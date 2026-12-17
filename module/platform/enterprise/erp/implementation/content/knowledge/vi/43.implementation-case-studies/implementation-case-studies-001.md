# Lập phương án lựa chọn ERP từ yêu cầu và kịch bản demo

## Mục tiêu học tập

Sau tình huống này, người học có thể:

1. Chuyển mục tiêu kinh doanh thành yêu cầu ERP có thể kiểm chứng.
2. Phân biệt yêu cầu bắt buộc, yêu cầu quan trọng và yêu cầu mong muốn.
3. Thiết kế kịch bản demo theo luồng nghiệp vụ liên phòng ban thay vì xem các màn hình rời rạc.
4. Đánh giá fit-gap, mức độ tùy biến, tích hợp, dữ liệu, bảo mật và khả năng vận hành.
5. Xây dựng mô hình chấm điểm có trọng số và áp dụng điều kiện loại trừ (hard gate).
6. So sánh tổng chi phí sở hữu (TCO) trên cùng phạm vi và giả định.
7. Đưa ra khuyến nghị lựa chọn ERP có căn cứ, điều kiện hợp đồng và kế hoạch xác minh tiếp theo.

Bài thuộc chương **Tình huống tổng hợp** của module **ERP_IMPLEMENTATION**. Phạm vi module bao gồm lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Vì vậy, quyết định chọn ERP phải tính đến toàn bộ vòng đời triển khai và vận hành, không chỉ tính năng trong buổi trình diễn.

Tình huống dưới đây là **case study giả định dùng cho học tập**, không mô tả doanh nghiệp hay báo giá của nhà cung cấp có thật. Các tên Vendor A/B/C, số liệu, trọng số, chi phí và kết quả demo được đặt ra để người học thực hành phương pháp lựa chọn. Khi áp dụng thực tế, cần thay bằng yêu cầu, dữ liệu, hợp đồng và bằng chứng đã được doanh nghiệp xác nhận.

## 1. Bối cảnh doanh nghiệp và quyết định cần đưa ra

### 1.1. Doanh nghiệp giả định

Công ty Cổ phần Thiết bị An Phú (An Phú) phân phối thiết bị công nghiệp và thực hiện lắp ráp nhẹ theo đơn hàng. Công ty muốn thay thế các hệ thống rời rạc bằng một nền tảng ERP thống nhất để cải thiện kiểm soát tài chính, tồn kho, mua hàng, bán hàng và kế hoạch lắp ráp.

**Quy mô giả định tại thời điểm đánh giá:**

| Thuộc tính | Hiện trạng |
|---|---:|
| Pháp nhân | 2 |
| Nhà máy lắp ráp | 1 |
| Kho | 2 |
| Người dùng dự kiến | 120 |
| Mã hàng/SKU | 6.000 |
| Khách hàng | 2.500 |
| Nhà cung cấp | 450 |
| Đơn bán trung bình mỗi tháng | 6.000 |
| Hóa đơn mua hàng trung bình mỗi tháng | 3.000 |
| Giao dịch kho trung bình mỗi tháng | 35.000 |

Các số liệu trên là baseline để yêu cầu nhà cung cấp giải thích năng lực, tải và chi phí. Chúng cần được xác minh bằng dữ liệu thực tế trước khi phát hành RFP hoặc ký hợp đồng.

### 1.2. Hệ thống và vấn đề hiện tại

An Phú đang sử dụng phần mềm kế toán riêng, bảng tính để lập kế hoạch và theo dõi công nợ, hệ thống kho độc lập, công cụ bán hàng và phần mềm chấm công. Dữ liệu khách hàng, hàng hóa và nhà cung cấp có mã không đồng nhất. Một số báo cáo phải ghép thủ công; số liệu kho và công nợ được đối chiếu vào cuối kỳ, tốn nhiều thời gian.

Các vấn đề kinh doanh chính:

- Không có một nguồn dữ liệu chuẩn xuyên suốt từ đơn hàng đến thu tiền.
- Tồn kho khả dụng không cập nhật kịp theo đơn hàng và reservation.
- Quy trình mua hàng, nhận hàng và đối chiếu hóa đơn chưa được kiểm soát thống nhất.
- Kế hoạch lắp ráp phụ thuộc bảng tính và kinh nghiệm của từng nhân viên.
- Hai pháp nhân có cách tổng hợp báo cáo và kiểm soát kỳ khác nhau.
- Phân quyền và phê duyệt chưa được quản lý theo vai trò xuyên suốt.
- Dữ liệu lịch sử và số dư đầu kỳ cần được làm sạch, mapping và đối soát khi chuyển đổi.

### 1.3. Mục tiêu lựa chọn

Ban chỉ đạo đặt ra các mục tiêu:

1. Có một nền tảng quản lý tài chính, mua hàng, bán hàng, kho và lắp ráp nhẹ cho hai pháp nhân.
2. Chuẩn hóa dữ liệu chủ và kiểm soát số dư đầu kỳ.
3. Hỗ trợ luồng nghiệp vụ liên phòng ban và khả năng truy vết từ chứng từ nguồn đến sổ cái.
4. Tích hợp được với hệ thống kho, kênh bán, ngân hàng, hóa đơn điện tử và nhân sự theo kiến trúc được duyệt.
5. Có phân quyền theo vai trò, phân tách nhiệm vụ (SoD), nhật ký kiểm toán và cơ chế phê duyệt.
6. Đạt mức hiệu năng, khả năng phục hồi và hỗ trợ phù hợp với giờ vận hành.
7. Nằm trong ngân sách chương trình và có TCO minh bạch trong 5 năm.

### 1.4. Câu hỏi quyết định

Ban chỉ đạo cần chọn một giải pháp có thể đáp ứng yêu cầu bắt buộc, phù hợp quy trình, tích hợp được, triển khai được với nguồn lực hiện có và có chi phí vòng đời chấp nhận được. Câu hỏi không phải “vendor nào có nhiều tính năng nhất?” mà là:

- Giải pháp nào đáp ứng các yêu cầu bắt buộc với bằng chứng?
- Khoảng cách nào cần cấu hình, add-on, phát triển riêng hoặc thay đổi quy trình?
- Rủi ro triển khai và phụ thuộc nhà cung cấp là gì?
- Demo có chứng minh được luồng nghiệp vụ thực tế không?
- Chi phí 5 năm và chi phí nội bộ có nằm trong giới hạn?
- Điều kiện nào phải đưa vào hợp đồng và tiêu chí nghiệm thu?

## 2. Xây dựng yêu cầu trước khi mời demo

