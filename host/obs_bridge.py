#!/usr/bin/env python3
"""SHOOT 01 브리지 — ESP32-S3 펌웨어(USB CDC JSON 라인)와 OBS WebSocket v5를 잇는다.

표준 라이브러리만 사용한다 (외부 의존성 없음).
  - 시리얼: /dev/cu.* , /dev/ttyUSB* 등 OS별 포트 탐색 + --port 지정
  - WebSocket: 소켓으로 직접 구현한 최소 클라이언트 (프레임 마스킹/수신 파싱, 핑 응답)
  - OBS 인증: secret = base64(sha256(password+salt)), auth = base64(sha256(secret+challenge))

사용법:
  OBS_PASSWORD=xxxx python3 host/obs_bridge.py [--port /dev/cu.usbmodem...] [--host 127.0.0.1] [--ws-port 4455]

OBS 쪽 설정: 도구 > WebSocket 서버 설정에서 서버를 켜고 인증을 설정한다.
비밀번호는 파일에 넣지 않고 환경변수 OBS_PASSWORD 로만 전달한다.
"""
import argparse
import base64
import glob
import hashlib
import json
import os
import random
import socket
import struct
import sys
import threading
import time

# ---------------------------------------------------------------- OBS WebSocket

class ObsWebSocket:
    def __init__(self, host, port, password):
        self.host, self.port, self.password = host, port, password
        self.sock = None
        self.send_lock = threading.Lock()
        self.req_id = 0
        self.pending = {}   # requestId -> (event, result)
        self.lock = threading.Lock()
        self.scene = "-"
        self.recording = False
        self.connected = False

    # -- 프레임 송수신 -------------------------------------------------------
    def _send_frame(self, payload: bytes, opcode=0x1):
        mask = os.urandom(4)
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
        header = bytes([0x80 | opcode])
        ln = len(payload)
        if ln < 126:
            header += bytes([0x80 | ln])
        elif ln < 65536:
            header += bytes([0x80 | 126]) + struct.pack("!H", ln)
        else:
            header += bytes([0x80 | 127]) + struct.pack("!Q", ln)
        with self.send_lock:
            self.sock.sendall(header + mask + masked)

    def _recv_exact(self, n):
        buf = b""
        while len(buf) < n:
            chunk = self.sock.recv(n - len(buf))
            if not chunk:
                raise ConnectionError("OBS 연결 끊김")
            buf += chunk
        return buf

    def _read_message(self):
        # 조각난 프레임은 하나로 합친다 (OBS 메시지는 보통 단일 프레임).
        parts = b""
        while True:
            b1, b2 = self._recv_exact(2)
            fin = b1 & 0x80
            opcode = b1 & 0x0F
            ln = b2 & 0x7F
            if ln == 126:
                ln = struct.unpack("!H", self._recv_exact(2))[0]
            elif ln == 127:
                ln = struct.unpack("!Q", self._recv_exact(8))[0]
            if b2 & 0x80:
                self._recv_exact(4)  # 서버 프레임은 마스킹되지 않지만 방어적으로 소비
            payload = self._recv_exact(ln) if ln else b""
            if opcode == 0x9:  # ping -> pong
                self._send_frame(payload, opcode=0xA)
                continue
            if opcode == 0x8:
                raise ConnectionError("OBS가 연결을 닫음")
            parts += payload
            if fin:
                return parts

    def _send_json(self, obj):
        self._send_frame(json.dumps(obj).encode())

    # -- 연결/인증 -----------------------------------------------------------
    def connect(self):
        self.sock = socket.create_connection((self.host, self.port), timeout=10)
        key = base64.b64encode(os.urandom(16)).decode()
        req = (
            f"GET / HTTP/1.1\r\nHost: {self.host}:{self.port}\r\n"
            "Upgrade: websocket\r\nConnection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n"
            "Sec-WebSocket-Protocol: obswebsocket.json\r\n\r\n"
        )
        self.sock.sendall(req.encode())
        resp = b""
        while b"\r\n\r\n" not in resp:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise ConnectionError("핸드셰이크 실패")
            resp += chunk
        if b"101" not in resp.split(b"\r\n", 1)[0]:
            raise ConnectionError(f"핸드셰이크 거부: {resp[:200]!r}")

        hello = json.loads(self._read_message())
        d = hello.get("d", {})
        auth = None
        if d.get("authenticationRequired"):
            salt, challenge = d["salt"], d["challenge"]
            secret = base64.b64encode(
                hashlib.sha256((self.password + salt).encode()).digest()).decode()
            auth = base64.b64encode(
                hashlib.sha256((secret + challenge).encode()).digest()).decode()
        ident = {"op": 1, "d": {"rpcVersion": 1}}
        if auth:
            ident["d"]["authentication"] = auth
        self._send_json(ident)
        # Identified(op=2) 까지 읽는다.
        while True:
            msg = json.loads(self._read_message())
            if msg.get("op") == 2:
                break
        self.connected = True
        threading.Thread(target=self._reader, daemon=True).start()

    def _reader(self):
        try:
            while True:
                msg = json.loads(self._read_message())
                op = msg.get("op")
                if op == 5:  # RequestResponse
                    d = msg.get("d", {})
                    with self.lock:
                        ev = self.pending.pop(d.get("requestId"), None)
                    if ev:
                        status = d.get("requestStatus", {})
                        ev.set()
                        ev.result = d.get("responseData", {}) if status.get("result") else {}
                elif op == 6:  # Event
                    d = msg.get("d", {})
                    etype = d.get("eventType", "")
                    data = d.get("eventData", {})
                    if etype in ("RecordStateChanged", "RecordStatusChanged"):
                        self.recording = bool(data.get("outputActive", self.recording))
                    if etype == "CurrentProgramSceneChanged":
                        self.scene = data.get("currentProgramSceneName", self.scene)
        except Exception:
            self.connected = False

    def request(self, request_type, request_data=None, timeout=8):
        with self.lock:
            self.req_id += 1
            rid = str(self.req_id)
        ev = threading.Event()
        ev.result = {}
        with self.lock:
            self.pending[rid] = ev
        self._send_json({"op": 6, "d": {
            "requestType": request_type, "requestId": rid,
            "requestData": request_data or {}}})
        if ev.wait(timeout):
            return ev.result
        with self.lock:
            self.pending.pop(rid, None)
        return {}

    def close(self):
        self.connected = False
        try:
            if self.sock:
                self.sock.close()
        except OSError:
            pass


