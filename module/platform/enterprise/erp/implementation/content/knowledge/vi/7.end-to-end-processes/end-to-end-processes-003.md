# Record-to-report từ giao dịch nguồn đến sổ cái và báo cáo

## 1. Mục tiêu và vị trí của record-to-report trong triển khai ERP

**Record-to-report (R2R)** là chuỗi hoạt động biến các giao dịch kinh doanh và điều chỉnh kế toán thành số liệu sổ sách đáng tin cậy, sau đó đối soát, khóa sổ và lập báo cáo tài chính hoặc báo cáo quản trị. Điểm bắt đầu của R2R không nhất thiết là màn hình nhập bút toán. Một giao dịch bán hàng, nhận hàng, tính lương hoặc ghi tăng tài sản có thể phát sinh ở phân hệ nghiệp vụ trước khi trở thành bút toán trong sổ cái tổng hợp (general ledger, GL).

Bài học thuộc chương **Quy trình xuyên suốt** của dịch vụ **ERP_IMPLEMENTATION**. Dịch vụ này tập trung lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; đồng thời tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Vì thế, mô hình R2R cần được hiểu ở cả góc độ nghiệp vụ kế toán, dữ liệu, tích hợp và kiểm soát hệ thống.

Sau bài học, người học có thể:

- Diễn giải luồng **giao dịch nguồn → chứng từ/phân hệ → định khoản → sổ phụ → sổ cái → đối soát/khóa sổ → báo cáo**.
- Nhận diện điểm bàn giao giữa bán hàng, mua hàng, kho, tài sản, nhân sự, ngân hàng và kế toán, kể cả khi hệ thống vệ tinh tham gia.
- Xác định quy tắc ánh xạ tài khoản, chiều phân tích, kỳ hạch toán và cách sửa sai có dấu vết.
- Thiết kế bước kiểm soát đối soát sổ phụ–GL, kiểm tra dữ liệu, xử lý bút toán chờ và tổ chức đóng kỳ.
- Đọc một ví dụ có số liệu đầy đủ, kiểm tra bút toán cân bằng, truy vết số dư và lập báo cáo đơn giản.
- Biến quy trình R2R thành đầu vào cho khảo sát fit–gap, cấu hình ERP, tích hợp, di chuyển dữ liệu và SIT/UAT.

**Lưu ý:** ví dụ hạch toán, thuế suất và báo cáo trong bài là giả định giảng dạy, không thay thế chính sách kế toán, chuẩn mực, luật thuế, chế độ chứng từ và quy định của pháp nhân cụ thể. Nhóm dự án phải xác nhận các quy tắc áp dụng cùng bộ phận tài chính, kế toán và chuyên gia liên quan.

## 2. Bức tranh đầu-cuối và ranh giới quy trình

### 2.1. Luồng nghiệp vụ chuẩn

R2R là chuỗi có thể quan sát và kiểm chứng, không chỉ một công việc chốt số cuối tháng:

1. **Phát sinh nghiệp vụ:** hệ thống nghiệp vụ tạo đơn hàng, phiếu nhập/xuất, hóa đơn, bảng lương, dòng ngân hàng hoặc chứng từ tài sản.
2. **Kiểm tra và phê duyệt:** xác định chứng từ hợp lệ, chính sách giá/thuế/đối tượng, người phê duyệt và điều kiện ghi nhận.
3. **Phân hệ ghi nhận:** sổ phụ công nợ phải thu (AR), phải trả (AP), kho, tài sản cố định (FA), chi phí hoặc phân hệ khác hình thành phát sinh chi tiết.
4. **Sinh và chuyển bút toán:** quy tắc hạch toán ánh xạ đối tượng nghiệp vụ sang tài khoản GL, pháp nhân, trung tâm chi phí, đơn vị kinh doanh và các chiều phân tích.
5. **Kiểm tra giao dịch hạch toán:** xác minh số phát sinh Nợ/Có, kỳ, tiền tệ, trạng thái, giao diện nhận dữ liệu; lỗi phải vào hàng đợi xử lý có người chịu trách nhiệm.
6. **Đối soát và điều chỉnh:** sổ phụ với GL, sao kê ngân hàng với sổ ngân hàng, tồn kho với giá trị sổ cái, nội bộ các công ty; ghi bút toán điều chỉnh có phê duyệt.
7. **Đóng kỳ:** hoàn tất công việc cut-off, dồn tích, phân bổ, khấu hao, đánh giá lại, đối soát, phê duyệt và khóa kỳ theo lịch.
8. **Lập và phát hành báo cáo:** bảng cân đối phát sinh, báo cáo kết quả kinh doanh, bảng cân đối kế toán, lưu chuyển tiền tệ và báo cáo quản trị theo định nghĩa được phê duyệt.

Sơ đồ thông tin khái quát:

**P2P / O2C / Kho / Lương / Tài sản / Ngân hàng → Chứng từ và sổ phụ → Accounting engine / Journal → GL → Đối soát và đóng kỳ → Báo cáo tài chính, báo cáo quản trị, hồ sơ kiểm toán.**

Mũi tên có thể đại diện cho ghi nhận trực tiếp trong ERP, tích hợp API, sự kiện hoặc batch. Trong hệ thống thực, một số bút toán như dồn tích và điều chỉnh kết chuyển **đi thẳng vào GL qua quy trình journal có kiểm soát**, nhưng vẫn phải có nguồn giải trình, người phê duyệt và dấu vết.

### 2.2. Phân biệt R2R với các quy trình liên quan

| Quy trình | Mục tiêu chính | Điểm bàn giao sang R2R |
|---|---|---|
| **Procure-to-pay (P2P)** | Từ nhu cầu mua, đặt hàng, nhận hàng đến hóa đơn và thanh toán | Ghi nhận hàng, chi phí, phải trả, thuế và thanh toán vào sổ kế toán. |
| **Order-to-cash (O2C)** | Từ đơn bán, giao hàng, lập hóa đơn đến thu tiền | Ghi nhận doanh thu theo chính sách, phải thu, thuế, giá vốn và tiền thu. |
| **Inventory / manufacturing** | Quản lý vật tư, kho, sản xuất và giá thành | Chuyển động và định giá tồn kho, giá vốn, chênh lệch kiểm kê, dở dang. |
| **Hire-to-retire / payroll** | Quản lý nhân sự và bảng lương | Chi phí lương, khoản phải trả/khấu trừ và phân bổ theo bộ phận. |
| **Fixed assets** | Ghi tăng, điều chuyển, khấu hao, thanh lý tài sản | Nguyên giá, khấu hao, giá trị còn lại, lãi/lỗ thanh lý vào GL. |
| **Treasury / banking** | Quản lý dòng tiền, ngân hàng, thanh khoản | Phát sinh thu/chi, lãi, phí và đối chiếu sao kê với số dư kế toán. |
| **R2R** | Đảm bảo ghi nhận nhất quán, chính xác, đối soát và báo cáo | Chốt số liệu đã được xác nhận và cung cấp báo cáo đúng kỳ. |

**Phân hệ nghiệp vụ không đồng nghĩa sổ cái:** AP có thể chứa hàng nghìn hóa đơn, còn GL tổng hợp theo tài khoản và các chiều. Mỗi mức chi tiết có chức năng riêng. Phải có khả năng truy vết từ số tổng hợp đến chứng từ nguồn theo phạm vi lưu trữ được phê duyệt.

## 3. Các giao dịch nguồn và chứng từ kế toán

### 3.1. Lập bản đồ nguồn