### 2.1. Từ mục tiêu đến yêu cầu có thể kiểm chứng

Không nên bắt đầu bằng danh sách tính năng do từng phòng ban tự thu thập. Nhóm lựa chọn cần tổ chức workshop theo quy trình, xác định vấn đề hiện tại, kết quả mong muốn, người dùng, dữ liệu, kiểm soát và chỉ số thành công.

Ví dụ chuyển mục tiêu thành yêu cầu:

| Mục tiêu | Yêu cầu có thể kiểm chứng | Bằng chứng |
|---|---|---|
| Kiểm soát công nợ | Mỗi khoản phải thu/phải trả liên kết được với đối tác và chứng từ gốc | Demo drill-down từ GL/subledger đến chứng từ |
| Tăng độ chính xác tồn kho | Theo dõi tồn theo SKU, kho, vị trí, lô/serial và đơn vị | Demo nhập, xuất, chuyển kho và đối chiếu tồn |
| Kiểm soát mua hàng | Hỗ trợ phê duyệt và đối chiếu PO–receipt–invoice | Demo 3-way match và xử lý sai lệch |
| Quản lý lắp ráp | Có BOM, nhu cầu vật tư, lệnh lắp ráp và ghi nhận thành phẩm | Demo MRP hoặc quy trình lập kế hoạch tương đương |
| Đóng sổ đáng tin cậy | Có kiểm soát kỳ, audit trail và đối chiếu subledger–GL | Demo posting, báo cáo và quyền đóng kỳ |
| Giảm nhập liệu lặp | Có API hoặc cơ chế tích hợp được quản trị | Tài liệu API, demo retry/idempotency và log |

### 2.2. Phân cấp yêu cầu

Mỗi yêu cầu cần được gắn mức ưu tiên:

- **Must-have (M):** thiếu sẽ không đáp ứng mục tiêu, nghĩa vụ pháp lý/kiểm soát hoặc điều kiện vận hành. Dùng làm hard gate.
- **Should-have (S):** rất quan trọng; có thể chấp nhận giải pháp thay thế nếu chi phí, rủi ro và owner được phê duyệt.
- **Could-have (C):** hữu ích nhưng không quyết định lựa chọn trong giai đoạn hiện tại.

Không biến mọi mong muốn thành Must-have. Nếu danh sách bắt buộc quá rộng, dự án sẽ thu hẹp cạnh tranh, tăng tùy biến và kéo dài triển khai.

### 2.3. Danh mục yêu cầu minh họa

| ID | Miền | Yêu cầu | Mức | Cách xác minh |
|---|---|---|---|---|
| FIN-01 | Finance | Hai pháp nhân, sổ cái, AR/AP và báo cáo hợp nhất theo cấu trúc được duyệt | M | Demo multi-entity và đối chiếu |
| FIN-02 | Finance | Kiểm soát kỳ, audit trail và truy vết subledger–GL | M | Demo ghi sổ, truy vết và đóng kỳ |
| LOC-01 | Localization | Hỗ trợ yêu cầu kế toán/thuế Việt Nam và tích hợp hóa đơn điện tử theo thiết kế | M | Bằng chứng sản phẩm, demo và xác nhận chuyên gia |
| SCM-01 | Procurement | Phê duyệt mua hàng và 3-way match PO–receipt–invoice | M | Kịch bản mua hàng |
| O2C-01 | Sales | Đơn hàng, kiểm tra tín dụng, reservation, giao hàng và hóa đơn | M | Kịch bản bán hàng |
| INV-01 | Inventory | Tồn theo SKU, kho, vị trí, lô/serial và đơn vị tính | M | Kịch bản nhập/xuất/chuyển kho |
| MFG-01 | Assembly | BOM, lập nhu cầu vật tư và lệnh lắp ráp nhẹ | M | Kịch bản lắp ráp |
| DATA-01 | Data | Nạp dữ liệu, lưu log, quản lý lỗi và đối soát source-to-target | M | Demo import/export và reconciliation |
| INT-01 | Integration | API hoặc cơ chế tích hợp có xác thực, log, retry và chống xử lý trùng | M | Demo hoặc PoC tích hợp |
| SEC-01 | Security | RBAC, SoD, MFA theo thiết kế và audit hoạt động trọng yếu | M | Demo role và access test |
| OPS-01 | Operations | Monitoring, backup/restore, DR và hỗ trợ theo SLA | M | Tài liệu, demo và xác minh hợp đồng |
| BI-01 | Reporting | Dashboard theo vai trò và drill-down theo quyền | S | Demo báo cáo |
| MOB-01 | Mobility | Truy cập di động cho một số vai trò hiện trường | C | Demo nếu nằm trong phạm vi |

### 2.4. Tiêu chí chất lượng của một yêu cầu

Một yêu cầu tốt cần:

- Có mã định danh ổn định.
- Diễn đạt một kết quả hoặc hành vi rõ ràng.
- Có lý do kinh doanh và người sở hữu.
- Có mức ưu tiên và cách kiểm thử.
- Có tiêu chí chấp nhận định lượng hoặc quan sát được khi phù hợp.
- Có quan hệ với quy trình, dữ liệu, vai trò và hệ thống tích hợp.

Tránh yêu cầu mơ hồ như “dễ dùng”, “linh hoạt”, “nhanh” hoặc “đầy đủ báo cáo” nếu chưa có tiêu chí đo hoặc ví dụ cụ thể.

## 3. Thiết kế kịch bản demo theo quy trình

### 3.1. Nguyên tắc tổ chức demo

Nhà cung cấp cần trình diễn trên cùng bộ kịch bản, cùng dữ liệu mẫu và cùng thời lượng. Demo phải cho thấy người dùng thực hiện công việc, hệ thống kiểm soát, dữ liệu đi qua các phân hệ và kết quả cuối cùng. Slide giới thiệu hoặc video dựng sẵn không thay thế bằng chứng thao tác.

Trước demo, doanh nghiệp gửi:

- Kịch bản và mục tiêu từng phần.
- Dữ liệu mẫu đã ẩn danh.
- Vai trò người dùng sẽ tham gia.
- Điều kiện đầu vào và kết quả mong đợi.
- Các tình huống lỗi/ngoại lệ cần trình diễn.
- Quy tắc ghi nhận câu trả lời, ảnh và tài liệu.

Không cho một vendor dùng dữ liệu hoặc kịch bản dễ hơn vendor khác. Nếu vendor không thể demo một yêu cầu, ghi rõ lý do và loại bằng chứng thay thế; không chấm điểm dựa trên lời hứa chung.