# ---------------------------------------------------------------- 시리얼

def find_serial_port(explicit=None):
    if explicit:
        return explicit
    patterns = ["/dev/cu.usbmodem*", "/dev/cu.usbserial*", "/dev/ttyUSB*",
                "/dev/ttyACM*", "/dev/cu.SLAB*"]
    for pat in patterns:
        hits = sorted(glob.glob(pat))
        if hits:
            return hits[0]
    return None


class SerialBridge:
    """POSIX termios 기반 최소 시리얼 (외부 라이브러리 없음)."""

    def __init__(self, path):
        import termios
        self.path = path
        self.fd = os.open(path, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
        attrs = termios.tcgetattr(self.fd)
        attrs[0] = 0                      # c_iflag
        attrs[1] = 0                      # c_oflag
        attrs[2] = attrs[2] & ~termios.PARENB | termios.CS8 | termios.CREAD | termios.CLOCAL
        attrs[3] = 0                      # c_lflag (canonical 끔)
        attrs[4] = termios.B115200
        attrs[5] = termios.B115200
        attrs[6][termios.VMIN] = 0
        attrs[6][termios.VTIME] = 2
        termios.tcsetattr(self.fd, termios.TCSANOW, attrs)
        self.buf = b""

    def readline(self, timeout=0.2):
        end = time.time() + timeout
        while time.time() < end:
            if b"\n" in self.buf:
                line, self.buf = self.buf.split(b"\n", 1)
                return line.decode("utf-8", "replace").strip()
            try:
                chunk = os.read(self.fd, 1024)
                if chunk:
                    self.buf += chunk
                else:
                    time.sleep(0.02)
            except BlockingIOError:
                time.sleep(0.02)
        return None

    def write_line(self, text):
        os.write(self.fd, (text + "\n").encode())

    def close(self):
        try:
            os.close(self.fd)
        except OSError:
            pass


# ---------------------------------------------------------------- 메인 루프

def main():
    ap = argparse.ArgumentParser(description="SHOOT 01 브리지 (펌웨어 <-> OBS)")
    ap.add_argument("--port", default=None, help="시리얼 포트 (미지정 시 자동 탐색)")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--ws-port", type=int, default=4455)
    args = ap.parse_args()

    port = find_serial_port(args.port)
    if not port:
        print("시리얼 포트를 찾지 못했습니다. --port 로 지정하세요.", file=sys.stderr)
        return 2
    password = os.environ.get("OBS_PASSWORD", "")

    serial = SerialBridge(port)
    print(f"시리얼 연결: {port}")

    obs = ObsWebSocket(args.host, args.ws_port, password)
    last_seq = -1
    scenes = []
    scene_idx = 0

    def ensure_obs():
        nonlocal scenes, scene_idx
        backoff = 1
        while not obs.connected:
            try:
                obs.connect()
                data = obs.request("GetSceneList")
                names = [s.get("sceneName", "") for s in data.get("scenes", [])]
                cur = data.get("currentProgramSceneName", "")
                if names:
                    scenes = names
                    scene_idx = names.index(cur) if cur in names else 0
                st = obs.request("GetRecordStatus")
                obs.recording = bool(st.get("outputActive", False))
                print(f"OBS 연결됨 (장면 {len(scenes)}개)")
                return
            except Exception as e:
                print(f"OBS 재연결 대기 ({backoff}s): {e}")
                obs.close()
                time.sleep(backoff)
                backoff = min(backoff * 2, 30)

    ensure_obs()
    last_poll = 0.0
    try:
        while True:
            if not obs.connected:
                ensure_obs()

            line = serial.readline()
            if line:
                try:
                    msg = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if msg.get("type") == "button":
                    seq = msg.get("seq", -1)
                    if seq == last_seq:      # 중복 명령 무시
                        continue
                    last_seq = seq
                    action = msg.get("action")
                    if action == "toggle_rec":
                        obs.request("ToggleRecord")
                        st = obs.request("GetRecordStatus")
                        obs.recording = bool(st.get("outputActive", obs.recording))
                    elif action in ("scene_next", "scene_prev") and scenes:
                        step = 1 if action == "scene_next" else -1
                        scene_idx = (scene_idx + step) % len(scenes)
                        obs.request("SetCurrentProgramScene",
                                    {"sceneName": scenes[scene_idx]})
                        obs.scene = scenes[scene_idx]

            now = time.time()
            if now - last_poll >= 1.0:       # 실제 녹화 상태 폴링
                last_poll = now
                st = obs.request("GetRecordStatus", timeout=3)
                if st:
                    was = obs.recording
                    obs.recording = bool(st.get("outputActive", was))
                tc = ""
                if obs.recording:
                    ms = int(st.get("outputDuration", 0)) if st else 0
                    s = ms // 1000
                    tc = f"{s // 3600:02d}:{(s % 3600) // 60:02d}:{s % 60:02d}"
                serial.write_line(json.dumps({
                    "type": "state", "recording": obs.recording,
                    "timecode": tc, "scene": obs.scene, "connected": True}))
    except KeyboardInterrupt:
        pass
    finally:
        serial.write_line(json.dumps({
            "type": "state", "recording": False, "timecode": "",
            "scene": obs.scene, "connected": False}))
        serial.close()
        obs.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
