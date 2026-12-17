# Chạy kịch bản mua hàng, nhập kho, bán hàng và thu tiền trên hai hệ thống với cùng dữ liệu đầu vào và tiêu chí nghiệm thu

## Mục tiêu thực hành

Sau bài lab, người học có thể:

1. Thiết lập một phép đối chứng **Odoo và ERPNext** bằng cùng dữ liệu, quy tắc nghiệp vụ, mốc thời gian và tiêu chí chấp nhận.
2. Thực hiện một chuỗi giao dịch từ **yêu cầu mua → đơn mua → nhập kho → hóa đơn mua → đơn bán → giao hàng → hóa đơn bán → trả hàng → thu tiền**, rồi đối chiếu tồn kho và công nợ.
3. Dừng ở checkpoint **GR-81** để so sánh việc **lập hóa đơn theo hàng đã nhận**, chỉ rõ số lượng đã nhận, số còn mở và giá trị đủ điều kiện ghi nhận.
4. Kiểm tra các điều kiện dễ tạo sai lệch: khóa nhà cung cấp, phân quyền phê duyệt, gửi lại thông điệp, phân bổ cước mua, hàng trả lại và dữ liệu đồng bộ đến muộn.
5. Ghi lại **bằng chứng thực thi** và phân biệt kết quả đã chạy thử với suy luận từ tài liệu, thay vì chọn nền tảng theo cảm nhận giao diện.

Bài thuộc chương **Lab và đối chứng** của **ERP_IMPLEMENTATION**, hoạt động lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành, bao gồm tích hợp, phân quyền, di chuyển/đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Kịch bản minh họa một quy trình thương mại có cả mua hàng, kho, bán hàng, tài chính và các sự kiện tích hợp. Một hệ thống được xem là đáp ứng yêu cầu **chỉ khi có chứng cứ nghiệp vụ và số liệu theo phạm vi đã kiểm thử**.

> **Giới hạn của bài lab:** Đây là **kịch bản và hướng dẫn tổ chức phép thử**, chưa phải biên bản đã thao tác thành công trên một phiên bản Odoo hoặc ERPNext cụ thể. Tên menu, tính năng mặc định, cách định giá hàng tồn, tài liệu kế toán và cơ chế xử lý trả hàng có thể khác giữa phiên bản, cấu hình và các ứng dụng đã cài. Khi thực hành, phải ghi phiên bản, cấu hình, thay đổi/bổ sung và bằng chứng thực tế; không tự đánh dấu “Đạt” chỉ vì phần mềm quảng cáo có chức năng.

## 1. Mục tiêu của phép so sánh: cùng yêu cầu, cùng dữ kiện, cùng cách đo

**So sánh có kiểm soát** không phải là đăng nhập hai hệ thống, tạo vài chứng từ rồi quyết định hệ thống nào thuận tiện hơn. Nó yêu cầu cả hai nhận **cùng các sự kiện đầu vào** và được đánh giá theo **cùng kết quả đầu ra**. Giao diện khác nhau là bình thường; sai khác về số lượng đã nhận, công nợ, tồn kho hoặc quyền phê duyệt phải được giải thích và xử lý.

| Thành phần phải tương đương | Cách cố định trong bài lab |
|---|---|
| **Phạm vi** | Công ty TM01, tổ chức mua M01, kho K01, hàng HH-08, khách KH-08, nhà cung cấp NCC-08; cùng chuỗi mua–nhập–bán–thu. |
| **Thời gian** | Tháng 06/2026, múi giờ Việt Nam, chốt sổ **23:59 ngày 30/06/2026**; không so báo cáo hai thời điểm khác nhau. |
| **Dữ liệu** | Cùng số lượng, đơn giá, mã chứng từ, lô, vị trí, điều kiện giao, hóa đơn, khoản trả và thu tiền. |
| **Chính sách** | Lập hóa đơn mua **theo số hàng đã nhận**; không âm kho; cước mua phân bổ đều cho cả lô; cước giao khách ghi chi phí bán hàng. |
| **Kiểm soát** | Người đề nghị và người duyệt tách biệt; khóa mua mới không xóa đơn cũ; không tạo giao dịch trùng khi gửi lại. |
| **Nguyên tắc ghi nhận** | Tách ngày sự kiện nghiệp vụ, ngày hệ thống nhận và ngày ghi sổ; thiết lập chính sách/kỳ kế toán tương thích trước phép thử. |
| **Tiêu chí đạt** | Cùng kết quả sổ lượng, giá trị và bằng chứng phê duyệt; khác biệt hợp lệ phải được ghi trong fit-gap, không “điều chỉnh tay” để che sai. |

Nên chạy hai môi trường thử **độc lập**, ví dụ môi trường A là Odoo và B là ERPNext. Mỗi môi trường có bộ dữ liệu ban đầu riêng nhưng giống nhau; không dùng chung cơ sở dữ liệu hoặc đẩy giao dịch của môi trường này sang môi trường kia. Mỗi lần chạy cần có mã **RUN**, phiên bản ứng dụng, module/kết nối đã bật, chính sách kế toán và thời gian thực hiện.

### 1.1. Phân biệt ba dạng kết luận

- **Đã kiểm thử (observed):** có ID chứng từ, thời điểm, ảnh/chứng cứ hoặc log và số liệu sau giao dịch.
- **Theo tài liệu (documented):** đọc được chức năng hoặc hướng dẫn chính thức nhưng chưa thực thi với bộ dữ liệu TM-08.
- **Chưa xác minh (unverified):** chưa có bằng chứng hoặc chưa đủ quyền/môi trường; không được coi là đạt.

Nếu một nền tảng cần cấu hình thêm, quy trình ngoài chuẩn hoặc tích hợp bổ sung để đạt tiêu chí, hãy ghi công sức, chủ sở hữu và rủi ro bảo trì. **Không mặc định tính năng chuẩn của Odoo và ERPNext giống nhau**; phép đối chứng nhằm phát hiện chính những khác biệt có ý nghĩa với doanh nghiệp.

## 2. Bộ dữ liệu chung TM-08 và các quy ước

### 2.1. Thông số ban đầu

| Thuộc tính | Giá trị cố định |
|---|---|
| Công ty, tổ chức mua và kho | **TM01**, **M01**, **K01** |
| Kỳ và thời điểm khóa | Tháng **06/2026**, giờ Việt Nam; **23:59 ngày 30/06/2026** |
| Vật tư | **HH-08**, đơn vị **chiếc**, lô **L8** |
| Nhà cung cấp chính | **NCC-08**, mã đăng ký mẫu **DK08**, tài khoản thử **TK08** |
| Khách mua chịu | **KH-08** |
| Giá mua trước cước | **100.000 đồng/chiếc** |
| Giá bán | **160.000 đồng/chiếc** |
| Tồn đầu kỳ, phải thu và phải trả của ca chính | Đều bằng **0** |
| Thuế, chiết khấu và chênh lệch tỷ giá của ca chính | Đều bằng **0** |
| Cước mua | **1.000.000 đồng**, phân bổ **theo số lượng** cho toàn lô 100 chiếc, kể cả phần đã bán |
| Cước giao khách | Hạch toán riêng vào **chi phí bán hàng**, không cộng vào giá nhập |
| Hàng trả lại | Còn đủ điều kiện bán, nhập lại kho theo lô và vị trí đã xác định |
| Tiền đầu kỳ dùng cho đối chiếu sổ tổng hợp của ca chính | **20.000.000 đồng** |