### 3.2. Kịch bản D-01 — Procure-to-Pay

**Bối cảnh:** Bộ phận mua hàng cần mua 100 bộ linh kiện cho nhà máy. PO được phê duyệt theo hạn mức. Kho nhận 98 bộ; hóa đơn nhà cung cấp ghi 100 bộ.

**Các bước cần demo:**

1. Tạo PR và chuyển thành PO.
2. Thực hiện phê duyệt theo vai trò/hạn mức.
3. Ghi nhận receipt 98 bộ.
4. Nhập hóa đơn 100 bộ.
5. Chạy 3-way match và thể hiện sai lệch 2 bộ.
6. Chứng minh hệ thống chặn hoặc đưa vào exception theo tolerance đã cấu hình.
7. Xác nhận người có quyền xử lý và audit trail.

**Kết quả mong đợi:** Không tự động thanh toán phần chênh lệch vượt tolerance; có lý do, owner và đường xử lý. Người tạo PO không được tự phê duyệt nếu SoD yêu cầu tách vai trò.

### 3.3. Kịch bản D-02 — Order-to-Cash

**Dữ liệu demo:**

- Khách hàng C-101 có hạn mức tín dụng 500 triệu đồng.
- Exposure hiện tại là 420 triệu đồng.
- Đơn hàng mới trị giá 100 triệu đồng.
- Đơn hàng yêu cầu 80 chiếc SKU P-100.
- SKU P-100 có tồn 120 chiếc, đã có reservation 30 chiếc và safety stock 20 chiếc.

**Tính tồn khả dụng trước đơn mới:**

\[
120 - 30 - 20 = 70 \text{ chiếc}
\]

**Các bước cần demo:**

1. Tạo đơn hàng 100 triệu đồng cho C-101.
2. Kiểm tra hạn mức: exposure sau đơn là 420 + 100 = 520 triệu đồng.
3. Xác nhận hệ thống giữ đơn hoặc yêu cầu phê duyệt do vượt hạn mức 20 triệu.
4. Kiểm tra khả dụng của P-100: chỉ có 70 chiếc.
5. Demo giữ 70 chiếc và đưa 10 chiếc còn thiếu vào backorder/exception theo chính sách.
6. Sau khi được phê duyệt tín dụng và có hàng, hoàn tất giao hàng, hóa đơn và thu tiền.
7. Truy vết từ đơn hàng đến AR và GL.

**Kết quả mong đợi:** Hệ thống không bỏ qua kiểm soát tín dụng hoặc hứa giao đủ 80 chiếc khi khả dụng chỉ có 70; trạng thái và phần thiếu được thể hiện rõ.

### 3.4. Kịch bản D-03 — Inventory và lắp ráp nhẹ

**Bối cảnh:** Một bộ thành phẩm KIT-01 cần 2 chiếc PART-A và 1 chiếc PART-B theo BOM. Nhóm kế hoạch phải xác định khả năng lắp ráp 40 bộ. Tồn khả dụng trước lệnh là 90 chiếc PART-A và 35 chiếc PART-B.

**Các bước cần demo:**

1. Xem BOM và phiên bản hiệu lực.
2. Kiểm tra tồn khả dụng của PART-A và PART-B theo kho.
3. Tính nhu cầu vật tư cho 40 bộ: 80 chiếc PART-A và 40 chiếc PART-B; PART-B thiếu 5 chiếc.
4. Tạo planned order hoặc lệnh lắp ráp.
5. Xuất vật tư theo lệnh và ghi nhận thành phẩm.
6. Theo dõi phế liệu/hao hụt nếu quy trình hỗ trợ.
7. Xác định giá trị thành phẩm và ảnh hưởng tồn kho/GL.

**Kết quả mong đợi:** Người dùng truy được từ thành phẩm về BOM và vật tư; hệ thống chỉ ra thiếu 5 chiếc PART-B; thiếu hụt không bị che; movement và giá trị được ghi nhận theo quy tắc.

### 3.5. Kịch bản D-04 — Finance và đóng kỳ

**Các bước cần demo:**

1. Ghi nhận một hóa đơn mua và một hóa đơn bán.
2. Xem bút toán AR/AP và journal GL.
3. Truy vết subledger đến tài khoản đối chiếu.
4. Kiểm tra kỳ kế toán và quyền ghi sổ.
5. Chạy báo cáo công nợ, tồn kho và trial balance.
6. Thể hiện cách phát hiện và xử lý journal lỗi.
7. Chứng minh người không có quyền không thể mở/đóng kỳ hoặc sửa bút toán đã khóa.

**Kết quả mong đợi:** Có audit trail, kiểm soát kỳ, khả năng đối chiếu và báo cáo theo pháp nhân. Vendor phải chỉ rõ tính năng chuẩn, cấu hình và phần cần add-on.

### 3.6. Kịch bản D-05 — Migration, dữ liệu và tích hợp

**Các bước cần demo:**

1. Nạp một tập dữ liệu mẫu gồm khách hàng, nhà cung cấp và khoản mở AR/AP.
2. Thể hiện mapping source-to-target và lỗi dữ liệu không hợp lệ.
3. Từ chối bản ghi thiếu trường bắt buộc với lý do cụ thể.
4. Nạp lại bản ghi sau khi sửa, không tạo duplicate.
5. Đối chiếu số lượng và giá trị giữa nguồn và đích.
6. Mô phỏng một message tích hợp bị timeout hoặc gửi lặp.
7. Tra trạng thái đích trước retry và chứng minh idempotency.

**Kết quả mong đợi:** Có manifest, log, error handling, retry có kiểm soát và báo cáo reconciliation. Không chấp nhận chỉ trình diễn số lượng import thành công mà không có đối soát.

### 3.7. Kịch bản D-06 — Phân quyền và kiểm soát

**Các bước cần demo:**

1. Tạo vai trò người lập PO và người duyệt PO.
2. Thử để cùng một người tạo và duyệt chứng từ.
3. Kiểm tra hệ thống ngăn vi phạm SoD theo chính sách.
4. Kiểm tra quyền xem dữ liệu lương hoặc công nợ theo phạm vi.
5. Thử truy cập chức năng ngoài vai trò.
6. Tra audit log của cấp quyền, phê duyệt và thao tác.

**Kết quả mong đợi:** Quyền theo vai trò và phạm vi dữ liệu; có kiểm soát SoD, audit và quy trình cấp/thu hồi quyền.

### 3.8. Phiếu ghi nhận demo

Mỗi kịch bản cần lưu:

- Demo ID và Requirement ID liên quan.
- Vendor, phiên bản sản phẩm và môi trường.
- Người trình diễn và vai trò người dùng.
- Dữ liệu đầu vào.
- Bước đã thực hiện.
- Kết quả quan sát được.
- Bằng chứng (ảnh, log, report hoặc tài liệu).
- Mức đáp ứng và gap.
- Câu hỏi mở, owner và hạn trả lời.

Nếu vendor bỏ qua một bước hoặc dùng thao tác ngoài kịch bản, ghi nhận rõ để tránh so sánh không công bằng.

## 4. Fit-gap và đánh giá cách đáp ứng yêu cầu

### 4.1. Phân loại fit-gap

| Loại | Ý nghĩa | Tác động cần đánh giá |
|---|---|---|
| Standard fit | Tính năng chuẩn đáp ứng yêu cầu | Cấu hình, license và giới hạn phiên bản |
| Configuration | Đáp ứng bằng cấu hình được hỗ trợ | Công sức, bảo trì và khả năng chuyển môi trường |
| Supported add-on | Dùng tiện ích được vendor hỗ trợ | License, tương thích, roadmap và hỗ trợ |
| Extension/customization | Phải phát triển thêm | Chi phí, regression, nâng cấp và phụ thuộc đội phát triển |
| Process workaround | Thay đổi cách làm để phù hợp giải pháp | Chấp nhận của nghiệp vụ, kiểm soát và đào tạo |
| Gap/unavailable | Không đáp ứng hoặc chưa có giải pháp khả thi | Có thể là hard-gate failure hoặc rủi ro cần quyết định |

### 4.2. Nguyên tắc đánh giá gap

Với mỗi gap, cần ghi:

- Requirement ID và mức ưu tiên.
- Quy trình/pháp nhân/người dùng bị ảnh hưởng.
- Cách đáp ứng đề xuất và bằng chứng.
- Phân loại standard/config/add-on/custom/workaround/unavailable.
- Chi phí ban đầu và chi phí vòng đời.
- Tác động tới nâng cấp, bảo mật, hiệu năng và vận hành.
- Chủ sở hữu và thời hạn xử lý.
- Điều kiện nghiệm thu và cách kiểm thử.

Không đánh đồng “có thể làm được” với “đã có sẵn”. Một yêu cầu được đáp ứng bằng phát triển riêng có rủi ro và chi phí khác với chức năng chuẩn.

### 4.3. Ma trận fit-gap minh họa

| Requirement | Vendor A | Vendor B | Vendor C |
|---|---|---|---|
| FIN-01 multi-entity | Standard | Standard | Standard |
| SCM-01 3-way match | Standard | Standard | Standard |
| INV-01 lot/location | Configuration | Standard | Standard |
| MFG-01 light assembly | Add-on | Configuration | Standard |
| LOC-01 localization/e-invoice | Standard, cần xác minh connector | Standard, có đối tác được nêu | **Chưa chứng minh đủ yêu cầu bắt buộc** |
| DATA-01 reconciliation | Add-on report | Standard import log + report | Configuration |
| SEC-01 SoD/audit | Standard | Standard | Standard |
| INT-01 API/retry | Configuration | Standard API + middleware | Configuration |

Ma trận là kết quả giả định của case study. “Standard” chỉ được xác nhận khi có bằng chứng sản phẩm, phiên bản, license và điều kiện sử dụng; lời trình bày của sales chưa đủ để kết luận.

## 5. Điều kiện loại trừ (hard gate)

### 5.1. Vì sao cần hard gate?

Điểm tổng hợp có thể che giấu một thiếu sót nghiêm trọng. Một giải pháp có giao diện tốt, giá thấp và điểm UX cao vẫn không phù hợp nếu không đáp ứng yêu cầu bắt buộc về kế toán/thuế, bảo mật, dữ liệu hoặc quy trình cốt lõi.

Hard gate là các điều kiện phải đạt trước khi dùng điểm trọng số để xếp hạng. Không cộng điểm cao ở tiêu chí khác để bù cho một yêu cầu bắt buộc bị fail.

### 5.2. Hard gate của An Phú

| Gate | Điều kiện | Bằng chứng cần có |
|---|---|---|
| G-01 | Hỗ trợ hai pháp nhân và cấu trúc tài chính đã duyệt | Demo, tài liệu cấu hình và xác nhận Finance |
| G-02 | Đáp ứng yêu cầu kế toán/thuế Việt Nam trong phạm vi dự án | Bằng chứng localization, cập nhật và xác nhận chuyên gia |
| G-03 | Kiểm soát role, SoD và audit cho nghiệp vụ trọng yếu | Access test và audit evidence |
| G-04 | Nạp dữ liệu và đối soát được số dư/khoản mở | Demo migration, manifest và reconciliation |
| G-05 | Tích hợp được các hệ thống bắt buộc theo kiến trúc | API/connector, xác thực, retry và log |
| G-06 | Có phương án backup/restore, DR và hỗ trợ vận hành | Kết quả kiểm chứng, RTO/RPO và cam kết hỗ trợ |
| G-07 | Đáp ứng quy trình cốt lõi mua–bán–kho–lắp ráp–tài chính | Demo xuyên quy trình và kết quả fit-gap |

### 5.3. Kết quả hard gate minh họa

| Nhà cung cấp | G-01 | G-02 | G-03 | G-04 | G-05 | G-06 | G-07 | Kết luận |
|---|---|---|---|---|---|---|---|---|
| Vendor A | Pass | Pass | Pass | Pass | Pass | Pass | Pass | Đủ điều kiện chấm điểm |
| Vendor B | Pass | Pass | Pass | Pass | Pass | Pass | Pass | Đủ điều kiện chấm điểm |
| Vendor C | Pass | **Fail** | Pass | Pass | Pass | Pass | Pass | Không đủ điều kiện trao chọn ở trạng thái hiện tại |

Vendor C có điểm chức năng cao nhưng chưa chứng minh được localization/e-invoice bắt buộc. Vendor chỉ có thể được xem xét lại nếu bổ sung bằng chứng và vượt gate trước thời điểm quyết định. Không được xem một lời hứa phát triển trong tương lai là Pass.

## 6. Mô hình chấm điểm có trọng số

### 6.1. Nhóm tiêu chí và trọng số

Hội đồng ghi điểm theo cùng một scorecard trên thang 1–5. Hard gate được áp dụng độc lập; chỉ ứng viên đạt tất cả gate mới đủ điều kiện xếp hạng cuối:

| Tiêu chí | Trọng số |
|---|---:|
| Functional fit theo quy trình | 30% |
| Tích hợp quy trình liên phòng ban | 15% |
| Dữ liệu, migration và reporting | 10% |
| API và tích hợp hệ thống | 10% |
| Bảo mật, quyền và kiểm soát | 10% |
| Năng lực triển khai và hỗ trợ | 10% |
| TCO và tính minh bạch chi phí | 10% |
| Khả năng sử dụng và mở rộng | 5% |
| **Tổng** | **100%** |

### 6.2. Thang điểm 1–5

| Điểm | Cách hiểu |
|---:|---|
| 1 | Không đáp ứng hoặc chưa có bằng chứng |
| 2 | Đáp ứng một phần lớn bằng workaround/custom; rủi ro cao |
| 3 | Đáp ứng qua cấu hình hoặc giải pháp bổ sung có thể kiểm soát |
| 4 | Đáp ứng tốt, có bằng chứng và ít phụ thuộc tùy biến |
| 5 | Đáp ứng đầy đủ bằng chức năng chuẩn, đã chứng minh trong kịch bản |

Điểm phải dựa trên bằng chứng demo, tài liệu kỹ thuật, reference check và đánh giá của người sở hữu yêu cầu. Nếu chưa có bằng chứng, không tự cho điểm 4 hoặc 5.

### 6.3. Công thức

Với điểm tiêu chí \(s_i\) trên thang 1–5 và trọng số \(w_i\) theo phần trăm:

\[
\text{Tổng điểm}=\frac{\sum_i (w_i \times s_i)}{5}
\]

Tổng điểm tối đa là 100. Trọng số phải cộng đúng 100%; điểm từng tiêu chí cần có giải thích và nguồn bằng chứng.

### 6.4. Kết quả chấm điểm minh họa

| Tiêu chí | Trọng số | Vendor A | Vendor B | Vendor C |
|---|---:|---:|---:|---:|
| Functional fit | 30% | 4,2 | 4,0 | 4,5 |
| Tích hợp quy trình | 15% | 4,0 | 4,5 | 3,5 |
| Data/migration/reporting | 10% | 3,5 | 4,0 | 3,0 |
| API/tích hợp hệ thống | 10% | 4,0 | 4,5 | 3,5 |
| Bảo mật/kiểm soát | 10% | 4,5 | 4,0 | 4,0 |
| Triển khai/hỗ trợ | 10% | 3,5 | 4,0 | 3,5 |
| TCO/minh bạch chi phí | 10% | 3,5 | 4,2 | 3,0 |
| Usability/mở rộng | 5% | 4,0 | 3,5 | 4,5 |
| **Tổng điểm / 100** | **100%** | **79,2** | **82,4** | **76,0** |

Tổng tích trọng số trước khi chia 5 lần lượt là Vendor A = 396,0; Vendor B = 412,0; Vendor C = 380,0. Chia các giá trị này cho 5 thu được 79,2; 82,4 và 76,0 điểm. Điểm Vendor C chỉ được giữ để minh bạch hồ sơ đánh giá; vì C chưa qua G-02 nên không được xếp hạng như một ứng viên đủ điều kiện.

Ví dụ tính Vendor B:

\[
\frac{30(4,0)+15(4,5)+10(4,0)+10(4,5)+10(4,0)+10(4,0)+10(4,2)+5(3,5)}{5}
=82,4
\]

Trong nhóm đã qua hard gate, Vendor B đạt 82,4 điểm và Vendor A đạt 79,2 điểm. Vendor C có điểm tham khảo 76,0 nhưng không đủ điều kiện lựa chọn do chưa qua G-02. Điểm số không thể bù cho hard gate chưa đạt.

### 6.5. Kiểm soát thiên lệch khi chấm điểm

- Người chấm độc lập trước khi họp thống nhất.
- Ghi bằng chứng và lý do cho từng điểm.
- Người sở hữu quy trình chấm phần nghiệp vụ; IT/Security chấm phần kỹ thuật và kiểm soát.
- Không để vendor tự chấm điểm thay hội đồng.
- Ghi xung đột lợi ích và cách xử lý.
- Phân tích độ nhạy nếu thay đổi trọng số.
- Lưu cả điểm ban đầu và điểm sau khi hội đồng thống nhất.

## 7. So sánh TCO trong 5 năm

### 7.1. Nguyên tắc so sánh

TCO phải dùng cùng thời hạn, số người dùng, pháp nhân, phạm vi module, giả định tăng trưởng, dịch vụ hỗ trợ và phương pháp tính. Không so một báo giá chỉ gồm license với một báo giá đã gồm triển khai và hỗ trợ.

Các khoản cần xem xét:

- License/subscription và số người dùng.
- Phí triển khai, cấu hình và quản lý dự án.
- Tích hợp, middleware và connector.
- Làm sạch, migration, lưu trữ và đối soát dữ liệu.
- Hạ tầng, bảo mật, backup và DR.
- Đào tạo, quản trị thay đổi và hỗ trợ go-live.
- Bảo trì/hỗ trợ trong 5 năm.
- Nguồn lực nội bộ và chi phí cơ hội.
- Add-on, custom, nâng cấp và chi phí thoát/chuyển đổi.

### 7.2. TCO minh họa

Đơn vị: **tỷ đồng VND**, cùng giả định phạm vi 5 năm, trước VAT, chưa tính lạm phát hoặc biến động tỷ giá. Các ước tính cần được xác minh và chuyển thành điều khoản hợp đồng.

| Nhà cung cấp | TCO cơ sở 5 năm | Dự phòng 10% | Tổng có dự phòng | Ngân sách trần |
|---|---:|---:|---:|---:|
| Vendor A | 22,40 | 2,24 | 24,64 | 24,00 |
| Vendor B | 21,70 | 2,17 | 23,87 | 24,00 |
| Vendor C | 24,60 | 2,46 | 27,06 | 24,00 |

Vendor B nằm trong ngân sách giả định sau khi cộng dự phòng 10%, nhưng phần dư chỉ còn 0,13 tỷ đồng. Vì vậy, lựa chọn này vẫn cần xác minh phạm vi, điều khoản tăng giá, chi phí phát sinh và cơ chế kiểm soát change.

### 7.3. Cấu phần TCO của Vendor B

| Cấu phần | Chi phí 5 năm |
|---|---:|
| Subscription | 7,00 |
| Triển khai/cấu hình | 4,40 |
| Tích hợp | 2,00 |
| Làm sạch và migration | 1,30 |
| Hạ tầng và bảo mật | 1,00 |
| Đào tạo và change management | 0,70 |
| Hỗ trợ/bảo trì | 4,00 |
| Nguồn lực nội bộ | 1,30 |
| **TCO cơ sở** | **21,70** |
| Dự phòng 10% | 2,17 |
| **Tổng kế hoạch** | **23,87** |

