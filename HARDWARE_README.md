# SHOOT 01 — 조립 · 플래시 · 실행 안내

USB OBS 촬영 컨트롤러 프로토타입의 조립과 실행 절차입니다.
설계 근거는 `REQUIREMENTS.md`, `ARCHITECTURE.md`, 핀 연결은 `WIRING.md`,
부품 목록은 `BOM.csv`, 공식 출처는 `HARDWARE_SOURCES.md`를 참조하세요.

## 1. 배선
`WIRING.md` 표대로 점퍼 와이어를 연결합니다.
- OLED: GPIO8(SDA), GPIO9(SCL), 3.3V, GND — 주소 0x3C
- 버튼 3개: GPIO4(REC), GPIO5(장면 다음), GPIO6(장면 이전) ↔ GND (INPUT_PULLUP)
- LED: GPIO7 → 220Ω → LED 애노드, 캐소드 GND
- GPIO35·36·37은 연결하지 않습니다 (N16R8 옥탈 PSRAM 점유).
- OLED 모듈에 I2C 풀업이 내장돼 있는지 구매 변형 문서로 확인하고,
  없으면 SDA/SCL에 4.7kΩ 풀업을 추가합니다. (실물 확인 필요)

## 2. 펌웨어 빌드 · 업로드
PlatformIO가 필요합니다.

```sh
pio run -d firmware            # 빌드만 (디지털 검증)
pio run -d firmware -t upload  # 보드에 업로드 (네이티브 USB 포트 사용)
pio device monitor -d firmware # 시리얼 모니터 (선택)
```

빌드 환경: `esp32-s3-devkitc-1`, Arduino 프레임워크, 네이티브 USB CDC.
라이브러리(Adafruit SSD1306/GFX/BusIO)는 `lib_deps`에서 받습니다.

## 3. OBS 설정
1. OBS Studio > 도구 > WebSocket 서버 설정: 서버 활성화 + 인증 비밀번호 설정.
2. 비밀번호는 파일에 적지 않습니다. 아래처럼 환경변수로만 전달합니다.

## 4. 브리지 실행
```sh
OBS_PASSWORD='설정한비밀번호' python3 host/obs_bridge.py
# 포트 직접 지정: --port /dev/cu.usbmodemXXXX  (macOS)
# OBS 호스트/포트가 다르면: --host 127.0.0.1 --ws-port 4455
```

동작 확인 순서:
1. OLED에 `LINK LOST`가 사라지고 `READY` + 장면명이 표시되는지 확인합니다.
2. REC 버튼을 누르면 OBS 녹화가 토글되고, OLED 경과 시간과 LED가 **실제 녹화 상태**를 따라갑니다.
3. 장면 버튼으로 장면이 전환되는지, LED가 버튼 자체가 아닌 OBS 상태로 켜지는지 확인합니다.
4. USB를 뽑으면 OLED에 `LINK LOST`가 표시되는지 확인합니다.

## 5. 케이스
- 원본: `enclosure/enclosure.scad` (파라메트릭, `-D part="bottom"|"top"`)
- 출력물: `enclosure/bottom.stl`, `enclosure/top.stl`
- 보드 포켓 치수는 실측 전 가정값 파라미터입니다. 실물 보드를 재고
  `board_w/board_l/board_x/board_y`를 맞춘 뒤 다시 내보내세요.
- 미리보기: `preview/index.html` 또는 루트 `1-controller-3d.html`
  (시뮬레이션 — 실제 USB/OBS를 제어하지 않습니다)

## 6. 미검증 (실물 확인 필요)
실제 버튼/LED/OLED 동작, USB 전류 실측, 포트·구멍 공차, 실제 OBS 연동 성공 여부는
실물 제작 후 확인해야 합니다. 자세한 목록은 `HARDWARE_VERIFICATION.md`에 있습니다.
구매·제작 발주·유료 생성은 이 저장소에서 수행하지 않았습니다.