**Mã hóa và đơn vị phải được giữ nguyên.** Trong các màn hình tạo chứng từ, nếu phần mềm sinh số tự động khác PO-08, GR-81..., hãy dùng trường tham chiếu ngoài để giữ mã bài lab và lưu bảng ánh xạ **mã thực tế ↔ mã TM-08**. Không đổi HH-08 thành mặt hàng khác giữa hai hệ thống, không thay đơn vị chiếc thành hộp và không trộn số liệu các nhánh độc lập của phụ lục vào sổ ca chính.

### 2.2. Dòng sự kiện chính

| Ngày | Mã sự kiện | Đầu vào chung và kết quả nghiệp vụ mong đợi |
|---|---|---|
| **01/06** | **PR-08** | Phê duyệt đề nghị mua **100 chiếc HH-08**. Lịch giao hẹn: đợt đầu **04/06**, đợt hai **06/06**. |
| **02/06** | **PO-08** | Đặt mua **100 chiếc** từ NCC-08, tổng tiền hàng **10.000.000 đồng**. |
| **04/06** | **GR-81 / IV-81** | Nhận **60 chiếc** lô L8, kiện **HU-81**, vị trí **A01**; hóa đơn mua **6.000.000 đồng**, chưa trả. |
| **05/06** | **HOLD-08** | Tạm chặn mua mới do đề nghị đổi tài khoản NCC-08; vẫn còn **40 chiếc** trên PO-08. |
| **07/06** | **GR-82 / IV-82** | Sau phê duyệt tiếp tục đơn cũ, nhận **40 chiếc** cùng lô L8, kiện **HU-82**, vị trí **A02**; hóa đơn mua **4.000.000 đồng**. |
| **09/06** | **SO-08** | Bán chịu **75 chiếc** cho KH-08, giá **160.000 đồng/chiếc**, tiền hàng **12.000.000 đồng**; hạn mức trước khi bán còn **13.000.000 đồng**. |
| **10–11/06** | **DL-81 / DL-82** | Giao lần lượt **50 chiếc** từ A01 và **25 chiếc** từ A02; tổng hàng giao **75 chiếc**. |
| **12/06** | **AR-08** | Sau khi nhận đầy đủ thông tin xuất, lập **một hóa đơn bán 12.000.000 đồng** cho hai lần giao, vào **08:00**. |
| **12/06** | **RT-08 / CM-08** | Lúc **10:00**, khách trả **5 chiếc** thuộc DL-82, nhập kiện mới **HU-RT08** tại A02; giảm phải thu **800.000 đồng**. |
| **15/06** | **IN-08** | Hóa đơn cước mua của **VC-01** là **1.000.000 đồng**, phải phân bổ cho **100 chiếc**. |
| **18/06** | **PAY-08** | Lô thanh toán thử cho **NCC-08: 10.000.000 đồng** và **VC-01: 1.000.000 đồng** qua tệp ngân hàng mô phỏng. |
| **20/06** | **RC-08** | KH-08 thanh toán **8.000.000 đồng** tham chiếu hóa đơn AR-08. |
| **30/06** | **CLOSE-08** | Đối chiếu tồn, giá vốn, công nợ, tiền và khóa sổ tại **23:59**. |

Lô hàng **100 chiếc đều đạt chất lượng**. Đợt nhận đầu 60 chiếc đúng hạn, đợt sau 40 chiếc có ngày nhận thực tế 07/06, trễ một ngày so với hạn 06/06. Vì thế **tỷ lệ giao đúng hạn theo số chiếc = 60/100 = 60%**. Tỷ lệ này là chỉ số mua hàng, không được nhầm với tỷ lệ giao hàng cho khách ở các chuyến FO-81/FO-82.

### 2.3. Dữ liệu kiểm soát bổ sung

Trong cùng ca chính, có các sự kiện phải giữ tính nguyên vẹn:

- **NCC-88** khai cùng mã đăng ký DK08 với NCC-08 nhưng khác tài khoản: **phải xác minh trước khi tạo mã hợp lệ**, không tự động coi là nhà cung cấp mới độc lập.
- HOLD-08 **chặn PO mới 10 chiếc** cho NCC-08 tại M01 nhưng **không xóa PO-08**, không bỏ số dư hóa đơn **IV-81: 6.000.000 đồng** và không cho người yêu cầu tự gỡ khóa. Trưởng mua chỉ phê duyệt hoàn tất 40 chiếc còn mở; khóa thanh toán được gỡ độc lập **16/06** sau khi kiểm soát viên xác minh qua đầu mối đã đăng ký. Đề nghị đổi tài khoản bị bác, tiếp tục dùng tài khoản cũ đã xác minh.
- Ở nhánh thử riêng của IV-81, dung sai số lượng bằng **0**: hóa đơn dự thảo **61 chiếc × 100.000 = 6.100.000 đồng** vượt đúng **1 chiếc/100.000 đồng**, không được ghi sổ; hóa đơn đúng **60 chiếc/6.000.000 đồng** phải được chấp nhận. Cấm ghi trùng cùng nhà cung cấp + số hóa đơn + giá trị.
- Lệnh quét giao hàng **DL-82 lấy 25 chiếc** bị gửi lại; việc nhận lại sự kiện phải **không xuất thêm 25 chiếc**. Tương tự, gửi lại RT-08 không được tạo kiện HU-RT08 hay phiếu giảm giá lần hai.
- Chuyến giao khách **FO-81** và **FO-82** có tải thực tế **50 kg** và **25 kg** vì mỗi chiếc nặng **1 kg**; xe giới hạn **50 kg**, nên hai chuyến phù hợp mức tải.
- Cước giao khách của **VC-02** sẽ được đối chiếu riêng; cuối kỳ còn khoản phải trả **1.100.000 đồng** cho đơn vị này.

Các nhánh độc lập về chặn tín dụng, bán chiếc cuối, thuế thử, giao dịch nội bộ và vốn lưu động trong dữ liệu TM-08 có thể dùng làm bài kiểm thử mở rộng, **phải đặt lại dữ liệu trước mỗi nhánh**. Bài lab chính không cộng số liệu các nhánh đó vào SO-08 hay sổ CLOSE-08.

## 3. Chuẩn bị hai môi trường và bảng truy vết

### 3.1. Cố định cấu hình trước khi chạy

Người điều phối kiểm thử tạo một **phiếu cấu hình chạy** cho từng môi trường:

| Thông tin | Môi trường A: Odoo | Môi trường B: ERPNext |
|---|---|---|
| Mã lượt thử | Điền RUN-A-01 | Điền RUN-B-01 |
| Phiên bản/build, ngày cài | Điền theo môi trường thực | Điền theo môi trường thực |
| Module/ứng dụng bật và phần mở rộng | Ghi rõ | Ghi rõ |
| Đơn vị tiền và tỷ giá | VND, cùng giả định | VND, cùng giả định |
| Công ty, kho, vật tư và lô | TM01/K01/HH-08/L8 | TM01/K01/HH-08/L8 |
| Chính sách hóa đơn mua | **Theo số đã nhận** | **Theo số đã nhận** |
| Cách ghi nhận tồn và giá vốn | Ghi phương pháp, tài khoản và điểm ghi sổ | Ghi phương pháp, tài khoản và điểm ghi sổ |
| Phân bổ cước mua | Theo **100 chiếc**, kể cả phần đã xuất; ghi cách xử lý điều chỉnh sau bán | Cùng yêu cầu; ghi cách xử lý điều chỉnh sau bán |
| Vai trò và quyền | Người tạo, duyệt mua, data owner, kho, bán hàng, kế toán, kiểm soát viên | Cùng nguyên tắc phân tách |
| Tích hợp/thử gửi lại | Sandbox hoặc sự kiện mô phỏng có ID cố định | Sandbox hoặc sự kiện mô phỏng có ID cố định |
| Nhật ký và bằng chứng | ID chứng từ, thời điểm, số liệu, ảnh/log | Cùng danh mục bằng chứng |

