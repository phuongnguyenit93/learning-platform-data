# Giải thích chênh lệch tồn kho khi hai nền tảng áp dụng thời điểm ghi nhận khác nhau cho cùng một lần nhận hàng

## 1. Mục tiêu bài lab và nguyên tắc đối chứng

Trong **ERP_IMPLEMENTATION**, việc so sánh Odoo, ERPNext hoặc hai cấu hình ERP chỉ có giá trị khi cùng dùng **sự kiện nghiệp vụ, dữ liệu nguồn, phạm vi và thời điểm ghi nhận**. Một lô hàng đã đến kho nhưng môi trường A đã xác nhận phiếu nhập, còn môi trường B mới lưu bản nháp, sẽ khiến **tồn ghi nhận** trên báo cáo khác nhau dù không hề mất hàng vật lý.

Bài thuộc chương **Lab và đối chứng**, sử dụng tình huống **TM-08 – Từ đơn mua đến khóa sổ công ty thương mại**, mã ngữ cảnh **thuong-mai**. Trọng tâm là **GR-81 ngày 04/06/2026**: lần nhận đầu tiên của đơn PO-08, không trộn với các ca độc lập khác trong phụ lục. Kết quả học tập:

1. Phân biệt **hàng đến thực tế**, **chứng từ nháp**, **chứng từ đã ghi nhận tồn**, **tồn dự kiến**, **tồn khả dụng** và **hóa đơn phải trả**.
2. Xác định vì sao tồn theo sổ có thể lệch **60 chiếc** khi một bên ghi nhận GR-81 sớm hơn, và vì sao chênh lệch phải về **0** sau khi cả hai cùng xác nhận đúng.
3. Thiết kế phép thử chung cho Odoo/ERPNext, ghi phiên bản, edition/gói, quyền, cấu hình, thời điểm chứng từ và ảnh/báo cáo chứng minh kết quả.
4. Phát hiện sai lệch thật sự do bộ lọc kho, lô, đơn vị, giao dịch trùng, ngày hạch toán hoặc tích hợp đến muộn.
5. Bàn giao các khoảng trống vào fit–gap, thiết kế di chuyển dữ liệu, tích hợp, kiểm thử liên phòng ban và chuẩn bị go-live.

**Giới hạn kết luận:** tình huống không cung cấp kết quả chạy thật trên Odoo hoặc ERPNext. Các bảng A/B trong bài là **thí nghiệm giả định có kiểm soát**. Không kết luận một sản phẩm luôn ghi nhận tồn kho nhanh hoặc chậm hơn sản phẩm kia; điểm ghi nhận thực tế phụ thuộc phiên bản, edition/gói, mô hình kho, trạng thái chứng từ và quy trình đã cấu hình.

## 2. Dữ kiện gốc của TM-08 phải giữ nguyên

Ca chính thuộc **TM01**, kho **K01**, tháng **06/2026**, giờ Việt Nam, khóa sổ **23:59 ngày 30/06/2026**. Mặt hàng **HH-08**, đơn vị **chiếc**. **Tồn đầu kỳ bằng 0**; phải thu, phải trả đầu kỳ bằng 0; thuế, chiết khấu và chênh lệch tỷ giá bằng 0. Giá mua ban đầu **100.000 VND/chiếc**. Trước khi làm lab cần xác nhận các số sau:

| Mã/ngày | Sự kiện nguồn | Tác động đối với bài đối chứng |
|---|---|---|
| **PR-08, 01/06** | Đề nghị mua **100 chiếc** đã được duyệt. | Chưa phát sinh tăng tồn. |
| **PO-08, 02/06** | Đặt **100 chiếc HH-08** từ NCC-08, giá trị **10.000.000 VND**. | Lượng đã đặt mua, chưa phải hàng có sẵn. |
| **GR-81, 04/06** | Nhận **60 chiếc** lô **L8**, kiện **HU-81**, vị trí **A01**, kho K01; hàng đạt. | **Sự kiện chính để so sánh thời điểm ghi nhận tồn.** |
| **IV-81, 04/06** | Hóa đơn mua **6.000.000 VND**, chấp nhận nhưng chưa thanh toán. | Kiểm tra chính sách **lập hóa đơn theo hàng đã nhận**. |
| **HOLD-08, 05/06** | Khóa mua **mới** do đề nghị đổi tài khoản NCC-08. | Không được tự xóa số lượng PO-08 còn mở. |
| **GR-82, 07/06** | Sau phê duyệt nhận tiếp **40 chiếc**, cùng lô L8, kiện HU-82 ở A02. | Chỉ dùng để kiểm tra sau, **không đưa vào snapshot GR-81**. |