| Nguồn giao dịch | Chứng từ/sự kiện | Phát sinh tài chính thường gặp | Kiểm soát trọng tâm |
|---|---|---|---|
| Bán hàng | Giao hàng, hóa đơn, trả hàng, thu tiền | Doanh thu, phải thu, thuế, giảm trừ, giá vốn | Điều kiện ghi nhận, số lượng và giá, hợp lệ chứng từ, tránh ghi nhận trùng. |
| Mua hàng | Nhận hàng, hóa đơn nhà cung cấp, thanh toán | Hàng tồn kho/chi phí, phải trả, thuế đầu vào, chênh lệch giá | Đối chiếu đơn mua–nhận hàng–hóa đơn, phân quyền duyệt và kỳ ghi nhận. |
| Kho | Nhập, xuất, chuyển, kiểm kê, điều chỉnh | Tồn kho, giá vốn, chi phí hoặc chênh lệch kiểm kê | Đơn vị tính, phương pháp giá, cut-off và quyền điều chỉnh. |
| Tài sản cố định | Ghi tăng, điều chuyển, khấu hao, thanh lý | Nguyên giá, hao mòn lũy kế, chi phí, thu nhập/chi phí thanh lý | Hồ sơ tài sản, ngày đưa vào sử dụng, vòng đời, phương pháp khấu hao. |
| Lương/nhân sự | Bảng lương được duyệt, phân bổ, thanh toán | Chi phí lương, phải trả, các khoản khấu trừ | Phê duyệt, bảo mật, phân bổ theo đơn vị, đối soát tổng chi trả. |
| Ngân hàng | Sao kê, thanh toán, phí, lãi, tỷ giá | Tiền gửi, công nợ, chi phí, thu nhập | Khớp giao dịch, tài khoản, ngày giá trị, giao dịch không nhận diện. |
| Nhật ký điều chỉnh | Dồn tích, trích trước, phân bổ, kết chuyển, đánh giá lại | Bút toán GL theo kỳ, hoàn nhập, kết chuyển | Căn cứ, phê duyệt độc lập, kiểm tra kỳ, nhật ký và bằng chứng. |
| Hệ thống vệ tinh | POS, WMS, CRM, hệ thống hóa đơn, kế toán phụ | Theo mapping và sự kiện nghiệp vụ cụ thể | Hợp đồng dữ liệu, chống trùng, xử lý lỗi và đối soát nguồn–đích. |

Một chứng từ có thể tạo **nhiều bút toán khác nhau ở các thời điểm khác nhau**, tùy chính sách ghi nhận. Ví dụ, lúc nhận hàng có thể phát sinh tồn kho và tài khoản hàng nhận chưa có hóa đơn; khi nhận hóa đơn mới ghi phải trả và xử lý chênh lệch. Không mặc định một đơn mua luôn tạo ngay nghĩa vụ thanh toán hoặc một đơn bán luôn là thời điểm ghi doanh thu.

### 3.2. Định nghĩa sự kiện kế toán trước khi cấu hình

Mỗi sự kiện cần mô tả tối thiểu:

| Thuộc tính | Câu hỏi phải trả lời |
|---|---|
| Event ID / loại sự kiện | Điều gì thực sự làm phát sinh hạch toán: nhận hàng, hóa đơn, nghiệm thu hay thanh toán? |
| Chứng từ và nguồn | ID chứng từ, phiên bản, hệ thống khởi tạo và người có thẩm quyền? |
| Điều kiện ghi nhận | Đã đủ trạng thái phê duyệt/giao nhận/điều kiện hợp đồng chưa? |
| Ngày | Ngày nghiệp vụ, ngày chứng từ, ngày hạch toán và kỳ tài chính khác nhau thế nào? |
| Tiền tệ | Tiền tệ giao dịch, tiền tệ chức năng, tỷ giá và thời điểm quy đổi? |
| Đối tượng kế toán | Pháp nhân, tài khoản, khách hàng/nhà cung cấp, kho, tài sản, cost center, dự án? |
| Giá trị và số lượng | Đơn vị tính, giá, thuế, chiết khấu, giá vốn, làm tròn và đối soát tổng? |
| Tính duy nhất | Sự kiện này có thể gửi lặp không? Cách chống ghi nhận trùng? |
| Sửa/hủy/hoàn | Khi chứng từ thay đổi, có đảo bút toán, bút toán điều chỉnh hoặc chứng từ thay thế? |
| Truy vết | Có liên kết từ nhật ký đến chứng từ, nguồn và lần gửi tích hợp không? |

Bảng mapping nên do **nghiệp vụ + kế toán + IT** cùng duyệt; hệ thống có thể ghi nhận được về mặt kỹ thuật nhưng sai tài khoản, sai chiều báo cáo hoặc sai kỳ.

## 4. Sơ đồ tài khoản và chiều phân tích: xương sống của GL

### 4.1. Cấu trúc dữ liệu hạch toán

Hệ thống ERP thường sử dụng **chart of accounts (CoA, hệ thống tài khoản kế toán)** và các chiều phân tích (dimensions). Một dòng journal có thể mang:

- **Pháp nhân/sổ kế toán:** xác định đơn vị ghi nhận, đồng tiền và chuẩn mực/chính sách hạch toán.
- **Tài khoản GL:** phân loại tài sản, nợ phải trả, vốn chủ, doanh thu, giá vốn, chi phí.
- **Kỳ tài chính và ngày hạch toán:** phục vụ cut-off, mở/khóa kỳ và báo cáo.
- **Cost center / profit center / bộ phận:** phân bổ và đánh giá hiệu quả nội bộ.
- **Dự án, sản phẩm, nhóm khách hàng, kênh hoặc địa điểm:** cung cấp báo cáo quản trị khi có mục đích và quản trị dữ liệu rõ.
- **Đối tác và chứng từ gốc:** truy vết AR/AP, thanh toán, giao nhận và đối soát.
- **Tiền tệ giao dịch và giá trị quy đổi:** phục vụ đa tiền tệ và đánh giá lại khi áp dụng.

Không nên tạo vô hạn chiều phân tích vì mỗi chiều phát sinh chi phí nhập liệu, kiểm soát master data, kiểm thử và chuyển đổi dữ liệu. Chỉ đưa vào khi có người sở hữu, quy tắc điền và mục đích sử dụng rõ ràng.

### 4.2. Mẫu quy tắc ánh xạ

| Sự kiện | Nợ (debit) | Có (credit) | Chiều bắt buộc | Điểm kiểm tra |
|---|---|---|---|---|
| Bán chịu đủ điều kiện ghi nhận | Phải thu | Doanh thu + nghĩa vụ thuế liên quan (nếu áp dụng) | Pháp nhân, khách hàng, kênh, kỳ | Tổng công nợ bằng giá trị hóa đơn hợp lệ; thuế tính đúng. |
| Xuất kho ghi giá vốn | Giá vốn | Hàng tồn kho | Kho, mã hàng/nhóm hàng, pháp nhân | Số lượng và giá theo phương pháp định giá đã duyệt. |
| Nhận hóa đơn mua hàng nhập kho | Tồn kho hoặc tài khoản trung gian + thuế được khấu trừ nếu đủ điều kiện | Phải trả | Pháp nhân, nhà cung cấp, kho, kỳ | Tránh tính hai lần nếu đã ghi nhận ở sự kiện nhận hàng. |
| Thu tiền khách hàng | Tiền gửi | Phải thu | Tài khoản ngân hàng, khách hàng | Sao kê khớp số tiền, mã giao dịch, tỷ giá nếu có. |
| Trích khấu hao | Chi phí khấu hao | Hao mòn lũy kế | Tài sản, cost center, kỳ | Tổng từ sổ tài sản khớp GL. |
| Chi phí dồn tích | Chi phí phù hợp | Khoản phải trả/trích trước | Pháp nhân, cost center, kỳ | Có cơ sở ước tính, chính sách và kế hoạch hoàn nhập/đối chiếu. |

