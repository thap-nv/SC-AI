# HỒ SƠ YÊU CẦU KỸ THUẬT

**CÔNG TY CỔ PHẦN CÀ PHÊ HÒA TAN TRUNG NGUYÊN**
*Nhà máy Trung Nguyên Legend — KCN Tân Đông Hiệp, TP. Hồ Chí Minh*

**DỰ ÁN:**

## HỆ THỐNG AI GOVERNANCE CENTER — GIÁM SÁT NHÂN SỰ & TUÂN THỦ SẢN XUẤT

*(AI-Powered Compliance & Governance Center for Manufacturing Facility)*

> Tài liệu nội bộ — Chỉ lưu hành trong phạm vi đấu thầu

> Ghi chú chuyển đổi: bản Markdown này được chép lại từ bản scan PDF `HS_Ky_Thuat_AI_Governance_Center_TNG-1-6-2026.pdf` (21 trang, scan ngày 02/06/2026). Số trang gốc được đánh dấu bằng chú thích `<!-- Trang N -->`.

---

<!-- Trang 2 -->

## PHẦN A: TỔNG QUAN DỰ ÁN

### A.1. Giới thiệu tổ chức phát hành

Công ty Cổ phần Cà Phê Hòa Tan Trung Nguyên (sau đây gọi là "Trung Nguyên Legend") là doanh nghiệp hàng đầu trong lĩnh vực sản xuất và kinh doanh cà phê tại Việt Nam. Nhà máy tại Khu A, Khu Công nghiệp Tân Đông Hiệp, phường Dĩ An, TP. Hồ Chí Minh vận hành liên tục 3 ca/ngày với khoảng 40 nhân viên mỗi ca.

Trong khuôn khổ chiến lược chuyển đổi số và nâng cao quản trị sản xuất, Trung Nguyên Legend phát hành Hồ sơ Yêu cầu Kỹ thuật này để mời các nhà thầu có đủ năng lực tham gia báo giá triển khai Hệ thống AI Governance Center.

### A.2. Bối cảnh & Vấn đề cần giải quyết

Hiện tại, nhà máy đã được trang bị hệ thống 113 camera Advidia phục vụ ghi hình thụ động. Tuy nhiên, hệ thống camera hiện tại chưa có khả năng phân tích AI tự động, dẫn đến các vấn đề sau:

- Quy trình rửa tay 6 bước (chuẩn WHO) trước khi vào phòng sạch không được giám sát tự động; việc tuân thủ phụ thuộc hoàn toàn vào ý thức cá nhân và kiểm tra thủ công.
- Trang bị bảo hộ lao động (PPE) — khẩu trang, mũ/nón trùm đầu, màu đồng phục theo khu vực — chưa được kiểm tra tự động; xác minh thủ công dễ bỏ sót, đặc biệt ở ca đêm.
- An ninh hàng rào và cổng ra vào không có cảnh báo tự động khi phát hiện xâm nhập ngoài giờ quy định.
- Thiếu dữ liệu định lượng về tỷ lệ tuân thủ theo ca, khu vực, cá nhân để Ban lãnh đạo ra quyết định dựa trên bằng chứng.
- Không có nền tảng tập trung để quản lý chính sách, xử lý vi phạm và kiểm soát dữ liệu hình ảnh.

### A.3. Mục tiêu của dự án

- Tự động hóa giám sát tuân thủ quy trình rửa tay, PPE và an ninh cổng/hàng rào bằng công nghệ Camera AI.
- Thiết lập hệ thống cảnh báo đa kênh theo thời gian thực: còi/đèn tại chỗ và thông báo từ xa qua Zalo, Microsoft Teams, Email.
- Xây dựng nền tảng AI Governance Center tập trung: quản lý chính sách, quản trị dữ liệu, xử lý vi phạm và vận hành toàn hệ thống.
- Cung cấp dashboard KPI và báo cáo tuân thủ theo ca, khu vực, toàn nhà máy.
- Tích hợp với hệ thống ERP/HRM hiện hữu thông qua API mở để đồng bộ dữ liệu.
- Thiết kế kiến trúc linh hoạt, mở rộng được ra các nhà máy khác của Trung Nguyên Legend.

<!-- Trang 3 -->

### A.4. Phạm vi áp dụng

Hệ thống sẽ được triển khai tại Nhà máy Trung Nguyên Legend, Khu A, KCN Tân Đông Hiệp, TP. Hồ Chí Minh, bao gồm toàn bộ khu vực sản xuất (tầng trệt, lửng, tầng 1, tầng 2), khu vực rửa tay trước phòng sạch, hệ thống cổng ra vào và hàng rào bao quanh khu A.

Tổng số điểm camera kết nối ban đầu: 51 điểm (35 camera hiện hữu tích hợp lại + 16 camera mới lắp bổ sung), vận hành qua 10 thiết bị AI Edge Box phân tán.

---

## PHẦN B: PHẠM VI CUNG CẤP

### B.1. Tổng quan hạng mục

Nhà thầu cung cấp trọn gói (turnkey) toàn bộ giải pháp bao gồm phần cứng, phần mềm, triển khai, đào tạo và bảo hành. Phạm vi được chia thành 3 hạng mục chính:

| Hạng mục | Nội dung chính | Ghi chú |
|---|---|---|
| **A — Phần cứng** | Camera IP mới; AI Edge Box (thiết bị xử lý AI cạnh); Server trung tâm; Thiết bị mạng, UPS, phụ kiện; Lắp đặt, cấu hình, đấu nối hạ tầng | Nhà thầu chịu trách nhiệm toàn bộ |
| **B — Phần mềm** | Modules AI Camera (rửa tay, PPE, an ninh cổng, hàng rào); Nền tảng AI Governance Center (8 module quản trị); Tích hợp ERP/HRM; Toàn bộ source code và license | Phần mềm độc lập, không vendor lock-in |
| **C — Dịch vụ** | Triển khai, cấu hình tại nhà máy; Tích hợp 113 camera hiện hữu (Advidia); Đào tạo người dùng và quản trị viên; Tài liệu kỹ thuật và hướng dẫn vận hành; Bảo hành 12 tháng | Bao gồm fine-tuning AI tại thực địa |

### B.2. Phân tách hạng mục — Báo giá bắt buộc

Nhà thầu PHẢI tách biệt rõ ràng trong hồ sơ báo giá các mục sau đây. Không chấp nhận báo giá gộp chung phần cứng và phần mềm mà không có chi tiết từng dòng:

- Chi phí từng loại thiết bị phần cứng (camera, AI Box, server, switch, UPS, v.v.) — đơn giá và số lượng
- Chi phí phần mềm theo từng module/nhóm tính năng
- Chi phí dịch vụ triển khai, cài đặt, cấu hình
- Chi phí đào tạo
- Chi phí bảo hành hàng năm sau kỳ bảo hành miễn phí
- Chi phí duy trì và hỗ trợ vận hành hàng tháng/năm (nếu có)

### B.3. Những gì không nằm trong phạm vi

- Cải tạo điện, mạng nội bộ (trong trường hợp hạ tầng đã sẵn sàng — Trung Nguyên sẽ thông báo cụ thể)

<!-- Trang 4 -->

- Phát triển module ERP/HRM của bên thứ ba (chỉ yêu cầu API connector từ phía hệ thống AI)
- Mua bổ sung camera cho 62 điểm camera Advidia không thuộc nhóm 51 điểm được tích hợp AI

---

## PHẦN C: YÊU CẦU KỸ THUẬT PHẦN CỨNG

### C.1. Kiến trúc tổng thể phần cứng (on prem)

Yêu cầu kiến trúc Full Edge AI: toàn bộ suy diễn AI (inference) phải thực hiện tại thiết bị AI Edge Box đặt gần camera, KHÔNG xử lý AI trên server trung tâm. Server (on prem) chỉ đảm nhận lưu trữ sự kiện, metadata, video và vận hành nền tảng Governance. Yêu cầu này nhằm đảm bảo độ trễ dưới 1 giây và khả năng vận hành độc lập khi mạng gián đoạn.

Luồng dữ liệu yêu cầu: Camera → RTSP → AI Edge Box (inference tại chỗ) → Server (metadata, event, snapshot, video clip). Nhà thầu có thể đề xuất kiến trúc khác nhưng phải chứng minh đáp ứng yêu cầu độ trễ và khả năng vận hành offline.