**Chốt phép thử chính ngay tại GR-81.** Khi đó chưa có GR-82, giao hàng, hàng trả hoặc phân bổ cước mua. Không cộng số từ tình huống độc lập tín dụng, chiếc cuối, PAY-08, IC-08, thuế giả lập hay vốn lưu động vào kết quả của GR-81.

Các số kiểm soát sau khi GR-81 được **ghi nhận hợp lệ**:

| Chỉ tiêu | Phép tính | Kết quả |
|---|---|---:|
| Số đặt mua PO-08 | Theo PO đã duyệt | **100 chiếc** |
| Số đã nhận GR-81 | Theo phiếu nhập đã xác nhận | **60 chiếc** |
| **PO còn mở** | 100 − 60 | **40 chiếc** |
| Giá trị nhận theo giá mua ban đầu | 60 × 100.000 | **6.000.000 VND** |
| Giá trị phần PO còn mở | 40 × 100.000 | **4.000.000 VND** |
| **Tồn thực tế K01** sau khi hàng đã vào kho | 0 + 60 | **60 chiếc** |
| **Tồn đã ghi nhận K01** sau khi xác nhận GR-81 | 0 + 60 | **60 chiếc** |

Đây là kết quả của **một lần nhận 60 chiếc**, không phải nhận đủ cả PO 100. Trên hai nền tảng, **100 chiếc trên PO** không được tự động xem là 100 chiếc tồn kho. IV-81 trị giá 6.000.000 VND cũng không được hạch toán như một lần nhập thêm 60 chiếc nữa.

## 3. Phân biệt các “thời điểm nhận hàng” dễ bị nhầm

| Mốc logic | Nội dung | Tồn đã ghi nhận kỳ vọng trong ca |
|---|---|---:|
| **T0 – Trước khi hàng đến** | PO-08 đặt 100 chiếc; chưa có nhập thực. | **0 chiếc** |
| **T1 – Hàng đến kho** | Kho thực kiểm 60 chiếc tại K01/A01/HU-81/L8. | Có thể **chưa tăng trên sổ** nếu chưa xác nhận chứng từ. |
| **T2 – Lưu bản nháp** | Phiếu nhận chứa 60 chiếc nhưng chưa đạt trạng thái làm phát sinh giao dịch tồn. | **0 chiếc** nếu luồng nháp chưa ghi sổ. |
| **T3 – Xác nhận/ghi nhận phiếu nhập** | Giao dịch GR-81 có hiệu lực và tăng tồn theo luồng đã cấu hình. | **60 chiếc** |
| **T4 – Chấp nhận IV-81** | Ghi nhận nghĩa vụ phải trả **6.000.000 VND**, chưa thanh toán. | Vẫn **60 chiếc**, không tăng lần hai. |
| **T5 – Chạy báo cáo/đối soát** | Đọc tồn, số PO đã nhận, PO còn mở và công nợ trên cùng mốc. | Phụ thuộc **cutoff, trạng thái và bộ lọc**, không chỉ ngày trên màn hình. |

**T1–T5 mô tả thứ tự logic, không phải giờ thực tế được cung cấp.** Phụ lục cho biết **ngày 04/06/2026** của GR-81, không có giờ đến kho, giờ nhấn xác nhận hoặc giờ hệ thống ghi sổ. Khi chạy lab, phải thu các giờ đó từ chứng từ/log thật; không tự đặt thời điểm rồi coi là sự kiện lịch sử TM-08.

Các mốc cần ghi riêng:

- **Ngày nghiệp vụ** GR-81: 04/06/2026.
- **Thời điểm tạo/lưu nháp:** ghi từ hệ thống chạy thử.
- **Thời điểm xác nhận/submit/validate:** ghi từ lịch sử và quyền người thực hiện.
- **Ngày hiệu lực tồn kho và ngày hạch toán:** kiểm tra cách sản phẩm và cấu hình xử lý.
- **Thời điểm chụp báo cáo:** cùng cutoff; kèm múi giờ **Asia/Ho_Chi_Minh**.
- **Thời điểm dữ liệu được nhận qua tích hợp:** nếu có, tách riêng khỏi ngày nghiệp vụ.

Một báo cáo dùng **ngày tạo chứng từ** ở bên A và **ngày ghi nhận có hiệu lực** ở bên B không đủ để kết luận hai nền tảng khác số tồn. Cần chuẩn hóa định nghĩa trước.

### 3.1. Chú ý trạng thái trên Odoo và ERPNext

Khi làm thực tế, với **Odoo** cần đối chiếu phiếu nhận/receipt và trạng thái hoàn thành của các dịch chuyển kho theo phiên bản, edition, luồng kho, vị trí và tùy chọn kiểm soát đã khai báo. Với **ERPNext** cần đối chiếu **Purchase Receipt**, trạng thái bản nháp/đã **submit**, ngày hiệu lực và sổ tồn tương ứng, cùng phiên bản **ERPNext và Frappe Framework**, app bổ sung. Chữ trên nút, trình tự xác nhận và hiệu lực kế toán có thể khác khi thay cấu hình hoặc tiện ích.