**Nợ/Có không tự động đồng nghĩa tiền vào/tiền ra.** Chúng là hai phía của định khoản kép; tác động tăng/giảm tùy tính chất tài khoản. Với mỗi nghiệp vụ, tổng giá trị Nợ phải bằng tổng giá trị Có trong cùng cơ sở tiền tệ hạch toán, nhưng **cân bằng Nợ–Có không chứng minh định khoản đúng**: vẫn có thể sai kỳ, sai tài khoản hoặc bỏ sót giao dịch.

### 4.3. Kiểm soát master data và mapping

Trước khi chạy nghiệp vụ, cần làm rõ chủ sở hữu và quy tắc cho: tài khoản, khách hàng/nhà cung cấp, mã hàng, kho, đơn vị tính, trung tâm chi phí, pháp nhân, tỷ giá, thuế, nhóm hàng, quy tắc ghi nhận doanh thu/chi phí, danh mục tài sản. Một mã hàng có nhóm tài khoản sai sẽ tạo hàng loạt bút toán cân bằng nhưng vào sai dòng báo cáo.

Đối với mapping cũ–mới khi triển khai ERP, lập danh sách:

1. Mã nguồn, mô tả và phạm vi áp dụng.
2. Mã đích, quy tắc chuyển đổi và trường hợp nhiều-một / một-nhiều.
3. Ngày hiệu lực và tác động đến dữ liệu lịch sử.
4. Ví dụ giao dịch đại diện, kết quả dự kiến và cách kiểm thử.
5. Người đề xuất, người duyệt và nhật ký phiên bản.

Không được tự đổi chính sách hạch toán để thuận tiện cho tích hợp; thay đổi tài khoản, chiều hoặc kỳ cần phê duyệt theo quy trình kế toán và quản trị thay đổi dự án.

## 5. Từ sổ phụ đến sổ cái: ghi nhận, chuyển bút toán và xử lý lỗi

### 5.1. Các trạng thái nghiệp vụ quan trọng

Một chuỗi điển hình có thể là:

**Draft → Validated → Approved → Posted to subledger → Transferred to GL → GL posted → Reconciled → Period closed.**

Không phải phần mềm ERP nào cũng có đầy đủ hoặc đặt tên giống nhau. Nhóm dự án phải lập bản đồ trạng thái thực tế của sản phẩm được chọn, đặc biệt:

- Chứng từ mới lưu nháp khác gì chứng từ đã được phê duyệt?
- Chứng từ được ghi vào sổ phụ đã phản ánh GL ngay hay phải chạy batch chuyển sổ?
- Nhật ký đã gửi đến GL nhưng còn lỗi xác thực tài khoản hoặc kỳ có bị treo không?
- Chứng từ bị hủy sau khi ghi sổ có cần bút toán đảo/điều chỉnh không?
- Có thể truy vết cùng source ID qua lần retry và qua hai kỳ không?

**Không coi “đã đồng bộ thành công” là “đã hạch toán thành công”** nếu API/batch chỉ xác nhận đã nhận thông điệp. Cần kiểm chứng trạng thái hạch toán cuối cùng và số tiền trên GL.

### 5.2. Kiểm tra dữ liệu trước khi posting

| Kiểm soát | Kiểm tra mục đích |
|---|---|
| Tính hợp lệ nguồn | Số chứng từ, trạng thái duyệt, loại giao dịch, nghiệp vụ đủ điều kiện. |
| Trường bắt buộc | Pháp nhân, tài khoản, ngày, kỳ, tiền tệ, số tiền, cost center nếu yêu cầu. |
| Tài khoản và tổ hợp chiều | Tồn tại, hiệu lực, cho phép ghi sổ và tổ hợp chiều không bị cấm. |
| Cân bằng bút toán | Tổng Nợ/Có bằng nhau theo quy tắc tiền tệ và làm tròn. |
| Chống trùng | Khóa theo hệ thống nguồn + loại event + mã giao dịch + phiên bản/ngữ nghĩa sự kiện. |
| Kỳ hạch toán | Kỳ mở, đúng chính sách cut-off, trường hợp lùi kỳ có phê duyệt. |
| Thuế và quy tắc kinh doanh | Mã thuế, đối tượng, căn cứ tính và trạng thái chứng từ đúng chính sách. |
| Khả năng truy vết | Link chứng từ, event ID, batch ID, người xử lý, lý do sửa và ngày giờ. |

### 5.3. Xử lý sai và không làm mất dấu vết

Khi đã ghi sổ, phương án sửa phải theo thiết kế hệ thống và chính sách kiểm soát: **reversal (đảo bút toán), adjusting entry (bút toán điều chỉnh), credit note hoặc chứng từ thay thế**. Không sửa trực tiếp lịch sử GL đã chốt nếu chính sách và cơ chế audit không cho phép.

Ví dụ bút toán sai ghi Nợ chi phí 12 triệu/Có phải trả 12 triệu thay vì Nợ tồn kho 12 triệu/Có phải trả 12 triệu. Phương án điều chỉnh minh họa khi được phép: **Nợ hàng tồn kho 12 triệu/Có chi phí 12 triệu**. Chứng từ điều chỉnh phải dẫn tới chứng từ gốc và giải trình nguyên nhân. Nếu sai là giao dịch chưa đủ điều kiện ghi nhận hoặc kỳ đã khóa thì cần phương án theo chính sách kế toán, không áp dụng máy móc cách trên.

Các lỗi giao diện phải có **exception queue** lưu ID, nguyên nhân, người phụ trách, tuổi lỗi, mức ảnh hưởng và trạng thái xử lý. Khi phát lại, cần bảo đảm idempotency để không tạo bút toán trùng. Theo dõi ba đại lượng riêng: số giao dịch nguồn, số giao dịch nhập sổ phụ và số bút toán đã ghi GL.

## 6. Đối soát: từ chứng từ chi tiết đến số dư đáng tin cậy

### 6.1. Vì sao bảng cân đối phát sinh vẫn có thể sai?

Một trial balance cân bằng chỉ chứng minh **tổng Nợ bằng tổng Có**. Nó không phát hiện đầy đủ:

- Hóa đơn nguồn bị bỏ sót hoàn toàn.
- Một giao dịch được ghi hai lần nhưng mỗi lần vẫn cân bằng.
- Giá vốn/chi phí ghi sai tài khoản hoặc sai kỳ.
- Sổ phụ đã có giao dịch nhưng chưa chuyển thành công vào GL.
- Hai pháp nhân hoặc chi nhánh ghi nhận khác nhau cùng một giao dịch.
- Hạch toán dùng tỷ giá hoặc chiều phân tích không đúng.

Do đó, **đối soát số lượng, giá trị, trạng thái và tính đầy đủ** cần được thực hiện theo luồng nghiệp vụ và nguồn dữ liệu.

### 6.2. Ma trận đối soát thường gặp

| Đối tượng | Nguồn A | Nguồn B | Điều cần khớp/giải thích |
|---|---|---|---|
| Phải thu khách hàng | Chi tiết AR theo hóa đơn/khách hàng | Tài khoản kiểm soát AR trong GL | Số đầu kỳ + phát sinh tăng – thu tiền/giảm trừ = số cuối kỳ; giải thích bút toán lệch. |
| Phải trả nhà cung cấp | Chi tiết AP | Tài khoản kiểm soát AP trong GL | Công nợ theo đối tác, hóa đơn, thanh toán, công nợ chưa xác định. |
| Tồn kho | Số lượng × giá theo kho/lô và sổ chi tiết | GL tồn kho | Phương pháp tính giá, biến động kiểm kê, hàng đang đi đường, chênh lệch cut-off. |
| Tiền gửi | Sao kê ngân hàng | Sổ ngân hàng/GL | Giao dịch chưa ghi sổ, phí, tiền đang chuyển, ngày giá trị, giao dịch trùng. |
| Tài sản | Sổ tài sản chi tiết | GL nguyên giá/hao mòn | Tăng/giảm, khấu hao, thời điểm đưa vào sử dụng và phân bổ. |
| Lương | Bảng lương/phân bổ đã duyệt | GL chi phí/phải trả | Tổng chi trả, khấu trừ, phân bổ cost center và chênh lệch thời điểm. |
| Thuế | Sổ thuế/phân hệ hóa đơn | Tài khoản thuế GL, hồ sơ kê khai nếu áp dụng | Căn cứ tính, thuế suất, kỳ, tình trạng khấu trừ/bù trừ theo quy định. |
| Liên công ty | Phải thu nội bộ bên A | Phải trả nội bộ bên B | Mã đối tác, tiền tệ, kỳ ghi nhận, số tiền và giao dịch đang chuyển. |
| Tích hợp | Giao dịch nguồn và control totals | Sổ phụ/GL đích | Số lượng, tổng giá trị, giao dịch lỗi/chờ, trạng thái và khóa chống trùng. |