Kiểm tra tổng: 7,00 + 4,40 + 2,00 + 1,30 + 1,00 + 0,70 + 4,00 + 1,30 = 21,70 tỷ đồng. Dự phòng 10% = 2,17 tỷ; tổng kế hoạch = 23,87 tỷ.

### 7.4. Các câu hỏi cần làm rõ trong TCO

- Subscription có tăng theo số người dùng, pháp nhân hoặc transaction volume không?
- Phí môi trường test, sandbox, DR và storage đã bao gồm chưa?
- Connector, API call, middleware hoặc e-invoice có phí riêng không?
- Phí nâng cấp và hỗ trợ sau năm đầu thay đổi thế nào?
- Tùy biến có làm tăng chi phí regression hoặc nâng cấp không?
- Chi phí dữ liệu lịch sử, lưu trữ và xuất dữ liệu khi kết thúc hợp đồng?
- Điều khoản tỷ giá, tăng giá, gia hạn và chấm dứt?
- Nguồn lực nội bộ và chi phí cơ hội đã được tính chưa?

## 8. Đánh giá năng lực triển khai và vận hành

### 8.1. Đội dự án

Đánh giá:

- Kinh nghiệm triển khai ERP trong ngành tương tự.
- Năng lực Finance, Supply Chain, Manufacturing và Integration.
- Vai trò và tỷ lệ tham gia của chuyên gia chủ chốt.
- Kinh nghiệm migration, reconciliation và cutover.
- Khả năng làm việc với người dùng nghiệp vụ bằng tiếng Việt.
- Cơ chế thay thế nhân sự và chuyển giao tri thức.

Không chỉ xem số lượng dự án tham chiếu; cần gọi reference và hỏi về thời gian, phạm vi, chất lượng dữ liệu, thay đổi chi phí, mức tùy biến và chất lượng Hypercare.

### 8.2. Kiến trúc và kỹ thuật

Kiểm tra:

- Mô hình cloud/on-premise/hybrid và trách nhiệm vận hành.
- Khả năng mở rộng theo số giao dịch và người dùng.
- API, middleware, event, batch và cơ chế retry.
- Identity, MFA, role, SoD, audit và mã hóa.
- Backup, restore, DR, RTO/RPO và kết quả kiểm thử.
- Monitoring, log, alert và quyền truy cập dữ liệu.
- Khả năng export dữ liệu và phương án exit.

### 8.3. Hỗ trợ sau go-live

Yêu cầu nhà cung cấp mô tả:

- Mô hình L1/L2/L3 và ranh giới trách nhiệm.
- Giờ hỗ trợ, on-call, P1/P2 và escalation.
- SLA phản hồi, khôi phục và xử lý defect.
- Kênh mở case và quyền truy cập từ xa.
- Chính sách patch, release và thông báo lỗi bảo mật.
- Hỗ trợ Hypercare, knowledge transfer và bàn giao.

## 9. Quy trình lựa chọn và governance

### 9.1. Vai trò

| Vai trò | Trách nhiệm |
|---|---|
| Steering Committee | Phê duyệt mục tiêu, hard gate, ngân sách và quyết định chọn |
| Project Manager | Điều phối tiến độ, RFP, demo, risk và decision log |
| Business Process Owners | Xác định yêu cầu, tham gia demo và chấp nhận fit-gap |
| Finance/Procurement | Kiểm tra TCO, điều khoản thương mại và hợp đồng |
| Enterprise Architect/IT | Đánh giá kiến trúc, tích hợp, hiệu năng và khả năng mở rộng |
| Security/Data Owners | Đánh giá bảo mật, dữ liệu, quyền và migration |
| Evaluation Panel | Chấm điểm độc lập và ghi nhận bằng chứng |
| Legal/Vendor Management | Rà soát trách nhiệm, SLA, dữ liệu và điều khoản vendor |

### 9.2. Quy trình 10 tuần minh họa

| Tuần | Hoạt động | Đầu ra |
|---|---|---|
| 1–2 | Workshop quy trình, baseline, yêu cầu và ưu tiên | Requirements catalogue, process map, hard gates |
| 3 | Phát hành RFI/RFP và bộ dữ liệu demo | RFP, demo scripts, response template |
| 4 | Phân tích hồ sơ, fit-gap sơ bộ và loại trừ ứng viên không đạt | Compliance matrix, shortlist |
| 5 | Chuẩn bị demo, xác nhận dữ liệu và panel | Demo pack, evaluator guide |
| 6 | Demo theo kịch bản và ghi điểm độc lập | Demo evidence, scorecards, open questions |
| 7 | Architecture/security review và reference check | Technical assessment, reference report |
| 8 | Chuẩn hóa TCO và thương thảo sơ bộ | TCO model, commercial clarifications |
| 9 | PoC/đối chứng gap trọng yếu và rà soát hợp đồng | PoC evidence, fit-gap baseline, contract issues |
| 10 | Hội đồng tổng hợp, quyết định và phê duyệt | Recommendation, decision log, approval |

Lịch là ví dụ. Nếu có PoC, đánh giá an ninh hoặc đàm phán phức tạp, cần kéo dài thời gian thay vì bỏ qua bước xác minh.

### 9.3. Quản lý bằng chứng và quyết định

Mỗi kết luận quan trọng phải truy vết được về:

- Requirement ID.
- Demo ID hoặc test case.
- Vendor response/document/version.
- Người đánh giá và ngày đánh giá.
- Điểm, lý do và gap.
- Chi phí hoặc rủi ro liên quan.
- Quyết định, người phê duyệt và điều kiện.

Decision log cần ghi cả phương án bị loại và lý do. Điều này giúp giải thích quyết định sau này khi thay đổi lãnh đạo, ngân sách hoặc phạm vi.

## 10. Kết quả đánh giá và phương án đề xuất

### 10.1. Tổng hợp kết quả

Theo dữ liệu giả định:

- Vendor A qua tất cả hard gate, đạt 79,2 điểm; có năng lực chức năng tốt nhưng TCO có dự phòng vượt ngân sách trần 0,64 tỷ đồng.
- Vendor B qua tất cả hard gate, đạt 82,4 điểm; mạnh ở tích hợp quy trình, API và dữ liệu; tổng TCO có dự phòng là 23,87 tỷ đồng, thấp hơn trần 24 tỷ 0,13 tỷ.
- Vendor C đạt 76,0 điểm nhưng chưa chứng minh yêu cầu localization/e-invoice bắt buộc; không đủ điều kiện trao chọn ở trạng thái hiện tại và TCO có dự phòng vượt trần.