Không ép hai sản phẩm dùng cùng tên màn hình hay cùng bộ tài khoản kế toán nội bộ. Điều cần tương đương là **nghĩa nghiệp vụ, dữ liệu đầu vào và kết quả chấp nhận**. Nếu một sản phẩm không hỗ trợ một quy tắc theo cấu hình đang có, ghi **GAP – cần cấu hình/mở rộng hoặc quy trình thay thế**, kèm chi phí, rủi ro và tiêu chí kiểm thử lại; không ngầm thay giả định đầu vào.

### 3.2. Cấu trúc bằng chứng cho từng bước

Mỗi lần chạy ghi tối thiểu:

| Trường trong phiếu thực thi | Ý nghĩa |
|---|---|
| **RUN / STEP / mã TM-08** | Ví dụ RUN-A-01 / P-03 / GR-81; thuận tiện so hai hệ thống. |
| **Môi trường và cấu hình** | Sản phẩm, phiên bản, chính sách, module/extension được dùng. |
| **Vai trò thực thi và thời điểm** | Người thao tác/chức năng, giờ nghiệp vụ, giờ hệ thống nhận, giờ ghi sổ nếu khác. |
| **Đầu vào** | Mã tham chiếu, số lượng, tiền, ngày, lô/kiện/vị trí, dữ liệu trước thao tác. |
| **Đầu ra** | ID chứng từ, trạng thái, tồn kho, nợ phải thu/trả, số bút toán và log. |
| **Kết quả và chứng cứ** | Pass/Fail/Blocked/Not tested; đường dẫn hoặc mã ảnh, log, báo cáo và nguyên nhân. |
| **Phân loại sai lệch** | Cấu hình, dữ liệu, quyền, ứng dụng, tích hợp, quy tắc kế toán hoặc giới hạn sản phẩm. |

**Nguyên tắc ảnh/báo cáo:** Ảnh màn hình đơn hàng chưa đủ để xác nhận kết quả kế toán; cần đối chiếu cả bản ghi phát sinh, sổ phụ, báo cáo tồn và sổ công nợ. Ngược lại, báo cáo tổng giá trị khớp chưa chứng minh kiện hàng, lô, vị trí và quyền duyệt là đúng.

## 4. Kịch bản có thể thực hiện trên cả Odoo và ERPNext

Thực hiện từ **bước P-01 đến C-03** riêng trong A và B, sau mỗi checkpoint lưu snapshot hoặc số liệu xuất ra. Phần dưới mô tả **hành động nghiệp vụ cần thao tác và kết quả cần kiểm chứng**, không giả định đường dẫn menu hoặc nhãn chức năng cố định ở mọi phiên bản.

### Giai đoạn P — Tạo nhà cung cấp, đề nghị mua và đơn mua

**P-01 — Chuẩn bị và kiểm tra nhà cung cấp.** Tạo/nhập thông tin mẫu NCC-08, DK08, TK08, phạm vi tổ chức M01 và hiệu lực đến 30/06. Gán vai trò: nhân viên mua tạo đề nghị, người kiểm tra xác minh hồ sơ, trưởng mua phê duyệt. Thử hồ sơ NCC-88 có DK08 trùng: kết quả mong đợi là **đưa vào hàng chờ xác minh**, không cấp mã hoạt động vô điều kiện. Giữ bằng chứng kiểm tra trùng và lịch sử người duyệt.

**P-02 — PR-08 và PO-08.** Ngày 01/06 phê duyệt PR-08 **100 chiếc**. Ngày 02/06 tạo PO-08 cho NCC-08, giá **100.000 đồng/chiếc**, tổng **10.000.000 đồng**, hai lịch giao **60 chiếc trước/đúng 04/06**, **40 chiếc hẹn 06/06**. Ghi rõ các mốc đã được duyệt và số còn mở; không tách thành hai PO có điều kiện khác nhau.

**P-03 — Checkpoint bắt buộc: dừng lần đầu tại GR-81.** Ngày 04/06 ghi nhận **60 chiếc** lô L8 trong HU-81 ở A01. Lập hoặc kiểm tra IV-81 theo chính sách **hóa đơn theo hàng đã nhận**, đơn giá **100.000 đồng**:

| Chỉ số tại checkpoint GR-81 | Kết quả bắt buộc |
|---|---:|
| Số lượng PO-08 đã đặt | **100 chiếc** |
| Đã nhận có chứng từ GR-81 | **60 chiếc** |
| Còn mở chưa nhận | **40 chiếc** |
| Đơn giá hàng | **100.000 đồng/chiếc** |
| Giá trị hàng đã nhận/đủ điều kiện hóa đơn theo hàng nhận | **6.000.000 đồng** |
| Giá trị hàng còn chờ nhận | **4.000.000 đồng** |
| Hóa đơn IV-81 được chấp nhận | **60 chiếc / 6.000.000 đồng** |
| Tồn K01 ngay sau GR-81, trước các sự kiện tiếp theo | **60 chiếc** |

**Đây là điểm so sánh đầu tiên bắt buộc với Odoo và ERPNext.** Ghi phiên bản, lựa chọn cấu hình lập hóa đơn theo hàng đã nhận, tham chiếu PO-08 và GR-81, ID chứng từ thực tế, trạng thái hóa đơn và **ngày/giờ ghi sổ**. Nếu có khác biệt do cơ chế lập hóa đơn hay việc tự động sinh bút toán, giải thích bằng tài liệu cấu hình và kết quả thử; không chuyển chính sách sang “theo số đặt” chỉ để các màn hình trông giống nhau.

**P-04 — Kiểm tra dung sai và trùng hóa đơn.** Thử trong bản nháp riêng IV-81 với **61 chiếc/6.100.000 đồng** khi mới nhận 60 chiếc. Với dung sai bằng 0, **không được ghi sổ/duyệt vượt**, giữ dấu vết chặn **1 chiếc, 100.000 đồng**. Sau đó dùng hóa đơn đúng 60 chiếc. Gửi lại cùng hóa đơn (nhà cung cấp, số hóa đơn, giá trị) phải bị chặn hoặc phát hiện trùng trước khi gây **hai khoản phải trả**.

### Giai đoạn R — Khóa mua mới nhưng hoàn tất đơn cũ

**R-01 — HOLD-08.** Ngày 05/06 có yêu cầu đổi tài khoản NCC-08. Khóa việc đặt PO mới 10 chiếc ở M01; **không tự hủy 40 chiếc còn mở của PO-08** và không xóa công nợ IV-81 **6.000.000 đồng**. Người đề nghị không được tự gỡ khóa. Trưởng mua cho phép tiếp nhận nốt đơn cũ, nhưng quyền đặt mua mới vẫn chưa mở. Kế toán khóa việc thanh toán độc lập.

**R-02 — GR-82 và IV-82.** Ngày **07/06** nhập thêm **40 chiếc**, lô **L8**, kiện **HU-82**, vị trí **A02** và ghi IV-82 **4.000.000 đồng**. Trước khi bán, tồn sau cả hai đợt là **100 chiếc**; PO-08 đã nhận **100/100**, còn mở **0**. Tổng nợ nhà cung cấp hàng hóa **10.000.000 đồng**, chưa có thanh toán. Mốc giao thứ hai **trễ một ngày**, tỷ lệ nhận đúng hạn theo chiếc **60%**.