### C.2. Camera IP

Yêu cầu tối thiểu cho 17 camera IP ADVIDIA M-29-V bổ sung:

| Thông số | Yêu cầu tối thiểu | Ghi chú |
|---|---|---|
| **Độ phân giải** | 2MP, 1920×1080 @ ≥ 25fps | Full HD ổn định |
| **Cảm biến** | 1/2.7" Progressive Scan CMOS trở lên | |
| **Hồng ngoại** | IR range ≥ 30m, tự động chuyển ngày/đêm | |
| **Chuẩn kết nối** | RJ45, PoE IEEE 802.3af, RTSP | ONVIF Profile S/G |
| **Giao thức** | IPv4, TCP/IP, UDP, RTSP, HTTP/HTTPS, SMTP | |
| **Bảo vệ** | IP66 trở lên | Môi trường nhà máy thực phẩm |
| **Nhiệt độ hoạt động** | -20°C đến 60°C | |
| **Góc nhìn ngang** | ≥ 80° (góc rộng) | |
| **Âm thanh** | Có microphone tích hợp (khuyến nghị) | |
| **Chứng nhận** | CE, FCC hoặc tương đương | |
| **Nguồn** | DC 12V hoặc PoE, tiêu thụ ≤ 12W | |
| **Giao thức bảo mật** | Hỗ trợ HTTPS, mã hóa stream | |

**Lưu ý:** 35 camera Advidia hiện hữu sẽ được tích hợp vào hệ thống thông qua RTSP. Nhà thầu phải đảm bảo tương thích và ổn định với toàn bộ 52 luồng camera.

### C.3. AI Edge Box (thiết bị xử lý AI cạnh)

Yêu cầu tối thiểu cho 10 AI Edge Box (9 vận hành + 1 dự phòng nóng):

<!-- Trang 5 -->

| Thông số | Yêu cầu tối thiểu | Ghi chú |
|---|---|---|
| **Hiệu năng AI** | ≥ 100 TOPS (INT8) | Xử lý ≥ 6 luồng 1080p/30fps đồng thời, bao gồm Pose Estimation |
| **CPU** | ≥ 8 nhân Arm 64-bit @ ≥ 1.9GHz | Arm Cortex-A78 hoặc tương đương trở lên |
| **GPU / NPU** | CUDA 11.x trở lên, TensorRT 8.x trở lên | Kiểm tra tương thích TensorRT trước khi đề xuất thiết bị |
| **RAM** | ≥ 16GB LPDDR5 (unified memory) | Đủ cho 3 model AI song song: Pose + Object + Tracking |
| **Lưu trữ hệ điều hành + models** | ≥ 256GB NVMe SSD M.2 | KHÔNG chấp nhận eMMC — I/O tốc độ cao cho model loading |
| **Kết nối mạng** | ≥ 2 cổng Gigabit Ethernet (ONVIF/RTSP) | 1 cổng camera, 1 cổng quản lý — tách biệt mạng |
| **USB** | ≥ 2 cổng USB 3.2 Gen 1 trở lên | Cho firmware update và thiết bị ngoại vi |
| **Nhiệt độ hoạt động** | 0°C đến 70°C liên tục | Có tản nhiệt thụ động/chủ động phù hợp môi trường nhà máy |
| **Công suất tiêu thụ** | ≤ 40W dưới tải đầy | Có quản lý nguồn tự động |
| **Vỏ bảo vệ** | IP54 tối thiểu, vỏ kim loại công nghiệp | KHÔNG chấp nhận vỏ nhựa; chứng nhận IP từ cơ quan độc lập |
| **Bảo vệ điện** | Chống sét lan truyền, bảo vệ quá áp ≥ 1500V | Surge protection bắt buộc — môi trường nhà máy |
| **Watchdog phần cứng** | Hardware watchdog timer | Tự reset ≤ 30 giây nếu hệ thống treo; không phụ thuộc software |
| **Kiểm thử FAT** | Burn-in test liên tục ≥ 72 giờ | Tại nhiệt độ hoạt động tối đa, có biên bản FAT đính kèm khi giao hàng |
| **AI Framework hỗ trợ** | TensorRT 8.x+, ONNX Runtime, DeepStream | Nhà thầu trình bày benchmark FPS thực tế trên thiết bị đề xuất |
| **Model AI bắt buộc chạy được** | YOLOv8/v9, Pose Estimation ≥17 keypoint, Multi-object Tracking (ByteTrack/DeepSORT) | Nhà thầu cung cấp bằng chứng benchmark |
| **Luồng xử lý đồng thời** | ≥ 6 luồng @ 1080p/30fps | Pose Estimation trên tất cả luồng đồng thời |
| **Nguồn** | 24/7 liên tục, hardware watchdog, auto-start | Khởi động tự động toàn bộ AI services sau khi phục hồi điện |
| **Chứng nhận thiết bị** | CE, FCC hoặc tương đương | Bắt buộc cung cấp chứng chỉ trước khi nghiệm thu |

### C.4. Server trung tâm (On prem)

Yêu cầu tối thiểu cho 1 server (**Dell/HP/IBM/HPE**) trung tâm đặt tại nhà máy:

<!-- Trang 6 -->

| Thông số | Yêu cầu tối thiểu | Ghi chú |
|---|---|---|
| **CPU** | ≥ 16 nhân, 32 luồng, ≥ 2.4GHz base / ≥ 3.2GHz Turbo | Intel Xeon Silver/Gold hoặc AMD EPYC Gen3 trở lên; KHÔNG dùng CPU desktop |
| **RAM** | ≥ 64GB ECC DDR4/DDR5, có thể nâng cấp lên 128GB | ECC bắt buộc; kiểm tra slot mở rộng |
| **RAID Controller** | RAID 5 hardware với cache ≥ 2GB, Battery-backed write cache | Không chấp nhận RAID phần mềm cho ổ dữ liệu |
| **Lưu trữ OS + DB** | ≥ 1TB NVMe SSD (RAID 1 gương 2 ổ) | OS, PostgreSQL, Redis, ứng dụng; tách vật lý với ổ dữ liệu |
| **Lưu trữ video/sự kiện** | ≥ 24TB usable sau RAID 5 (tối thiểu 4 ổ × 8TB+) | Lưu video clip + snapshot 51 camera ≥ 30 ngày @ 720p-1080p |
| **Kết nối mạng** | ≥ 2 cổng 10GbE hoặc 4 cổng GbE (teaming/bonding) | Bandwidth đủ cho 10 AI Box truyền đồng thời |
| **Quản lý từ xa** | iDRAC9 Enterprise, iLO5 hoặc tương đương | KVM over IP, virtual media, power control |
| **Form factor** | Rack 1U-2U hoặc Tower tương đương với bộ trượt rack | Dự phòng không gian rack cho mở rộng |
| **Hệ điều hành** | Ubuntu Server 22.04 LTS hoặc RHEL/Rocky Linux 9 | Hỗ trợ dài hạn ≥ 5 năm kể từ ngày lắp đặt |
| **Nguồn dự phòng** | Dual PSU hot-swap ≥ 800W | Redundant; hỗ trợ thay nóng mà không tắt server |
| **Chứng nhận** | Server từ nhà sản xuất cấp enterprise (Dell/ HPE) | Không chấp nhận white-box; cung cấp hợp đồng hỗ trợ nhà sản xuất |
| **Bảo hành phần cứng** | ≥ 3 năm Next Business Day on-site | Nhà sản xuất trực tiếp hỗ trợ, không qua trung gian |

### C.5. Thiết bị mạng & phụ trợ

Nhà thầu cung cấp và lắp đặt đầy đủ thiết bị phụ trợ bao gồm tối thiểu:

| Thiết bị | Yêu cầu tối thiểu | SL |
|---|---|---|
| **Switch PoE Managed (Cisco)** | ≥ 24 cổng PoE (802.3af/at), ≥ 4 cổng Uplink SFP+, throughput ≥ 32Gbps, VLAN, QoS | 1 |
| **UPS Rack/Tower (Cyber PP3KRT 3KVA)** | 3KVA, bảo vệ Server + Switch, thời gian dự phòng ≥ 10 phút khi đầy tải | 1 |
| **PDU** | ≥ 12 ổ cắm, Rack 1U, kiểu nối đất an toàn | 1 |
| **Thiết bị cảnh báo tại chỗ** | Loa/còi cảnh báo kết nối với AI Box, dải tần nghe rõ trong môi trường nhà máy | Theo vị trí |
| **Đèn cảnh báo** | Đèn LED cảnh báo 3 màu hoặc đèn chớp nháy tại điểm rửa tay/cổng | Theo vị trí |
| **Tablet Android (SamSung)** | ≥ 10", Android 11+, built-in speaker, dùng làm màn hình cảnh báo tại trạm kiểm soát | 1 |
| **Đầu đọc nhận diện khuôn mặt (tùy chọn)** | Màn hình ≥ 3.97", camera nhận diện, dùng cho điểm kiểm tra đầu ca | 1 |

### C.6. Phân bổ AI Box theo khu vực

Nhà thầu thiết kế và đề xuất phân bổ AI Box. Trung Nguyên Legend cung cấp sơ đồ mặt bằng chi tiết sau khi ký hợp đồng. Tham khảo phân bổ dự kiến:

<!-- Trang 7 -->

| AI Box | Khu vực giám sát | Camera kết nối | Chức năng AI chính |
|---|---|---|---|
| Box 1 | Trạm rửa tay bên trái | 1 (hiện hữu) | Giám sát rửa tay |
| Box 2 | Trạm rửa tay bên phải | 1 (hiện hữu) | Giám sát rửa tay |
| Box 3 | An ninh: hàng rào trái/cổng/kho 2 | 10 (9 cũ + 1 mới) | Phát hiện xâm nhập, kiểm soát cổng |
| Box 4 | An ninh: hàng rào cột cờ/kho 1 | 10 (5 cũ + 5 mới) | Phát hiện xâm nhập, kiểm soát cổng |
| Box 5 | An ninh: hàng rào sau/kho nguyên liệu | 5 (4 cũ + 1 mới) | Phát hiện xâm nhập |
| Box 6 | PPE: sản xuất tầng trệt | 7 (5 cũ + 2 mới) | Nhận diện mặt, kiểm tra PPE |
| Box 7 | PPE: sản xuất tầng lửng | 5 (3 cũ + 2 mới) | Kiểm tra PPE, phát hiện xâm nhập |
| Box 8 | PPE: sản xuất tầng 1 + lửng | 6 (4 cũ + 2 mới) | Kiểm tra PPE, phát hiện xâm nhập |
| Box 9 | PPE: sản xuất tầng 2 + khu còn lại | 6 (4 cũ + 2 mới) | Kiểm tra PPE |
| Box 10 | Dự phòng nóng (Hot Standby) | — | Linh hoạt thay thế box hỏng trong 30 phút |

---

## PHẦN D: YÊU CẦU CHỨC NĂNG PHẦN MỀM

### D.1. Tổng quan kiến trúc phần mềm

Phần mềm bao gồm ba nhóm chức năng chính: (i) Modules AI Camera thực thi trên AI Edge Box, (ii) Nền tảng AI Governance Center chạy trên server trung tâm, và (iii) Dịch vụ triển khai & tối ưu hóa. Nhà thầu sở hữu và bàn giao toàn bộ mã nguồn, không phụ thuộc vào dịch vụ cloud bên ngoài trong quá trình vận hành thường xuyên (ngoại trừ các tích hợp thông báo như Zalo, Teams có thể dùng cloud endpoint).

### D.2. Nhóm I: Modules AI Camera

#### D.2.1 Module giám sát quy trình rửa tay trước phòng sạch

*Đây là module cốt lõi và có yêu cầu kỹ thuật cao nhất trong toàn hệ thống. Nhà thầu phải trình bày giải pháp chi tiết cho từng yêu cầu dưới đây trong hồ sơ kỹ thuật.*

- Pose Estimation 17 keypoint trở lên: Sử dụng mô hình phát hiện điểm khớp xương toàn thân (full-body keypoint detection) với tối thiểu 17 điểm theo chuẩn COCO hoặc tương đương. Các điểm khớp bàn tay, cổ tay và ngón tay (21 keypoint/tay theo chuẩn MediaPipe Hand hoặc tương đương) phải được phát hiện riêng để đánh giá chính xác từng bước WHO.
- Nhận diện và đánh giá đúng trình tự 6 bước WHO: Hệ thống phải xác nhận từng bước được thực hiện ĐÚNG THỨ TỰ (Bước 1 → Bước 2 → ... → Bước 6). Phát hiện bỏ bước hoặc thực hiện sai trình tự là vi phạm ngay cả khi tổng thời gian đủ. Mỗi bước phải duy trì tối thiểu 2 giây. Tổng thời gian rửa tay ≥ 30 giây.

<!-- Trang 8 -->

- Person Re-ID và xử lý đồng thời: Theo dõi và phân biệt ≥ 2 người đang rửa tay đồng thời trên cùng khung hình. Mỗi người được gán ID riêng và đánh giá quy trình độc lập. Khi người rời khỏi và quay lại vùng trạm rửa tay, hệ thống phát hiện đây là phiên mới và yêu cầu thực hiện lại từ đầu.
- Phát hiện gian lận (Fraud Detection): Phân biệt rửa tay thật với hành vi gian lận bao gồm: (a) vẫy tay nhanh không có biên độ đặc trưng của từng bước WHO; (b) tay không tiếp xúc đúng vùng (mu bàn tay, kẽ ngón, ngón cái, đầu ngón); (c) bỏ tay khỏi vùng quan sát để né camera. Mỗi bước phải có biên độ chuyển động tối thiểu được kiểm tra qua keypoint velocity và joint angle.
- Xác nhận sử dụng xà phòng/dung dịch sát khuẩn: Hệ thống phát hiện hành động bơm xà phòng hoặc dùng gel sát khuẩn xảy ra trong phiên rửa tay. Nếu không có thao tác này, phiên được đánh dấu cảnh báo "Không dùng xà phòng" ngay cả khi đủ 6 bước. Confidence threshold cho quyết định này ≥ 0.80.
- Hiệu năng mô hình bắt buộc đạt và trình bày trong hồ sơ dự thầu: Precision phân loại từng bước ≥ 95%; Recall phát hiện bước thực hiện ≥ 93%; False Positive Rate (báo đạt khi thực ra không đạt) ≤ 4%; False Negative Rate (bỏ sót vi phạm) ≤ 5%; Confidence threshold tối thiểu cho quyết định Pass/Fail tổng ≥ 0.85; Thời gian inference mỗi khung hình ≤ 80ms tại 30fps trên AI Box đề xuất.
- Xử lý điều kiện môi trường khó tại nhà máy thực phẩm: Tay ướt/đầy xà phòng, ánh sáng huỳnh quang trắng lẫn ánh sáng vàng từ cửa sổ, góc camera lắp từ trên cao hoặc chính diện, đồng phục tay trắng/xanh nhạt gần màu găng tay. Nhà thầu phải trình bày test cases và kết quả benchmark với các tình huống này.
- Hồ sơ lưu trữ mỗi phiên rửa tay đầy đủ: ảnh snapshot và video clip, timestamp bắt đầu và kết thúc, kết quả từng bước (đạt/không đạt/thiếu), thời gian thực hiện mỗi bước, kết quả tổng (Pass/Fail), mức confidence tổng, có xà phòng hay không, camera ID, ca làm việc.
- Cảnh báo tức thì khi Fail: kích hoạt loa/đèn tại chỗ và gửi thông báo đa kênh (Zalo, Microsoft Teams, Email) đến nhóm phụ trách trong ≤ 3 giây sau khi phiên kết thúc. Trường hợp Pass: chỉ lưu log, không cảnh báo.

*Lưu ý đặc biệt về camera trạm rửa tay: Camera lắp tại trạm rửa tay phải đáp ứng thêm: góc nhìn ngang ≥ 120° (bao phủ toàn bộ trạm kể cả khi 2 người đứng cạnh nhau), WDR ≥ 120dB (xử lý ánh sáng lẫn lộn đèn nhà máy và cửa sổ), IP67 (môi trường ẩm ướt liên tục), frame rate ≥ 30fps. Camera thông thường (IP66, góc 80°) không đáp ứng yêu cầu này.*

