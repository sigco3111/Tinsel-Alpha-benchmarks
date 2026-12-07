# 아키텍처 — USB OBS 촬영 컨트롤러

```
[물리 버튼 3개]        [ESP32-S3 펌웨어]          [호스트 브리지]           [OBS Studio]
 REC/장면+/-  ──GPIO──▶  디바운스+seq             Python stdlib
                            │  USB CDC (JSON)        WebSocket v5
  OLED 0.96"  ◀──I2C──  화면 표시            ───────────────────▶  녹화 토글/장면전환
  LED(빨강)   ◀──GPIO7─  실제 녹화상태 LED         상태 폴링(1초)
```

## 보드 고정
- **ESP32-S3-DevKitC-1-N16R8** (ESP32-S3-WROOM-1 모듈, 16MB Flash, 8MB Octal PSRAM)
- 옥탈 PSRAM/N16R8 구성에서는 GPIO35·36·37이 모듈 내부 SPI에 쓰여 외부 사용 불가.
  이 핀들은 배선에 사용하지 않는다.
- 네이티브 USB는 GPIO19(D-) / GPIO20(D+) — 보드 USB 포트 사용.

## 핀 배정 (상세는 WIRING.md)

| 기능 | GPIO | 비고 |
|---|---|---|
| OLED SDA | 8 | I2C, 주소 0x3C, 3.3V |
| OLED SCL | 9 | I2C |
| REC 버튼 | 4 | 접점-그라운드, INPUT_PULLUP |
| 장면 다음 | 5 | 접점-그라운드, INPUT_PULLUP |
| 장면 이전 | 6 | 접점-그라운드, INPUT_PULLUP |
| 녹화 LED | 7 | 220Ω 직렬 → LED 애노드 |

## 프로토콜 (USB CDC, JSON 라인, \n 종료)

펌웨어 → 브리지 (버튼 이벤트, `seq`는 중복 방지용 단조 증가):
```json
{"type":"button","action":"toggle_rec","seq":1}
{"type":"button","action":"scene_next","seq":2}
{"type":"button","action":"scene_prev","seq":3}
```

브리지 → 펌웨어 (실제 OBS 상태, 주기적 전송):
```json
{"type":"state","recording":true,"timecode":"00:03:12","scene":"메인","connected":true}
{"type":"state","recording":false,"timecode":"","scene":"메인","connected":true}
```

- LED 규칙: `recording:true` 일 때만 점등. 버튼을 눌렀다는 이유만으로 켜지 않는다.
- 연결 끊김 규칙: 브리지 프레임이 3초 이상 없으면 OLED에 `LINK LOST`, LED 소등.
- 중복 명령 방지: 브리지는 마지막으로 처리한 `seq`를 기억하고 같은 `seq`는 무시한다.

## OBS WebSocket v5
- 인증: `secret = base64(sha256(password + salt))`,
  `auth = base64(sha256(secret + challenge))` (공식 프로토콜 인증 절차)
- 요청: `ToggleRecord`, `SetCurrentProgramScene`, `GetRecordStatus`, `GetSceneList`
- 브리지는 1초마다 `GetRecordStatus`를 폴링해 실제 상태를 펌웨어로 보낸다.
- 연결이 끊기면 지수 백오프로 재연결을 시도한다.

## 전원 예산 (근사, 실측 아님)
| 부하 | 전류 가정 |
|---|---|
| ESP32-S3 보드 (Wi-Fi 끔) | 최대 약 160mA |
| SSD1306 OLED 128x64 | 약 20mA |
| LED (220Ω) | 약 8mA |
| 버튼 풀업 | 무시 가능 |
| **합계** | **약 190mA → USB 2.0 500mA 예산 안에 여유** |

정확한 수치는 데이터시트 조건과 실측으로 확인해야 한다. 무선 라디오는 끄고 쓴다.

## 통신 범위 밖 (미검증)
실물 배선, USB 열거, 실제 OBS 연동, 전류 실측, 기계 공차는 실물 제작 후 확인한다.