Người học **không được khẳng định** Odoo luôn tăng tồn lúc nhấn một nút cụ thể hoặc ERPNext luôn đợi hóa đơn mới tăng tồn trong mọi chế độ. Bài giả định hai luồng đã chọn đều lấy **chứng từ nhận có hiệu lực** làm điểm kiểm soát tăng tồn và dùng chính sách **hóa đơn theo số đã nhận**; nếu cấu hình thực tế khác, ghi khác biệt rõ ràng và điều chỉnh thử nghiệm.

## 4. Thí nghiệm A/B: tạo sai khác do thứ tự xác nhận GR-81

Giả sử A dùng một cấu hình **Odoo**, B dùng một cấu hình **ERPNext**. Cùng dữ liệu **TM01/K01/HH-08/L8/A01/HU-81**, cùng PO-08, cùng giá mua và tồn đầu 0, không có giữ hàng, không có giao dịch từ nhánh khác. **Cố ý xác nhận GR-81 ở A trước B**.

| Snapshot | Vật lý tại kho K01 | A: tồn ghi nhận | B: tồn ghi nhận | Chênh A − B | Giải thích |
|---|---:|---:|---:|---:|---|
| **S0** – trước khi GR-81 đến | 0 | 0 | 0 | **0** | PO không tăng tồn. |
| **S1** – hàng đã đến; A đã xác nhận, B mới lưu nháp | **60** | **60** | **0** | **+60 chiếc** | Cùng hàng vật lý, **khác trạng thái chứng từ**. |
| **S2** – B cũng xác nhận GR-81 | **60** | **60** | **60** | **0** | Cùng sự kiện đã được ghi nhận ở cả hai bên. |
| **S3** – cả hai chấp nhận IV-81 | **60** | **60** | **60** | **0** | Hóa đơn làm tăng công nợ, không phát sinh lần nhập khác. |

**S1 là tình huống giả định được thiết kế để tạo chênh lệch.** Đây là khác biệt do **quy trình chạy lab**, không phải kết quả kiểm tra thực tế khẳng định tính năng hoặc tốc độ của Odoo/ERPNext. Nếu **B xác nhận trước A** sau khi đặt lại dữ liệu, tại snapshot tương tự có thể có **A = 0, B = 60**; dấu chênh đảo chiều. Khi cả hai đã xác nhận cùng sự kiện, số tồn cần bằng nhau là **60 chiếc**.

Tại S1, so cả **số nhận đã ghi nhận và phần còn mở của PO-08**:

| Chỉ tiêu | A – đã xác nhận GR-81 | B – GR-81 còn nháp |
|---|---:|---:|
| PO ban đầu | 100 | 100 |
| Số nhận **đã ghi nhận** | **60** | **0** |
| Số có trên nháp nhưng **chưa được ghi nhận** | 0 | **60** |
| Số lượng PO **chưa được ghi nhận là đã nhận** | **40** | **100** |
| Tồn vật lý đã đến K01 | 60 | 60 |
| Giá trị được ghi nhận là hàng đã nhận để lập hóa đơn theo chính sách mẫu | **6.000.000 VND** | **0**, chờ xác nhận |

Ở B, “100 chiếc chưa được ghi nhận” **không đồng nghĩa 100 chiếc chưa đến**: 60 chiếc có mặt vật lý nhưng còn ở nháp. Một màn hình có thể ghi “số dự kiến nhận” hoặc “số phiếu nháp” khác nhau; hãy chọn **đúng định nghĩa lượng** và chứng cứ sổ tồn, không so nhầm các cột có tên gần giống.

Sau S2, đối chứng bắt buộc trên **cả hai ứng viên**:

~~~text
Số PO-08 ban đầu:           100 chiếc
Nhận đã ghi nhận GR-81:      60 chiếc
PO-08 còn mở:                40 chiếc
Tồn ghi nhận K01/L8:         60 chiếc
Giá trị đã nhận:          6.000.000 VND
Giá trị PO còn mở:        4.000.000 VND
~~~

Sơ đồ luồng chung:

~~~mermaid
flowchart LR
    PO["PO-08: 100 chiếc"] --> NH["GR-81: 60 chiếc vào K01/A01"]
    NH --> D["Lưu phiếu nhận"]
    D --> V["Xác nhận có hiệu lực"]
    V --> STOCK["Tồn +60 / PO còn 40"]
    STOCK --> IV["IV-81: phải trả 6.000.000"]
    IV --> REC["Đối soát cùng mốc và báo cáo"]