### 10.2. Khuyến nghị

**Đề xuất đưa Vendor B vào vòng đàm phán cuối và chuẩn bị quyết định lựa chọn có điều kiện.** Cơ sở:

1. Đã qua các hard gate trong case study.
2. Có tổng điểm cao nhất trong nhóm đủ điều kiện.
3. Kịch bản demo cho thấy khả năng xử lý luồng liên phòng ban, tích hợp và đối soát.
4. TCO kế hoạch sau dự phòng nằm trong ngân sách giả định.
5. Có cơ sở để ràng buộc gap, SLA, dữ liệu và tiêu chí nghiệm thu trong hợp đồng.

Đây chưa phải quyết định ký hợp đồng tự động. Khoảng dư ngân sách chỉ 0,13 tỷ đồng là rất mỏng; cần xác minh lại khối lượng, giả định và chi phí chưa bao gồm trước khi cam kết.

### 10.3. Điều kiện trước khi trao chọn/ký hợp đồng

- Chốt phạm vi module, pháp nhân, nhà máy, kho, số người dùng và khối lượng giao dịch.
- Đưa yêu cầu Must-have và kết quả demo vào phụ lục hợp đồng.
- Ghi rõ gap nào được giải quyết bằng cấu hình, add-on hay custom.
- Có estimate, owner, due date và tiêu chí nghiệm thu cho từng gap trọng yếu.
- Chốt giá, cơ chế thay đổi giá, license/subscription và giới hạn phí phát sinh.
- Chốt API, connector, quyền sở hữu dữ liệu, export và điều khoản exit.
- Chốt SLA, giờ hỗ trợ, escalation, Hypercare và vendor access.
- Chốt RTO/RPO, backup/restore, DR và quyền kiểm tra bằng chứng.
- Có kế hoạch migration, reconciliation, cutover, rollback và sign-off.
- Có tiêu chí nghiệm thu theo giai đoạn, giữ lại thanh toán và xử lý defect.

## 11. Rủi ro và biện pháp kiểm soát

| Rủi ro | Dấu hiệu | Biện pháp |
|---|---|---|
| Demo được chuẩn bị quá kỹ, không phản ánh thực tế | Vendor né dữ liệu lỗi/ngoại lệ | Dùng script và dữ liệu giống nhau; yêu cầu xử lý tình huống phát sinh |
| Yêu cầu chưa rõ | Mỗi vendor hiểu một cách | Business Owner duyệt requirement catalogue và tiêu chí |
| Customization tăng | Gap bị đánh dấu “sẽ phát triển” | Ước tính TCO, upgrade impact và điều kiện nghiệm thu |
| TCO thiếu chi phí | Chỉ so license/triển khai | Chuẩn hóa 5-year TCO và contingency |
| Localization chưa được chứng minh | Chỉ có lời hứa từ sales | Hard gate và xác nhận chuyên gia/bằng chứng phiên bản |
| Dữ liệu khó chuyển đổi | Mã trùng, thiếu owner, chất lượng kém | Data profiling, sample migration và reconciliation PoC |
| Tích hợp phụ thuộc vendor | API giới hạn hoặc thiếu retry | Architecture review, API test và điều khoản hỗ trợ |
| Vendor phụ thuộc cá nhân | Chuyên gia chủ chốt không cam kết | Đưa key personnel, substitution và knowledge transfer vào hợp đồng |
| Điểm số bị thiên lệch | Chấm theo cảm nhận hoặc quan hệ | Chấm độc lập, bằng chứng, conflict declaration và audit |
| Ngân sách quá sát trần | Dự phòng còn ít | Re-scope, đàm phán cap, kiểm soát change và xác minh estimate |

## 12. Bộ câu hỏi phản biện cho hội đồng lựa chọn

Trước khi phê duyệt, hội đồng cần tự trả lời:

1. Mỗi Must-have đã có bằng chứng hay chỉ có lời hứa?
2. Kịch bản demo có chạy xuyên các phân hệ và có ngoại lệ thực tế không?
3. Ai xác nhận kết quả ở từng quy trình?
4. Những gap nào cần custom và chi phí vòng đời là bao nhiêu?
5. Có thể xuất toàn bộ dữ liệu và chuyển sang nhà cung cấp khác không?
6. Ai sở hữu dữ liệu chủ, mapping và quy tắc đối soát?
7. Quyền, SoD, audit và truy cập vendor có được kiểm chứng không?
8. TCO có tính đủ subscription, support, integration, data, training, internal cost và contingency không?
9. SLA có bao gồm thời gian hỗ trợ thực tế và lịch đóng sổ không?
10. Hợp đồng có tiêu chí nghiệm thu, xử lý defect, warranty và điều khoản thoát rõ ràng không?

## 13. Bộ kiểm thử và tiêu chí nghiệm thu quy trình lựa chọn

### 13.1. Bộ test tối thiểu

| Test ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| **SEL-01** | Yêu cầu được tạo từ mục tiêu kinh doanh | Có ID, owner, priority và cách xác minh |
| **SEL-02** | Yêu cầu Must-have thiếu tiêu chí | Được làm rõ trước RFP |
| **SEL-03** | Vendor không chứng minh một hard gate | Bị loại hoặc giữ trạng thái chưa đạt, không bù bằng điểm |
| **SEL-04** | Các vendor chạy demo cùng kịch bản | Có dữ liệu, bước và thời lượng so sánh được |
| **SEL-05** | Đơn hàng vượt hạn mức tín dụng | Hệ thống hold/escalate đúng chính sách |
| **SEL-06** | Tồn khả dụng thấp hơn số lượng đặt | Có partial reservation/backorder hoặc exception rõ |
| **SEL-07** | Invoice lệch receipt vượt tolerance | Không tự động thanh toán phần sai lệch |
| **SEL-08** | BOM thiếu vật tư | Phát hiện thiếu hụt và không tạo kế hoạch giả định đủ vật tư |
| **SEL-09** | Migration có bản ghi thiếu trường | Từ chối có lý do và cho phép xử lý lại có kiểm soát |
| **SEL-10** | Message gửi lặp hoặc timeout | Tra trạng thái gốc và chống duplicate |
| **SEL-11** | Người tạo tự duyệt giao dịch | SoD ngăn hoặc tạo kiểm soát ngoại lệ theo chính sách |
| **SEL-12** | Vendor không có bằng chứng localization | Hard gate G-02 chưa đạt |
| **SEL-13** | Điểm tiêu chí được thay đổi | Có lý do, bằng chứng và lịch sử người sửa |
| **SEL-14** | Trọng số thay đổi | Tổng trọng số vẫn bằng 100% và có phê duyệt |
| **SEL-15** | TCO thiếu chi phí nội bộ/hỗ trợ | Bị yêu cầu chuẩn hóa trước so sánh |
| **SEL-16** | Contingency được cộng vào TCO | Công thức và cơ sở tính được kiểm tra |
| **SEL-17** | Điểm tổng cao nhưng hard gate fail | Ứng viên không được xếp là đủ điều kiện trao chọn |
| **SEL-18** | Reference check có vấn đề | Có risk entry và quyết định xử lý |
| **SEL-19** | Hợp đồng chưa có acceptance criteria | Chưa phê duyệt ký |
| **SEL-20** | Quyết định cuối được ban hành | Có scorecard, TCO, fit-gap, risk, decision log và phê duyệt |