#### D.2.2 Module kiểm tra trang bị bảo hộ (PPE)

- Nhận diện tự động: (a) khẩu trang — đeo đúng cách, che kín mũi; (b) mũ/nón trùm đầu — che toàn bộ tóc; (c) đồng phục màu theo khu vực: màu trắng, xanh navy, xanh đen tùy bộ phận.
- Tạo báo cáo tuân thủ PPE theo ca và theo khu vực cho QC.
- Ghi nhận sự kiện: ảnh chụp và metadata mỗi lần phát hiện không tuân thủ.
- Chế độ cảnh báo: mặc định chỉ lưu log, có thể bật thông báo khi cấu hình.
- Phân biệt màu đồng phục cho ≥ 3 loại màu khác nhau trong cùng một khung hình.

#### D.2.3 Module an ninh cổng ra vào

- Cấu hình vùng quan tâm (ROI) theo từng camera cổng.
- Phát hiện người hoặc phương tiện ra/vào ngoài khung giờ cho phép.

<!-- Trang 9 -->

- Tự động chuyển profile ngày/đêm theo thời gian thực hoặc điều kiện ánh sáng.
- Kích hoạt còi/đèn tại chỗ và gửi thông báo đa kênh đến nhóm bảo vệ và vận hành.
- Lưu trữ hồ sơ sự kiện: ảnh chụp, video clip, chi tiết sự cố (thời gian, camera, loại cảnh báo).
- Không phát sinh cảnh báo sai trong giờ hoạt động bình thường.

#### D.2.4 Module an ninh hàng rào

- Cấu hình ROI dọc theo hàng rào bao quanh khu A.
- Phát hiện tự động hành vi xâm nhập trái phép qua hàng rào.
- Cấu hình ngưỡng cảnh báo khác nhau cho ban ngày và ban đêm.
- Kích hoạt còi/đèn/loa tại chỗ và thông báo tức thì đa kênh.
- Lưu trữ hồ sơ sự kiện để điều tra và báo cáo.

#### D.2.5 Pipeline huấn luyện, gán nhãn & tinh chỉnh mô hình AI

- Pipeline hoàn chỉnh: thu thập dữ liệu → gán nhãn (annotation/labeling) → tăng cường dữ liệu (augmentation) → huấn luyện → đánh giá → triển khai.
- Công cụ MLOps với CI/CD: tự động tích hợp model mới sau khi đánh giá đạt ngưỡng.
- Chỉ số đánh giá: Accuracy, Precision, Recall, F1-score, False Positive Rate, False Negative Rate.
- Hỗ trợ fine-tuning tại thực địa sau khi thu thập dữ liệu thực tế từ camera nhà máy.
- Quy trình xử lý False Positive/Negative: phân tích → gán nhãn lại → retrain gia tăng.

### D.3. Nhóm II: Nền tảng AI Governance Center

#### D.3.1 Portal quản trị & phân quyền (Admin Portal / RBAC)

- Cổng quản lý trung tâm truy cập qua web browser (không yêu cầu cài đặt client).
- Xác thực: username/password + hỗ trợ 2FA (Two-Factor Authentication).
- Phân quyền RBAC với ≥ 4 vai trò tối thiểu:
  - → Quản trị hệ thống: Toàn quyền; quản lý user, thiết bị, cấu hình
  - → Quản lý vận hành: Xem dashboard, KPI, xử lý vé vi phạm, nhận cảnh báo
  - → Nhân viên QC: Xem sự kiện vệ sinh/PPE, xác nhận vi phạm, tạo báo cáo tuân thủ
  - → Nhân viên bảo vệ: Xem luồng camera, nhận cảnh báo hàng rào/cổng, xác nhận sự cố an ninh
- Quản lý tài khoản: tạo, sửa, khóa/mở khóa, phân quyền theo vai trò.
- Quản lý thiết bị và camera: trạng thái kết nối, cấu hình, giám sát hoạt động.
- Dashboard tổng quan: trạng thái hệ thống, sự kiện gần nhất, chỉ số quan trọng.
- Cấu hình hệ thống: múi giờ, ngôn ngữ, định nghĩa ca làm việc, phân khu vực.

#### D.3.2 Engine quản lý chính sách & quy tắc (Policy & Rule Engine)

- Tạo, chỉnh sửa, quản lý toàn bộ chính sách tuân thủ và ngưỡng cảnh báo trong hệ thống.
- Cấu hình quy tắc linh hoạt theo: khu vực, ca làm việc, camera cụ thể.
- Lịch sử phiên bản chính sách: tất cả thay đổi được ghi lại, có thể xem/khôi phục bản cũ.
- Giao diện cấu hình không yêu cầu kiến thức kỹ thuật cho người dùng quản lý.

<!-- Trang 10 -->

#### D.3.3 Quản trị dữ liệu & Nhật ký kiểm toán (Data Governance & Audit Log)

- Quản lý chính sách lưu trữ dữ liệu hình ảnh/video: mặc định tối thiểu 6 tháng, cấu hình được.
- Nhật ký kiểm toán đầy đủ: ai, lúc nào, thao tác gì (xem/tải/xóa dữ liệu).
- Tính năng bảo mật riêng tư: làm mờ khuôn mặt (face blur) theo yêu cầu kiểm duyệt.
- Xuất dữ liệu với kiểm soát quyền truy cập (dùng cho kiểm tra nội bộ/kiểm toán).
- Phân quyền truy cập dữ liệu theo vai trò (RBAC).

#### D.3.4 Quản lý quy trình xử lý vi phạm (Workflow & Ticket)

- Tự động tạo vé (ticket) vi phạm khi AI phát hiện sự cố.
- Luồng xử lý: Mở → Đang xử lý → Chờ xác nhận → Hoàn thành.
- Tự động leo thang (escalation) khi vé quá hạn SLA được cấu hình.
- Lưu trữ toàn bộ lịch sử xử lý vi phạm để tra cứu, kiểm toán.
- Gán vé cho người xử lý theo vai trò và khu vực.

#### D.3.5 Trung tâm thông báo & cảnh báo (Notification & Alert Hub)

- Gửi thông báo đa kênh: Zalo OA, Microsoft Teams, Email, SMS, thiết bị tại chỗ (loa, đèn).
- Template thông báo có thể tùy chỉnh nội dung theo từng loại sự kiện.
- Nhóm người nhận theo vai trò, khu vực, ca làm việc.
- Lịch sử gửi thông báo và trạng thái giao nhận (delivered/failed).
- Quản lý giờ im lặng (do-not-disturb) theo người dùng.

#### D.3.6 Tích hợp hệ thống (Integration Hub)

- Cung cấp REST API chuẩn để hệ thống ngoài truy vấn dữ liệu sự kiện và tuân thủ.
- Hỗ trợ Webhook để đẩy sự kiện ra hệ thống ngoài theo thời gian thực.
- Connector tích hợp sẵn với ERP: đồng bộ thông tin nhân viên, khu vực làm việc.
- Connector tích hợp sẵn với HRM: đồng bộ thông tin nhân viên, lịch ca, sơ đồ tổ chức.
- Tài liệu API đầy đủ (OpenAPI/Swagger spec) bàn giao cùng sản phẩm.

#### D.3.7 Dashboard KPI & báo cáo điều hành (Compliance Dashboard)

- Hiển thị KPI tuân thủ theo thời gian thực: theo ca, theo khu vực, toàn nhà máy.
- So sánh benchmark giữa các ca và các giai đoạn thời gian.
- Báo cáo định kỳ tự động (tuần/tháng) gửi đến Ban lãnh đạo qua email.
- Phân tích xu hướng và nhận diện nguyên nhân gốc rễ của vi phạm.
- Responsive: hiển thị tốt trên desktop, tablet và điện thoại di động.

#### D.3.8 Công cụ tạo báo cáo tùy chỉnh (Report Builder)

- Giao diện kéo-thả hoặc cấu hình để tạo báo cáo theo chỉ số và bộ lọc tùy chọn.
- Bộ lọc: ca làm việc, khu vực, loại vi phạm, khung thời gian, nhân viên.
- Xuất báo cáo ra định dạng Excel (.xlsx) và PDF.
- Lưu template báo cáo để tái sử dụng.