~~~

## 5. Chọn đúng đại lượng: vật lý, sổ tồn, khả dụng, dự kiến và giá trị

| Đại lượng | Câu hỏi cần trả lời | Kết quả với TM-08 tại S2 |
|---|---|---:|
| **Tồn vật lý** | Hàng thực đã nhận vào kho bao nhiêu? | **60 chiếc** |
| **Tồn theo sổ (*on-hand*)** | Bao nhiêu đã phát sinh giao dịch kho có hiệu lực? | **60 chiếc** |
| **Tồn dự kiến nhận** | Còn bao nhiêu trên PO chưa nhận hợp lệ? | **40 chiếc** |
| **Tồn khả dụng** | Tồn đã ghi nhận trừ giữ chỗ, hàng bị chặn và các ràng buộc theo cấu hình? | **60 chiếc nếu không có giữ/chặn** |
| **Tồn chi tiết** | HH-08 ở lô L8, K01, A01, kiện HU-81? | **60 chiếc** |
| **Giá trị hàng đã nhận theo giá mua** | 60 × 100.000? | **6.000.000 VND** |
| **Công nợ nhà cung cấp** | IV-81 đã chấp nhận, chưa thanh toán? | **6.000.000 VND sau S3** |

Trong một ERP, hàng ở khu kiểm phẩm, hàng giữ chỗ, hàng đang chuyển kho hoặc tồn theo chủ sở hữu có thể hiển thị khác tùy quy tắc báo cáo. Tuy nhiên **TM-08 cho biết GR-81 hàng đạt và ở A01**; không tự tạo khu cách ly hoặc giao dịch giữ hàng chỉ để giải thích chênh lệch chưa chứng minh được.

Nếu A báo tồn **toàn K01** còn B báo tồn **chỉ A01** hoặc **chỉ khả dụng**, cần đổi về cùng phạm vi rồi mới kết luận. Nếu số lượng 60 khớp nhưng giá trị tồn khác, đó là **vấn đề định giá/ghi sổ**, không nhất thiết là lệch số lượng do lần nhận.

## 6. Quy trình lab từng bước, có thể chạy lại

### Bước 1 – Khóa bản khai cấu hình

Ghi vào biên bản: sản phẩm, phiên bản/build, edition/gói quyền, mô hình triển khai, app mua/kho/kế toán, tiện ích, phương pháp ghi nhận tồn và giá trị, chính sách hóa đơn theo hàng nhận, cấu hình công ty/kho/lô, quyền xác nhận chứng từ. Với ERPNext ghi thêm phiên bản Frappe Framework; với Odoo ghi loại edition theo cấu hình thực tế. Không lấy kết quả của một bản phát hành làm kết luận cho mọi bản khác.

### Bước 2 – Nạp cùng dữ liệu, chốt S0

Trong **mỗi** môi trường thử được phép:

1. Tạo TM01, K01, vị trí A01, lô L8 và cách quản lý kiện HU-81, sản phẩm HH-08 đơn vị chiếc.
2. Thiết lập NCC-08 và giá mua mẫu **100.000 VND/chiếc**.
3. Xác nhận tồn đầu **0**, không còn dữ liệu từ lượt thử trước.
4. Tạo và duyệt **PO-08 = 100 chiếc**, tổng **10.000.000 VND**.
5. Chụp báo cáo: **PO đã đặt 100, tồn ghi nhận 0**, thời điểm và bộ lọc.

Nếu phần mềm không có cấu trúc kiện HU trực tiếp trong phiên bản/gói thử, ghi rõ cách ánh xạ hoặc add-on; **không bỏ số liệu lô/kho/vị trí** khỏi kiểm tra.

### Bước 3 – Tạo chứng từ GR-81 nhưng chưa xác nhận

Ghi **04/06/2026**, **60 chiếc**, **HH-08**, lô **L8**, kiện **HU-81**, K01/A01, liên kết PO-08. Lưu nháp theo luồng thực tế, ghi tên trạng thái, người thực hiện và ảnh sổ tồn. Nếu cấu hình có xử lý tự động ngay khi lưu, **không được giả vờ vẫn ở nháp**; mô tả khác biệt và thiết kế lại mốc S1 để có chứng cứ.

### Bước 4 – Xác nhận A trước, đo S1

Hoàn tất nghiệp vụ nhận tại A; B vẫn chưa xác nhận. Chụp cùng lúc và cùng phạm vi: phiếu nhận, trạng thái, số đã nhận trên PO, PO còn mở, tồn theo lô/vị trí và lịch sử biến động. **Kỳ vọng lý thuyết A = 60, B = 0; lệch 60.** Đây chỉ là kết quả thực nghiệm khi các log chứng minh đúng trạng thái đã khai báo.

