# 호스트 브리지 (host/)

ESP32-S3 펌웨어(USB CDC JSON 라인)와 OBS Studio(obs-websocket v5)를 잇는 Python 브리지입니다.
표준 라이브러리만 사용합니다 (pip 설치 불필요).

## 실행
1. OBS Studio에서 도구 > WebSocket 서버 설정을 열고 서버를 활성화한 뒤 인증 비밀번호를 설정합니다.
2. 펌웨어를 업로드하고 USB 케이블로 연결합니다.
3. 브리지를 실행합니다:

```sh
OBS_PASSWORD='설정한비밀번호' python3 host/obs_bridge.py
# 포트를 직접 지정하려면:
OBS_PASSWORD='...' python3 host/obs_bridge.py --port /dev/cu.usbmodemXXXXXXXX
```

비밀번호는 환경변수로만 전달합니다. 코드나 설정 파일에 넣지 않습니다.

## 동작
- 펌웨어 버튼 이벤트(`toggle_rec`, `scene_next`, `scene_prev`)를 받아 OBS 요청으로 변환합니다.
- 1초마다 `GetRecordStatus`를 폴링해 **실제** 녹화 상태를 펌웨어로 돌려보냅니다.
  펌웨어 LED와 OLED 경과 시간은 이 실제 상태로 구동됩니다.
- 같은 `seq`의 중복 이벤트는 무시합니다.
- OBS 연결이 끊기면 지수 백오프로 재연결합니다.

미검증: 실제 OBS 환경에서의 연동 성공, 시리얼 포트 열거, USB CDC 동작은 실물로 확인해야 합니다.