<!-- Trang 11 -->

### D.4. Nhóm III: Triển khai & Tối ưu hóa

- Lắp đặt và cấu hình hoàn chỉnh toàn bộ hệ thống tại nhà máy.
- Kết nối và tích hợp 35 camera Advidia hiện hữu vào hệ thống.
- Cấu hình ROI, chính sách và quy tắc ban đầu theo yêu cầu vận hành.
- Thu thập dữ liệu thực địa để tinh chỉnh (fine-tune) mô hình AI theo điều kiện ánh sáng, góc camera và đặc thù thực tế của nhà máy.
- Đánh giá hiệu năng hệ thống sau triển khai: thời gian phản hồi, throughput, mức sử dụng tài nguyên.
- Tối ưu AI inference cho xử lý real-time trên toàn bộ 51 camera.
- Viết và bàn giao tài liệu hướng dẫn người dùng, tài liệu kỹ thuật, as-built drawing.
- Đào tạo thực hành cho: Quản lý vận hành, QC, Bảo vệ và Quản trị hệ thống (tối thiểu 2 ngày).

---

## PHẦN E: YÊU CẦU PHI CHỨC NĂNG

### E.1. Hiệu năng & Độ trễ

- Độ trễ AI inference tại AI Box (từ frame capture đến khi tạo event): ≤ 80ms/frame @ 30fps.
- Độ trễ cảnh báo tại chỗ (loa/đèn) sau khi phát hiện vi phạm: ≤ 1 giây.
- Độ trễ gửi thông báo đa kênh (Zalo/Teams/Email) sau khi vi phạm xác nhận: ≤ 3 giây.
- Dashboard cập nhật real-time: ≤ 3 giây làm mới dữ liệu sự kiện.
- Hệ thống xử lý ổn định đồng thời toàn bộ 51 camera trong suốt 3 ca (24/7), không suy giảm hiệu năng sau 72 giờ hoạt động liên tục.
- Tỷ lệ uptime toàn hệ thống: ≥ 99% tính theo tháng (ngoại trừ bảo trì có thông báo trước).
- Hiệu năng riêng cho Module Giám sát Rửa Tay (bắt buộc đạt sau fine-tuning thực địa): Precision phân loại bước ≥ 95%; Recall phát hiện bước ≥ 93%; False Positive Rate (báo đạt sai) ≤ 4%; False Negative Rate (bỏ sót vi phạm) ≤ 5%. Kiểm định trên tập test độc lập ≥ 200 phiên rửa tay thực tế tại nhà máy.
- False Positive Rate toàn hệ thống (các module khác): ≤ 5% sau fine-tuning thực địa.
- False Negative Rate toàn hệ thống (các module khác): ≤ 3% sau fine-tuning thực địa.
- Thời gian khởi động lại toàn bộ AI services sau sự cố điện: ≤ 5 phút.

### E.2. Bảo mật thông tin

- Toàn bộ giao tiếp giữa AI Box và Server qua kết nối mã hóa (TLS 1.2 trở lên).
- Mã hóa dữ liệu nhạy cảm (ảnh, video, metadata nhân viên) khi lưu trữ (at-rest encryption).
- Xác thực người dùng: hỗ trợ 2FA; mật khẩu phải tuân thủ chính sách phức tạp tối thiểu.
- Phân quyền tối thiểu quyền hạn (principle of least privilege) cho từng vai trò.
- Nhật ký kiểm toán (audit log) không thể xóa/sửa bởi người dùng thông thường.
- Bảo vệ API: xác thực bằng API key hoặc OAuth2; rate limiting.
- Tuân thủ Nghị định 13/2023/NĐ-CP về bảo vệ dữ liệu cá nhân.

<!-- Trang 12 -->

- Không lưu trữ hoặc gửi dữ liệu ra ngoài lãnh thổ Việt Nam mà không có sự đồng ý của Trung Nguyên.

### E.3. Khả năng mở rộng

- Kiến trúc cho phép thêm AI Box mới cho khu vực/nhà máy mới mà không cần nâng cấp server.
- Hỗ trợ tăng số lượng camera theo từng AI Box lên đến giới hạn phần cứng.
- Có thể nhân rộng triển khai sang nhà máy khác bằng cách sao chép cấu hình và thêm AI Box.
- Thiết kế microservices hoặc container-based (Docker/K8s) để dễ dàng mở rộng ngang.
- Database phải hỗ trợ phân vùng (partition) để duy trì hiệu năng khi dữ liệu tăng theo năm.

### E.4. Khả năng tích hợp & Giao thức mở

- REST API theo chuẩn OpenAPI 3.0, có tài liệu Swagger.
- Hỗ trợ Webhook theo chuẩn JSON payload.
- Tương thích với camera ONVIF Profile S/G/T.
- Hỗ trợ RTSP H.264/H.265 cho luồng video camera.
- Tích hợp thông báo Zalo OA, Microsoft Teams qua API chính thức.
- Không yêu cầu cài phần mềm riêng tại phía trình duyệt; web app thuần.

### E.5. Độ tin cậy & Khôi phục sự cố

- Mỗi AI Box vận hành độc lập: 1 box lỗi không ảnh hưởng các box khác.
- Box dự phòng nóng (hot standby) có thể thay thế box hỏng trong ≤ 30 phút.
- Server: dual PSU hoặc UPS đảm bảo graceful shutdown khi mất điện.
- Hệ thống tự khởi động lại sau sự cố điện (auto-start on power restore).
- Backup dữ liệu cấu hình tự động theo lịch.
- Recovery Point Objective (RPO): ≤ 24 giờ; Recovery Time Objective (RTO): ≤ 4 giờ.

---

## PHẦN F: YÊU CẦU TRIỂN KHAI, ĐÀO TẠO & TÀI LIỆU

### F.1. Yêu cầu triển khai tại thực địa

- Nhà thầu chịu trách nhiệm toàn bộ quá trình lắp đặt phần cứng và cấu hình phần mềm.
- Công tác lắp đặt tuân thủ tiêu chuẩn an toàn điện, phòng cháy chữa cháy và quy định nội bộ của nhà máy thực phẩm (GMP, HACCP).
- Nhà thầu cần phối hợp với IT Trung Nguyên để cấp quyền truy cập mạng, nguồn điện đúng vị trí.
- Cung cấp kế hoạch triển khai chi tiết (Gantt chart) sau khi ký hợp đồng.
- Kiểm thử nghiệm thu (UAT): nhà thầu tổ chức UAT toàn bộ chức năng trước khi bàn giao chính thức.
- Bàn giao bao gồm: as-built drawing (sơ đồ vị trí camera, cable routing, rack layout).

<!-- Trang 13 -->

### F.2. Thời gian triển khai dự kiến

Nhà thầu đề xuất thời gian triển khai trong hồ sơ dự thầu. Tham khảo mốc thời gian kỳ vọng:

| Giai đoạn | Nội dung | Thời gian kỳ vọng |
|---|---|---|
| **Giai đoạn 1** | Mua sắm & giao thiết bị phần cứng | 2–5 tuần từ ngày ký HĐ |
| **Giai đoạn 2** | Lắp đặt phần cứng, cấu hình hạ tầng | 1–2 tuần |
| **Giai đoạn 3** | Triển khai phần mềm, tích hợp camera, cấu hình ban đầu | 2–4 tuần |
| **Giai đoạn 4** | Fine-tuning AI tại thực địa, thu thập dữ liệu thực tế | 3–4 tuần |
| **Giai đoạn 5** | UAT, đào tạo người dùng, tối ưu hóa, bàn giao chính thức | 1–2 tuần |
| **Tổng thời gian** | Kể từ ngày ký hợp đồng đến nghiệm thu | ≤ 16 tuần (tham khảo) |

### F.3. Yêu cầu đào tạo