### 6.3. Ví dụ công thức đối soát

**Phải thu cuối kỳ = Phải thu đầu kỳ + Hóa đơn ghi tăng + điều chỉnh tăng – Thu tiền – giảm trừ/điều chỉnh giảm**, sau khi quy đổi và phân loại đúng theo phạm vi. Tương tự:

**Tồn kho cuối kỳ = Tồn đầu kỳ + Nhập hợp lệ – Xuất theo giá vốn ± điều chỉnh giá trị/chênh lệch kiểm kê.**

Một chênh lệch có thể đến từ **khác thời điểm chốt** chứ chưa chắc là sai dữ liệu. Khi giải thích cần ghi ngày cut-off, kỳ, trạng thái chờ, mã giao dịch, bằng chứng và người phê duyệt. Không xoá chênh lệch bằng một bút toán “cân số” mà chưa biết nguyên nhân.

## 7. Đóng kỳ kế toán: thứ tự công việc, phụ thuộc và phê duyệt

### 7.1. Lịch đóng kỳ minh họa

Lịch sau chỉ thể hiện một cách tổ chức: D0 là ngày kết thúc kỳ, D+N là ngày làm việc tương đối sau D0. Doanh nghiệp phải phê duyệt lịch riêng theo chính sách kế toán, chuẩn mực, thời hạn báo cáo, quy mô và nguồn lực.

| Mốc minh họa | Công việc | Điều kiện đầu ra |
|---|---|---|
| **Trước D0** | Rà soát đơn hàng, phiếu nhận/xuất, hóa đơn và chứng từ đang treo; thông báo cut-off | Các luồng nghiệp vụ biết kỳ hạch toán và hạn nộp chứng từ. |
| **D+1** | Xác nhận phát sinh sổ phụ, kiểm tra giao dịch đồng bộ chưa vào GL, đối soát doanh thu/mua/kho | Danh sách lỗi và bút toán đang chờ có owner và hạn giải quyết. |
| **D+2** | Dồn tích, phân bổ, khấu hao, đối soát ngân hàng và các tài khoản trọng yếu | Journal hợp lệ được duyệt, sổ phụ–GL khớp hoặc có giải trình. |
| **D+3** | Rà soát công nợ, số dư bất thường, ngoại tệ, thuế và các giao dịch nội bộ nếu có | Các chênh lệch trọng yếu được xử lý theo chính sách. |
| **D+4** | Lập trial balance, báo cáo dự thảo và phân tích biến động | Số liệu nhất quán giữa sổ và các báo cáo, checklist được xác nhận. |
| **D+5** | Phê duyệt cuối kỳ, khóa kỳ theo quyền hạn; phát hành báo cáo | Hồ sơ đóng kỳ, quyết định phê duyệt, phiên bản báo cáo lưu vết. |

Các bước có thể chạy song song nhưng **phụ thuộc trọng yếu phải rõ**. Chẳng hạn chưa hoàn thành định giá kho thì chưa chắc giá vốn chính xác; chưa xử lý bút toán chưa chuyển GL thì trial balance có thể thiếu; chưa đối soát số dư liên công ty thì báo cáo hợp nhất dễ lệch.

### 7.2. Các bút toán cuối kỳ thường cần xem xét

- **Accrual / dồn tích:** chi phí hoặc doanh thu thuộc kỳ nhưng chưa nhận đủ chứng từ theo chính sách.
- **Prepayment / phân bổ trả trước:** chi phí trả trước được phân bổ theo kỳ hưởng lợi.
- **Depreciation / amortization:** khấu hao và phân bổ các khoản đủ điều kiện.
- **Inventory valuation / cost adjustment:** định giá tồn và giá vốn, chênh lệch kiểm kê được phê duyệt.
- **Foreign-currency revaluation:** đánh giá lại các khoản mục tiền tệ khi chính sách áp dụng yêu cầu.
- **Intercompany reconciliation/elimination:** đối chiếu và loại trừ nội bộ ở cấp báo cáo hợp nhất khi phù hợp.
- **Tax and other closing entries:** ghi nhận nghĩa vụ thuế hoặc các khoản điều chỉnh cuối kỳ theo khung kế toán và dữ liệu được xác nhận.

Không phải tất cả khoản mục đều được hạch toán cho mọi doanh nghiệp. **Sự kiện ghi nhận, cách đo và kỳ áp dụng** phải do chính sách kế toán được phê duyệt xác định.

### 7.3. Khóa kỳ và xử lý điều chỉnh sau khóa

Cơ chế kiểm soát thường gồm:

1. Công bố lịch cut-off và nhắc các luồng gửi chứng từ.
2. Rà các journal ở trạng thái nháp, chờ phê duyệt, lỗi chuyển sổ hoặc chưa hạch toán.
3. Hoàn tất đối soát và lưu bằng chứng; vấn đề trọng yếu chưa xử lý phải được đưa đúng cấp.
4. Kế toán chịu trách nhiệm xác nhận kết quả; cấp có thẩm quyền phê duyệt việc khóa kỳ.
5. Khóa kỳ theo cấu hình; chỉ người được ủy quyền có thể mở lại kỳ khi chính sách cho phép.
6. Mọi điều chỉnh sau khóa đi theo quy trình có lý do, chấp thuận và log; đánh giá tác động đến báo cáo đã phát hành.

Một kỳ đã khóa **không tự bảo đảm mọi giao dịch đều đúng**; đó là cổng kiểm soát nhằm hạn chế sửa đổi và bảo toàn số liệu đã được phê duyệt.

## 8. Từ GL đến báo cáo tài chính và báo cáo quản trị

### 8.1. Những lớp đầu ra

| Đầu ra | Mục đích | Lưu ý dữ liệu và điều kiện xác nhận |
|---|---|---|
| **Bảng cân đối phát sinh (trial balance)** | Kiểm tra phát sinh và số dư Nợ/Có theo tài khoản, kỳ, pháp nhân | Cân bằng không chứng minh mọi bút toán đúng; đối soát cần hoàn thành. |
| **Báo cáo kết quả kinh doanh** | Tổng hợp doanh thu, giá vốn, chi phí và kết quả của kỳ | Mapping tài khoản, chiều và cách phân loại phải được phê duyệt. |
| **Bảng cân đối kế toán** | Tình trạng tài sản, nợ phải trả, vốn chủ tại thời điểm báo cáo | Kiểm tra công thức tài sản = nợ phải trả + vốn chủ, phân loại ngắn/dài hạn nếu yêu cầu. |
| **Báo cáo lưu chuyển tiền tệ** | Dòng tiền theo hoạt động kinh doanh, đầu tư, tài trợ | Cách lập trực tiếp/gián tiếp, phân loại tiền và tương đương tiền theo chính sách; không đồng nhất với biến động số dư tài khoản ngân hàng. |
| **Báo cáo quản trị** | Lợi nhuận theo trung tâm, chi nhánh, dự án, sản phẩm; thực hiện so với ngân sách | Dimension và quy tắc phân bổ phải rõ, có giải thích nguồn. |
| **Báo cáo/nhật ký kiểm toán** | Truy vết người xử lý, thay đổi, phê duyệt và chứng từ | Quyền xem, thời gian lưu và khả năng xuất theo chính sách. |
| **Báo cáo hợp nhất (nếu áp dụng)** | Tổng hợp các đơn vị thuộc phạm vi và loại trừ giao dịch nội bộ | Cần kỳ, tỷ giá, mapping và căn cứ điều chỉnh thống nhất. |