**R-03 — Xác minh thanh toán.** Ngày **16/06**, kiểm soát viên xác minh qua đầu mối đăng ký; đề nghị đổi tài khoản bị bác, tiếp tục TK08 đã kiểm chứng và chỉ sau đó xử lý mở khóa thanh toán. Kiểm tra log hai quyền mua mới và thanh toán **độc lập**: cho hoàn tất PO cũ không đồng nghĩa được mở PO mới hoặc chuyển tiền ngay khi chưa xác minh.

> **Điểm kiểm soát:** Nếu một trong hai hệ thống chỉ có một cờ khóa chung mà không đáp ứng được ranh giới “cấm mua mới, cho hoàn tất PO cũ, giữ AP, khóa thanh toán riêng”, ghi GAP cùng phương án kiểm soát bù trừ có người duyệt. Không thay đổi tiêu chí chỉ để nhận kết quả Pass.

### Giai đoạn S — Bán chịu và giao hàng hai đợt

**S-01 — SO-08.** Ngày 09/06, tạo đơn bán chịu **75 chiếc HH-08** cho KH-08, giá **160.000 đồng/chiếc**, tổng **12.000.000 đồng**. Trong **ca chính**, hạn mức khả dụng trước giao dịch là **13.000.000 đồng** nên đơn này nằm trong giới hạn. Không lấy dữ kiện nợ cũ 2.000.000 đồng của bài **SO-CR08 độc lập** để chặn nhầm đơn SO-08.

**S-02 — DL-81.** Ngày **10/06**, xuất **50 chiếc** từ **HU-81/A01** và giao theo DL-81; còn **10 chiếc** trong HU-81. Ghi nguồn hàng, lô, người xuất, tham chiếu đơn bán và lần giao.

**S-03 — DL-82.** Ngày **11/06**, xuất **25 chiếc** từ **HU-82/A02**; còn **15 chiếc** trong HU-82. Khi thiết bị quét gửi lại cùng tác vụ lấy 25 chiếc, phải nhận diện **cùng mã sự kiện** và không trừ kho lần thứ hai. Tại thời điểm sau hai lần xuất, trước trả hàng, tổng tồn **25 chiếc**.

Phiếu xuất DL-82 từ kho thuê ngoài đến hệ thống ERP vào **12/06**, nhưng ngày xuất thực tế là **11/06**. Đối chiếu FO-82 theo **ngày xuất thực**, giữ mã định danh DL-82 và không tạo thêm một chuyến hoặc một lần xuất mới. Hệ thống phải lưu hoặc truy vết được **ngày sự kiện 11/06** và **thời điểm ERP nhận 12/06**; đánh giá xử lý kỳ hạch toán theo cấu hình/kỳ đã phê duyệt.

**S-04 — Hóa đơn bán AR-08.** Sau khi nhận đủ chứng từ xuất, lúc **08:00 ngày 12/06** lập **một** hóa đơn AR-08 cho cả DL-81 và DL-82: \(75\times160.000=\mathbf{12.000.000}\) đồng. Tổng phải thu ban đầu **12.000.000 đồng**, chưa thu tiền. Không phát hành thêm hóa đơn chỉ vì DL-82 đến ERP trễ.

### Giai đoạn T — Trả hàng, điều chỉnh tồn và giá trị

**T-01 — RT-08 và CM-08.** Lúc **10:00 ngày 12/06**, khách trả **5 chiếc** của DL-82, cùng lô L8, đủ điều kiện bán. Nhập lại vào kiện **HU-RT08** tại **A02**. Tạo chứng từ giảm phải thu **CM-08 = 5 × 160.000 = 800.000 đồng**. Khi RT-08 được gửi lại với cùng mã, không tạo **kiện thứ hai**, không cộng thêm **5 chiếc** và không lập **CM-08 thứ hai**.

**T-02 — Đối chiếu tồn ngay sau trả hàng.**

| Vị trí và kiện | Số chiếc còn tại K01 |
|---|---:|
| **A01 / HU-81** | **10** |
| **A02 / HU-82** | **15** |
| **A02 / HU-RT08** | **5** |
| **Tổng tồn vật lý và hệ thống** | **30** |

Kiện hàng trả **giữ mã riêng**, dù được đặt cùng vị trí A02. Gắn lô L8 và liên kết RT-08 → DL-82 → SO-08 → AR-08/CM-08. Việc tổng tồn là 30 chiếc chưa đủ để chứng minh đúng nếu kiện, vị trí hoặc lô sai.

**T-03 — Phân bổ cước mua IN-08.** Ngày **15/06**, nhận hóa đơn cước mua **1.000.000 đồng** từ **VC-01**, phân bổ theo số lượng cho **100 chiếc** của PO-08:

\[
\text{Cước mua trên 1 chiếc}
=\frac{1.000.000}{100}=\mathbf{10.000\ đồng}.
\]

Giá nhập đầy đủ là **110.000 đồng/chiếc**, gồm giá mua 100.000 và cước mua 10.000. Vì cước đến **sau khi đã giao và nhận lại một phần hàng**, phải kiểm chứng hệ thống xử lý điều chỉnh giá trị **cả phần đã bán lẫn phần còn tồn** theo chính sách định giá được phê duyệt. Không được cộng cả 1.000.000 vào tồn cuối kỳ chỉ vì thời điểm nhận hóa đơn cước muộn.

**T-04 — Giá vốn và hàng tồn cuối kỳ.** Đã giao **75**, khách trả **5**, số bán thuần **70 chiếc**. Vì hàng trả đủ điều kiện bán và cùng giá trị đơn vị:

\[
\text{Giá vốn thuần}=70\times110.000=\mathbf{7.700.000\ đồng}.
\]

\[
\text{Tồn cuối kỳ}=30\times110.000=\mathbf{3.300.000\ đồng}.
\]

Trong đó **700.000 đồng cước mua** thuộc phần 70 chiếc đã bán thuần và **300.000 đồng** thuộc 30 chiếc còn tồn. Nếu sản phẩm dùng chứng từ chi phí mua trả sau, bút toán điều chỉnh hoặc cơ chế landed cost riêng, phải lưu cách làm và báo cáo kết quả. **Kết quả giá trị** mới là điểm nghiệm thu, không phải việc hai sản phẩm có cùng một tên chức năng.

### Giai đoạn F — Kiểm tra cước giao khách và thời gian giao nhận

Mỗi chiếc nặng **1 kg**; tải trọng xe tối đa **50 kg**. FO-81 giao 50 chiếc ngày 10/06 và FO-82 giao 25 chiếc ngày 11/06, không gom thành một chuyến 75 kg vượt tải.

Cước mỗi chuyến = **200.000 đồng cố định + 8.000 đồng/kg thực giao + 50.000 đồng phụ phí một lần**.

| Chuyến | Tải thực giao | Cước trước phụ phí | Phụ phí | Cước hợp lệ |
|---|---:|---:|---:|---:|
| **FO-81** | 50 kg | 600.000 | 50.000 | **650.000** |
| **FO-82** | 25 kg | 400.000 | 50.000 | **450.000** |
| **Tổng** | 75 kg | 1.000.000 | 100.000 | **1.100.000** |

VC-02 đề nghị **1.150.000 đồng** vì cộng lặp một phụ phí **50.000 đồng**. Cả hai hệ thống phải ghi nhận khiếu nại/điều chỉnh, chỉ chấp nhận **1.100.000 đồng** làm **chi phí bán hàng** và **phải trả VC-02**, chưa thanh toán. Không đưa khoản này vào giá mua 110.000 đồng/chiếc.