### Bước 5 – Xác nhận B, đo S2

Xác nhận đúng một lần GR-81 tại B. Chạy lại cùng báo cáo và cutoff. Phải kiểm tra **tồn 60**, **PO còn 40**, giá trị hàng đã nhận theo giá mua **6.000.000 VND** ở mỗi bên; mọi dòng đều tham chiếu GR-81. Nếu vẫn lệch, mở điều tra thay vì mặc định nguyên nhân là thời điểm.

### Bước 6 – Chấp nhận IV-81, đo S3

Từ GR-81 hợp lệ, kiểm tra **IV-81 = 6.000.000 VND chưa thanh toán** theo chính sách lập hóa đơn dựa trên hàng nhận. Kết quả đúng: ghi nghĩa vụ phải trả trong phạm vi mẫu, **tồn vẫn 60 chiếc**. Không tạo chứng từ nhập thứ hai chỉ vì chấp nhận hóa đơn.

### Bước 7 – Thử gửi lại cùng sự kiện

Trên bản thử, gửi lại thông điệp GR-81 hoặc yêu cầu tích hợp có **cùng định danh nguồn**. Đảm bảo luồng nhận **không tăng tồn từ 60 lên 120**. Định nghĩa khóa chống trùng theo hợp đồng giao tiếp, tối thiểu liên kết **TM01 / PO-08 / GR-81**, mở rộng định danh dòng, nguồn gửi và phiên bản sự kiện khi cần. Không suy rằng mọi API của Odoo/ERPNext tự có cơ chế chống trùng theo khóa nghiệp vụ của dự án.

### Bước 8 – Đặt lại dữ liệu rồi đảo thứ tự

Khôi phục snapshot đầu, xác nhận B trước A. Nếu cả hai dùng cùng quy tắc nhận có hiệu lực, ở điểm giữa có thể quan sát **B = 60, A = 0**; sau khi A xác nhận, cả hai bằng 60. Phép đảo thứ tự giúp phân biệt **lệch do luồng thao tác của thí nghiệm** với sự khác biệt cố hữu chưa được chứng minh của sản phẩm.

## 7. Bằng chứng bắt buộc để giải thích chênh lệch

Mỗi lần chạy lưu một hồ sơ có thể tái lập:

| Trường | Nội dung ghi nhận |
|---|---|
| Test ID | **thuong-mai / TM-08 / GR-81 / lần chạy N** |
| Môi trường A/B | Tên sản phẩm, phiên bản/build, edition/gói, app, cấu hình, mô hình hosting, quyền người thử. |
| Baseline chung | TM01, K01, HH-08, L8, A01, HU-81, PO-08 100 chiếc, giá 100.000 VND, tồn đầu 0. |
| Ngày nghiệp vụ | **04/06/2026**, múi giờ **Asia/Ho_Chi_Minh**. |
| Ngày/giờ thao tác | Tạo, xác nhận, ghi nhận hiệu lực và chạy báo cáo **lấy từ log thực tế**. |
| Bộ lọc báo cáo | Cùng công ty, kho, lô, vị trí, đơn vị, cutoff và loại lượng **đã ghi nhận**. |
| Trạng thái chứng từ | Nháp, đã xác nhận, đã hạch toán – tên chính xác của từng hệ thống. |
| Bằng chứng | Phiếu GR-81, sổ biến động tồn/stock ledger, báo cáo PO, IV-81, ảnh trạng thái, log tích hợp nếu có. |
| Kiểm soát | Số GR đã nhận, PO còn mở, tồn, giá trị hàng nhận, công nợ, chênh và lý do. |
| Người xác nhận | Chủ quy trình mua, trưởng kho, kế toán và nhóm ERP. |

Mẫu kết quả **để điền sau khi chạy thực tế**:

| Chỉ tiêu tại S2 | Kỳ vọng | Odoo thực đo | ERPNext thực đo |
|---|---:|---|---|
| PO-08 đặt ban đầu | 100 | *Chưa thử* | *Chưa thử* |
| GR-81 nhận đã ghi nhận | 60 | *Chưa thử* | *Chưa thử* |
| PO-08 còn mở | 40 | *Chưa thử* | *Chưa thử* |
| Tồn K01/HH-08/L8 | 60 | *Chưa thử* | *Chưa thử* |
| Giá trị nhận ban đầu | 6.000.000 VND | *Chưa thử* | *Chưa thử* |
| IV-81 phải trả sau S3 | 6.000.000 VND | *Chưa thử* | *Chưa thử* |