**Báo cáo không nên chỉ là phép cộng trực tiếp mọi tài khoản.** Có các quy tắc phân loại, đối chiếu, làm tròn, điều chỉnh, hiển thị số âm/dương, mapping báo cáo và quyền theo pháp nhân. Nếu người dùng chỉnh tay báo cáo cuối cùng, phải lưu dấu vết nguồn, lý do và cách tái lập.

### 8.2. Truy vết một số báo cáo

Khi thấy dòng **Giá vốn hàng bán = 180 triệu đồng** trong báo cáo kết quả kinh doanh, người kiểm tra phải có thể lần theo chuỗi:

**Dòng báo cáo → nhóm tài khoản giá vốn → phát sinh GL → mã journal → giao dịch xuất kho và phương pháp tính giá → chứng từ bán/giao hàng → bản ghi nguồn.**

Tương tự số dư phải thu cuối kỳ trên bảng cân đối kế toán phải đối chiếu được tới **sổ phụ AR và từng đối tác**. Đây là yêu cầu quan trọng cho nghiệm thu ERP, kiểm toán và vận hành hậu triển khai.

### 8.3. Phân quyền đối với thông tin R2R

Quy trình tài chính cần phân tách nhiệm vụ (segregation of duties, SoD): người lập journal có thể khác người duyệt; người thay đổi mapping tài khoản không tự ý phê duyệt thay đổi; người tạo nhà cung cấp không nên có toàn quyền tự tạo, duyệt và thanh toán. Ma trận phân quyền phải xét cả **vai trò, pháp nhân, cost center, quyền sửa sau posting, quyền mở kỳ và quyền xuất dữ liệu nhạy cảm**.

## 9. Ví dụ định lượng xuyên suốt từ giao dịch đến báo cáo

### 9.1. Giả định và số dư đầu kỳ

Doanh nghiệp giả định có một pháp nhân, hạch toán bằng VND. Đơn vị trình bày trong tất cả bảng: **triệu đồng**. Để tập trung vào luồng R2R, giả định thuế trên một số giao dịch là 10%, phần thuế đầu vào đáp ứng điều kiện ghi nhận; chưa thực hiện bù trừ thuế, chưa xét thuế thu nhập doanh nghiệp hoặc phân loại ngắn/dài hạn. Bán hàng được giả định đã đủ điều kiện ghi nhận doanh thu trong kỳ và giá vốn đã xác định đúng. Toàn bộ thu/chi đi qua tài khoản ngân hàng.

Số dư đầu kỳ:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi ngân hàng | 300 | – |
| Phải thu khách hàng | 40 | – |
| Hàng tồn kho | 120 | – |
| Tài sản cố định – nguyên giá | 100 | – |
| Phải trả nhà cung cấp | – | 60 |
| Vốn chủ sở hữu đầu kỳ | – | 500 |
| **Tổng cộng** | **560** | **560** |

Chưa có hao mòn lũy kế và công nợ thuế tại thời điểm đầu kỳ trong bài toán giả định.

### 9.2. Mười sự kiện và bút toán

Tất cả số tiền dưới đây tính theo **triệu đồng**; giao dịch có chứng từ và phê duyệt phù hợp theo giả định bài học.

| ID | Sự kiện nguồn | Bút toán Nợ | Bút toán Có |
|---|---|---|---|
| E01 | Nhập kho vật tư mua chịu: giá chưa thuế 150, thuế 15 | Hàng tồn kho 150; Thuế đầu vào 15 | Phải trả nhà cung cấp 165 |
| E02 | Bán hàng thu ngay qua ngân hàng: giá chưa thuế 100, thuế 10 | Ngân hàng 110 | Doanh thu 100; Thuế đầu ra 10 |
| E03 | Ghi nhận giá vốn lô hàng E02 | Giá vốn 60 | Hàng tồn kho 60 |
| E04 | Bán hàng trả chậm: giá chưa thuế 200, thuế 20 | Phải thu khách hàng 220 | Doanh thu 200; Thuế đầu ra 20 |
| E05 | Ghi nhận giá vốn lô hàng E04 | Giá vốn 120 | Hàng tồn kho 120 |
| E06 | Khách hàng thanh toán nợ qua ngân hàng | Ngân hàng 100 | Phải thu khách hàng 100 |
| E07 | Thanh toán nợ nhà cung cấp | Phải trả nhà cung cấp 80 | Ngân hàng 80 |
| E08 | Chi phí vận hành trả qua ngân hàng: giá chưa thuế 20, thuế đầu vào 2 | Chi phí vận hành 20; Thuế đầu vào 2 | Ngân hàng 22 |
| E09 | Cuối kỳ ghi nhận chi phí dịch vụ đã sử dụng nhưng chưa lập hóa đơn, chưa xét thuế | Chi phí vận hành 8 | Chi phí phải trả/dồn tích 8 |
| E10 | Khấu hao tài sản trong kỳ | Chi phí khấu hao 5 | Hao mòn lũy kế 5 |

Mỗi dòng có tổng Nợ bằng tổng Có. Không nhất thiết mỗi giao dịch tạo hai dòng GL duy nhất: hệ thống thực có thể sinh nhiều dòng chi tiết theo đối tượng, tiền tệ, thuế hoặc chiều phân tích.

### 9.3. Đối soát các sổ phụ

- **Phải thu khách hàng (AR):** 40 đầu kỳ + 220 hóa đơn bán chịu – 100 tiền đã thu = **160** cuối kỳ.
- **Phải trả nhà cung cấp (AP):** 60 đầu kỳ + 165 hóa đơn mua chịu – 80 đã trả = **145** cuối kỳ.
- **Hàng tồn kho:** 120 đầu kỳ + 150 nhập – 60 xuất giá vốn lần 1 – 120 xuất giá vốn lần 2 = **90** cuối kỳ.
- **Ngân hàng:** 300 đầu kỳ + 110 bán thu tiền + 100 thu nợ – 80 thanh toán – 22 chi phí = **408** cuối kỳ.
- **Thuế đầu vào:** 15 + 2 = **17** (ghi ở phía Nợ theo giả định chưa bù trừ).
- **Thuế đầu ra:** 10 + 20 = **30** (ghi ở phía Có theo giả định chưa bù trừ).
- **Tài sản cố định:** nguyên giá 100, hao mòn lũy kế 5, giá trị thuần **95**.

Những phép đối soát này có thể được tự động hóa nếu ERP lưu đầy đủ liên kết nguồn–đích và có mapping nhất quán. Tuy nhiên, **kết quả tính đúng trên giấy** vẫn cần được đối chiếu chứng từ, log và trạng thái khi thực thi ERP.

### 9.4. Bảng cân đối phát sinh cuối kỳ trước kết chuyển