- Tổ chức đào tạo thực hành tại nhà máy sau khi hệ thống chạy ổn định.
- Đào tạo chia theo nhóm vai trò: Quản trị hệ thống, Quản lý vận hành/QC, Bảo vệ.
- Tối thiểu 2 ngày đào tạo toàn bộ; nhà thầu chuẩn bị tài liệu đào tạo in sẵn và file PDF.
- Video tutorial ngắn (≤ 5 phút/chủ đề) cho các thao tác thường gặp.
- Hỗ trợ đào tạo bổ sung online trong 3 tháng đầu vận hành.

### F.4. Yêu cầu tài liệu bàn giao

- Tài liệu kỹ thuật hệ thống (System Technical Document): kiến trúc, cấu hình, sơ đồ mạng.
- As-built drawing: vị trí camera, cable routing, rack layout.
- Tài liệu API (OpenAPI/Swagger spec) cho Integration Hub.
- Hướng dẫn vận hành (Operation Manual) theo từng vai trò người dùng.
- Hướng dẫn quản trị hệ thống (Admin Manual): backup, restore, nâng cấp.
- Hướng dẫn xử lý sự cố thường gặp (Troubleshooting Guide).
- Mã nguồn (source code) toàn bộ phần mềm cùng README/setup guide.
- Tất cả tài liệu bằng tiếng Việt; tài liệu kỹ thuật có thể song ngữ Việt-Anh.

---

## PHẦN G: BẢO HÀNH & HỖ TRỢ SAU TRIỂN KHAI

### G.1. Bảo hành phần mềm

- Bảo hành miễn phí tối thiểu 12 tháng kể từ ngày ký nghiệm thu bàn giao.
- Phạm vi bảo hành phần mềm:
  - → Sửa lỗi phần mềm (bug fix) không phát sinh thêm chi phí.
  - → Hỗ trợ kỹ thuật từ xa trong giờ hành chính.
  - → Retraining mô hình AI khi phát hiện suy giảm độ chính xác do thay đổi điều kiện nhà máy.
- Không thuộc phạm vi bảo hành: yêu cầu mới, module mới, thay đổi phần cứng.
- SLA xử lý lỗi: Lỗi nghiêm trọng (hệ thống ngừng hoạt động) ≤ 4 giờ; Lỗi thường ≤ 2 ngày làm việc.

<!-- Trang 14 -->

### G.2. Bảo hành phần cứng & lắp đặt

- Bảo hành thiết bị: theo chế độ bảo hành của nhà sản xuất (tối thiểu 12 tháng cho các thiết bị, máy chủ bảo hành 36 tháng).
- Bảo hành dịch vụ lắp đặt: 12 tháng kể từ ngày nghiệm thu.
- Thay thế thiết bị lỗi trong thời gian bảo hành không phát sinh chi phí.

### G.3. Dịch vụ duy trì sau bảo hành (tùy chọn)

Nhà thầu đề xuất gói hỗ trợ & duy trì sau kỳ bảo hành miễn phí với nội dung và mức phí hàng năm tiếp theo (năm 2, năm 3) rõ ràng trong hồ sơ dự thầu. Tham khảo nội dung mong muốn:

- Hỗ trợ kỹ thuật từ xa và tại chỗ (theo SLA).
- Nâng cấp phần mềm phiên bản minor.
- Retraining định kỳ mô hình AI (ít nhất 1 lần/năm hoặc khi độ chính xác giảm dưới ngưỡng).
- Báo cáo sức khỏe hệ thống hàng tháng.

---

## PHẦN H: YÊU CẦU NĂNG LỰC NHÀ THẦU

### H.1. Năng lực pháp lý

- Doanh nghiệp hợp pháp đăng ký tại Việt Nam, ngành nghề liên quan đến phần mềm/công nghệ thông tin.
- Không trong tình trạng giải thể, phá sản hoặc tranh chấp pháp lý ảnh hưởng đến khả năng thực hiện hợp đồng.
- Có đủ tư cách tham gia đấu thầu theo quy định hiện hành.

### H.2. Năng lực kỹ thuật (bắt buộc)

- Đã triển khai thực tế ít nhất 1 hệ thống Camera AI có tính năng Pose Estimation hoặc nhận diện hành vi trong môi trường sản xuất/thực phẩm/bệnh viện. Bắt buộc cung cấp thư tham chiếu từ khách hàng đó và mô tả kết quả đạt được (Precision/Recall thực tế).
- Đội ngũ AI có ≥ 2 kỹ sư Computer Vision với kinh nghiệm ≥ 2 năm, thành thạo PyTorch hoặc TensorFlow, đã huấn luyện mô hình Pose Estimation (YOLO-Pose, MediaPipe, OpenPose hoặc tương đương). Cung cấp CV kỹ sư kèm danh sách dự án đã làm.
- Năng lực tự phát triển và huấn luyện mô hình AI từ đầu (custom training), không phụ thuộc hoàn toàn vào sản phẩm đóng gói của bên thứ ba.
- Kinh nghiệm tối ưu hóa mô hình AI cho thiết bị Edge: TensorRT quantization, ONNX export, INT8/FP16 deployment trên NVIDIA Jetson hoặc thiết bị ARM NPU tương đương.
- Có quy trình MLOps hoàn chỉnh: từ thu thập dữ liệu thực địa, gán nhãn, augmentation, huấn luyện tăng dần (incremental training) đến đánh giá và triển khai tự động.
- Kinh nghiệm tích hợp RTSP/ONVIF với pipeline AI inference real-time (GStreamer, DeepStream hoặc tương đương).

<!-- Trang 15 -->

> *Ghi chú chuyển đổi: bản gốc không có mục H.3 — tài liệu chuyển thẳng từ H.2 sang H.4.*

### H.4. Đội ngũ nhân sự chính (bắt buộc)

Nhà thầu cam kết phân công đội ngũ chính có đủ năng lực trong suốt dự án:

| Vai trò | Yêu cầu tối thiểu | Số lượng |
|---|---|---|
| **Giám đốc dự án (PM)** | ≥ 3 năm quản lý dự án phần mềm/AI; có kinh nghiệm triển khai tại thực địa nhà máy; chịu trách nhiệm toàn bộ tiến độ và chất lượng bàn giao | 1 |
| **AI/ML Engineer — Lead** | ≥ 3 năm Computer Vision; đã triển khai thực tế Pose Estimation hoặc Action Recognition; thành thạo PyTorch, TensorRT, ONNX; có kinh nghiệm fine-tuning trên thiết bị Edge AI | 1 |
| **AI/ML Engineer** | ≥ 2 năm Computer Vision; YOLO, Tracking (ByteTrack/DeepSORT), Pose Estimation; có kinh nghiệm gán nhãn dữ liệu và xây dựng pipeline MLOps | ≥ 1 |
| **Backend Developer** | ≥ 2 năm Python/Node.js; REST API, WebSocket real-time, PostgreSQL, Redis; kinh nghiệm xử lý stream video và event-driven architecture | ≥ 1 |
| **Frontend Developer** | ≥ 2 năm React.js; Dashboard real-time, WebSocket, responsive UI; đã làm hệ thống giám sát hoặc dashboard hiển thị dữ liệu liên tục là lợi thế | ≥ 1 |
| **Kỹ sư hạ tầng / Lắp đặt** | ≥ 2 năm lắp đặt camera IP, mạng, server trong môi trường công nghiệp; thành thạo cấu hình RTSP/ONVIF; có kinh nghiệm môi trường nhà máy thực phẩm (GMP) là lợi thế | ≥ 1 |
| **Kỹ thuật viên vận hành / QA** | Kinh nghiệm vận hành Linux server, Docker container, giám sát hệ thống (Grafana/Prometheus); hỗ trợ kiểm thử UAT và đào tạo người dùng | ≥ 1 |

---

## PHẦN I: TIÊU CHÍ ĐÁNH GIÁ VÀ LỰA CHỌN NHÀ THẦU

### I.1. Phương thức đánh giá

Trung Nguyên Legend áp dụng phương thức đánh giá tổng hợp kết hợp kỹ thuật và tài chính. Hồ sơ dự thầu trước tiên được đánh giá đạt/không đạt về mặt kỹ thuật; chỉ hồ sơ đạt kỹ thuật mới được mở và so sánh giá.

### I.2. Tiêu chí đánh giá kỹ thuật