Không điền “đạt” chỉ vì đã xem video demo hoặc tài liệu. Phân loại **đạt / đạt có điều kiện / chưa đạt / chưa thử** dựa trên đầu vào và bằng chứng của cấu hình đúng; nếu một bên cần tùy biến, add-on hoặc thay luồng, ghi rõ điều kiện, chi phí, thời hạn và kịch bản phải kiểm lại.

## 8. Quy trình tìm nguyên nhân khi S2 vẫn chênh

Ngay cả sau khi hai bên xác nhận, chênh lệch vẫn có thể do nguyên nhân khác thời điểm. Điều tra theo thứ tự sau:

| Nhóm nguyên nhân | Dấu hiệu | Cách kiểm tra |
|---|---|---|
| **Trạng thái chưa có hiệu lực** | Ở B có nháp 60 nhưng sổ biến động chưa có. | Kiểm tra bước xác nhận cuối cùng, quyền và chứng từ liên quan. |
| **Cutoff/định nghĩa thời gian khác** | Một bên lọc theo ngày tạo, bên khác theo ngày ghi nhận. | Lấy timestamp thực, ngày chứng từ, ngày hiệu lực và cùng mốc báo cáo. |
| **Lọc kho/vị trí khác** | Tổng K01 một bên so A01 bên khác hoặc cộng hàng cách ly. | Chuẩn hóa công ty/kho/vị trí/kiện, xem cả tổng và chi tiết. |
| **Khác loại tồn** | On-hand so với available, dự kiến hoặc đã giữ chỗ. | Chọn cùng chỉ tiêu và chính sách giữ/chặn hàng. |
| **Khác lô/đơn vị/mã** | HH-08 không map đúng L8 hoặc đơn vị chiếc. | Đối chiếu bộ mã, quy tắc quy đổi, khóa chứng từ nguồn. |
| **Trùng giao dịch** | Gửi lại GR-81 tạo lần nhập thứ hai, tồn lên 120. | Truy tìm tất cả dòng theo nguồn GR-81 và kiểm thử chống trùng. |
| **Nhập xuất sau mốc bị lẫn** | Một bên đã tính GR-82 hoặc phiếu xuất tháng 6. | Dừng tại GR-81, đặt lại snapshot trước từng lượt. |
| **Chênh về giá trị, không phải số lượng** | Đều 60 chiếc nhưng số tiền khác. | Kiểm tra valuation, giá mua, thời điểm landed cost, tài khoản và cách hạch toán. |
| **Dữ liệu tích hợp đến muộn** | Sự kiện vật lý có ngày thực khác lúc ERP nhận. | Đối chiếu ngày nguồn, khóa sự kiện, thời điểm nhận và ngày ghi nhận. |

Thứ tự kiểm tra ngắn gọn:

~~~text
Đúng đối tượng?           TM01 / K01 / HH-08 / L8 / A01 / chiếc
Cùng mốc?                 Ngày nghiệp vụ, ngày hiệu lực và cutoff
Cùng số đo?               Tồn ghi nhận, không lẫn tồn dự kiến
GR-81 có hiệu lực?        Cả hai đã xác nhận đúng một lần
Có phiếu khác xen vào?    Trước GR-82, chưa xuất/trả
Công nợ có đúng?          IV-81 6.000.000 chưa thanh toán sau S3
Có bằng chứng?            Sổ tồn, PO, phiếu nhận và log
~~~

Không chốt kết luận chỉ vì hai dashboard hiển thị khác số. **Cùng mốc và cùng trạng thái** là điều kiện cần để tìm lỗi thật; chênh lệch còn lại phải được giải thích theo **dòng giao dịch nguồn và sổ chi tiết**.

## 9. Đối chiếu sau GR-81: theo dõi số lượng và giá trị nhưng không trộn kỳ

Để xác minh sau khi đi qua các công đoạn còn lại của **ca chính TM-08**, người học có thể **đặt lại dữ liệu** và chạy đủ nhật ký liên quan:

| Ngày | Sự kiện | Số lượng HH-08 trên toàn K01 sau sự kiện |
|---|---|---:|
| Trước GR-81 | Tồn đầu ca | **0** |
| **04/06** | GR-81 nhận 60 vào HU-81/A01 | **60** |
| **07/06** | GR-82 nhận thêm 40 vào HU-82/A02 | **100** |
| **10/06** | DL-81 xuất 50 từ A01 | **50** |
| **11/06** | DL-82 xuất 25 từ A02 | **25** |
| **12/06** | RT-08 trả 5 từ DL-82 vào HU-RT08/A02 | **30** |
| **15/06** | IN-08 phân bổ cước mua cho 100 chiếc | **30** – không tăng lượng |