| Tài khoản | Số dư Nợ | Số dư Có |
|---|---:|---:|
| Tiền gửi ngân hàng | 408 | – |
| Phải thu khách hàng | 160 | – |
| Hàng tồn kho | 90 | – |
| Thuế đầu vào | 17 | – |
| Tài sản cố định – nguyên giá | 100 | – |
| Giá vốn | 180 | – |
| Chi phí vận hành | 28 | – |
| Chi phí khấu hao | 5 | – |
| Phải trả nhà cung cấp | – | 145 |
| Thuế đầu ra | – | 30 |
| Chi phí phải trả/dồn tích | – | 8 |
| Hao mòn lũy kế | – | 5 |
| Vốn chủ sở hữu đầu kỳ | – | 500 |
| Doanh thu | – | 300 |
| **Tổng cộng** | **988** | **988** |

Bảng thể hiện số dư cuối kỳ trên các tài khoản tạm thời **trước khi thực hiện bút toán kết chuyển kết quả kinh doanh**. Ở hệ thống thực, thời điểm và cơ chế kết chuyển có thể khác tùy chế độ sổ và sản phẩm ERP.

### 9.5. Báo cáo kết quả kinh doanh đơn giản

| Chỉ tiêu trong kỳ | Giá trị (triệu đồng) |
|---|---:|
| Doanh thu | 300 |
| Giá vốn | (180) |
| **Lãi gộp** | **120** |
| Chi phí vận hành: đã chi 20 + dồn tích 8 | (28) |
| Chi phí khấu hao | (5) |
| **Lợi nhuận giả định trước thuế** | **87** |

Chưa có giao dịch thu nhập/chi phí tài chính, các khoản khác và thuế thu nhập trong ví dụ. Nếu hệ thống có thêm các khoản ấy, phải ghi nhận và trình bày theo chính sách kế toán áp dụng.

### 9.6. Bảng cân đối kế toán giản lược cuối kỳ

| Tài sản | Giá trị | Nợ phải trả và vốn chủ | Giá trị |
|---|---:|---|---:|
| Tiền gửi ngân hàng | 408 | Phải trả nhà cung cấp | 145 |
| Phải thu khách hàng | 160 | Thuế đầu ra chưa bù trừ | 30 |
| Hàng tồn kho | 90 | Chi phí dồn tích phải trả | 8 |
| Thuế đầu vào chưa bù trừ | 17 | Vốn chủ đầu kỳ | 500 |
| Tài sản cố định thuần (100 – 5) | 95 | Lợi nhuận kỳ này (chưa kết chuyển) | 87 |
| **Tổng tài sản** | **770** | **Tổng nợ phải trả + vốn chủ** | **770** |

Đối chiếu: **770 = (145 + 30 + 8) + (500 + 87) = 183 + 587**. Trong thực tế, việc bù trừ/trình bày thuế, kết chuyển lợi nhuận và phân loại tài sản/nợ phải trả phải dựa trên quy định và chính sách tương ứng; bảng chỉ minh họa cách đối chiếu logic dòng dữ liệu.

### 9.7. Ba kiểm tra định lượng quan trọng

1. **Tính cân đối:** tổng Nợ/Có trên trial balance đều là 988; đồng thời tài sản 770 bằng tổng nợ và vốn chủ 770.
2. **Tính đầy đủ:** 10 sự kiện nguồn đã được đối chiếu với journal/sổ phụ và GL, không chỉ nhìn trạng thái batch “success”.
3. **Tính đúng bản chất:** 87 triệu là lợi nhuận theo các giả định, **khác với tăng số dư ngân hàng 108 triệu** (408 – 300) vì có bán chịu, mua chịu, biến động hàng tồn kho, dồn tích và khấu hao.

Đây chính là lý do không thể sử dụng số dư ngân hàng để suy trực tiếp doanh thu hay lợi nhuận.

## 10. Kiểm soát rủi ro và ngoại lệ R2R tại các điểm bàn giao

| Rủi ro | Ví dụ | Dấu hiệu phát hiện | Kiểm soát và hướng xử lý |
|---|---|---|---|
| Thiếu giao dịch | Hóa đơn có ở phân hệ nhưng chưa chuyển GL | Số lượng/tổng giá trị nguồn lệch đích | Reconcile theo ID, kiểm tra queue, phát lại có kiểm soát. |
| Hạch toán trùng | Gửi lại hóa đơn vì timeout, tạo journal lần hai | Hai journal trùng source event | Idempotency, kiểm tra unique business key, xử lý đảo nếu đã ghi. |
| Sai kỳ | Hàng giao ở kỳ trước nhưng hóa đơn đến kỳ sau | Ngày nghiệp vụ và ngày posting khác, cut-off exception | Quy tắc ghi nhận/cut-off, accrual, phê duyệt điều chỉnh. |
| Sai tài khoản/chiều | Mã hàng map nhầm nhóm tồn kho hoặc cost center | Báo cáo biến động bất thường, số phụ không khớp nhóm GL | Kiểm duyệt master data, mapping, test case theo nhóm. |
| Sai tỷ giá | Giao dịch ngoại tệ không dùng tỷ giá theo chính sách | Chênh lệch giữa sổ phụ và GL | Khóa nguồn tỷ giá, kiểm tra conversion và đánh giá lại nếu áp dụng. |
| Thao tác vượt quyền | Người lập tự duyệt journal trọng yếu hoặc mở lại kỳ | Log phê duyệt, ma trận SoD | Phân tách vai trò, phê duyệt độc lập, cảnh báo và rà đặc quyền. |
| Công nợ chưa đối soát | Có giao dịch thanh toán nhưng chưa cấn trừ hóa đơn | AR/AP aging bất thường | Đối chiếu mã tham chiếu, reconcile và xử lý khoản treo. |
| Báo cáo không tái lập được | Số đã xuất khác dashboard hiện tại | Không có snapshot/kỳ/phiên bản quy tắc | Lưu kỳ chốt, logic mapping, dấu vết chỉnh sửa và phê duyệt. |
| Mất dữ liệu khi chuyển hệ thống | Số dư mở đầu GL không bằng sổ phụ chuyển đổi | Chênh lệch đầu kỳ theo tài khoản/đối tượng | Mock migration, đối soát nguồn–đích, ký xác nhận trước go-live. |

Một lỗi nghiêm trọng về dữ liệu tài chính, phân quyền hoặc cân đối phải được xử lý theo **ngưỡng kiểm soát và cơ chế vượt cấp của dự án**. Không chờ báo cáo tuần khi lỗi có khả năng chặn khóa sổ, go-live hoặc gây sai báo cáo.

## 11. Thiết kế và kiểm thử R2R trong dự án ERP_IMPLEMENTATION

### 11.1. Đầu ra của khảo sát fit–gap

Khi khảo sát **as-is**, nhóm ERP cần ghi:

- Quy trình đóng kỳ hiện tại, lịch công việc, điểm chốt và cách phê duyệt.
- Danh sách hệ thống nguồn, chứng từ và phân hệ, cơ chế trao đổi dữ liệu.
- CoA và chiều phân tích, mapping, chính sách tỷ giá, thuế, giá vốn, khấu hao, dồn tích.
- Những journal đang nhập tay, file Excel ngoài hệ thống và điểm phụ thuộc cá nhân.
- Danh mục đối soát giữa AP/AR/kho/ngân hàng/tài sản và GL; cách lưu bằng chứng.
- Quyền lập, duyệt, posting, đảo, chỉnh sửa cấu hình, mở khóa kỳ và xem báo cáo.
- Các báo cáo bắt buộc và quản trị, công thức, thời điểm chốt, nguồn số liệu.
- Các trường hợp ngoại lệ: chứng từ đến muộn, trả hàng, hủy, mất kết nối, dữ liệu sai, chênh lệch tỷ giá, khác kỳ.

Tại **fit–gap**, so sánh yêu cầu đó với năng lực ERP tiêu chuẩn, cấu hình, mở rộng hoặc tích hợp, sau đó nêu tác động đến quy trình, kiểm soát, công sức triển khai, test và khả năng nâng cấp. Không nên bỏ qua workflow phê duyệt chỉ vì phần mềm tự động tạo journal.

