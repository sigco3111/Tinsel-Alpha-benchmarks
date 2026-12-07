// SHOOT 01 — 파라메트릭 케이스 (2파트 하우징)
// 사용법:
//   openscad -o bottom.stl -D part="bottom" enclosure.scad
//   openscad -o top.stl    -D part="top"    enclosure.scad
//
// 정직한 전제: 보드 외곽 치수는 제조사 DXF 도면 범위(약 44.4x74.2mm EXTMAX)를
// 확정 치수로 단정할 수 없어 파라미터 가정값으로 분리했다. 실물 보드를 실측한 뒤
// board_w/board_l/board_x/board_y 만 바꾸면 포켓이 따라간다. (HARDWARE_SOURCES.md 참조)

part = "bottom";            // "bottom" | "top"  (-D part=... 로 지정)

// ---- 전체 외형 (가정값, 실측 후 확정) ----
case_w   = 112;             // X
case_d   = 88;              // Y
wall     = 2.4;
floor_h  = 2.4;
bot_h    = 16;              // 바닥 파트 높이
top_h    = 10;              // 뚜껑 파트 높이

// ---- 보드 포켓 (가정값 파라미터) ----
board_w  = 52;              // 실측 전 가정값
board_l  = 74;              // 실측 전 가정값
board_x  = 0;               // 케이스 중심 기준 보드 중심 X
board_y  = 0;               // 케이스 중심 기준 보드 중심 Y
pocket_clearance = 0.6;     // 치수 여유 (mm)
pocket_depth = 3.0;
standoff_h = 4.0;           // 보드 지지 기둥 높이

// ---- 구멍/창 위치 (가정값) ----
oled_w = 30; oled_h = 13;   // 0.96인치 OLED 활성 영역 근사 + 여유
oled_x = 0;  oled_y = 30;
btn_r  = 3.4;               // 버튼 구멍 반지름 (6mm 택트 가정)
btn_y  = -26;
btn_xs = [-28, 0, 28];
led_r  = 1.8;
led_x  = 34; led_y = 30;
usb_w  = 12; usb_h = 5;     // 후면 USB 슬롯 (가정값)
screw_x = case_w/2 - 6;
screw_y = case_d/2 - 6;
screw_r = 1.6;              // M3 나사 구멍 근사

module rounded_box(w, d, h, r) {
    hull() {
        for (sx = [-1, 1], sy = [-1, 1])
            translate([sx*(w/2-r), sy*(d/2-r), 0]) cylinder(h=h, r=r, $fn=32);
    }
}

module screw_holes() {
    for (sx = [-1, 1], sy = [-1, 1])
        translate([sx*screw_x, sy*screw_y, -1]) cylinder(h=40, r=screw_r, $fn=24);
}

module bottom() {
    difference() {
        // 바닥 본체
        rounded_box(case_w, case_d, bot_h, 6);
        // 내부 공동
        translate([0, 0, floor_h])
            rounded_box(case_w - 2*wall, case_d - 2*wall, bot_h, 4);
        // 보드 포켓
        translate([board_x, board_y, floor_h + standoff_h - pocket_depth])
            cube([board_w + 2*pocket_clearance, board_l + 2*pocket_clearance, pocket_depth + 4], center=true);
        // 후면 USB 슬롯 (Y-쪽 벽)
        translate([board_x, -case_d/2, floor_h + standoff_h + 1])
            cube([usb_w, wall + 4, usb_h], center=true);
        screw_holes();
    }
    // 보드 지지 기둥 4개
    for (sx = [-1, 1], sy = [-1, 1])
        translate([board_x + sx*(board_w/2 - 5), board_y + sy*(board_l/2 - 5), floor_h])
            cylinder(h=standoff_h, r=3, $fn=24);
    // OLED 지지대 (대략 위치)
    translate([oled_x, oled_y, floor_h]) cube([oled_w + 4, oled_h + 4, 2], center=true);
}

module top() {
    difference() {
        translate([0, 0, 0]) rounded_box(case_w, case_d, top_h, 6);
        // 내부 공동 (위에서 파냄)
        translate([0, 0, -1])
            rounded_box(case_w - 2*wall, case_d - 2*wall, top_h - 1.6, 4);
        // OLED 창
        translate([oled_x, oled_y, -1])
            cube([oled_w, oled_h, top_h + 2], center=true);
        // 버튼 구멍 3개
        for (x = btn_xs)
            translate([x, btn_y, -1]) cylinder(h=top_h + 2, r=btn_r, $fn=24);
        // LED 구멍
        translate([led_x, led_y, -1]) cylinder(h=top_h + 2, r=led_r, $fn=20);
        screw_holes();
    }
}

if (part == "top") top(); else bottom();