Sau RT-08: **HU-81/A01 = 10**, **HU-82/A02 = 15**, **HU-RT08/A02 = 5**; tất cả thuộc **lô L8**, tổng **30 chiếc**. Gửi lại **RT-08** cùng mã không tạo kiện/phiếu giảm công nợ lần hai. Gửi lại tác vụ lấy **25 chiếc DL-82** không trừ thêm tồn. Đây là kiểm tra **định danh và thời điểm ghi nhận** ở giai đoạn sau, không phải ảnh chụp GR-81.

Ngày **15/06**, hóa đơn cước mua **IN-08 = 1.000.000 VND** của **VC-01** phân bổ cho **100 chiếc** đã mua, bao gồm cả hàng đã bán: cước mua **10.000 VND/chiếc**, giá đơn vị có cước **110.000 VND**. Khi hoàn tất đầy đủ ca:

~~~text
Tổng nhận:                           60 + 40 = 100 chiếc
Xuất:                                50 + 25 = 75 chiếc
Nhập trả:                            5 chiếc
Tồn cuối:                            100 - 75 + 5 = 30 chiếc
Giá đơn vị sau phân bổ cước:         100.000 + 10.000 = 110.000 VND
Giá trị tồn cuối:                    30 x 110.000 = 3.300.000 VND
Lượng bán thuần:                     75 - 5 = 70 chiếc
Giá vốn hàng bán thuần:              70 x 110.000 = 7.700.000 VND
~~~

**Không dùng tồn cuối 30 chiếc hoặc đơn giá 110.000 VND để kết luận GR-81 ngày 04/06 đã nhận sai 60 chiếc hoặc sai giá mua ban đầu.** Đây là các kết quả ở **mốc sau**, có thêm GR-82, xuất hàng, hàng trả và phân bổ cước. Cước giao cho khách (VC-02) ghi riêng vào chi phí bán hàng, **không cộng vào giá nhập**.

Phụ lục còn có ví dụ phiếu **DL-82 thực xuất 11/06 nhưng ERP nhận 12/06**. Khi đối soát sau ngày 11/06, phải dùng **ngày xuất thực 11/06** và khóa **DL-82** để ghép **FO-82**; không tạo chuyến hoặc phiếu xuất thứ hai chỉ vì thông tin đến muộn. Nguyên tắc đó cũng nhắc rằng **ngày nghiệp vụ, ngày thông điệp đến và ngày hạch toán** là ba khái niệm cần lưu riêng.

## 10. Bài tập thực hành

Một đội lựa chọn giải pháp ERP đã dựng hai môi trường thử, cùng dữ liệu TM-08 tại mốc GR-81. **Ngày 04/06/2026**, kho K01 nhận đúng **60 chiếc HH-08** lô L8, kiện HU-81, vị trí A01; PO-08 đặt **100 chiếc** giá **100.000 VND/chiếc**, tồn đầu 0. Chính sách chấp nhận hóa đơn theo số đã nhận; IV-81 có giá trị **6.000.000 VND** chưa thanh toán.

Tại snapshot **S1**, A đã xác nhận GR-81, B mới lưu nháp. Báo cáo tồn ghi nhận: **A = 60, B = 0**. Người quản lý phát biểu: *“B làm mất 60 chiếc, nên không phù hợp.”*

**Yêu cầu:**

1. Tính chênh lệch tồn **A − B** tại S1 và nêu ít nhất **bốn loại bằng chứng** để phân biệt sai khác trạng thái với mất hàng.
2. Tại S1, tính số nhận đã ghi nhận, số PO còn mở và giá trị hàng đủ căn cứ lập hóa đơn của **từng** môi trường.
3. Khi B cũng xác nhận GR-81, số tồn, số PO còn mở, giá trị hàng đã nhận phải là bao nhiêu ở **cả A và B**?
4. Khi chấp nhận IV-81 sau S2, khoản phải trả thay đổi thế nào? Vì sao không được tăng tồn thêm 60 chiếc?
5. Nếu S2 vẫn lệch, nêu **ba khả năng** cần kiểm tra ngoài “chưa xác nhận”.
6. Nếu tích hợp gửi lại cùng GR-81, làm thế nào để tồn vẫn **60** thay vì **120**?
7. Vì sao kết quả tồn cuối kỳ **30 chiếc**, giá trị tồn **3.300.000 VND** không thể dùng trực tiếp để đánh giá snapshot của GR-81?

### Gợi ý tự đối chiếu