### 11.2. Tổ hợp test case SIT/UAT tối thiểu

| Mã ví dụ | Bài thử | Kết quả cần xác minh |
|---|---|---|
| R2R-T01 | Bán chịu đủ điều kiện ghi nhận, thu tiền một phần | AR chi tiết và GL khớp; doanh thu, thuế, số dư công nợ đúng. |
| R2R-T02 | Nhập kho, nhận hóa đơn lệch giá, thanh toán | Kiểm soát đối chiếu; AP, tồn/chi phí và GL đúng theo quy tắc được duyệt. |
| R2R-T03 | Xuất kho, hoàn trả một phần, điều chỉnh giá vốn | Số lượng và giá trị kho khớp sổ phụ/GL, không hạch toán hai lần. |
| R2R-T04 | Retry thông điệp tích hợp, gửi trùng, timeout | Không mất/trùng journal; queue lỗi và log truy vết hoạt động. |
| R2R-T05 | Cố posting vào kỳ đóng hoặc tài khoản không hợp lệ | Hệ thống chặn/định tuyến xử lý theo quyền; có thông điệp lỗi và vết kiểm toán. |
| R2R-T06 | Lập journal cuối kỳ, phê duyệt, đảo kỳ sau | Quy tắc kỳ, người duyệt, dấu vết nguồn và bút toán hoàn nhập đúng. |
| R2R-T07 | Khấu hao và đối soát sổ tài sản–GL | Tổng giá trị và chi phí đúng theo kế hoạch khấu hao được phê duyệt. |
| R2R-T08 | Chạy closing checklist, trial balance và báo cáo | Đối soát đạt, số đã chốt tái hiện được, báo cáo theo mapping đúng. |
| R2R-T09 | Phân quyền: một người cố tự duyệt bút toán của mình | Quyền bị chặn theo ma trận SoD được phê duyệt, audit có đủ thông tin. |
| R2R-T10 | Cutover số dư đầu kỳ và giao dịch mở | Tổng GL, AR/AP theo đối tượng, tồn kho, tài sản và ngân hàng đối soát được. |

Các test phải dùng **dữ liệu đủ đa dạng và có oracle/expected results**: pháp nhân, tiền tệ, chi nhánh, kho, kỳ, số hóa đơn và trạng thái khác nhau. Đối với giao dịch nhạy cảm, tổ chức phải dùng bộ dữ liệu kiểm thử đã được cho phép hoặc dữ liệu ẩn danh, không sao chép dữ liệu sản xuất tùy tiện.

### 11.3. Dữ liệu chuyển đổi và đối soát đầu kỳ

R2R là một trong những luồng quyết định cutover ERP. Đối tượng thường cần lập kế hoạch chuyển:

| Nhóm dữ liệu | Phạm vi thường cân nhắc | Đối soát bắt buộc trước go-live |
|---|---|---|
| CoA và chiều phân tích | Tài khoản, cost center, pháp nhân, nhóm tài sản/kho | Mapping hiệu lực, không thiếu mã có giao dịch. |
| GL opening balances | Số dư theo tài khoản và chiều/kỳ tại cut-off | Tổng Nợ/Có, kiểm tra theo tài khoản/pháp nhân. |
| AR/AP open items | Hóa đơn, khoản ứng trước, dư nợ chi tiết, thanh toán chưa cấn trừ | Tổng chi tiết theo khách hàng/nhà cung cấp khớp tài khoản kiểm soát. |
| Inventory balances | Mã hàng, kho, lô nếu có, số lượng và giá trị | Số lượng thực tế/nguồn và giá trị kho khớp số GL liên quan. |
| Fixed assets | Danh mục, nguyên giá, hao mòn, giá trị còn lại | Sổ tài sản khớp các tài khoản nguyên giá/hao mòn trên GL. |
| Dữ liệu đối soát khác | Ngân hàng, công nợ nội bộ, kỳ chuyển tiếp, các khoản treo | Có biên bản, người chấp thuận sai lệch theo chính sách và kế hoạch xử lý. |

**Tránh hạch toán hai lần khi chuyển đổi:** nếu đưa vào hệ thống mới cả số dư GL tổng hợp của AR/AP và từng open item để chúng tự tạo lại số dư, có nguy cơ cộng trùng. Thiết kế cutover phải nói rõ **nguồn nào cấp số dư GL**, **sổ phụ nào sinh bút toán** và quy trình đối soát bảo đảm số cuối cùng đúng. Không tùy tiện nhập số dư có lẻ để cân báo cáo.

### 11.4. Điều kiện sẵn sàng vận hành

Trước khi nghiệm thu/go-live, xác nhận: cấu hình kỳ và CoA, mapping, tích hợp, phê duyệt và phân quyền, số dư mở đầu, lỗi journal còn tồn, runbook đóng kỳ, báo cáo trọng yếu, sao lưu/khôi phục, người trực hỗ trợ và quy trình xử lý trường hợp cut-off. **Quyết định go/no-go** phải dựa trên điều kiện đã được duyệt, không chỉ dựa vào tổng tỷ lệ testcase đã chạy.

## 12. Đo chất lượng R2R sau triển khai

| Chỉ số | Cách hiểu đúng | Cảnh báo khi đo |
|---|---|---|
| Số ngày làm việc đóng kỳ | Từ ngày kết thúc kỳ đến khi phê duyệt số liệu | Không rút ngắn bằng cách bỏ kiểm soát. |
| Tỷ lệ journal tự động | Bút toán hệ thống sinh/tổng bút toán theo định nghĩa | Journal tự động vẫn có thể sai mapping. |
| Tỷ lệ journal lỗi/chờ | Số journal không được post đúng hạn theo trạng thái | Cần tính tuổi lỗi và tác động, không chỉ số lượng. |
| Chênh lệch sổ phụ–GL | Giá trị và số lượng sai khác chưa giải thích theo đối tượng | Cần thống nhất mốc chốt và đơn vị. |
| Số điều chỉnh sau khóa | Phát sinh chỉnh kỳ đã phê duyệt sau khi chốt | Phân tích nguyên nhân và mức trọng yếu, tránh đo phạt khiến người dùng che giấu lỗi. |
| Tỷ lệ báo cáo tái lập được | Báo cáo có thể dựng lại từ snapshot và quy tắc đúng phiên bản | Phân biệt báo cáo nháp và bản phát hành có chữ ký. |
| Tỷ lệ đối soát đúng hạn | Hạng mục được kiểm tra/đóng theo lịch và chứng cứ | “Đã tick checklist” chưa chắc đối soát đạt. |
| Số vi phạm quyền/SoD | Trường hợp cấp hoặc dùng quyền vượt chính sách | Cần nguồn log, phân loại sự cố và cơ chế xử lý. |

Trong giai đoạn hypercare, nhóm kế toán, tích hợp, dữ liệu và vận hành cần cùng giám sát những chỉ số này ở kỳ đóng đầu tiên. Duy trì chủ sở hữu rõ ràng cho lỗi sổ phụ–GL và danh mục mở nhằm tránh sự cố nằm giữa hai nhóm.

## 13. Bài tập thực hành độc lập

**Tình huống giả định:** một pháp nhân có số dư đầu kỳ (đơn vị **triệu đồng**): ngân hàng 100, phải thu 20, tồn kho 50, phải trả 30 và vốn chủ sở hữu 140. Không có số dư đầu kỳ khác. Trong kỳ có các nghiệp vụ sau:

1. Mua hàng nhập kho trả chậm: giá chưa thuế 40, thuế đầu vào 4; ghi phải trả 44.
2. Bán hàng trả chậm: giá chưa thuế 60, thuế đầu ra 6; lập phải thu 66.
3. Ghi giá vốn hàng đã bán: 35.
4. Thu công nợ khách hàng qua ngân hàng: 20.
5. Trả nhà cung cấp qua ngân hàng: 30.
6. Thanh toán chi phí hoạt động qua ngân hàng: giá chưa thuế 10, thuế đầu vào 1.
7. Cuối kỳ dồn tích chi phí dịch vụ 5, chưa thanh toán và chưa xét thuế.