Khi đối chiếu giao nhận, dùng **giờ khách thực nhận trừ giờ hẹn gần nhất đã được khách duyệt**:

| Chuyến | Giờ hẹn được duyệt | Khách nhận | Đúng/trễ theo lịch đã duyệt |
|---|---|---|---|
| **FO-81** | 10/06 10:00 | 10/06 09:50 | **Sớm 10 phút** |
| **FO-82** | 11/06 11:00 | 11/06 11:20 | **Trễ 20 phút** |

FO-82 ban đầu hẹn **10/06 11:00**, nhưng khách đã duyệt dời vào **09:00 ngày 10/06**. So với lịch gốc, thời điểm thực nhận trễ **24 giờ 20 phút**; khi đo đúng hạn cam kết, dùng mốc **11/06 11:00** đã duyệt để tính **20 phút**. Phiếu xuất DL-82 về ERP **sau 23 giờ** so với thời điểm xuất thực 11/06 08:30; đó là **độ trễ ghi nhận của kho**, không phải thời gian giao hàng.

### Giai đoạn C — Thu tiền, thanh toán và chốt sổ

**C-01 — Thu tiền khách RC-08.** Ngày **20/06**, thu **8.000.000 đồng**, đối chiếu đúng AR-08 sau khi giảm CM-08. Công nợ KH-08 còn:

\[
12.000.000-800.000-8.000.000
=\mathbf{3.200.000\ đồng}.
\]

Không được đưa khoản thu vào một hóa đơn khác hoặc ghi trùng khi gửi lại tham chiếu RC-08.

**C-02 — Thanh toán nhà cung cấp qua tệp ngân hàng mô phỏng.** Chỉ dùng **tệp thử**, không đưa tài khoản thật vào lab. Ngày **18/06**, người lập **NV-LAP** đề xuất lô **PAY-08** gồm:

- **P1:** trả NCC-08 cho IV-81 và IV-82, tổng **10.000.000 đồng**.
- **P2:** trả VC-01 cho IN-08, tổng **1.000.000 đồng**.
- Người **NV-DUYET** kiểm tra tổng **11.000.000 đồng** và phê duyệt trước khi gửi.

| Giờ | Sự kiện ngân hàng mô phỏng | Phản ứng nghiệp vụ bắt buộc |
|---|---|---|
| **09:00** | ACK-08 xác nhận **đã nhận tệp** | P1 và P2 vẫn **chờ kết quả**, ACK không đồng nghĩa tiền đã chuyển. |
| **09:03** | Mất phản hồi P1; P2 bị từ chối vì sai mã thụ hưởng | Truy vấn P1 theo mã gốc, **không gửi lại cả lô**; IN-08 còn mở. |
| **09:10** | BK-81 có ghi nợ **10.000.000** cho P1 | Chỉ đối chiếu một lần cho IV-81 và IV-82, đóng công nợ NCC-08. |
| **10:00** | Sửa mã VC-01, duyệt **PAY-08R / P2R** tham chiếu P2 | Giữ lịch sử P2 bị từ chối, không lập hóa đơn mới. |
| **10:15** | BK-82 ghi nợ **1.000.000** cho P2R, sau đó gửi lại cùng thông báo | Chỉ ghi nhận **một** giao dịch BK-82; đóng IN-08. |

Kết quả cuối: **hai dòng sao kê duy nhất** (BK-81, BK-82) với tổng tiền đi **11.000.000 đồng**, không có khoản thanh toán kép; **AP NCC-08 = 0**, **AP VC-01 = 0**. Khoản phải trả VC-02 từ vận tải giao khách **vẫn còn 1.100.000 đồng**. Đây là phép thử phân quyền, đối chiếu và xử lý gửi lại, không phải giao dịch ngân hàng thật.

**C-03 — Chốt kết quả ngày 30/06.** Đối chiếu sổ tồn kho, sổ công nợ và sổ cái tại **23:59 ngày 30/06/2026**. Giữ riêng ngày nghiệp vụ và ngày ghi sổ; không thay đổi kỳ kế toán chỉ để báo cáo A và B tình cờ khớp.

## 5. Bảng kết quả chuẩn để tự đối chiếu

Với **ca chính TM-08** và các giả định đã nêu, cả hai hệ thống phải hướng tới:

| Chỉ số cuối kỳ hoặc checkpoint | Phép tính/nguồn | Kết quả chuẩn |
|---|---|---:|
| Mua hàng PO-08 | 100 × 100.000 | **10.000.000 đồng** |
| GR-81 / phần PO còn mở tại checkpoint đầu | 60 chiếc / 100 − 60 | **60 đã nhận, 40 còn mở** |
| Giá trị đủ điều kiện IV-81 tại GR-81 | 60 × 100.000 | **6.000.000 đồng** |
| GR-82 / IV-82 | 40 × 100.000 | **40 chiếc / 4.000.000 đồng** |
| Giao hàng hai đợt | 50 + 25 | **75 chiếc** |
| Hàng trả lại RT-08 | 5 chiếc, CM-08 5 × 160.000 | **5 chiếc / 800.000 đồng** |
| Số lượng bán thuần | 75 − 5 | **70 chiếc** |
| Tồn cuối K01, lô L8 | 100 − 75 + 5 | **30 chiếc** |
| Giá trị tồn cuối | 30 × (100.000 + 10.000) | **3.300.000 đồng** |
| Giá vốn thuần, đã tính cước mua | 70 × 110.000 | **7.700.000 đồng** |
| Doanh thu thuần | 12.000.000 − 800.000 | **11.200.000 đồng** |
| Lãi gộp | 11.200.000 − 7.700.000 | **3.500.000 đồng** |
| Chi phí giao khách hợp lệ | 650.000 + 450.000 | **1.100.000 đồng** |
| Kết quả kỳ còn lại sau cước bán | 3.500.000 − 1.100.000 | **2.400.000 đồng** |
| Phải thu KH-08 sau RC-08 | 12.000.000 − 800.000 − 8.000.000 | **3.200.000 đồng** |
| Phải trả NCC-08 và VC-01 | 10.000.000 + 1.000.000 − 11.000.000 | **0 đồng** |
| Phải trả VC-02 | Chưa thanh toán cước giao khách | **1.100.000 đồng** |
| Tiền cuối kỳ | 20.000.000 + 8.000.000 − 11.000.000 | **17.000.000 đồng** |
| Dòng tiền thuần giao dịch mẫu | 8.000.000 − 11.000.000 | **−3.000.000 đồng** |

**Kiểm tra cân đối sổ cái giản lược sau kết chuyển:**

\[
\underbrace{17.000.000+3.200.000+3.300.000}_{\text{Tiền + phải thu + hàng tồn}}
=\mathbf{23.500.000}.
\]

\[
\underbrace{1.100.000+20.000.000+2.400.000}_{\text{Phải trả + vốn đầu kỳ + kết quả kỳ}}
=\mathbf{23.500.000}.
\]

Hai vế cùng **23.500.000 đồng**. Đây là **mô hình sổ giản lược của dữ liệu học tập**, với thuế/chiết khấu/tỷ giá bằng 0 và không có các giao dịch ngoài đề. Khi chạy trên ERP thực tế, số lượng bút toán và tài khoản trung gian có thể khác do cấu hình kế toán; phải giải thích các tài khoản trung gian, trạng thái chứng từ, ngày ghi sổ và bút toán kết chuyển, nhưng tổng kết quả cuối phải đối chiếu được theo quy ước.

### 5.1. Tại sao chỉ so tổng tiền là chưa đủ?