| Câu | Kết quả và lập luận |
|---|---|
| **1** | Chênh **+60 chiếc**. Xem kiểm đếm vật lý, trạng thái phiếu GR-81, sổ tồn, báo cáo PO, thời điểm hiệu lực/cutoff, bộ lọc kho–lô–đơn vị. Nếu B còn nháp, **chưa đủ bằng chứng nói mất hàng**. |
| **2 – A** | Đã ghi nhận nhận **60**, PO còn **40**, giá trị hàng nhận **6.000.000 VND**. |
| **2 – B** | Đã ghi nhận **0**, PO chưa được ghi nhận đã nhận còn **100**; có **60 ở nháp**; giá trị hàng nhận đã có hiệu lực theo chính sách mẫu là **0**. |
| **3** | Mỗi bên: **60 chiếc tồn**, **40 chiếc PO còn mở**, giá trị hàng nhận **6.000.000 VND**, giá trị phần mở **4.000.000 VND**. |
| **4** | Chấp nhận IV-81 ghi khoản phải trả **6.000.000 VND chưa thanh toán**; số lượng tồn không tăng vì hàng đã nhận bởi GR-81. |
| **5** | Khác cutoff/ngày hiệu lực, khác loại báo cáo hoặc bộ lọc K01/A01/L8, sai đơn vị, giao dịch trùng, trạng thái không hợp lệ, lỗi tích hợp hoặc ánh xạ. |
| **6** | Xác định duy nhất giao dịch theo **TM01 / PO-08 / GR-81** và khóa dòng/sự kiện phù hợp. Gửi lặp phải được nhận diện và đối soát, **không tăng tồn**. |
| **7** | Sau 04/06 còn GR-82 +40, xuất 75, nhập trả 5 và phân bổ cước mua 1.000.000 ngày 15/06. 30 chiếc và 3.300.000 VND là kết quả **sau các nghiệp vụ đó**, không phải tồn tại thời điểm GR-81. |

Kết luận mẫu đủ căn cứ: **“Ở S1, tồn sổ lệch 60 chiếc vì A đã ghi nhận GR-81 còn B giữ bản nháp. Sau khi hai môi trường cùng xác nhận đúng GR-81, tồn tại K01/L8 bằng 60 chiếc, PO-08 còn 40 chiếc. Kết quả chỉ áp dụng cho cấu hình, phiên bản và các mốc đã ghi bằng chứng; chưa thể suy ra nền tảng nào luôn ghi nhận sớm hơn.”**

## 11. Checklist nghiệm thu và bàn giao bài lab

- [ ] Đã khóa **TM-08 / thuong-mai**, TM01/K01, HH-08, lô L8, A01/HU-81, ngày **04/06/2026** và đơn vị **chiếc** chưa?
- [ ] Đã xác nhận **PO-08 100**, **GR-81 60**, **còn mở 40**, **100.000 VND/chiếc** và **IV-81 6.000.000 VND** chưa?
- [ ] Đã chụp cùng **mốc S0–S3**, ghi trạng thái chứng từ, ngày nghiệp vụ, ngày hiệu lực, giờ thao tác và cutoff chưa?
- [ ] Đã so cùng **tồn ghi nhận**, không lẫn tồn vật lý, dự kiến, khả dụng, giữ chỗ hoặc kho/vị trí khác chưa?
- [ ] Đã lưu phiên bản, edition/gói, mô hình triển khai, ứng dụng, cấu hình, tiện ích và quyền xác nhận của từng ứng viên chưa?
- [ ] Đã so sánh **60 và 0 tại S1**, sau đó **60 và 60 tại S2**, kèm PO còn mở và giá trị nhận chưa?
- [ ] Đã kiểm tra IV-81 ghi công nợ **một lần** và không tự tạo một lần nhập mới chưa?
- [ ] Đã thử gửi lặp GR-81 không làm tồn lên **120** chưa?
- [ ] Đã tách phép thử GR-81 khỏi GR-82, DL-81, DL-82, RT-08, IN-08 và các **nhánh độc lập** của phụ lục chưa?
- [ ] Nếu vẫn chênh sau chuẩn hóa, đã mở vấn đề với sổ tồn, log, chủ xử lý, cách chạy lại và điều kiện đóng chưa?
- [ ] Kết quả đã được người phụ trách kho, mua hàng, kế toán và kiến trúc/tích hợp xác nhận trước khi đưa vào fit–gap, UAT và cutover chưa?

**Đầu ra cần đạt:** một báo cáo đối chứng có thể truy vết từ **PO-08 → GR-81 → sổ tồn/PO còn mở → IV-81**, ghi đủ phiên bản, cấu hình, trạng thái và thời điểm. Khi một bên còn nháp, **chênh 60 chiếc** là kết quả hợp lý của mốc ghi nhận khác nhau; khi cả hai ghi nhận hợp lệ cùng sự kiện, tồn phải là **60 chiếc**, còn trên PO **40 chiếc**. Mọi chênh lệch còn lại phải được giải thích bằng bằng chứng nghiệp vụ và kỹ thuật trước khi dùng kết quả để lựa chọn ERP hoặc nghiệm thu triển khai.