Giả định nghiệp vụ và thuế đều đủ điều kiện ghi nhận theo quy tắc bài học; chưa bù trừ thuế, chưa xét thuế thu nhập và các bút toán kết chuyển.

**Yêu cầu:**

1. Ghi định khoản Nợ/Có cho cả bảy nghiệp vụ.
2. Tính số dư cuối kỳ của ngân hàng, AR, AP, hàng tồn kho, thuế đầu vào, thuế đầu ra và chi phí phải trả.
3. Lập kết quả kinh doanh giản lược và xác nhận **tài sản = nợ phải trả + vốn chủ**.
4. Nêu ít nhất ba bước đối soát/bằng chứng cần có trước khi chấp nhận báo cáo kỳ này.

### 13.1. Hướng dẫn tự đối chiếu

**Định khoản (triệu đồng):**

| Sự kiện | Nợ | Có |
|---|---|---|
| 1 | Hàng tồn kho 40; Thuế đầu vào 4 | Phải trả 44 |
| 2 | Phải thu 66 | Doanh thu 60; Thuế đầu ra 6 |
| 3 | Giá vốn 35 | Hàng tồn kho 35 |
| 4 | Ngân hàng 20 | Phải thu 20 |
| 5 | Phải trả 30 | Ngân hàng 30 |
| 6 | Chi phí hoạt động 10; Thuế đầu vào 1 | Ngân hàng 11 |
| 7 | Chi phí hoạt động 5 | Chi phí phải trả/dồn tích 5 |

**Số dư cuối kỳ:** ngân hàng **79** (=100+20–30–11); phải thu **66** (=20+66–20); phải trả **44** (=30+44–30); tồn kho **55** (=50+40–35); thuế đầu vào **5**; thuế đầu ra **6**; chi phí phải trả **5**.

**Kết quả kinh doanh:** doanh thu 60 – giá vốn 35 – chi phí hoạt động (10+5) = **lợi nhuận 10**.

**Đối chiếu tài sản và nguồn vốn:** ngân hàng 79 + phải thu 66 + tồn kho 55 + thuế đầu vào 5 = **205** tài sản. Nợ phải trả 44+6+5 = **55**, vốn chủ 140+10 = **150**, nên **205 = 55+150**.

**Bằng chứng để kiểm tra:** (i) hóa đơn/phiếu nhập/xuất và log mapping sang GL; (ii) công nợ theo đối tác so với tài khoản kiểm soát AR/AP; (iii) sao kê ngân hàng và sổ ngân hàng; (iv) sổ kho và giá vốn; (v) hồ sơ dồn tích, người duyệt và lịch xử lý khi nhận hóa đơn. Chỉ khi số liệu nguồn, sổ phụ, GL và báo cáo khớp trong cùng kỳ mới có cơ sở xác nhận kết quả.

## 14. Những lỗi triển khai R2R thường gặp

| Cách làm sai | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ demo màn hình sổ cái, bỏ qua chứng từ nguồn | Không phát hiện vấn đề tích hợp, hạch toán sai sự kiện | Kiểm thử từ giao dịch nghiệp vụ qua sổ phụ tới GL/báo cáo. |
| Cân trial balance là coi như hoàn tất | Có thể thiếu/trùng chứng từ hoặc sai tài khoản/kỳ | Đối soát nguồn–sổ phụ–GL, kiểm tra biến động và dữ liệu chi tiết. |
| Mapping tài khoản bằng tên trường tương tự | Sai nhóm tài khoản, chiều, pháp nhân | Duyệt mapping theo nghiệp vụ và kiểm thử giao dịch ngoại lệ. |
| Không phân biệt ngày chứng từ và ngày hạch toán | Sai cut-off và kỳ báo cáo | Định nghĩa trường ngày, xử lý chứng từ đến muộn và kỳ đóng. |
| Cho phép chỉnh sửa journal đã duyệt không để lại vết | Khó kiểm toán, phát sinh sai lệch giữa kỳ | Reversal/adjustment có kiểm soát, log và phê duyệt. |
| Chỉ kiểm tra API trả thành công | Batch báo thành công nhưng sổ cái không có số | Xác nhận trạng thái post, đối soát ID/số lượng/giá trị nguồn–đích. |
| Bỏ qua truy vết các khoản báo cáo | Không giải thích được số tổng hợp | Dùng đường dẫn từ KPI → tài khoản → journal → chứng từ. |
| Cutover nhập cả số dư tổng và open item trùng cách hạch toán | Tăng kép số dư AR/AP hoặc tồn kho | Thiết kế nguồn bút toán mở đầu và đối soát từng sổ phụ. |
| Thiếu owner cho lỗi giữa phân hệ và GL | Lỗi treo qua nhiều kỳ | Exception queue có người xử lý, hạn, ảnh hưởng và cơ chế vượt cấp. |
| Lấy cùng phân quyền cho người lập và người duyệt | Vi phạm SoD và tăng nguy cơ gian lận | Ma trận vai trò, thử âm tính quyền, rà đặc quyền định kỳ. |

## 15. Checklist trước khi nghiệm thu luồng record-to-report

- [ ] Tất cả sự kiện kế toán quan trọng có nguồn, điều kiện ghi nhận, trạng thái, tài khoản và chiều phân tích đã được xác nhận.
- [ ] Cùng một event không thể tạo bút toán trùng khi retry; lỗi tích hợp có log, cảnh báo và cách phát lại.
- [ ] Chứng từ nguồn và sổ phụ truy vết được đến journal và GL theo ID, kỳ, pháp nhân, tiền tệ.
- [ ] Cấu hình CoA, chiều, mapping thuế/giá vốn/chi phí/định giá/khấu hao theo chính sách được duyệt.
- [ ] Kiểm thử các trường hợp thường và ngoại lệ, giao dịch đến muộn, hủy, trả, sửa sai, nhiều kỳ và đa đơn vị nếu áp dụng.
- [ ] Đối soát AR, AP, ngân hàng, tồn kho, tài sản, thuế và nội bộ theo đúng phạm vi.
- [ ] Journal tự động và thủ công có người chịu trách nhiệm, phê duyệt, lịch sử, cơ chế đảo/điều chỉnh.
- [ ] Kỳ được kiểm soát mở/đóng, lịch cut-off và quyền mở lại được cấu hình, kiểm thử.
- [ ] Bảng cân đối phát sinh và báo cáo tài chính/quản trị dùng mapping có phiên bản và có thể tái lập.
- [ ] Migration số dư đầu kỳ và các open item đã được đối soát để tránh hạch toán trùng.
- [ ] Quyền theo vai trò, pháp nhân, SoD, quyền truy xuất và nhật ký kiểm toán đã được kiểm tra.
- [ ] Kế hoạch close, runbook, hỗ trợ vận hành và phương án xử lý sự cố kỳ đầu được bàn giao.
- [ ] Người có thẩm quyền ký xác nhận tiêu chí UAT và điều kiện go/no-go đối với R2R.

**Ghi nhớ:** một quy trình R2R tốt biến số liệu từ **giao dịch nguồn → sổ phụ → sổ cái → đối soát → báo cáo** thành chuỗi có thể truy vết và kiểm chứng. Chất lượng R2R không nằm ở việc GL chỉ “cân” về toán học, mà ở tính đầy đủ của giao dịch, bản chất hạch toán, kỳ đúng, phân quyền, đối soát và khả năng giải thích từng con số khi doanh nghiệp khóa sổ và vận hành ERP.
