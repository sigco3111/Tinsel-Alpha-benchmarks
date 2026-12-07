# 하드웨어 공식 출처

구매·제작 전에 각 항목을 공식 문서로 다시 확인한다. 아래는 설계 시 확인한 출처와 항목이다.

| # | 출처 | URL | 확인한 항목 |
|---|---|---|---|
| 1 | Espressif ESP32-S3-DevKitC-1 사용자 가이드 v1.1 | https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32s3/esp32-s3-devkitc-1/user_guide_v1.1.html | 보드 변형표(N16R8 = WROOM-1/16MB/8MB 옥탈 PSRAM), J1/J3 핀 테이블(GPIO4·5·6·7·8·9·19·20 위치), 옥탈 구성에서 GPIO35~37 점유 주의, 네이티브 USB 포트 존재, RGB LED는 GPIO38(v1.1) |
| 2 | Espressif ESP32-S3 데이터시트 | https://www.espressif.com/sites/default/files/documentation/esp32-s3_datasheet_en.pdf | GPIO 전기적 특성·출력 전류 한계 참고 |
| 3 | Adafruit 모노크롬 OLED 브레이크아웃 가이드 | https://learn.adafruit.com/monochrome-oled-breakouts | SSD1306 컨트롤러, I2C 옵션, 0.96인치 STEMMA QT 변형의 자동 리셋/연결 방식 |
| 4 | obs-websocket v5 프로토콜 | https://github.com/obsproject/obs-websocket/blob/master/docs/generated/protocol.md | 인증 절차(SHA256 이중 해시 + base64), ToggleRecord, SetCurrentProgramScene, GetRecordStatus, GetSceneList 요청 이름 |
| 5 | OpenSCAD 공식 사이트 | https://openscad.org/ | 파라메트릭 CAD 원본 형식(.scad)과 STL 내보내기 |
| 6 | PlatformIO (ESP32-S3 보드 정의) | https://platformio.org/platforms/espressif32 | `esp32-s3-devkitc-1` 보드, Arduino 프레임워크, 네이티브 USB 빌드 옵션 |

## 치수에 대한 정직한 기록
- Espressif가 제공하는 DevKitC-1 치수 DXF의 도면 범위($EXTMAX)는 약 44.4 × 74.2mm였으나,
  이는 도면 극한값이지 보드 외곽 치수라고 단정할 수 없다.
- 따라서 `enclosure/enclosure.scad`에서는 보드 포켓을 **가정값 파라미터**
  (`board_w=52, board_l=74, pocket_clearance=0.6` 등)로 분리했고,
  실물 보드를 실측한 뒤 파라미터만 바꾸도록 했다. 가정값을 제조사 치수라고 주장하지 않는다.
- USB 포트 위치·버튼/OLED 실측 간격도 구매한 부품 실측 후 확정해야 한다 (미검증).