| STT | Tiêu chí | Trọng số | Mô tả thang điểm |
|---|---|---|---|
| 1 | Đáp ứng yêu cầu chức năng phần mềm (Phần D) | 30% | Điểm cao nếu đáp ứng ≥ 95% yêu cầu bắt buộc; có giải pháp cụ thể cho từng module |
| 2 | Chất lượng giải pháp AI & kiến trúc kỹ thuật | 20% | Kiến trúc hợp lý, AI inference performance, khả năng fine-tuning, độ tin cậy mô hình |
| 3 | Phần cứng đề xuất & đáp ứng yêu cầu phi chức năng | 15% | Thông số đáp ứng hoặc vượt yêu cầu; thương hiệu uy tín; bảo hành rõ ràng |
| 4 | Kinh nghiệm & năng lực nhà thầu | 15% | Dự án tham chiếu tương đồng; CV nhân sự chính; thời gian hoạt động của công ty |
| 5 | Kế hoạch triển khai & quản lý dự án | 10% | Gantt chart hợp lý; phân công nhân sự rõ ràng; phương án quản lý rủi ro |
| 6 | Bảo hành, hỗ trợ sau triển khai | 10% | SLA rõ ràng; gói duy trì cụ thể; cam kết retraining AI |

<!-- Trang 16 -->

### I.3. Tiêu chí đánh giá tài chính

Hồ sơ đạt kỹ thuật sẽ được so sánh tổng giá dự thầu (bao gồm phần cứng + phần mềm + dịch vụ triển khai). Tổng giá thấp nhất trong các hồ sơ đạt kỹ thuật được đánh giá cao nhất về tài chính (phương pháp giá thấp nhất). Trung Nguyên Legend có quyền thương thảo với nhà thầu xếp hạng nhất trước khi ký hợp đồng.

### I.4. Tiêu chí loại hồ sơ ngay (Mandatory Fail)

- Không cung cấp đủ chứng chỉ pháp lý hoặc tài liệu chứng minh năng lực kỹ thuật bắt buộc.
- Không đáp ứng năng lực tài chính bắt buộc
- Hồ sơ báo giá không có bảng phân tách chi tiết theo hạng mục B.2.
- Không đáp ứng ≥ 70% yêu cầu chức năng bắt buộc trong Phần D.
- Không có kinh nghiệm dự án Camera AI tham chiếu với Pose Estimation hoặc nhận diện hành vi.
- Thời gian bảo hành phần mềm dưới 12 tháng.
- Không thực hiện Demo kỹ thuật bắt buộc (xem I.5) hoặc hệ thống demo không đáp ứng kịch bản tối thiểu.
- Không trình bày benchmark Precision/Recall thực tế cho module giám sát rửa tay.

> *Ghi chú chuyển đổi: bản gốc dẫn chiếu "xem I.5" nhưng tài liệu không có mục I.5.*

---

## PHẦN J: YÊU CẦU HỒ SƠ DỰ THẦU

### J.1. Thành phần hồ sơ bắt buộc

Hồ sơ dự thầu phải bao gồm đầy đủ các tài liệu sau đây (thiếu bất kỳ mục nào có thể dẫn đến hồ sơ không hợp lệ):

<!-- Trang 17 -->

| STT | Tài liệu | Bắt buộc | Ghi chú |
|---|---|---|---|
| 1 | Đề xuất kỹ thuật (Technical Proposal) | Bắt buộc | Mô tả giải pháp, kiến trúc, đáp ứng từng yêu cầu trong RFP |
| 2 | Bảng báo giá chi tiết (Commercial Proposal) | Bắt buộc | Tách biệt phần cứng / phần mềm / dịch vụ theo mục B.2 |
| 3 | Kế hoạch triển khai (Project Plan) | Bắt buộc | Gantt chart, phân công nhân sự, mốc bàn giao |
| 4 | Hồ sơ năng lực công ty | Bắt buộc | Giới thiệu công ty, lịch sử thành lập, nhân sự chủ chốt |
| 5 | CV nhân sự chính sẽ phân công | Bắt buộc | Tối thiểu: PM, AI Engineer (×2), Backend, Frontend, Kỹ sư lắp đặt |
| 6 | Tài liệu dự án tham chiếu (≥ 1 dự án) | Bắt buộc | Tên dự án, khách hàng, mô tả tóm tắt, kết quả, thư tham chiếu nếu có |
| 7 | Giấy phép đăng ký kinh doanh (bản sao) | Bắt buộc | |
| 8 | Cam kết bảo mật thông tin (NDA) | Bắt buộc | Ký bởi người đại diện pháp lý |
| 9 | Báo cáo tài chính hoặc tờ khai thuế (2023-2024–2025) | Bắt buộc | |
| 10 | Demo/video minh chứng giải pháp AI đã triển khai | Khuyến nghị | Video ≤ 5 phút hoặc link demo trực tiếp |
| 11 | Thư từ khách hàng tham chiếu | Khuyến nghị | Tăng điểm đánh giá năng lực |

### J.2. Hình thức nộp hồ sơ

- Hồ sơ nộp gồm 2 phong bì: bì 1 chứa hồ sơ kỹ thuật và báo cáo tài chính 3 năm gần nhất, bì 2 chứa báo giá có niêm phong đóng dấu.
- File mềm hồ sơ kỹ thuật nộp thêm qua email hoặc link download.
- Bì đựng hồ sơ tham gia thầu dán kín, ghi rõ: Tên nhà thầu và đúng thông tin quy định trên thư mời.
- Hồ sơ nộp muộn hơn thời hạn quy định sẽ không được chấp nhận.

### J.3. Yêu cầu ngôn ngữ

Hồ sơ viết bằng tiếng Việt. Tài liệu kỹ thuật có thể song ngữ Việt-Anh. Thuật ngữ kỹ thuật viết tắt phải có giải thích lần đầu xuất hiện.

---

## PHẦN K: QUY TRÌNH VÀ LỊCH TRÌNH MỜI THẦU

### K.1. Quy trình đấu thầu

1. Phát hành Hồ sơ Yêu cầu Kỹ thuật (RFP) đến nhà thầu được mời.
2. Nhà thầu đọc kỹ và gửi câu hỏi làm rõ (nếu có) trước hạn Q&A.
3. Trung Nguyên Legend họp giải đáp thắc mắc (có thể qua online/trực tiếp).

<!-- Trang 18 -->

4. Nhà thầu chuẩn bị và nộp hồ sơ dự thầu.
5. Trung Nguyên Legend đánh giá kỹ thuật — mời demo/trình bày nếu cần.
6. Trung Nguyên Legend mở và đánh giá hồ sơ tài chính của nhà thầu đạt kỹ thuật.
7. Thương thảo hợp đồng với nhà thầu xếp hạng nhất.
8. Ký kết hợp đồng và khởi động dự án.

### K.2. Lịch trình tham khảo

Ngày cụ thể sẽ được xác nhận trong Thư Mời Thầu chính thức. Lịch trình dưới đây là tham khảo để nhà thầu lập kế hoạch:

| Sự kiện | Mốc thời gian (tham khảo) |
|---|---|
| **Phát hành RFP đến nhà thầu được mời** | Ngày D (ngày phát hành) |
| **Hạn gửi câu hỏi làm rõ** | D + 5 ngày làm việc |
| **Họp giải đáp thắc mắc / Q&A** | D + 7 ngày làm việc |
| **Hạn nộp hồ sơ dự thầu** | D + 14 ngày làm việc |
| **Đánh giá kỹ thuật & mời demo (nếu có)** | D + 16 đến D + 20 ngày làm việc |
| **Thông báo kết quả kỹ thuật & mở hồ sơ tài chính** | D + 22 ngày làm việc |
| **Thương thảo hợp đồng** | D + 25 đến D + 28 ngày làm việc |
| **Ký kết hợp đồng dự kiến** | D + 30 ngày làm việc |

### K.3. Đầu mối liên hệ

Mọi thắc mắc về Hồ sơ Yêu cầu Kỹ thuật này và quy trình đấu thầu, nhà thầu vui lòng liên hệ theo thông tin được cung cấp trong Thư Mời Thầu chính thức. Không liên hệ trực tiếp với các bộ phận khác của Trung Nguyên Legend trong giai đoạn đấu thầu để đảm bảo tính minh bạch và công bằng.

### K.4. Điều khoản chung của hồ sơ mời thầu