Ba dạng sai có thể không xuất hiện nếu chỉ xem tổng báo cáo:

1. **Tổng tồn 30 chiếc nhưng vị trí sai:** nếu HU-RT08 bị cộng vào A01 thay vì A02, tổng đúng nhưng truy xuất lô và thực hiện kho sai.
2. **Tổng công nợ giảm đúng nhưng thanh toán bị gán nhầm:** báo cáo tổng AR có thể tình cờ khớp dù RC-08 không được đối chiếu đúng AR-08.
3. **Tổng doanh thu 11.200.000 nhưng hóa đơn bị nhân đôi và đảo sau đó:** cần truy vết quan hệ AR-08, CM-08, RT-08 và số giao dịch được phép, không chỉ kiểm một số tổng.

Do đó kiểm tra **khóa nghiệp vụ, liên kết chứng từ, nhật ký phê duyệt, trạng thái idempotency (gửi lại cùng sự kiện không tạo thêm nghiệp vụ)** và số liệu cuối.

## 6. Phiếu so sánh kết quả Odoo và ERPNext

Để hoàn tất bài lab, nhóm kiểm thử phải điền **giá trị thực quan sát được** vào cột A, B. Bảng này là **mẫu trống**, không phải bằng chứng đã chạy.

| Checkpoint | Điều kiện nghiệm thu | Odoo: kết quả/ID bằng chứng | ERPNext: kết quả/ID bằng chứng | Kết luận |
|---|---|---|---|---|
| **C1 – PR/PO** | PR-08 được duyệt; PO-08 **100 chiếc, 10.000.000**; phân quyền mua đúng | *Điền khi chạy* | *Điền khi chạy* | *Chưa kiểm thử* |
| **C2 – GR-81** | **60 nhận, 40 mở, IV-81 tối đa 6.000.000** theo hàng đã nhận; ghi thời điểm ghi sổ | *Điền khi chạy* | *Điền khi chạy* | *Chưa kiểm thử* |
| **C3 – Nhà cung cấp/IV** | HOLD-08 chặn PO mới, cho hoàn tất PO cũ có duyệt, chặn IV-81 61 chiếc và trùng hóa đơn | *Điền khi chạy* | *Điền khi chạy* | *Chưa kiểm thử* |
| **C4 – GR-82** | Nhận đủ **100 chiếc**, IV-82 **4.000.000**, nhận đúng hạn **60%** theo số chiếc | *Điền khi chạy* | *Điền khi chạy* | *Chưa kiểm thử* |
| **C5 – Bán/giao** | SO-08 **75 chiếc/12.000.000**; DL-81 **50**, DL-82 **25**; gửi lại DL-82 không xuất kép | *Điền khi chạy* | *Điền khi chạy* | *Chưa kiểm thử* |
| **C6 – Trả hàng** | RT-08 **5 chiếc**, CM-08 **800.000**; tồn **30** đúng HU và vị trí, gửi lại không tăng đôi | *Điền khi chạy* | *Điền khi chạy* | *Chưa kiểm thử* |
| **C7 – Giá trị** | Cước mua 1.000.000 phân bổ; tồn **3.300.000**; giá vốn **7.700.000** | *Điền khi chạy* | *Điền khi chạy* | *Chưa kiểm thử* |
| **C8 – Vận tải** | Cước giao **1.100.000** là chi phí bán; FO-81 sớm 10 phút, FO-82 trễ 20 phút theo lịch mới | *Điền khi chạy* | *Điền khi chạy* | *Chưa kiểm thử* |
| **C9 – Thu và chi** | RC-08 **8.000.000**, AR còn **3.200.000**; PAY-08 **11.000.000** không thanh toán kép | *Điền khi chạy* | *Điền khi chạy* | *Chưa kiểm thử* |
| **C10 – Khóa sổ** | Tiền **17.000.000**, AP VC-02 **1.100.000**, kết quả kỳ **2.400.000**, cân đối **23.500.000** | *Điền khi chạy* | *Điền khi chạy* | *Chưa kiểm thử* |

Mỗi dòng phải có **ít nhất một minh chứng trực tiếp**: ảnh chứng từ kèm ID, xuất báo cáo hoặc log thể hiện sự kiện, kết quả và thời điểm. Với các dòng kiểm soát quyền, cần bằng chứng thử **vai trò không có quyền** và **vai trò có quyền**. Chỉ cho kết luận “Đạt” khi các điều kiện trọng yếu của checkpoint đều đạt trong cùng RUN; nếu có tiêu chí không đạt, ghi lỗi cụ thể và phân tích giải pháp.

### 6.1. Cách ghi chênh lệch để phục vụ fit-gap

| Trường | Ví dụ cách ghi |
|---|---|
| **GAP-ID** | GAP-MIG-01 hoặc GAP-INV-01; không dùng tên sản phẩm làm nguyên nhân. |
| **Yêu cầu và chứng từ** | “Tại GR-81, hóa đơn mua chỉ được chấp nhận tối đa 60 chiếc/6.000.000 đồng.” |
| **Đã quan sát** | Màn hình, bút toán, cảnh báo, log, ID và thời điểm ở RUN-A-01 hoặc RUN-B-01. |
| **Phân loại** | Thiếu cấu hình, thiết kế sai, chưa có dữ liệu, giới hạn ứng dụng, quyền, tích hợp hoặc chưa kiểm thử. |
| **Ảnh hưởng nghiệp vụ** | Có thể ghi nhận AP khi chưa nhận hàng, trùng xuất kho, sai giá vốn hoặc không đối soát ngân hàng. |
| **Phương án** | Cấu hình chuẩn, thay đổi quy trình đã duyệt, bổ sung kiểm soát, phát triển có kiểm soát hoặc chấp nhận giới hạn có phê duyệt. |
| **Xác minh lại** | Người chịu trách nhiệm, test case cần chạy lại và bằng chứng đóng GAP. |

Không kết luận “Odoo tốt hơn” hoặc “ERPNext kém hơn” từ **một màn hình chưa cấu hình**. Ngược lại, không được coi một công việc thủ công ngoài hệ thống như chức năng tự động mặc định của sản phẩm. Khi thử SAP hoặc Dynamics sau này, dùng lại **PO-08 / HH-08 / GR-81** và cùng định nghĩa C2, ghi phiên bản/cấu hình/bằng chứng riêng, không cộng kết quả của các lần thử độc lập.

## 7. Các bài kiểm tra biên độc lập sau ca chính

Những phép thử sau nhằm phát hiện rủi ro triển khai ERP nhưng **không thay đổi** số liệu chốt của SO-08. Trước mỗi nhánh, **khôi phục bộ dữ liệu ban đầu phù hợp** và đặt mã lượt RUN riêng; không cộng số liệu giữa các nhánh.

### 7.1. Chặn tín dụng trước khi giao (SO-CR08)

Thiết lập riêng hạn mức KH-08 **13.000.000 đồng**, dư nợ cũ **2.000.000 đồng**, chưa có đơn giữ hạn mức. Đơn **SO-CR08 = 12.000.000 đồng** làm tổng sử dụng dự kiến **14.000.000 đồng**, vượt **1.000.000 đồng**. Kết quả:

1. Chặn giao, lưu lý do; nhân viên bán hàng không được tự gỡ.
2. Sau khi đối chiếu khoản khách trả nợ cũ **1.500.000 đồng**, trưởng tín dụng xác nhận và phê duyệt **REL-08**.
3. Tổng sử dụng sau duyệt **12.500.000 đồng**, hạn mức còn **500.000 đồng**.
4. Khi phát hành hóa đơn, chuyển giá trị giữ hạn mức trên đơn thành công nợ tương ứng, **không tính cả giữ chỗ và công nợ hai lần**.