### 13.2. Tiêu chí nghiệm thu quy trình lựa chọn

Quy trình lựa chọn ERP đạt yêu cầu khi:

- Có baseline doanh nghiệp và mục tiêu được phê duyệt.
- Requirement catalogue có owner, priority và tiêu chí kiểm thử.
- Must-have/hard gate được xác định trước khi demo.
- Các vendor được đánh giá bằng cùng kịch bản và bộ dữ liệu.
- Có demo evidence và fit-gap được xác nhận bởi chủ quy trình.
- Có kiến trúc, bảo mật, dữ liệu, migration và vận hành được đánh giá.
- Scorecard có trọng số tổng 100%, công thức và bằng chứng.
- TCO cùng phạm vi, thời hạn và giả định.
- Reference check và rủi ro nhà cung cấp được ghi nhận.
- Khuyến nghị có lý do, điều kiện và phương án dự phòng.
- Hợp đồng có phạm vi, deliverables, SLA, acceptance, warranty, dữ liệu và exit terms.
- Ban chỉ đạo phê duyệt và lưu decision log.

## 14. Bài tập thực hành và tự đối chiếu

### Bài 1 — Viết yêu cầu có thể demo

Một quản lý nói: “Tôi muốn hệ thống kho chính xác và cập nhật nhanh”.

**Yêu cầu:** Viết lại thành một yêu cầu có thể kiểm thử.

**Tự đối chiếu:** Nêu phạm vi SKU/kho/vị trí/lô, thời điểm cập nhật, nguồn dữ liệu, cách xử lý giao dịch pending, tiêu chí đối chiếu số lượng và người xác nhận. Ví dụ: sau khi ghi nhận goods receipt, số lượng on-hand và available phải cập nhật theo quy tắc reservation đã duyệt; báo cáo phải drill-down đến chứng từ nguồn.

### Bài 2 — Phân biệt hard gate và weighted score

Vendor C có điểm tổng 76,0, nhưng chưa chứng minh localization/e-invoice bắt buộc. Vendor B đạt 82,4 và đã qua gate.

**Yêu cầu:** Có thể chọn Vendor C vì điểm chức năng cao hơn không?

**Tự đối chiếu:** Không. Hard gate là điều kiện đủ/không đủ; weighted score chỉ xếp hạng ứng viên đã đạt điều kiện bắt buộc. Vendor C chỉ được xem xét lại nếu bổ sung bằng chứng và vượt G-02 trước thời điểm quyết định.

### Bài 3 — Kiểm tra kịch bản Order-to-Cash

Khách hàng có credit limit 500 triệu, exposure 420 triệu và đơn mới 100 triệu. SKU có on-hand 120, reservation 30 và safety stock 20.

**Yêu cầu:** Tính exposure sau đơn và số lượng khả dụng.

**Tự đối chiếu:** Exposure = 420 + 100 = 520 triệu, vượt hạn mức 20 triệu nên phải hold/escalate. Available = 120 − 30 − 20 = 70 chiếc; nếu đặt 80 thì chỉ có thể reserve 70 và ghi nhận 10 chiếc thiếu theo chính sách.

### Bài 4 — Tính TCO

Vendor B có các cấu phần: subscription 7,00; triển khai 4,40; tích hợp 2,00; migration 1,30; hạ tầng/bảo mật 1,00; đào tạo/change 0,70; hỗ trợ 4,00; nguồn lực nội bộ 1,30 tỷ đồng. Dự phòng 10%, ngân sách trần 24 tỷ.

**Yêu cầu:** Tính TCO cơ sở, dự phòng và phần ngân sách còn lại.

**Tự đối chiếu:** TCO cơ sở = 21,70 tỷ. Dự phòng = 2,17 tỷ. Tổng = 23,87 tỷ. Phần còn lại = 24,00 − 23,87 = 0,13 tỷ. Cần xác minh kỹ vì biên dự phòng rất mỏng.

### Bài 5 — Đánh giá demo và điều kiện hợp đồng

Vendor trình diễn được quy trình chuẩn nhưng phần retry tích hợp, export dữ liệu và SLA chỉ trả lời bằng slide.

**Yêu cầu:** Ghi nhận kết quả và điều kiện trước khi chọn.

**Tự đối chiếu:** Đánh dấu các yêu cầu chưa có bằng chứng, không cho điểm cao theo lời hứa; yêu cầu PoC/tài liệu kỹ thuật/reference và đưa tiêu chí, trách nhiệm, thời hạn, SLA, quyền export và xử lý defect vào hợp đồng. Nếu là Must-have mà không chứng minh được, hard gate chưa đạt.

## Ghi nhớ

Lựa chọn ERP phải bắt đầu từ yêu cầu có thể kiểm chứng, dùng hard gate để bảo vệ điều kiện bắt buộc và dùng demo theo kịch bản liên phòng ban để đánh giá khả năng vận hành thực tế. Fit-gap phải chỉ rõ cấu hình, add-on, custom, workaround và chi phí vòng đời. Weighted score giúp so sánh ứng viên đã qua gate; TCO phải chuẩn hóa trên cùng phạm vi và thời hạn. Trong case giả định, Vendor B đạt 82,4 điểm và tổng kế hoạch 23,87 tỷ đồng, nhưng chỉ nên vào vòng đàm phán cuối sau khi xác minh các giả định và ràng buộc đầy đủ acceptance, SLA, dữ liệu, tích hợp và exit trong hợp đồng. **Một quyết định lựa chọn tốt phải truy vết được từ yêu cầu đến bằng chứng demo, điểm số, chi phí, rủi ro và phê duyệt.**