- Trung Nguyên Legend có quyền hủy hoặc thay đổi quy trình đấu thầu bất kỳ lúc nào mà không chịu trách nhiệm với nhà thầu.
- Chi phí chuẩn bị và nộp hồ sơ dự thầu do nhà thầu hoàn toàn chịu.
- Thông tin trong RFP này và hồ sơ dự thầu của nhà thầu được bảo mật; vi phạm dẫn đến loại khỏi danh sách nhà thầu.
- Trung Nguyên Legend không có nghĩa vụ chọn hồ sơ có giá thấp nhất.
- Nhà thầu trúng thầu phải ký Cam kết Bảo mật (NDA) trước khi nhận thêm thông tin chi tiết về hạ tầng và quy trình nhà máy.
- Giá dự thầu phải giữ nguyên hiệu lực tối thiểu 60 ngày kể từ ngày đóng thầu.

---

<!-- Trang 19 -->

## PHỤ LỤC

### Phụ lục 1: Bảng kiểm tra yêu cầu (Compliance Matrix)

Nhà thầu PHẢI điền vào bảng dưới đây và đính kèm trong hồ sơ dự thầu. Với mỗi yêu cầu: ghi "Đáp ứng đầy đủ" / "Đáp ứng một phần" / "Không đáp ứng". Nếu đáp ứng một phần, giải thích cụ thể phần nào chưa đáp ứng và giải pháp thay thế đề xuất.

| STT | Mã yêu cầu | Mô tả yêu cầu | Đáp ứng | Ghi chú nhà thầu |
|---|---|---|---|---|
| 1 | D.2.1-01 | Pose Estimation ≥ 17 keypoint toàn thân + keypoint bàn tay | | |
| 2 | D.2.1-02 | Nhận diện và đánh giá đúng trình tự 6 bước WHO, từng bước ≥ 2 giây | | |
| 3 | D.2.1-03 | Phát hiện bỏ bước, sai trình tự là vi phạm độc lập với tổng thời gian | | |
| 4 | D.2.1-04 | Person Re-ID: theo dõi ≥ 2 người đồng thời, mỗi người có ID độc lập | | |
| 5 | D.2.1-05 | Fraud Detection: phân biệt rửa tay thật với vẫy tay/biên độ không đủ | | |
| 6 | D.2.1-06 | Xác nhận sử dụng xà phòng/gel sát khuẩn, confidence ≥ 0.80 | | |
| 7 | D.2.1-07 | Precision phân loại bước ≥ 95%; Recall phát hiện bước ≥ 93% | | |
| 8 | D.2.1-08 | Inference ≤ 80ms/frame @ 30fps trên thiết bị AI Box đề xuất | | |
| 9 | D.2.1-09 | Demo LIVE 4 kịch bản (Pass, Fail-bỏ bước, Fail-gian lận, 2 người đồng thời) trên AI Box thực tế | | |
| 10 | D.2.2-01 | Nhận diện khẩu trang (đúng/sai cách đeo, che kín mũi) | | |
| 11 | D.2.2-02 | Nhận diện mũ trùm đầu (che toàn bộ tóc) | | |
| 12 | D.2.2-03 | Phân biệt màu đồng phục ≥ 3 màu trong cùng khung hình | | |
| 13 | D.2.3-01 | Phát hiện ra/vào ngoài giờ tại cổng qua ROI | | |
| 14 | D.2.4-01 | Phát hiện xâm nhập hàng rào qua ROI cấu hình được | | |
| 15 | D.2.5-01 | Pipeline huấn luyện đầy đủ: gán nhãn, augmentation, retrain, CI/CD | | |
| 16 | D.3.1-01 | Admin Portal với RBAC ≥ 4 vai trò, hỗ trợ 2FA | | |
| 17 | D.3.2-01 | Policy Engine cấu hình theo khu vực, ca, camera riêng biệt | | |
| 18 | D.3.3-01 | Data retention ≥ 6 tháng, face blur, audit log không thể sửa/xóa | | |
| 19 | D.3.4-01 | Workflow ticket: 4 trạng thái + escalation tự động theo SLA | | |
| 20 | D.3.5-01 | Thông báo đa kênh: Zalo OA, Teams, Email, SMS, loa/đèn tại chỗ | | |
| 21 | D.3.6-01 | REST API OpenAPI 3.0 + Webhook JSON + Connector ERP/HRM | | |
| 22 | D.3.7-01 | Dashboard KPI real-time theo ca/khu vực, báo cáo tự động tuần/tháng | | |
| 23 | D.3.8-01 | Report Builder: bộ lọc tùy chọn, xuất Excel & PDF, lưu template | | |
| 24 | E.1-01 | Độ trễ inference ≤ 80ms/frame; cảnh báo tại chỗ ≤ 1 giây | | |
| 25 | E.1-07 | Module rửa tay: FPR ≤ 4%, FNR ≤ 5% sau fine-tuning thực địa | | |
| 26 | E.1-06 | Uptime ≥ 99%/tháng; khởi động lại sau sự cố điện ≤ 5 phút | | |
| 27 | E.2-01 | Mã hóa TLS 1.2+; at-rest encryption; 2FA; audit log bất biến | | |
| 28 | E.3-01 | Kiến trúc Full Edge AI — toàn bộ inference tại AI Box, không qua server | | |
| 29 | C.3-01 | AI Edge Box ≥ 100 TOPS, ≥ 16GB LPDDR5, ≥ 256GB NVMe SSD | | |
| 30 | C.3-02 | AI Box: IP54 vỏ kim loại, surge ≥ 1500V, burn-in test ≥ 72 giờ | | |
| 31 | C.3-03 | AI Box xử lý ≥ 6 luồng 1080p/30fps với Pose Estimation đồng thời | | |
| 32 | C.4-01 | Server: ≥ 16 nhân ECC, ≥ 64GB RAM, ≥ 24TB usable, Dual PSU hot-swap | | |
| 33 | C.4-02 | Server: bảo hành phần cứng ≥ 3 năm NBD on-site từ nhà sản xuất | | |
| 34 | G.1-01 | Bảo hành phần mềm ≥ 12 tháng kể từ ngày ký nghiệm thu | | |
| 35 | G.1-04 | SLA lỗi nghiêm trọng ≤ 4 giờ; lỗi thường ≤ 2 ngày làm việc | | |

<!-- Trang 20 -->

### Phụ lục 2: Bảng câu hỏi thường gặp (FAQ) — Trả lời sau phiên Q&A

Phụ lục này sẽ được bổ sung sau phiên giải đáp thắc mắc chính thức. Nhà thầu gửi câu hỏi trước ngày D+5 để đảm bảo được giải đáp đầy đủ.

<!-- Trang 21 -->

### Phụ lục 3: Sơ đồ mặt bằng nhà máy (Tham khảo)

Sơ đồ mặt bằng chi tiết (vị trí camera hiện hữu, hàng rào, cổng, khu vực sản xuất) sẽ được cung cấp cho nhà thầu sau khi ký Cam kết Bảo mật (NDA). Nhà thầu có thể yêu cầu tham quan thực địa theo lịch hẹn với Phòng IT.

### Phụ lục 4: Mẫu Cam kết Bảo mật (NDA)

Mẫu NDA sẽ được đính kèm trong Thư Mời Thầu chính thức. Nhà thầu phải ký và nộp NDA trước khi nhận thêm thông tin chi tiết về hạ tầng nhà máy.

---

## XÁC NHẬN PHÁT HÀNH

Hồ sơ Yêu cầu Kỹ thuật này được phát hành bởi Công ty Cổ phần Cà Phê Hòa Tan Trung Nguyên, nhà máy Trung Nguyên Legend, và có hiệu lực kể từ ngày phát hành.

| Người soạn thảo | Người phê duyệt |
|---|---|
| *(đã ký)* | *(đã ký)* |
| **TRẦN BẢO QUỐC** | **LÊ HỒNG HÀ** |
| *Trưởng phòng Hạ Tầng CNTT* | *Giám đốc khối CNTT* |
| Ngày: 01/06/2026 | Ngày: 01/06/2026 |

<p align="center"><em>— Hết tài liệu RFP-TNCM-AI-2026-003 —</em></p>