Tình huống này **không phải** dữ liệu hạn mức của SO-08 trong ca chính.

### 7.2. Cạnh tranh bán chiếc cuối (POS-08 và WEB-08)

Đặt lại môi trường với **1 chiếc HH-08** khả dụng ở K01, chưa giữ chỗ, không cho tồn âm. **POS-08** và **WEB-08** cùng yêu cầu 1 chiếc lúc **09:00**:

- Nếu xử lý giữ chỗ POS-08 trước, tồn vật lý **1**, đã giữ **1**, khả dụng **0**; WEB-08 chờ, không giao/thu tiền.
- Gửi lại POS-08 không tạo giữ chỗ mới. Xuất POS-08 một lần thì tồn vật lý **0**.
- Đặt lại từ đầu để WEB-08 thắng trước thì kết quả đổi bên. Nếu đơn thắng hủy **trước xuất**, giải phóng đúng **1 chiếc** rồi mới cấp cho đơn chờ.

Thử trường hợp này để kiểm tra **tính nguyên tử và tính duy nhất của giữ tồn**, không cộng chiếc tồn thử vào kho cuối kỳ ca chính.

### 7.3. Kiện, pick và vận tải

Trong các nhánh độc lập, có thể thử:

- Tách HU-82 **35 chiếc đạt** và **5 chiếc chờ kiểm**, tổng tồn vật lý vẫn **40** trước các lần xuất.
- Khi yêu cầu lấy **25 chiếc** nhưng chỉ lấy được **23**, còn **2 chiếc mở**; nếu đã lấy 25 nhưng khách giảm trước xuất xuống 20 thì trả **5 chiếc về A02**.
- Hai đơn **độc lập** cùng tuyến có tải **30 kg** và **25 kg** không được xếp chung một xe **50 kg**; nếu nhà vận tải từ chối chuyến thứ hai thì giữ **25 kg** chưa phân công và cập nhật giờ dự kiến.
- Nếu kiểm kê khi một tác vụ kho còn mở, phải ghi thời điểm chốt, đối chiếu tác vụ rồi mới duyệt chênh lệch; không nhân đôi lượng hàng “đang đi”.

### 7.4. Nhánh thuế, giao dịch nội bộ và vốn lưu động

**Không nhập vào sổ chính.** Các nhánh này dành cho nhóm muốn đánh giá sâu khả năng đối chiếu kế toán:

- **Thuế mô phỏng 10%:** trên AR-08 là **1.200.000**, trên CM-08 giảm **80.000**; phải thu sau trả, trước thu tiền **12.320.000 đồng**. Đây chỉ là giả định bài tập, không phải kết luận về nghĩa vụ thuế thực tế.
- **IC-08 liên công ty** dùng riêng HH-IC và TM01 → TM02: 10 chiếc × 200.000 = **2.000.000 đồng**. Quyền kiểm soát chuyển khi giao nhà vận tải **30/06**; TM02 nguồn ghi nhận ngày **01/07**, cần điều chỉnh hàng đang chuyển và AP **2.000.000** trước khóa kỳ, để chênh lệch giữa hai sổ về **0**. Ngày 01/07 chuyển hàng đang đi đường sang tồn; nếu nhận hàng tự tạo AP thì hoàn nhập bút toán tạm để không trùng công nợ.
- **Biến thể vốn lưu động 30 ngày** dùng đơn vị **triệu đồng** và số tổng hợp **toàn công ty**, không cộng PO-08. AR bình quân \( (80+100)/2=90\), tồn bình quân \((100+140)/2=120\), AP bình quân \((50+70)/2=60\); bán chịu 270, giá vốn 180, mua chịu 220. Khi đó DSO **10 ngày**, DIO **20 ngày**, DPO **8,18 ngày** (mẫu số mua chịu) và chu kỳ tiền mặt **21,82 ngày**. Nếu dùng giá vốn làm mẫu DPO, kết quả **10 ngày** và chu kỳ **20 ngày**; ghi định nghĩa trước khi đánh giá chênh lệch. Có mẫu số bằng 0 thì ghi **không xác định**.

Nhóm thực hành có thể bổ sung riêng thử thu khoản phải thu quá hạn **15 triệu** ngày 28: AR cuối từ 100 còn **85**, DSO **9,17 ngày** và tiền cuối từ 30 lên **45 triệu**; hoặc **độc lập** dời thanh toán nhà cung cấp **10 triệu** theo thỏa thuận: AP cuối từ 70 lên **80**, DPO **8,86 ngày**, tiền cuối từ 30 lên **40 triệu**. Không nhập hai phương án vào kết quả gốc hoặc gộp với TM-08 nếu chưa mở RUN mới.

## 8. Tiêu chí nghiệm thu và quyết định lựa chọn nền tảng

### 8.1. Cổng nghiệm thu của bài lab

Không nên chấm “Đạt” chỉ bằng tổng điểm đẹp nếu thiếu một kiểm soát trọng yếu. Chia kết luận thành:

| Nhóm tiêu chí | Bằng chứng tối thiểu | Nguyên tắc đánh giá |
|---|---|---|
| **Nghiệp vụ xuyên phòng ban** | Luồng PR/PO/GR/IV/SO/DL/AR/RT/CM/RC/PAY liên kết đúng mã | Thiếu liên kết hoặc sai trạng thái nghiệp vụ trọng yếu → **Fail** |
| **Dữ liệu và truy vết** | Lô L8, kiện HU, vị trí A01/A02, ngày xuất thực, log gửi lại | Sai lô/kiện, tạo trùng chứng từ hoặc mất sự kiện → **Fail** |
| **Giá trị kế toán** | GR-81 6 triệu, tồn 3,3 triệu, COGS 7,7 triệu, AR 3,2 triệu, tiền 17 triệu | Lệch số khi cùng chính sách và kỳ kế toán → **Fail**, phải truy nguyên |
| **Kiểm soát và phân quyền** | Người tạo/kiểm tra/duyệt, HOLD-08, chặn IV vượt, PAY-08 | Cho người không có quyền tự bỏ khóa/duyệt/chi → **Fail** |
| **Ghi nhận thời gian** | Ngày xuất DL-82 thực, giờ hệ thống nhận, giờ hẹn đã duyệt và giờ khách nhận | Lẫn giờ ERP ghi nhận với giờ giao hàng → cần sửa quy tắc/báo cáo |
| **Bằng chứng và tái lập** | RUN, phiên bản, cấu hình, chứng từ và báo cáo định danh | Không có bằng chứng → **Not tested**, không suy thành Pass |

**Pass** là đạt các tiêu chí bắt buộc đã được process owner, data owner và IT thống nhất cho phạm vi này; **Fail** là có bằng chứng sai; **Blocked** là thiếu quyền, dữ liệu hoặc môi trường; **Not tested** là chưa chạy. Chỉ chấp nhận workaround nếu được phê duyệt, có kiểm soát và đã thử lại với cùng dữ kiện. Mức độ ảnh hưởng của một GAP cần cân nhắc theo quy trình thực tế của doanh nghiệp, không tự coi mọi khác biệt giao diện là lỗi.

### 8.2. Ai xác nhận kết quả?

