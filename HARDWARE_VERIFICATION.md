# 하드웨어 검증 기록 (05 — USB OBS 촬영 컨트롤러)

실제로 실행한 디지털 검증만 기록합니다. 실물로만 확인 가능한 항목은 미검증으로 구분합니다.
실물 제작이나 실제 기기 테스트를 했다고 주장하지 않습니다.

## 실행한 검증

### 1. 펌웨어 빌드 — 성공
- 환경: PlatformIO Core 6.2.0, macOS(arm64), 보드 `esp32-s3-devkitc-1`, Arduino 프레임워크
- 명령: `pio run -d firmware`
- 결과: **SUCCESS** (308.56초), 종료 코드 0
  - RAM 7.5% (24,416 / 327,680 bytes)
  - Flash 9.9% (331,877 / 3,342,336 bytes)
  - `firmware.bin` (ESP32-S3 이미지) 생성 완료
- 참고: 첫 시도에서 패키지 미러 1곳의 DNS 해석 실패가 있었으나
  PlatformIO가 다른 미러로 자동 전환해 설치를 완료했습니다.

### 2. CAD (OpenSCAD) — STL 생성 성공
- 도구: OpenSCAD 2021.01 CLI
- `enclosure/enclosure.scad`에서 `-D part="bottom"` / `"top"`으로 각각 내보냈습니다.
  - `enclosure/bottom.stl` (176,340 bytes)
  - `enclosure/top.stl` (169,863 bytes)
- 보드 포켓·USB 슬롯·버튼/OLED 구멍 위치는 **가정값 파라미터**이며,
  실물 보드 실측 후 확정해야 합니다 (`enclosure.scad` 주석과 HARDWARE_SOURCES.md 참조).

### 3. 브리지 문법 검사 — 통과
- `python3 -m py_compile host/obs_bridge.py` 통과 (표준 라이브러리만 사용).

### 4. 3D 미리보기 렌더링 — 확인
- `preview/index.html` / `1-controller-3d.html`을 로컬 서버에서 헤드리스 Chrome으로 열어
  스크린샷 `shots/controller-3d-final.png`를 확인했습니다 (케이스 열림 상태, OLED READY 표시).
- 미리보기는 시뮬레이션입니다. 실제 USB/OBS를 제어하지 않습니다.

## 미검증 항목 (실물 제작 후 확인 필요)
- 실제 ESP32-S3 보드에서의 펌웨어 동작 (부팅, USB CDC 열거, 시리얼 송수신)
- 버튼 디바운스 실동작, OLED I2C 통신(주소 0x3C, 풀업 내장 여부), LED 전류
- USB 전류 실측과 전원 예산 확정
- 실제 OBS Studio와의 WebSocket 연동 성공 여부, 녹화 상태 동기화 정확도
- 케이스 실측 치수: 보드 외곽, USB 포트 위치, 버튼·OLED 간격, 나사 공차, 간섭 여부
- 구매 부품의 정확한 변형 확정 (버튼·LED 등 BOM에 "미확정"으로 표기한 항목)

## 인수 테스트 체크리스트 (실물 제작 시)
1. 전원 투입 시 OLED에 SHOOT 01 부팅 화면이 표시되는가
2. 브리지 실행 시 OLED가 LINK LOST에서 READY로 바뀌는가
3. REC 버튼 → OBS 녹화 시작, OLED 경과 시간 증가, LED 점등이 실제 녹화 상태와 일치하는가
4. 장면 이전/다음 버튼으로 OBS 프로그램 장면이 전환되는가
5. USB 단선 시 OLED에 LINK LOST가 표시되고 LED가 꺼지는가
6. 케이스에 보드·버튼·OLED가 공차 내로 들어가고 나사 체결이 가능한가