| Vai trò | Điều cần phê duyệt hoặc xác nhận |
|---|---|
| **Process owner mua/bán** | Đơn hàng, khóa nhà cung cấp, quy tắc nhận và trả hàng, trách nhiệm ngoại lệ, kết quả UAT nghiệp vụ. |
| **Key user mua, kho, bán** | Test case, thao tác thực tế, số lượng và liên kết chứng từ, bằng chứng từng bước. |
| **Data owner** | Mã NCC/KH/HH, lô, nguồn và đích, quy tắc làm sạch, kết quả đối soát dữ liệu. |
| **IT/tích hợp** | Cấu hình, quyền, log, xử lý sự kiện lặp, thời gian đồng bộ, độ tin cậy tích hợp. |
| **Kế toán/finance** | Giá trị tồn, COGS, AR/AP, ngân hàng, cut-off và sổ cái cuối kỳ. |
| **Đối tác triển khai** | Tài liệu thiết kế, khả năng cấu hình, bằng chứng fix, phát triển bổ sung, đề xuất fit-gap. |
| **PM/sponsor theo phân quyền** | Phạm vi từng RUN, issue/GAP, chi phí và lịch khắc phục; quyết định lựa chọn theo tiêu chí đã được duyệt. |

Việc hai hệ thống đều đạt **C2 – GR-81** không đủ để kết luận cả hai đều phù hợp triển khai toàn doanh nghiệp. Tương tự, nếu một hệ thống xử lý được ca chính nhưng không xử lý đúng bản gửi lại DL-82 hay phân quyền PAY-08, cần xem đó là rủi ro trọng yếu trước khi quyết định.

## 9. Bài tập thực hành và phần tự đối chiếu

### Bài 1 — Dừng tại GR-81

Ngày 04/06, người học tạo PO-08 **100 chiếc** với giá **100.000 đồng/chiếc**, đã nhận GR-81 **60 chiếc**. Cả hai môi trường đều chọn chính sách lập hóa đơn theo hàng đã nhận.

**Yêu cầu:** Ghi số đã nhận, số còn mở, giá trị đủ điều kiện hóa đơn tại checkpoint, sau đó chụp bằng chứng số liệu và ngày ghi sổ. Nếu một phần mềm hiển thị 100 chiếc đủ lập hóa đơn trước nhận, nên xử lý kết luận thế nào?

**Tự đối chiếu:** Đã nhận **60 chiếc**, còn **40 chiếc**, giá trị đủ điều kiện **6.000.000 đồng**, chưa nhận **4.000.000 đồng**. Cần kiểm tra cấu hình và số liệu thực tế: nếu không đáp ứng điều kiện “theo hàng đã nhận”, ghi **Fail/GAP** hoặc **Blocked** nếu chưa thiết lập đúng; không đổi quy tắc bài tập sang lập hóa đơn theo số đặt.

### Bài 2 — Đối soát kho và giá vốn sau trả hàng

Sau khi nhập đủ 100 chiếc, giao 50 từ HU-81 và 25 từ HU-82, nhận lại 5 từ DL-82, rồi phân bổ cước mua **1.000.000 đồng** cho cả lô. Người học cần lập báo cáo vị trí, lô và giá trị tồn cuối.

**Yêu cầu:** Tính tồn, giá đơn vị, tồn cuối và giá vốn thuần. Nêu một lý do tổng tồn đúng vẫn chưa thể nghiệm thu.

**Tự đối chiếu:** Tồn cuối **30 chiếc** = HU-81/A01 **10**, HU-82/A02 **15**, HU-RT08/A02 **5**. Giá đầy đủ **110.000 đồng/chiếc**; tồn cuối **3.300.000**, giá vốn thuần **7.700.000 đồng**. Tổng đúng vẫn chưa đủ nếu kiện hàng trả, lô, vị trí sai hoặc gửi lại RT-08 tạo thêm chứng từ.

### Bài 3 — Đối chiếu phải thu và thanh toán

AR-08 ghi **12.000.000 đồng**, CM-08 giảm **800.000 đồng**, khách thanh toán RC-08 **8.000.000 đồng**. Lô PAY-08 gồm P1 **10.000.000** và P2 **1.000.000**; ACK nhận tệp nhưng P2 bị từ chối, P1 có BK-81, P2R có BK-82 và BK-82 gửi lại.

**Yêu cầu:** Tính AR cuối; xác định số lần ghi nhận tiền ngân hàng; giải thích vì sao không gửi lại cả lô khi P1 mất phản hồi.

**Tự đối chiếu:** AR cuối **3.200.000 đồng**. Có **hai khoản ghi nợ ngân hàng duy nhất**, tổng **11.000.000**, dù BK-82 được gửi lại. ACK không phải thanh toán hoàn tất; P1 phải được tra cứu theo mã gốc trước khi phát lệnh khác để tránh thanh toán NCC-08 hai lần.

### Bài 4 — Giờ giao hàng và độ trễ đồng bộ

FO-82 có hẹn gốc **10/06 11:00**; khách duyệt dời lúc **09:00 ngày 10/06**, hẹn mới **11/06 11:00**; khách nhận **11/06 11:20**. Kho xuất DL-82 **11/06 08:30**, ERP nhận phiếu **12/06 07:30**.

**Yêu cầu:** Tính độ trễ giao hàng theo cam kết mới, chênh lệch với lịch gốc và độ trễ ghi nhận kho. Vì sao không lấy thời điểm ERP nhận phiếu làm giờ khách nhận?

**Tự đối chiếu:** Trễ theo lịch đã duyệt **20 phút**; trễ so với lịch gốc **24 giờ 20 phút**; độ trễ phiếu xuất đi vào ERP **23 giờ**. Hai chỉ số khác sự kiện và nguồn dữ liệu, không thể thay thế nhau.

### Bài 5 — Phân loại kết quả so sánh

Một nhóm chỉ đọc tài liệu nhà cung cấp và tin rằng hệ thống A có thể phân bổ cước mua; một nhóm khác đã chạy trên hệ thống B nhưng chưa đối soát giá vốn của 70 chiếc bán thuần.

**Yêu cầu:** Có được đánh dấu C7 “Đạt” cho cả hai không? Cần bằng chứng bổ sung nào?

**Tự đối chiếu:** **Chưa**. Với A, trạng thái **Documented/Not tested** vì chưa chạy. Với B, còn thiếu báo cáo giá vốn sau phân bổ, đối chiếu tồn 30 chiếc và bút toán điều chỉnh cước cho phần đã bán; phải giữ trạng thái chưa đạt tiêu chí nghiệm thu. Khi hai môi trường được chạy và kiểm đúng **3.300.000 tồn cuối, 7.700.000 giá vốn**, mới có căn cứ xem xét Pass.

## Ghi nhớ

So sánh hai nền tảng ERP bằng một bộ dữ liệu chung yêu cầu **đồng nhất đầu vào, cấu hình tương đương, cùng checkpoint, cùng tiêu chí và bằng chứng truy vết được**. Với TM-08, phải **dừng lần đầu ở GR-81** để chứng minh chính sách hóa đơn theo hàng đã nhận (**60 chiếc, 40 còn mở, 6.000.000 đồng đủ điều kiện**), rồi hoàn tất các luồng mua–nhập–bán–trả–thu và đối chiếu kế toán cuối kỳ. Kết quả chuẩn của ca chính là **30 chiếc tồn trị giá 3.300.000 đồng**, **giá vốn 7.700.000**, **phải thu KH-08 3.200.000**, **tiền 17.000.000** và sổ cái giản lược cân đối **23.500.000 đồng**. Kết luận lựa chọn Odoo hay ERPNext phải dựa trên **kết quả đã kiểm thử, GAP còn tồn tại và chi phí/rủi ro xử lý**, không dựa trên tài liệu quảng bá hoặc khác biệt bề ngoài.
