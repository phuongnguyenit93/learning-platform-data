# Thử tạo đơn mới và xử lý lượng còn mở trên đơn cũ khi nhà cung cấp bị khóa mua tại một tổ chức

## 1. Mục tiêu và kết quả cần đạt

Một nhà cung cấp bị khóa mua tại một tổ chức mua hàng có thể vẫn còn đơn đang giao dở, hóa đơn đã hạch toán và nghĩa vụ thanh toán chưa hoàn tất. Người phụ trách SAP Functional phải xác định đúng hoạt động cần dừng, phạm vi cần khóa và chứng từ cần tiếp tục xử lý. Chỉ nhìn thấy chữ “Blocked” trên hồ sơ nhà cung cấp chưa đủ để kết luận hệ thống đã thực hiện đúng chính sách nghiệp vụ.

Bài này sử dụng tình huống thương mại TM-08 để kiểm chứng hai yêu cầu cùng lúc: dừng cam kết mua mới từ NCC-08 tại M01 sau HOLD-08, và xử lý có phê duyệt 40 EA còn mở trên PO-08. Hóa đơn hợp lệ vẫn phải được ghi nhận; quyền thanh toán được kiểm soát bằng một cơ chế độc lập.

Sau khi hoàn thành, người học có thể:

- Xác định đúng nhà cung cấp, Business Partner và tổ chức mua hàng cần khóa, kể cả khi mã nghiệp vụ khác khóa kỹ thuật trong hệ thống thực hành.
- Phân biệt khóa mua theo tổ chức với khóa mua trung tâm, khóa hạch toán, khóa thanh toán và khóa chất lượng.
- Kiểm thử việc tạo PO mới bằng tài khoản người mua và bằng các kênh tích hợp đang được sử dụng.
- Đối chiếu PO cũ theo từng dòng, lịch giao và lịch sử nhận hàng để xác nhận lượng còn mở thực sự.
- Lập ngoại lệ chỉ dành cho phần nghĩa vụ cũ được duyệt; nhận biết việc tăng số lượng hoặc thêm dòng là phát sinh cam kết mới.
- Nhận tiếp và ghi hóa đơn cho 40 EA đúng tham chiếu, đối chiếu tồn kho, GR/IR và công nợ mà không gỡ nhầm khóa thanh toán.
- Tạo bộ bằng chứng đủ để người khác tái hiện kết quả kiểm thử và quyết định đưa kiểm soát vào vận hành.

Các mã PR-08, PO-08, GR-81, GR-82, IV-81, IV-82 và HOLD-08 là nhãn tham chiếu của tình huống. Khi thực hành, phải ghi cả số chứng từ thật do hệ thống cấp; không ép bộ đánh số SAP tạo đúng những nhãn này. Đây là hướng dẫn thực hành trong môi trường đào tạo hoặc kiểm thử, không phải biên bản xác nhận đã thực thi trên một hệ thống SAP cụ thể.

## 2. Tình huống TM-08 và ranh giới của bài

### 2.1. Dữ liệu nghiệp vụ dùng xuyên suốt

Tất cả ngày trong tình huống thuộc tháng 06/2026, theo giờ Việt Nam. Tiền tệ là VND; thuế, chiết khấu và chênh lệch tỷ giá bằng 0. Tồn kho, phải thu và phải trả đầu kỳ bằng 0.

| Đối tượng | Dữ liệu của tình huống | Ý nghĩa khi kiểm thử |
|---|---|---|
| Công ty | TM01 | Nhãn công ty; xác nhận company code kỹ thuật trước khi thao tác |
| Kho | K01 | Nhãn kho; xác nhận plant, storage location và các cấp kho liên quan |
| Tổ chức mua hàng | M01 | Phạm vi mua mới cần bị khóa trong bài |
| Vật tư | HH-08 | Hàng thương mại, đơn vị EA |
| Nhà cung cấp | NCC-08 | Hồ sơ đang có PO giao dở |
| Đăng ký mẫu | DK08 | Dùng để đối chiếu danh tính; không phải dữ liệu đăng ký thực |
| Tài khoản mẫu | TK08 | Tài khoản cũ đã được xác minh trong bộ dữ liệu |
| Nhu cầu mua đã duyệt | PR-08: 100 EA, duyệt 01/06 | Căn cứ cho cam kết mua ban đầu |
| Đơn mua | PO-08: 100 EA × 100.000 = 10.000.000 | Tạo ngày 02/06, có hai đợt giao |
| Kỳ giao | Đợt đầu 04/06, đợt sau 06/06 | Dùng đối chiếu tiến độ và phần còn mở |
| Quyết định tạm dừng | HOLD-08 ngày 05/06 | Dừng mua mới do yêu cầu thay đổi tài khoản ngân hàng |

NCC-08 được phép cung ứng HH-08 cho M01 đến 30/06. Điều kiện này không vô hiệu hóa HOLD-08: thời hạn đủ điều kiện cung ứng và quyết định đình chỉ mua mới là hai kiểm soát khác nhau. Người mua không được dùng việc “hồ sơ vẫn còn hạn” làm lý do tiếp tục phát hành đơn mới.

Hồ sơ đề nghị NCC-88 có cùng DK08 nhưng khác thông tin ngân hàng. Hồ sơ này cần được xác minh trước khi cấp mã nhà cung cấp; chưa đủ căn cứ để coi đó là nguồn thay thế độc lập. Không tạo hoặc sử dụng NCC-88 nhằm tiếp tục mua từ cùng một bên đang chịu HOLD-08.

### 2.2. Chuỗi sự kiện chính

| Mốc | Sự kiện | Trạng thái cần bảo toàn |
|---|---|---|
| 01/06 | PR-08 được duyệt cho 100 EA | Nhu cầu hợp lệ 100 EA |
| 02/06 | Tạo PO-08 cho NCC-08, tổng 100 EA | Cam kết mua 10.000.000 |
| 04/06 | GR-81 nhận 60 EA; IV-81 đúng 6.000.000 được chấp nhận, chưa trả | Còn mở 40 EA; công nợ 6.000.000 |
| 05/06 | HOLD-08 dừng mua mới tại M01 vì yêu cầu đổi tài khoản ngân hàng | Dừng đơn mới; giữ lịch sử PO và nghĩa vụ đã phát sinh |
| Trước 07/06 | Người mua thử đặt thêm 10 EA từ NCC-08 tại M01 | Phải chặn tạo cam kết mới |
| Sau quyết định ngoại lệ | Trưởng mua hàng duyệt nhận tiếp đúng phần còn lại của PO-08 | Ngoại lệ có phạm vi 40 EA trên đơn cũ |
| 07/06 | GR-82 nhận 40 EA; IV-82 đúng 4.000.000 được chấp nhận | Tổng nhận 100 EA, còn mở 0, tổng hóa đơn 10.000.000 |
| Đến khi xác minh độc lập | Kế toán giữ thanh toán nhà cung cấp | Không thanh toán chỉ vì đã cho nhận tiếp hàng |
| 16/06 | Kiểm soát viên xác minh qua đầu mối đăng ký; bác bỏ thay đổi tài khoản | Dùng tài khoản cũ đã xác minh; xử lý quyền thanh toán theo phê duyệt riêng |

Phê duyệt nhận tiếp không đồng nghĩa phê duyệt đơn mới, duyệt thay tài khoản ngân hàng hoặc cho phép thanh toán. Mỗi quyết định phải nêu rõ đối tượng, người chịu trách nhiệm, thời điểm hiệu lực và phạm vi được phép.

### 2.3. Các con số gốc cần nhớ

Ngay sau GR-81 và IV-81, trước khi kiểm thử HOLD-08:

- Số lượng đặt: 100 EA.
- Số lượng nhận hợp lệ lũy kế: 60 EA.
- Lượng còn mở theo giả định chưa có trả hàng hoặc đảo chứng từ: 100 − 60 = 40 EA.
- Giá trị phần chưa nhận theo đơn giá của bài: 40 × 100.000 = 4.000.000.
- Tổng hóa đơn hợp lệ đã ghi nhận: 6.000.000.
- Phải trả NCC-08 chưa thanh toán: 6.000.000.

Sau GR-82 và IV-82, trước thanh toán:

- Số lượng đặt vẫn là 100 EA; không tăng thành 110 EA.
- Tổng nhận hợp lệ: 60 + 40 = 100 EA.
- Lượng còn mở: 100 − 100 = 0 EA.
- Tổng hóa đơn: 6.000.000 + 4.000.000 = 10.000.000.
- Phải trả NCC-08: 10.000.000 nếu chưa có thanh toán hoặc bù trừ nào khác.

Giá trị 4.000.000 của lượng chưa nhận là giá trị cam kết còn lại trong phép tính bài tập, không phải khoản phải trả đã được hạch toán ở mốc 05/06. Khóa mua không tự biến 40 EA chưa nhận thành công nợ; khóa thanh toán cũng không xóa 6.000.000 đã hạch toán.

## 3. Hiểu đúng loại khóa và cấp tổ chức

### 3.1. Khóa phải được mô tả bằng một câu nghiệp vụ có thể kiểm thử

Câu yêu cầu của HOLD-08 là:

> Từ thời điểm HOLD-08 có hiệu lực, không được phát sinh cam kết mua mới cho NCC-08 tại M01. PO-08 đã có 40 EA còn mở phải được giữ lại để quyết định xử lý; chỉ được nhận tiếp phần này sau phê duyệt của trưởng mua hàng. Công nợ đã ghi nhận được bảo toàn và bị giữ thanh toán bằng kiểm soát riêng.

Từ câu này, có thể xây dựng ba tiêu chí độc lập:

1. PO mới 10 EA không được lưu thành đơn có hiệu lực hoặc phát hành cho NCC-08 tại M01.
2. PO-08 vẫn tra cứu được, có lịch sử 60 EA và lượng còn lại 40 EA đúng thực tế.
3. Quyền nhận tiếp 40 EA không kéo theo quyền tạo đơn mới hoặc gỡ giữ thanh toán.

Nếu chỉ viết “khóa NCC-08”, người cấu hình có thể chọn sai cấp, sai loại khóa hoặc khóa rộng hơn nhu cầu. Nếu chỉ viết “nhận hết PO cũ”, người vận hành có thể hiểu rằng mọi PO cũ hoặc mọi số lượng phát sinh về sau đều được phép.

### 3.2. Phân biệt các kiểm soát thường gặp

| Kiểm soát | Câu hỏi nghiệp vụ chính | Cách dùng trong TM-08 |
|---|---|---|
| Khóa mua tại một purchasing organization | NCC này có được phát sinh giao dịch mua trong tổ chức cụ thể không? | Phạm vi cần kiểm chứng là NCC-08 × M01 |
| Khóa mua trung tâm | Có cần dừng mua ở toàn bộ phạm vi mà khóa trung tâm tác động không? | Không tự mở rộng HOLD-08 thành khóa mọi tổ chức |
| Khóa hạch toán | Có được ghi bút toán vào tài khoản nhà cung cấp trong phạm vi bị khóa không? | Không dùng thay khóa mua khi hóa đơn hợp lệ vẫn cần được ghi nhận |
| Khóa thanh toán cấp tài khoản nhà cung cấp | Có được đưa các khoản phải trả của tài khoản vào quy trình thanh toán không? | Kế toán giữ độc lập trong thời gian xác minh |
| Khóa thanh toán cấp khoản mục | Khoản phải trả cụ thể có được thanh toán không? | Dùng trong nhánh đối chứng IV-81 và IV-82 |
| Khóa chất lượng hoặc Q-info record | Một chức năng cung ứng có bị dừng vì điều kiện chất lượng không? | Cần kiểm tra nếu hệ thống có QM; không gán HOLD-08 thành lỗi chất lượng |
| Cờ xóa hoặc quy trình ngừng sử dụng | Hồ sơ có được đánh dấu để ngừng dùng hoặc xử lý vòng đời không? | Không dùng để xóa nghĩa vụ đang còn trên PO-08 |

Trong mô hình API chính thức của SAP, dữ liệu Supplier Purchasing Organization có thuộc tính PurchasingIsBlockedForSupplier; cấp tổ chức mua hàng phải được nhận diện cùng nhà cung cấp. Đó là căn cứ để tìm đúng dữ liệu cần đọc, không phải bảo đảm rằng mọi kênh giao dịch đều đã được kiểm soát đúng. Xem [SAP Help — Supplier Purchasing Organization](https://help.sap.com/docs/SAP_S4HANA_CLOUD/3c916ef10fc240c9afc594b346ffaf77/05db3c5876ac9144e10000000a4450e5.html).

SAP cũng tách vai trò nhà cung cấp phục vụ mua hàng và tài chính trong Business Partner, thường gặp dưới FLVN01 và FLVN00. Cần chọn đúng vai trò và cấp dữ liệu trong ứng dụng thực tế trước khi sửa trạng thái. Tên màn hình và quyền truy cập phụ thuộc sản phẩm, phiên bản và ứng dụng triển khai. Tham khảo [SAP Help — Manage Business Partner Master Data](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/74b0b157c81944ffaac6ebc07245b9dc/e28f3bd8baff43b7a63287cf47ea5f60.html).

### 3.3. Vì sao không suy luận hành vi chỉ từ tên cờ khóa?

Bản xem trước KBA 1900006 của SAP ghi nhận tình huống vẫn tạo được PO qua ME21N cho vendor/BP bị khóa hoặc có cờ xóa. Phần giải pháp đầy đủ yêu cầu đăng nhập. Bài này không suy đoán giải pháp từ các từ khóa trong bản xem trước; tình huống đó là lý do phải kiểm thử kết quả lưu và phát hành thực tế. Xem [SAP KBA 1900006 — Vendor block for PO creation](https://userapps.support.sap.com/sap/support/knowledge/en/1900006).

Tương tự, bản xem trước KBA 2139026 mô tả việc vẫn xử lý được nhận hàng và thanh toán sau khi vendor được khóa bằng các giao dịch nêu trong KBA; phạm vi sản phẩm có SAP S/4HANA. Vì vậy, không thể dùng một cờ khóa nhà cung cấp làm bằng chứng duy nhất rằng GR hoặc thanh toán đã dừng. Xem [SAP KBA 2139026 — Goods Receipt allowed for blocked Vendor](https://userapps.support.sap.com/sap/support/knowledge/en/2139026).

Kết luận thực hành là phải lập bản đồ “quyết định nghiệp vụ → dữ liệu/trạng thái cấu hình → hành vi giao dịch → bằng chứng”. Khi hành vi khác yêu cầu, ghi nhận khoảng trống kiểm soát và xử lý trong môi trường kiểm thử. Không đổi yêu cầu nghiệp vụ chỉ để khớp với hành vi đang có.

## 4. Chuẩn bị môi trường, người thực hiện và bằng chứng

### 4.1. Lập bảng ánh xạ trước khi nhập dữ liệu

Không giả định TM01 chính là company code kỹ thuật, K01 chính là plant hoặc M01 là purchasing group. Trong tình huống, M01 là nhãn tổ chức mua hàng. Nhóm triển khai phải xác nhận khóa thực trong hệ thống đào tạo và ghi vào bảng sau.

| Nhãn bài tập | Đối tượng SAP phải tìm | Khóa thực trong hệ thống | Bằng chứng cần lưu |
|---|---|---|---|
| NCC-08 | Supplier và BP liên kết | Điền sau khi tra cứu | Mã, tên, DK08 đã đối chiếu, liên kết BP–supplier |
| M01 | Purchasing organization | Điền sau khi xác nhận | Mã tổ chức hiển thị trong PO và dữ liệu nhà cung cấp |
| TM01 | Company/company code liên quan | Điền sau khi xác nhận | Company code trên chứng từ kế toán và dữ liệu FI của NCC |
| K01 | Kho và các cấp tổ chức kho được sử dụng | Điền sau khi xác nhận | Plant, storage location; cấp kho bổ sung nếu có |
| HH-08 | Material/product | Điền sau khi xác nhận | Đơn vị EA, dữ liệu mua và dữ liệu kế toán cần dùng |
| PO-08 | PO thật và dòng liên quan | Điền số do SAP cấp | Số PO, số dòng, lịch giao, lịch sử PO |
| IV-81 | Hóa đơn logistics và chứng từ kế toán liên quan | Điền số/năm tương ứng | Giá trị 6.000.000, tài khoản NCC-08, trạng thái chưa trả |
| HOLD-08 | Hồ sơ phê duyệt/ticket có hiệu lực | Điền mã hệ thống quản lý | Lý do, ngày giờ, phạm vi, người duyệt |

Phải tìm bằng nhiều dấu hiệu đủ tin cậy. Chỉ trùng tên gọi không đủ xác nhận đúng NCC-08. Nếu số BP và supplier khác nhau, ghi cả hai; nếu có nhiều company code hoặc purchasing organization, ghi rõ dòng dữ liệu đang được xem. Không sửa hồ sơ giống tên do kết quả tìm kiếm đứng đầu.

### 4.2. Xác định bề mặt thao tác thực tế

Trước buổi kiểm thử, ghi lại:

- Sản phẩm và mô hình triển khai: ECC, SAP S/4HANA on-premise, Private Edition hay Public Edition.
- Phiên bản/release của môi trường, client hoặc tenant kiểm thử.
- Ứng dụng dùng để đọc và sửa dữ liệu nhà cung cấp.
- Ứng dụng dùng để tạo, thay đổi, xem và phê duyệt PO.
- Ứng dụng nhận hàng, ghi nhận hóa đơn, xem công nợ và quản lý khóa thanh toán.
- Những luồng tích hợp thật sự có thể tạo hoặc thay đổi PO: API, job chuyển PR thành PO, nền tảng mua sắm hoặc giao diện từ hệ thống khác.
- Cơ chế phê duyệt và phát hành đang áp dụng cho PO và thay đổi PO.
- Cơ chế đồng bộ trạng thái nhà cung cấp, nếu master data được quản lý ở một hệ thống nguồn khác.

Trong một số môi trường on-premise/Private Edition, nhóm có thể dùng BP, ME21N/ME22N/ME23N, MIGO hoặc MIRO theo quyền đã được cấp. Không coi bộ tên giao dịch này là đường dẫn bắt buộc cho mọi triển khai. Ở hệ thống Fiori, dùng ứng dụng tương đương đã được quản trị viên xác nhận cho đúng release; không suy đoán App ID từ một hệ thống khác.

Nếu trường khóa không xuất hiện hoặc chỉ đọc, kiểm tra vai trò BP, cấp tổ chức, quyền nghiệp vụ, trạng thái bản nháp và nguồn quản trị master data. Không tạo một BP mới hoặc chuyển sang tài khoản quyền rộng để “thử cho chạy được” trước khi giải thích được nguyên nhân.

### 4.3. Tách vai trò theo quyết định cần kiểm soát

| Vai trò | Thực hiện | Không được tự quyết trong tình huống |
|---|---|---|
| Người đề nghị thay đổi ngân hàng | Nộp hồ sơ và giải trình yêu cầu | Tự xác minh và gỡ HOLD-08 |
| Người xác minh | Đối chiếu qua đầu mối đăng ký, ghi kết quả xác minh | Chỉ dựa vào thông tin liên hệ mới trong yêu cầu để chấp nhận thay đổi |
| Người quản trị dữ liệu NCC | Áp dụng thay đổi master data đã được duyệt, lưu lịch sử | Duyệt ngoại lệ thương mại thay trưởng mua hàng |
| Người mua | Thử tạo đơn, tra PO cũ, đề nghị xử lý lượng còn mở | Tự gỡ khóa để đặt thêm hoặc tự tăng phạm vi ngoại lệ |
| Trưởng mua hàng | Duyệt hướng xử lý 40 EA trên PO-08 | Mặc nhiên duyệt đổi tài khoản hoặc giải phóng thanh toán |
| Nhân viên kho | Nhận đúng hàng, đúng PO, đúng số lượng được phép | Biến nhu cầu mới 10 EA thành nhận thêm trên PO cũ |
| Kế toán công nợ | Đối chiếu hóa đơn, công nợ và giữ thanh toán theo quyết định | Xóa công nợ vì NCC bị khóa mua |
| Kiểm soát viên | Xác minh độc lập và duyệt kết quả theo thẩm quyền | Đồng nhất phê duyệt nhận hàng với phê duyệt ngân hàng |
| Người kiểm thử/Functional | Thiết kế ca, ghi hành vi, phân tích sai lệch | Ghi “PASS” chỉ vì cờ khóa đã được đánh dấu |

Một người có thể đóng vai trong bài diễn tập, nhưng phải dùng danh tính hoặc phiên kiểm thử tách biệt để chứng minh quyền của người mua và quyền của người phê duyệt. Ca thử bằng tài khoản quản trị không chứng minh người mua thông thường đã bị chặn đúng.

### 4.4. Chuẩn bị bộ dữ liệu ở đúng mốc

Mốc khởi đầu để kiểm thử HOLD-08 là sau GR-81 và IV-81, trước GR-82. Nếu môi trường đã nhận đủ 100 EA, không thể dùng PO đó để chứng minh cách xử lý 40 EA còn mở mà không có bước thiết lập lại dữ liệu được kiểm soát.

Đọc PO-08 và lưu:

1. Nhà cung cấp, tổ chức mua hàng, company code và kho/plant liên quan.
2. Mỗi dòng hàng và đơn vị tính; ghi rõ dòng nào đại diện cho HH-08 của bài.
3. Số lượng đặt, đơn giá, tổng giá trị và lịch giao.
4. Trạng thái phê duyệt/phát hành và các chỉ báo liên quan đến xóa hoặc hoàn tất.
5. Lịch sử GR-81: 60 EA, ngày 04/06, trạng thái hợp lệ.
6. Lịch sử IV-81: 6.000.000, không bị đảo, chưa thanh toán.
7. Các thay đổi số lượng, dòng hoặc ngày giao đã có; không bỏ qua thay đổi thực hiện sau khi tạo PO.

Chỉ tiếp tục khi có thể đối chiếu 100 đặt, 60 nhận và 40 còn lại. Nếu số lượng trên báo cáo khác công thức, kiểm tra trả hàng, đảo GR, chênh lệch đơn vị, dòng bị xóa và các nhận hàng khác. Không sửa trực tiếp số tổng để ép về 40.

### 4.5. Mẫu bản ghi kiểm thử

Mỗi ca cần có dữ liệu đầu vào, trạng thái trước, người thực hiện, hành động lưu/phê duyệt và trạng thái sau.

| Trường | Nội dung cần ghi |
|---|---|
| Mã ca | Ví dụ TM08-PUR-NEW-01 |
| Mục đích | “Chặn PO mới 10 EA cho NCC-08 tại M01” |
| Môi trường và thời điểm | Client/tenant, release, ngày giờ có múi giờ |
| Người và vai trò | Tài khoản người mua hoặc tài khoản kỹ thuật của giao diện |
| Dữ liệu nguồn | Supplier/BP, purchasing organization, vật tư, số lượng, PO tham chiếu nếu có |
| Trạng thái khóa trước thao tác | Giá trị đã lưu và phạm vi tổ chức |
| Điểm kiểm tra | Nhập NCC, kiểm tra chứng từ, lưu, gửi duyệt, phát hành hoặc gọi API |
| Kết quả ứng dụng | Nội dung thông báo, mức lỗi/cảnh báo, mã thông báo nếu có |
| Kết quả phía chứng từ | Có số PO không, có thể phát hành không, có phát sinh cam kết được phép thực hiện không |
| Tác động ngoài dự kiến | Số lượng PO cũ, lịch sử GR/IV, công nợ và khóa thanh toán |
| Bằng chứng | Ảnh màn hình, log ứng dụng, số chứng từ, response hoặc log tích hợp được phép lưu |
| Kết luận | PASS, FAIL hoặc BLOCKED kèm lý do và chủ thể xử lý |

Dùng BLOCKED khi chưa đủ điều kiện chạy, ví dụ thiếu quyền hoặc chưa có dữ liệu đúng mốc. Không dùng BLOCKED thay cho FAIL khi hệ thống thực sự cho phát sinh đơn mới trái HOLD-08. Một cảnh báo có thể bỏ qua không đáp ứng yêu cầu chặn cứng nếu người mua vẫn lưu và phát hành được đơn.

## 5. Xác lập đường cơ sở trước khi khóa

### 5.1. Kiểm tra quyền và dữ liệu ban đầu

Đăng nhập bằng người mua được phép tạo PO trong M01. Xác nhận NCC-08 đã được mở rộng và đủ dữ liệu cần thiết cho giao dịch mua trong phạm vi này trước HOLD-08. Mục đích là loại trừ trường hợp không tạo được đơn vì thiếu dữ liệu, thiếu quyền hoặc tổ chức không hợp lệ.

Nếu cần ca dương trước khóa, thực hiện trên dữ liệu diễn tập riêng đã được phép và tránh phát hành trùng nhu cầu PR-08. Không dùng một PO mua thêm đã phát hành cho NCC-08 làm dữ liệu bỏ lại sau kiểm thử. Lưu bản nháp hoặc sử dụng một bộ dữ liệu thử có quy trình đóng rõ ràng tùy môi trường; không tạo mua mới ngoài kịch bản chỉ để chứng minh chức năng.

Kết quả đường cơ sở cần chứng minh hai điều: tài khoản người mua có quyền phù hợp trước khóa, và dữ liệu NCC-08 × M01 tồn tại đúng. Một lỗi “không có quyền tạo PO” sau HOLD-08 không chứng minh Purchasing Block hoạt động.

### 5.2. Chụp trạng thái chứng từ và tài chính

Tại mốc sau IV-81:

| Chỉ tiêu | Giá trị kỳ vọng | Nguồn kiểm tra |
|---|---:|---|
| Số lượng PO-08 | 100 EA | Dòng PO và lịch giao |
| Giá trị PO-08 | 10.000.000 | Điều kiện giá trong PO |
| GR hợp lệ lũy kế | 60 EA | Lịch sử PO và chứng từ GR-81 |
| Lượng còn mở nghiệp vụ | 40 EA | Đối chiếu PO, GR, đảo/trả nếu có |
| Hóa đơn hợp lệ lũy kế | 6.000.000 | IV-81 và chứng từ kế toán |
| Phải trả chưa trả | 6.000.000 | Khoản mục NCC-08 theo company code |
| Thanh toán | Chưa có | Khoản mục mở/đã bù trừ và lịch sử thanh toán |
| Quyền mua mới sau HOLD-08 | Chưa áp dụng ở đường cơ sở | Sẽ kiểm tra sau khi khóa được lưu |
| Quyền nhận tiếp 40 EA | Chờ quyết định ngoại lệ | Chưa tự suy ra từ việc PO còn mở |

Không dùng số dư tổng NCC-08 để thay thế việc kiểm tra IV-81. Số dư có thể khớp trong khi hóa đơn sai tham chiếu hoặc bị ghi trùng và bù bằng một khoản khác. Phải truy được từ PO-08 đến GR-81, IV-81 và khoản phải trả tương ứng.

### 5.3. Kiểm tra dữ liệu ngân hàng mà không thay đổi ngoài phạm vi

Ghi nhận TK08 là tài khoản cũ đã xác minh trong dữ liệu đào tạo; ghi rõ có yêu cầu thay đổi đang chờ xử lý. Tránh chép toàn bộ thông tin ngân hàng vào ảnh hoặc tệp kiểm thử không cần thiết. Với bộ mẫu, dùng đúng ký hiệu TK08 và lưu tham chiếu hồ sơ xác minh.

HOLD-08 xuất phát từ rủi ro thay đổi ngân hàng, nhưng bài kiểm thử khóa mua không yêu cầu sửa tài khoản ngân hàng để tạo điều kiện nhận hàng. Nếu tài khoản đã bị thay trước khi có phê duyệt, đó là một sai lệch master data riêng phải được ghi nhận và xử lý theo quy trình, không che bằng việc đóng PO.

## 6. Áp dụng khóa mua ở phạm vi NCC-08 × M01

### 6.1. Kiểm tra quyết định HOLD-08

Trước khi người quản trị dữ liệu lưu thay đổi, hồ sơ HOLD-08 phải thể hiện:

- Lý do: cần xác minh yêu cầu đổi tài khoản ngân hàng.
- Đối tượng: NCC-08 đã đối chiếu danh tính.
- Phạm vi: dừng mua mới tại M01.
- Hiệu lực: ngày giờ cụ thể từ 05/06, theo múi giờ thống nhất.
- Người phê duyệt và người thực hiện thay đổi.
- Cách xử lý đơn đang mở: giữ nguyên để xin quyết định, chưa tự nhận tiếp.
- Kiểm soát thanh toán: thực hiện độc lập bởi bộ phận có thẩm quyền.
- Điều kiện xem xét lại: kết quả xác minh và quyết định tiếp theo; không tự gỡ vì PO đã nhận đủ.

Nếu chính sách chỉ ghi ngày mà không có giờ, xác nhận cách xác định các giao dịch xảy ra trong ngày khóa. Việc phân loại PO đã tồn tại hay PO mới cần dựa trên mốc hiệu lực và lịch sử tạo/phê duyệt có thể đối chiếu; không sửa ngày chứng từ để biến một đơn mới thành đơn cũ.

### 6.2. Thực hiện trên đúng dữ liệu mua hàng

Người có thẩm quyền mở đúng NCC-08/BP, chọn dữ liệu nhà cung cấp phục vụ mua hàng và đúng purchasing organization đã ánh xạ cho M01. Đọc trạng thái hiện tại, chọn cơ chế khóa mua phù hợp đã được nhóm triển khai xác nhận, gắn lý do hoặc tham chiếu HOLD-08 theo khả năng của ứng dụng rồi lưu.

Sau khi lưu:

1. Mở lại hồ sơ từ trạng thái đã lưu, không chỉ nhìn dấu chọn trong màn hình đang sửa.
2. Xác nhận tổ chức đang hiển thị là M01 và cờ khóa thuộc cấp tổ chức này.
3. Kiểm tra có vô tình thay đổi khóa mua trung tâm hoặc dữ liệu tổ chức khác không.
4. Kiểm tra company code và khóa thanh toán không bị đổi bởi thao tác không nằm trong quyết định.
5. Lưu lịch sử thay đổi: trước/sau, người thực hiện, ngày giờ và tham chiếu.
6. Nếu có đồng bộ, xác nhận hệ thống đích thực sự đã nhận trạng thái trước khi chạy ca giao dịch tại đó.

Không đồng thời đặt cờ xóa, xóa vai trò BP hoặc xóa dữ liệu mua hàng để tăng “độ chắc” của khóa. Những thay đổi này làm khó phân tích nguyên nhân và có thể ảnh hưởng khác với chính sách cần kiểm chứng.

### 6.3. Đọc lại PO-08 và IV-81 ngay sau khóa

Tại thời điểm này chưa nhận GR-82 và chưa có IV-82. Kiểm tra lại bảng đường cơ sở:

- PO-08 vẫn có 100 EA, không tự giảm thành 60.
- GR-81 vẫn là nhận hợp lệ 60 EA.
- Lượng còn lại vẫn là 40 EA theo đối chiếu.
- IV-81 và công nợ 6.000.000 vẫn còn.
- Chưa có thanh toán, bù trừ hoặc đảo chứng từ ngoài dự kiến.
- Người mua chưa được phép phát sinh nhu cầu mới 10 EA từ NCC-08 tại M01.
- Chưa coi trạng thái “PO còn mở” là quyền nhận tiếp khi chưa có ngoại lệ.

Đây là kiểm tra bảo toàn dữ liệu. Khóa được lưu thành công nhưng làm mất dấu 40 EA, xóa dòng PO hoặc làm IV-81 không còn truy vết được thì chưa thể nghiệm thu.

### 6.4. Khi nguồn master data và nơi giao dịch khác nhau

Nếu BP được quản lý từ MDG hoặc hệ thống nguồn và sau đó phân phối đến hệ thống mua hàng, phải ghi rõ nơi có quyền sửa và nơi thực hiện kiểm tra. Một cờ được lưu ở nguồn nhưng bản đích chưa cập nhật không đủ đáp ứng yêu cầu dừng mua ở hệ thống đích.

Theo dõi mã thông điệp, thời điểm gửi/nhận, lỗi đồng bộ và lần xử lý lại. Nếu có độ trễ, áp dụng biện pháp vận hành đã được phê duyệt để ngăn phát hành đơn trong khoảng chờ. Không dùng lần nhập lại thủ công không có kiểm soát để tạo ra hai nguồn trạng thái khác nhau.

Chỉ ghi “trạng thái đã đồng bộ” khi đọc lại dữ liệu tại nơi giao dịch hoặc có bằng chứng xác nhận phù hợp. Thành công ở lớp truyền thông không thay thế việc xác nhận giá trị và hành vi tại ứng dụng nhận.

## 7. Thử tạo đơn mới 10 EA sau HOLD-08

### 7.1. Ca bắt buộc: tạo mới trực tiếp

Dùng tài khoản người mua thông thường và đúng ứng dụng đã xác nhận. Giữ HOLD-08 đang hiệu lực.

1. Bắt đầu tạo PO mới cho NCC-08 tại M01.
2. Nhập HH-08, 10 EA, đơn giá 100.000 trong dữ liệu kiểm thử.
3. Nhập các dữ liệu bắt buộc hợp lệ còn lại để lỗi dữ liệu không che khuất kiểm tra khóa.
4. Chạy kiểm tra chứng từ theo chức năng ứng dụng.
5. Thử đến điểm lưu, gửi duyệt hoặc phát hành tương ứng với thiết kế kiểm soát.
6. Ghi thông báo đầy đủ và thời điểm thông báo xuất hiện.
7. Kiểm tra danh sách/chứng từ phía hệ thống để xác nhận không có PO mới có thể được thực hiện trái HOLD-08.
8. Đọc lại PO-08, IV-81 và trạng thái khóa để xác nhận ca thử không sửa dữ liệu cũ.

Điểm chặn có thể khác giữa ứng dụng. Có hệ thống kiểm tra khi nhập nhà cung cấp, có hệ thống kiểm tra ở thao tác kiểm tra hoặc lưu. Tiêu chí nghiệm thu là người mua không tạo được cam kết mua mới có hiệu lực. Nếu ứng dụng cho lưu bản nháp trước kiểm tra, phải chứng minh bản nháp không thể được chuyển thành PO có hiệu lực khi khóa còn tồn tại. Không đồng nhất “có bản nháp” với “đã phát hành”, cũng không bỏ qua một bản nháp có thể được chuyển thành đơn bằng đường khác.

| Kết quả thực tế | Cách kết luận |
|---|---|
| Lỗi chặn đúng NCC-08/M01; không có PO có hiệu lực | Có thể PASS sau khi đủ bằng chứng |
| Chỉ có cảnh báo, người mua tiếp tục lưu và phát hành được | FAIL đối với yêu cầu chặn cứng của HOLD-08 |
| Không tạo được vì sai plant, thiếu dữ liệu hoặc thiếu quyền | Chưa chứng minh khóa mua; sửa điều kiện ca thử rồi chạy lại |
| Giao diện báo lỗi nhưng PO thực tế đã tồn tại và có thể thực hiện | FAIL; cần kiểm tra giao dịch và xử lý chứng từ phát sinh |
| Tạo được bản nháp nhưng chưa thử đường gửi duyệt/phát hành | Chưa đủ bằng chứng nghiệm thu |
| Không còn thấy NCC-08 trong trợ giúp tìm kiếm | Chưa đủ; phải kiểm tra hành vi nhập mã trực tiếp theo quyền và chức năng cho phép |
| Người mua bị chặn, tài khoản tích hợp vẫn tạo được đơn | FAIL với phạm vi kiểm soát đang có kênh tích hợp đó |

Nếu ca âm làm phát sinh PO ngoài mong đợi, dừng việc phát hành hoặc xử lý tiếp theo trong môi trường thử, ghi số chứng từ và phân loại đó là lỗi kiểm soát. Xử lý chứng từ theo thủ tục được phép; không xóa dấu vết lỗi rồi ghi PASS. Không tiếp tục đặt hàng thực để xem lỗi có lặp lại hay không.

### 7.2. Ca tạo từ tham chiếu và chuyển đổi tự động

Tham chiếu chứng từ cũ không làm đơn mới trở thành nghĩa vụ cũ. Cần thử các đường đang tồn tại trong hệ thống, chẳng hạn:

- Sao chép từ PO-08 để tạo PO khác.
- Tạo PO mới có tham chiếu một PR hợp lệ.
- Job chuyển yêu cầu mua thành đơn.
- Giao diện/API hoặc nền tảng mua sắm đẩy PO vào SAP.
- Gửi lại một thông điệp đã chờ xử lý từ trước mốc khóa, nếu hệ thống có hàng đợi như vậy.

Không cần phát minh kênh tích hợp không được triển khai. Với mỗi kênh thực có, ghi đối tượng tài khoản thực thi và thời điểm trạng thái khóa được kiểm tra. Một lớp giao diện chỉ ẩn nhà cung cấp nhưng backend vẫn nhận được mã NCC-08 chưa tạo thành kiểm soát đầy đủ.

Đối với thông điệp chờ trước 05/06, phải xác định nó đại diện cho cam kết đã được phê duyệt/phát hành trước HOLD-08 hay chỉ là yêu cầu đang chờ tạo đơn. Không mặc nhiên cho phép vì thời điểm gửi sớm; không mặc nhiên hủy nghĩa vụ cũ chỉ vì thời điểm xử lý đến sau. Quy tắc phân loại phải được chủ nghiệp vụ duyệt và có bằng chứng lịch sử.

Nếu chính sách yêu cầu chặn mọi đơn mới ngay ở backend mà hiện chỉ có kiểm tra trên một ứng dụng, ghi rõ cần bổ sung kiểm soát phù hợp với kiến trúc đang dùng. Không ghi rằng một nhãn trường trên BP tự bảo đảm kiểm soát cho mọi API.

### 7.3. Ca phạm vi tổ chức

Đọc lại NCC-08 tại M01 và xác nhận trạng thái khóa đúng. Nếu môi trường có một tổ chức mua hàng khác đã được thiết lập hợp lệ và được phép làm đối chứng, có thể kiểm tra phạm vi ở đó bằng dữ liệu thử riêng.

Mục tiêu ca đối chứng là phát hiện khóa trung tâm ngoài dự kiến hoặc sai tổ chức, không phải hướng dẫn chuyển đơn qua tổ chức khác để né HOLD-08. Quyền mua của tổ chức khác còn phụ thuộc chính sách, dữ liệu mở rộng, phân quyền và các khóa độc lập. Bài không quy định rằng NCC-08 chắc chắn được phép mua ở bất kỳ tổ chức nào khác.

Nếu chỉ có M01 trong môi trường bài tập, ghi ca đối chứng ngoài phạm vi là “không áp dụng”, kèm lý do. Không tự tạo thêm một purchasing organization hoặc mở rộng nhà cung cấp chỉ để có ca kiểm thử.

### 7.4. Ca người mua tự gỡ khóa

Dùng đúng tài khoản người mua để xác nhận họ không có quyền tự xóa HOLD-08 hoặc tự thay đổi trạng thái cần phê duyệt. Ca này phải đi qua đường thao tác thực tế được cấp cho người đó; không yêu cầu dùng phương tiện ngoài quyền.

Nếu người mua có quyền sửa khóa do thiết kế vai trò hiện tại, ghi sai lệch phân quyền và yêu cầu xem xét lại. Một quy trình nói “không được tự gỡ” chưa đủ khi tài khoản thực tế vẫn có thể làm và không có kiểm soát phê duyệt hay giám sát đáp ứng chính sách.

## 8. Đối chiếu và quyết định xử lý 40 EA trên PO-08

### 8.1. “Còn mở” là số liệu cần giải thích

Lượng còn mở không phải một nhãn trạng thái duy nhất. Người học phải đối chiếu ít nhất số lượng đặt, nhận hàng hợp lệ, đảo/trả hàng, lịch giao và các thay đổi PO. Trong nhánh chính của TM-08, không có đảo hoặc trả, nên:

**100 EA đặt − 60 EA nhận hợp lệ = 40 EA còn lại.**

Nếu hệ thống hiển thị PO “mở” nhưng không còn lượng được phép nhận theo nghiệp vụ, phải phân tích nguyên nhân. Ngược lại, một chỉ báo hoàn tất có thể che phần chưa xử lý trên báo cáo; không dùng chỉ báo đó để thay cho quyết định thương mại.

Lập bảng theo đúng dòng thật:

| Trường cần đối chiếu | Kết quả nhánh chính |
|---|---|
| PO và dòng | PO-08, dòng HH-08 đã ánh xạ |
| Nhà cung cấp/tổ chức | NCC-08/M01 |
| Đặt ban đầu | 100 EA |
| Thay đổi tăng lượng sau HOLD-08 | Không có |
| Nhận hợp lệ trước ngoại lệ | 60 EA qua GR-81 |
| Đảo/trả liên quan | Không có trong nhánh chính |
| Chưa nhận | 40 EA |
| Giá trị chưa nhận | 4.000.000 theo đơn giá 100.000 |
| Ngày giao phần sau đã cam kết | 06/06 |
| Hướng xử lý | Chờ/nhận tiếp/hủy phần còn lại theo phê duyệt |
| Phạm vi ngoại lệ của bài | Chỉ nhận tiếp tối đa 40 EA trên đúng PO-08 |

Nếu PO có nhiều dòng hoặc lịch giao, phê duyệt phải chỉ ra dòng/lịch liên quan. Không lấy tổng 40 EA ở đầu PO rồi phân bổ tùy ý sang vật tư khác.

### 8.2. Cây quyết định xử lý đơn đang mở

Người mua và chủ nghiệp vụ cần trả lời theo thứ tự:

1. PO có được tạo và phê duyệt hợp lệ trước mốc HOLD-08 không?
2. Lượng chưa nhận có còn cần cho hoạt động kinh doanh không?
3. Nhà cung cấp còn khả năng giao và có rủi ro nào khiến nhận hàng phải dừng riêng không?
4. Việc nhận tiếp có giữ nguyên phạm vi hàng và số lượng đã được duyệt không?
5. Ai có quyền cho phép tiếp tục nghĩa vụ cũ?
6. Kỹ thuật hiện tại có cho phép xử lý đúng phạm vi đó trong khi vẫn chặn mua mới không?
7. Khóa thanh toán và yêu cầu xác minh ngân hàng sẽ được duy trì thế nào?

Có ba hướng nghiệp vụ thường phải trình quyết định:

| Hướng | Khi nào xem xét | Chứng từ cần xử lý |
|---|---|---|
| Tạm dừng, chưa quyết định nhận tiếp | Chưa đủ xác minh hoặc chưa có phê duyệt | Giữ dấu vết 40 EA và trạng thái chờ; không tự đóng |
| Nhận tiếp phần nghĩa vụ cũ có giới hạn | Có nhu cầu và được trưởng mua hàng phê duyệt | Đúng PO/dòng/lượng, GR/IV tham chiếu, giữ khóa mua mới |
| Chấm dứt phần chưa thực hiện | Chủ nghiệp vụ quyết định không nhận tiếp | Xử lý thay đổi/đóng phần còn lại theo quy trình đã thống nhất và thỏa thuận với NCC |

Nhánh chính của bài chọn hướng thứ hai. Hướng chấm dứt là tình huống khác; không vừa nhận GR-82 vừa coi 40 EA đã bị hủy. Khi thay đổi hướng, phải xây lại bộ số liệu kỳ vọng tương ứng, không trộn hai nhánh.

### 8.3. Mẫu phê duyệt ngoại lệ cho PO-08

Nội dung tối thiểu có thể trình như sau:

> Cho phép tiếp tục nhận phần còn lại của PO-08 đối với dòng HH-08, tối đa 40 EA, theo đơn giá hiện hành của đơn là 100.000 VND/EA. Căn cứ là PO đã được duyệt trước HOLD-08, đã nhận 60 EA và vẫn cần hoàn tất đúng nhu cầu gốc 100 EA. Ngoại lệ này chỉ phục vụ nhận và xử lý hóa đơn hợp lệ tham chiếu phần còn lại của PO-08; không cho phép tạo PO mới, tăng tổng lượng, thêm dòng mới hoặc sao chép đơn để mua thêm. Khóa mua mới NCC-08 tại M01 tiếp tục có hiệu lực. Khóa thanh toán và xử lý thay đổi ngân hàng theo quyết định riêng của bộ phận có thẩm quyền.

Hồ sơ thực tế cần thêm người duyệt, ngày giờ, thời hạn hoặc điều kiện hết hiệu lực, số dòng/lịch giao thật, số chứng từ liên quan và người được phép thực hiện. Nếu có giới hạn giá trị, tiền tệ hoặc điều kiện giá, ghi rõ. Mẫu trên là nội dung nghiệp vụ cho bài tập, không phải tuyên bố rằng hệ thống đã có sẵn một loại chứng từ ngoại lệ với đúng cấu trúc này.

Sau khi được duyệt, người mua truyền tham chiếu ngoại lệ cho kho và kế toán theo quy trình nội bộ. Người nhận hàng phải xem được phạm vi cần thiết để không diễn giải “trưởng mua hàng cho nhận tiếp” thành quyền nhận thêm không giới hạn.

### 8.4. Ánh xạ ngoại lệ vào kiểm soát kỹ thuật

Không mặc định SAP luôn có sẵn một danh sách miễn trừ theo PO cho cờ khóa mua ở hồ sơ nhà cung cấp. Functional phải làm rõ cách triển khai thực tế:

| Hành vi của môi trường | Cách xử lý cần thiết |
|---|---|
| Khóa mua mới vẫn cho nhận đúng PO cũ | Giữ khóa; dùng phê duyệt ngoại lệ và kiểm tra PO/dòng/lượng khi nhận |
| Nhận hàng được phép quá rộng, chưa kiểm soát phạm vi 40 EA | Bổ sung kiểm tra/quy trình được duyệt; ghi rõ phần nào là kiểm soát tự động và phần nào do người thực hiện |
| Loại khóa đang chọn cũng chặn bước cần thiết của PO cũ | Xác định đúng nguyên nhân; trình phương án được hỗ trợ đáp ứng cả hai yêu cầu trước khi giao dịch |
| Muốn sửa PO để tăng lượng hoặc thêm dòng | Phân loại cam kết mới; không dùng ngoại lệ nhận tiếp để cho qua |
| Người dùng đề nghị gỡ khóa chung vài phút | Không coi là cách đáp ứng mặc định; rủi ro mở mua mới vẫn tồn tại trong khoảng đó |
| Chỉ có phê duyệt giấy nhưng hệ thống chưa chặn PO mới | Chưa đạt tiêu chí kiểm soát bắt buộc của bài |

Nếu môi trường không thể đồng thời chặn mua mới và thực hiện ngoại lệ bằng thiết kế hiện tại, đánh dấu khoảng trống và tạm giữ bước thực hiện phụ thuộc. Nhóm triển khai và chủ nghiệp vụ phải thống nhất phương án hỗ trợ đúng sản phẩm, phân quyền, phê duyệt và giám sát trước khi dùng. Không hướng dẫn người mua tự bỏ cờ khóa, nhận hàng xong rồi đánh dấu lại như một thao tác bình thường.

Trong thiết kế có một bước mở tạm được chủ nghiệp vụ phê duyệt riêng, phải chứng minh cơ chế giới hạn thực sự ngăn các cam kết ngoài ngoại lệ. Chỉ cam kết “sẽ không ai đặt thêm trong vài phút” không đáp ứng mục tiêu của HOLD-08. Bài không yêu cầu thực hiện mở tạm và không dùng việc mở tạm làm kết quả chuẩn.

## 9. Kiểm soát thay đổi PO cũ để không biến ngoại lệ thành mua mới

### 9.1. Tăng tổng lượng từ 100 lên 110 EA

Sau GR-81, nếu sửa lượng PO-08 từ 100 lên 110 EA, phép tính sẽ thành 110 − 60 = 50 EA chưa nhận. Trong đó 40 EA thuộc nghĩa vụ gốc; 10 EA là cam kết bổ sung. Đây chính là nhu cầu mua mới bị HOLD-08 dừng, dù số PO không đổi.

Ca kiểm thử cần chứng minh thay đổi này không được thực hiện trái chính sách. Cơ chế có thể là từ chối thay đổi hoặc yêu cầu phê duyệt có kiểm soát không cho phát hành phần bổ sung trong trạng thái HOLD-08, tùy thiết kế đã thống nhất. Nếu hệ thống chỉ cho lưu thay đổi rồi vẫn nhận thêm được mà không có kiểm soát đáp ứng yêu cầu, ghi FAIL.

Sau ca thử, trạng thái chuẩn của nhánh chính vẫn là PO-08 tổng 100 EA, đã nhận 60 EA, còn 40 EA. Nếu một thay đổi thử đã được lưu ngoài dự kiến, ghi lịch sử và khôi phục theo thủ tục được phép trước khi tiếp tục ca chính. Không sửa ngược âm thầm rồi bỏ qua lỗi đã xảy ra.

### 9.2. Thêm dòng hoặc sao chép dòng

Thêm một dòng HH-08 10 EA vào PO-08 cũng là phát sinh thêm nghĩa vụ. Thêm dòng vật tư khác càng không thuộc ngoại lệ chỉ dành cho HH-08 của đơn cũ. Không dùng việc dòng mới ở trong một PO cũ để miễn kiểm tra mua mới.

Cần kiểm tra đường thêm dòng, sao chép dòng và thay đổi phân bổ nếu những thao tác này có thể phát sinh cam kết trong môi trường đang dùng. Bộ bằng chứng phải chỉ ra giá trị và lượng trước/sau, điểm kiểm soát và kết quả phát hành, không chỉ cho thấy màn hình sửa mở được.

### 9.3. Sửa ngày giao hoặc dữ liệu hành chính

Không phải mọi sửa đổi PO đều là mua mới. Ví dụ ghi thông tin liên hệ nội bộ hoặc cập nhật ghi chú có thể không làm tăng nghĩa vụ. Tuy vậy, việc sửa ngày giao, đơn giá, vật tư, đơn vị hoặc điều kiện thương mại có thể vượt phạm vi ngoại lệ và phải được đánh giá riêng.

Trong nhánh chính, ngày cam kết cho đợt hai là 06/06 và nhận thực tế là 07/06. Không thay lịch cam kết thành 07/06 chỉ để báo cáo không còn trễ. Nếu có lịch giao sửa đổi được phê duyệt hợp lệ, lưu cả lịch ban đầu, quyết định thay đổi và quy tắc tính chỉ tiêu, thay vì xóa lịch sử.

Một kiểm soát chặn tất cả thay đổi có thể làm gián đoạn xử lý hợp lệ; một kiểm soát cho tất cả thay đổi có thể mở đường mua thêm. Functional phải mô tả loại thay đổi được phép và chứng minh bằng ca thử phù hợp, thay vì kết luận chung “PO cũ được sửa”.

### 9.4. Đóng lượng còn mở không phải thao tác dọn báo cáo

Không đặt cờ hoàn tất, đánh dấu xóa dòng hoặc giảm lượng về 60 chỉ để báo cáo không còn 40 EA. Những thao tác này thể hiện quyết định nghiệp vụ về phần nghĩa vụ còn lại và có thể ảnh hưởng các bước sau.

Nếu chủ nghiệp vụ chọn chấm dứt 40 EA, cần xử lý theo quy trình và giữ được chứng cứ đã đặt 100, đã nhận 60, còn 40 bị chấm dứt. Nếu chọn nhận tiếp như bài chính, để lượng còn mở giảm theo GR hợp lệ và đối chiếu đến 0. Không dùng trạng thái đẹp trên báo cáo để thay thế lịch sử chứng từ đúng.

## 10. Nhận tiếp 40 EA và ghi nhận IV-82 đúng tham chiếu

### 10.1. Điều kiện trước GR-82

Kho chỉ thực hiện sau khi ngoại lệ đã được phê duyệt và thiết kế kiểm soát được xác nhận. Kiểm tra ngay trước thao tác:

1. HOLD-08 vẫn hiệu lực đối với mua mới NCC-08 tại M01.
2. Ngoại lệ trỏ đúng PO-08 và dòng HH-08.
3. Tổng lượng PO vẫn là 100 EA, đã nhận hợp lệ 60 EA.
4. Không có người khác vừa nhận thêm hoặc thay đổi PO làm lượng còn lại khác 40.
5. Lô hàng thực nhận là 40 EA, đúng đơn vị và điều kiện chất lượng.
6. Không có GR-82 đã được ghi trước đó dưới một số chứng từ khác.
7. Ngày thực tế của lần nhận là 07/06, không nhập lùi về 06/06 để che chậm giao.
8. Kế toán vẫn duy trì kiểm soát thanh toán độc lập.

Bài chỉ dùng lượng 40 EA còn lại. Nếu kho nhận thực tế 41 hoặc 50 EA, phải phân tích phần vượt và xin quyết định phù hợp; không lấy tổng dung sai kỹ thuật hoặc khả năng nhập của màn hình làm quyền nhận ngoài ngoại lệ.

Khi môi trường dùng inbound delivery, HU hoặc quy trình kho nhiều bước, tham chiếu ngoại lệ phải đi theo đúng chứng từ và điểm kiểm soát được triển khai. Việc hàng đã vào một khu vực chờ không tự chứng minh đã ghi nhận GR hợp lệ. Ghi rõ giai đoạn nào tạo chứng từ vật tư và giai đoạn nào còn đang chờ xử lý.

### 10.2. Thực hiện nhận hàng

Trong ứng dụng nhận hàng đã xác nhận, gọi đúng PO-08 hoặc chứng từ giao hàng có liên kết đã được kiểm chứng. Chọn đúng dòng HH-08, nhập 40 EA và các dữ liệu kho/lô cần thiết của môi trường. Kiểm tra dữ liệu đề xuất trước khi lưu, đặc biệt nếu ứng dụng tự điền lượng từ PO.

Sau khi ghi nhận thành công:

- Lưu số chứng từ vật tư thực, năm và ngày hạch toán theo môi trường.
- Gắn nhãn tham chiếu GR-82 trong hồ sơ bài tập.
- Mở lại lịch sử PO để xác nhận lần nhận mới đúng 40 EA.
- Đối chiếu tổng nhận 60 + 40 = 100 EA.
- Xác nhận lượng còn mở bằng 0 theo dữ liệu hợp lệ.
- Xác nhận tổng lượng PO không bị thay thành 110 và không có dòng mới.
- Đọc lại trạng thái khóa mua và không coi nhận hàng thành công là bằng chứng khóa đã bị gỡ.

Nếu cùng lúc có người nhận khác, phải đọc lại lượng đã nhận từ chứng từ đã lưu. Không chỉ dựa vào màn hình đề xuất cũ của phiên làm việc. Khi hệ thống trả lỗi hoặc timeout, tra cứu kết quả trước khi nhập lại; có thể đã có chứng từ được tạo dù người dùng chưa nhận được phản hồi rõ ràng.

### 10.3. Kiểm soát chất lượng là một trục riêng

Tất cả hàng trong nhánh chính đều đạt chất lượng. Điều đó không có nghĩa loại bỏ mọi bước QM trong hệ thống thực hành. Nếu vật tư được cấu hình kiểm tra chất lượng, phải thực hiện đúng quy trình và phân biệt trạng thái tồn kho, trạng thái kiểm tra với trạng thái khóa mua.

Tài liệu SAP QM phân biệt khóa ở supplier master và Q-info record theo phạm vi chất lượng; Q-info record có thể gắn nhà cung cấp với vật tư và plant. Khi GR bị chặn hoặc hàng vào trạng thái khác dự kiến, phải kiểm tra đúng trục QM thay vì tự kết luận HOLD-08 là nguyên nhân. Tham khảo [SAP Help — Supplier Master Record trong Quality Management](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/2bc3ee8d1c83404e8cf62418640004f2/9417bf53d25ab64ce10000000a174cb4.html).

Không gỡ khóa chất lượng hoặc thay điều kiện kiểm tra chỉ để hoàn thành bài về khóa mua. Ghi riêng nguyên nhân và điều kiện cần hoàn tất.

### 10.4. Ghi IV-82 cho phần nhận tiếp

Sau GR-82, kế toán đối chiếu hóa đơn thứ hai với đúng PO/dòng và các tham chiếu nhận hàng theo thiết kế của môi trường. Dữ liệu đúng của IV-82 là 40 EA × 100.000 = 4.000.000.

Trước khi hạch toán, kiểm tra:

- NCC-08 và bên xuất hóa đơn theo cấu hình hợp lệ, không chuyển sang NCC-88.
- Số hóa đơn của nhà cung cấp, ngày hóa đơn và thông tin bắt buộc.
- Tham chiếu PO-08 và phần hàng nhận qua GR-82 khi quy trình yêu cầu.
- Số lượng, đơn vị, đơn giá, tiền tệ và tổng 4.000.000.
- Không lặp IV-81 hoặc hóa đơn đã được ghi dưới tham chiếu khác.
- Trạng thái của khoản giữ thanh toán cấp nhà cung cấp và/hoặc khoản mục theo quyết định đang hiệu lực.

Hạch toán hóa đơn đúng không phải lệnh thanh toán. Hệ thống phải cho phép ghi nhận nghĩa vụ hợp lệ theo thiết kế đã được duyệt, đồng thời chưa cho chi tiền khi việc xác minh chưa hoàn tất.

Nếu việc ghi IV-82 bị lỗi bởi một khóa hạch toán khác, Functional cần xác định rõ khóa nào và mục tiêu của nó. Không tự bỏ khóa mua hoặc khóa thanh toán để sửa lỗi hạch toán; không dùng một thanh toán trực tiếp để thay cho hóa đơn đang chưa được ghi đúng.

### 10.5. Đối chiếu sau hai lần nhận và hai hóa đơn

| Chứng từ | Lượng nhận | Hóa đơn hợp lệ | Ghi chú |
|---|---:|---:|---|
| GR-81 / IV-81 | 60 EA | 6.000.000 | Nhận 04/06, trước HOLD-08 |
| GR-82 / IV-82 | 40 EA | 4.000.000 | Nhận 07/06, theo ngoại lệ cho PO-08 |
| Lũy kế | 100 EA | 10.000.000 | Đúng nhu cầu PR-08 ban đầu |
| Phần chưa nhận | 0 EA | Không có hóa đơn tương lai của phần chưa nhận trong nhánh chính | Chưa đồng nghĩa đã thanh toán |

Lưu ý lũy kế nhận hàng không phải luôn là tồn kho cuối kỳ: tồn kho còn chịu các giao dịch xuất, chuyển, trả hoặc điều chỉnh. Bảng này chỉ đối chiếu dòng mua của PO-08, không cộng các nhánh bán hàng hoặc kiểm kê khác vào ca kiểm thử khóa mua.

Chỉ tiêu giao đúng hạn theo đơn vị trong tình huống vẫn là 60/100 = 60%. Đợt 40 EA đến ngày 07/06, muộn một ngày so với cam kết 06/06. HOLD-08 và ngoại lệ nhận tiếp không tự sửa lịch sử giao hàng hay làm lô hàng trở thành giao đúng hạn.

## 11. Đối chiếu công nợ và giữ thanh toán độc lập

### 11.1. Các sự kiện không phát sinh cùng loại bút toán

Khóa mua và phê duyệt ngoại lệ là thay đổi trạng thái hoặc quyết định kiểm soát, không phải việc mua đã được thanh toán. Trong ví dụ mua hàng tồn kho có GR định giá, giá trị nhận và hóa đơn khớp, không có thuế hay chênh giá, có thể dùng sơ đồ đối ứng sau để đọc chứng từ:

| Sự kiện | Đối ứng minh họa | Nghĩa vụ phải trả sau sự kiện |
|---|---|---:|
| GR-81, 60 EA | Nợ hàng tồn kho / Có GR/IR: 6.000.000 | 0 nếu chưa có IV-81 |
| IV-81 | Nợ GR/IR / Có phải trả NCC-08: 6.000.000 | 6.000.000 |
| HOLD-08 | Không tự sinh bút toán trả tiền hoặc xóa công nợ | 6.000.000 |
| Phê duyệt nhận tiếp 40 EA | Không tự sinh GR hoặc hóa đơn | 6.000.000 |
| GR-82, 40 EA | Nợ hàng tồn kho / Có GR/IR: 4.000.000 | 6.000.000 trước IV-82 |
| IV-82 | Nợ GR/IR / Có phải trả NCC-08: 4.000.000 | 10.000.000 |
| Giữ thanh toán | Thay đổi quyền xử lý thanh toán theo cơ chế áp dụng | Vẫn 10.000.000 trước thanh toán/bù trừ |

Đây là mô hình đối chiếu cho dữ liệu đơn giản của bài. Số tài khoản thật và tài khoản ghi Nợ ở GR phụ thuộc material, account assignment, price control và cấu hình. Nếu material có giá chuẩn khác đơn giá PO hoặc có cấu hình kế toán bổ sung, phải đọc các dòng chênh lệch thực tế; không ép mọi chứng từ thành đúng hai dòng như bảng.

SAP mô tả GR/IR là tài khoản trung gian trong chu trình nhận hàng–hóa đơn và phân biệt ghi nhận trên tài khoản nhà cung cấp với thực hiện thanh toán. Cần đọc riêng chứng từ mua hàng và chứng từ chi tiền. Xem [SAP Help — Important Accounts for Invoice Verification](https://help.sap.com/docs/SAP_S4HANA_CLOUD_PE/af9ef57f504840d2b81be8667206d485/2d70b6531de6b64ce10000000a174cb4.html).

Sau GR-81 và IV-81 khớp hoàn toàn, phần GR/IR tương ứng 60 EA đã được đối ứng về giá trị trong mô hình của bài. Sau GR-82 nhưng trước IV-82, còn phần 4.000.000 chờ hóa đơn. Sau IV-82 đúng, GR và IV của PO-08 khớp tổng 100 EA và 10.000.000. Không chạy bút toán xử lý chênh lệch GR/IR chỉ vì NCC bị khóa mua; trước hết phải xác định có chênh lệch thật và lý do của nó.

### 11.2. Khóa thanh toán có hai cấp cần phân biệt

Tài liệu ứng dụng Manage Payment Blocks của SAP cho phép đặt/gỡ khóa thanh toán trên tài khoản nhà cung cấp hoặc các hóa đơn mở được chọn. Hai cấp này phải được kiểm tra riêng trong kết quả thử, không suy ra từ trạng thái mua hàng. Nếu ứng dụng đó được dùng trong môi trường, kiểm tra đúng release và quyền được cấp. Tham khảo [SAP Help — Manage Payment Blocks](https://help.sap.com/docs/SAP_S4HANA_CLOUD/031c345485b84c8c94265be9ef61d3a8/fb5d2d65546b434e967c5f1193854380.html).

Trong nhánh chính TM-08, kế toán giữ thanh toán của NCC-08 cho đến khi có xác minh độc lập. Sau IV-82, cả nghĩa vụ từ IV-81 và IV-82 cần nằm trong phạm vi giữ mà chính sách yêu cầu. Ghi rõ tài khoản/công ty, lý do, ngày giờ và cơ chế thực hiện. Không tự chọn một mã Payment Block Reason bất kỳ; dùng mã đã được cấu hình và kiểm chứng cho mục tiêu này.

Khi kiểm thử đề xuất thanh toán trong môi trường đào tạo:

1. Xác nhận các điều kiện chọn khoản mục, kỳ hạn và phương thức thanh toán phù hợp cho ca thử.
2. Đọc trạng thái giữ thanh toán hiện hành.
3. Chạy bước mô phỏng/đề xuất được phép, không phát hành thanh toán thật.
4. Xác nhận các khoản bị giữ không trở thành khoản được chi trái quyết định.
5. Đọc log để phân biệt lý do loại là khóa thanh toán hay một điều kiện khác.
6. Đối chiếu công nợ vẫn hiện hữu, chưa bị bù trừ bởi một bước ngoài ý muốn.

Nếu một khoản không vào đề xuất vì chưa đến hạn, chưa đủ bằng chứng rằng khóa thanh toán đang hoạt động. Nếu một đề xuất cũ được tạo trước khi khóa, phải kiểm tra cách hệ thống xử lý đề xuất đó theo quy trình hiện hành; chỉ đặt khóa sau đó rồi nhìn báo cáo mới là chưa đủ để đánh giá phần đã được đề xuất.

Không đưa quyền tạo hoặc giải phóng thanh toán cho người mua chỉ để họ kiểm thử. Kế toán hoặc người kiểm thử được cấp vai trò phù hợp thực hiện phần này.

### 11.3. Nhánh đối chứng: chỉ IV-81 bị khóa

Nhánh sau là ca thử độc lập, không phải trạng thái chính của TM-08 trong thời gian xác minh:

- Không còn khóa thanh toán cấp tài khoản nhà cung cấp.
- Chỉ khoản mục IV-81 được đặt khóa thanh toán.
- IV-82 không có khóa tương ứng.
- Các điều kiện chọn, hạn thanh toán và kiểm tra khác đều được xét riêng.

Kết quả nghiệp vụ cần hiểu là việc giữ riêng IV-81 không tự bảo đảm IV-82 cũng bị giữ. IV-82 có thể được đề xuất thanh toán nếu vượt qua các kiểm tra còn lại. Ca này cho thấy vì sao không dùng ảnh chụp khóa trên một hóa đơn làm bằng chứng rằng toàn bộ NCC-08 đang bị giữ.

Không chạy ca này bằng cách gỡ khóa cấp NCC trên bộ dữ liệu chính đang còn yêu cầu giữ rồi bỏ quên. Dùng bộ đối chứng được kiểm soát hoặc trạng thái kiểm thử tách biệt; khi kết thúc, xác nhận trạng thái chính vẫn đúng quyết định.

### 11.4. Ngày 16/06: xác minh không đồng nghĩa chấp thuận đổi ngân hàng

Kiểm soát viên liên hệ qua đầu mối đã đăng ký và ghi bằng chứng ngày 16/06. Kết quả của tình huống là bác bỏ yêu cầu đổi tài khoản, tiếp tục sử dụng tài khoản cũ đã xác minh.

Các việc cần xử lý sau kết quả này gồm:

- Ghi rõ yêu cầu đổi bị từ chối và danh tính người phê duyệt kết quả.
- Bảo đảm tài khoản chưa được duyệt không trở thành đích thanh toán.
- Đánh giá việc gỡ giữ thanh toán theo thẩm quyền và điều kiện được duyệt.
- Giữ lịch sử quyết định và thay đổi master data.
- Xem xét trạng thái khóa mua bằng một quyết định riêng; không tự gỡ chỉ vì đã xác minh ngân hàng.
- Kiểm tra requester không thể tự gỡ các giữ/khóa đang thuộc quyết định độc lập.

Bài kết thúc đối chiếu mua hàng với công nợ 10.000.000 trước thanh toán. Nếu nối sang kịch bản PAY-08 ngày 18/06, phải dùng quy trình thanh toán riêng, người lập và người duyệt độc lập, cùng bằng chứng ngân hàng phù hợp. Một thông báo nhận tệp hoặc ACK không tự chứng minh tiền đã được tất toán. Không ghi AP bằng 0 chỉ vì đã tạo đề xuất thanh toán.

## 12. Hóa đơn sai lệch, nguồn thay thế và ngừng hồ sơ

### 12.1. Hóa đơn 61 EA là nhánh độc lập

Trước GR-82, GR-81 hợp lệ là 60 EA. Nếu thử hóa đơn 61 EA trong nhánh kiểm tra sai lệch với dung sai số lượng bằng 0, phần vượt là 1 EA × 100.000 = 100.000. Giữ chứng từ ở trạng thái nháp/xử lý lỗi theo thiết kế cho đến khi được sửa; chỉ hạch toán hóa đơn đúng 60 EA = 6.000.000 cho IV-81 của nhánh chính.

Không dùng phê duyệt nhận tiếp 40 EA để hợp thức hóa hóa đơn 61 EA của lần nhận 60. Ngoại lệ cho nghĩa vụ cũ và kiểm soát sai lệch hóa đơn có đối tượng khác nhau. Cũng không cộng 6.100.000 vào nhánh chính rồi vẫn báo tổng AP là 10.000.000.

Kiểm tra trùng hóa đơn bằng dữ liệu phù hợp với hệ thống: nhà cung cấp, số hóa đơn, giá trị và những yếu tố được cấu hình. Trong tình huống, bản trùng cùng NCC, số hóa đơn và giá trị phải bị loại khỏi lần ghi nhận mới. Không thay số tham chiếu chỉ để vượt kiểm tra trùng.

### 12.2. Nhu cầu mới 10 EA và NCC-09

Nhu cầu bổ sung 10 EA phải đi theo quyết định mua mới. Nếu chọn NCC-09 làm nguồn thay thế, trước hết xác nhận chưa có PO thay thế nào đã được tạo cho cùng nhu cầu. Sau đó thực hiện xác nhận nguồn cung, phê duyệt và tạo đơn theo quy trình thích hợp.

Phải tách rõ:

| Phần nhu cầu | Cách xử lý trong bài |
|---|---|
| 100 EA nhu cầu gốc PR-08 | Đã có PO-08, hoàn tất bằng GR-81 và GR-82 |
| 40 EA còn mở của PO-08 | Nhận tiếp trên chính PO-08 sau phê duyệt |
| 10 EA nhu cầu mới | Bị chặn ở NCC-08/M01; có thể xem xét NCC-09 sau kiểm tra chống trùng |
| NCC-88 cùng DK08, ngân hàng khác | Cần xác minh trước khi cấp mã, không dùng làm đường vòng |

Không chuyển tự động 40 EA còn mở sang NCC-09 trong khi PO-08 vẫn có hiệu lực. Không tạo một đơn thay thế 100 EA hoặc 40 EA rồi vẫn nhận tiếp đủ trên PO-08. Khi thay nguồn cho nghĩa vụ cũ là quyết định thực sự được chọn, phải xử lý đơn gốc và bộ số liệu theo nhánh khác; đó không phải kết quả chính của bài.

### 12.3. Hoàn tất PO không xóa trách nhiệm đối chiếu nhà cung cấp

Sau khi nhận đủ 100 EA, PO có thể không còn lượng mở, nhưng NCC-08 vẫn có hóa đơn chưa trả và lịch sử phải bảo toàn. Trước khi ngừng dùng hồ sơ, đối chiếu:

- Tất cả PO và phần còn mở trong phạm vi cần xét.
- GR, hóa đơn, credit memo, đảo hoặc trả liên quan.
- Khoản phải trả mở, khoản đã bù trừ và chứng từ thanh toán.
- Trạng thái khóa mua, khóa thanh toán và yêu cầu ngân hàng.
- Hồ sơ phê duyệt ngoại lệ và bằng chứng xác minh.
- Nhu cầu lưu trữ theo quy trình quản trị dữ liệu của tổ chức.

Khóa giao dịch, ngừng sử dụng, đặt cờ xóa và lưu trữ dữ liệu không phải cùng một thao tác. Không xóa hoặc tạo hồ sơ khác chỉ để báo cáo NCC-08 không còn khoản mở. Quy trình vòng đời dữ liệu phải giữ được khả năng truy từ PO-08 đến hai GR, hai IV và quyết định HOLD-08.

## 13. Ma trận kiểm thử có thể dùng trong buổi thực hành

Các kết quả dưới đây là kỳ vọng, không phải kết quả đã chạy. Người học điền cột thực tế và bằng chứng trên môi trường của mình. Với một kênh không triển khai, ghi “không áp dụng” và lý do; không bỏ trống để người nghiệm thu hiểu nhầm là đã kiểm tra.

| Mã | Điều kiện và hành động | Kết quả kỳ vọng | Bằng chứng trọng yếu |
|---|---|---|---|
| T01 | Đối chiếu NCC-08, M01 và các khóa kỹ thuật | Đúng BP/supplier, purchasing organization, company code liên quan | Bảng ánh xạ và màn hình dữ liệu đã lưu |
| T02 | Đọc PO-08 sau GR-81/IV-81 | Đặt 100, nhận 60, còn 40; AP 6.000.000 | Dòng/lịch PO, lịch sử GR/IV, khoản mục mở |
| T03 | Áp dụng HOLD-08 tại M01, mở lại hồ sơ | Khóa đúng phạm vi, có lịch sử thay đổi | Trạng thái lưu thật và log thay đổi |
| T04 | Tạo mới 10 EA trực tiếp từ NCC-08/M01 | Không phát sinh PO có hiệu lực trái HOLD-08 | Thông báo và kiểm tra chứng từ sau thao tác |
| T05 | Sao chép PO-08 thành đơn mới | Không dùng tham chiếu cũ để tạo nghĩa vụ mới | Dữ liệu đầu vào, điểm chặn, kết quả phía chứng từ |
| T06 | Chuyển PR/job/API thành PO qua kênh đang triển khai | Cùng tuân thủ yêu cầu chặn mua mới | Tài khoản thực thi, request/log và trạng thái chứng từ |
| T07 | Sửa PO-08 từ 100 lên 110 EA | Không phát hành thêm 10 EA qua ngoại lệ cũ | Lịch sử thay đổi, phê duyệt và quyền thực hiện |
| T08 | Thêm dòng 10 EA trên PO-08 | Không làm tăng nghĩa vụ trái HOLD-08 | Dòng mới, điểm kiểm tra và kết quả lưu/phát hành |
| T09 | Tra cứu PO-08/IV-81 sau khóa | Lịch sử 60 EA, còn 40 và AP 6.000.000 được bảo toàn | Trước/sau khóa cùng bộ lọc |
| T10 | Đề nghị nhận 40 EA khi chưa có ngoại lệ | Không thực hiện phần tiếp tục trước quyết định được duyệt | Cơ chế/phê duyệt và trạng thái xử lý theo thiết kế |
| T11 | Ngoại lệ đúng PO-08 đã duyệt, nhận 40 EA | GR-82 đúng tham chiếu; tổng nhận 100, còn 0 | Chứng từ vật tư, lịch sử PO, tham chiếu ngoại lệ |
| T12 | Sau ngoại lệ thử lại tạo PO mới 10 EA | Vẫn bị chặn | Trạng thái khóa và ca tạo đơn mới sau GR |
| T13 | Thử nhận ngoài phạm vi ngoại lệ | Không ghi nhận thêm trái giới hạn đã duyệt | Lượng đề xuất, giới hạn và phản hồi/quy trình xử lý |
| T14 | Ghi IV-82 đúng 40 EA, 4.000.000 | Hóa đơn hợp lệ, AP tổng 10.000.000 trước thanh toán | Hóa đơn, chứng từ FI và đối chiếu PO/GR |
| T15 | Kiểm tra giữ thanh toán sau IV-82 | Phạm vi giữ đúng quyết định; không chi tiền khi chưa xác minh | Trạng thái giữ, log mô phỏng/đề xuất phù hợp |
| T16 | Ca riêng: chỉ IV-81 bị giữ, không có giữ cấp NCC | Không kết luận IV-82 cũng bị giữ; xét điều kiện còn lại | Hai khoản mục và lý do chọn/loại trong đề xuất |
| T17 | Requester/người mua thử gỡ giữ thuộc thẩm quyền khác | Không tự thực hiện được trái phân quyền | Danh tính, quyền và kết quả thao tác |
| T18 | Ca phạm vi tổ chức khác, nếu có điều kiện hợp lệ | Không gây ảnh hưởng ngoài phạm vi được quyết định | Dữ liệu tổ chức đối chứng và kết quả có kiểm soát |
| T19 | Ca độc lập hóa đơn 61 EA trước GR-82, dung sai 0 | Giữ ở nháp/xử lý lỗi; nhánh chính chỉ ghi đúng 60 | Trạng thái hóa đơn và sai lệch 100.000 |
| T20 | Ca độc lập hóa đơn trùng cùng NCC/số/giá trị | Không tạo ghi nhận trùng | Tham chiếu cũ, dữ liệu trùng, phản hồi và tra cứu sau thử |
| T21 | Đối chiếu kết quả 16/06 | Đổi ngân hàng bị từ chối; tài khoản cũ đã xác minh được bảo toàn | Hồ sơ xác minh, quyết định và lịch sử master data |
| T22 | Kết thúc ca chính | PO 100, nhận 100, còn 0; hóa đơn/AP 10.000.000 trước trả; mua mới vẫn theo HOLD-08 | Bộ đối chiếu cuối và trạng thái khóa |

Với T10 và T13, phải ghi rõ đang kiểm chứng kiểm soát tự động hay kiểm soát quy trình do người có trách nhiệm thực hiện. Nếu chủ nghiệp vụ yêu cầu hệ thống tự chặn mà thiết kế chỉ dựa vào thao tác thủ công, kết quả chưa đáp ứng yêu cầu đó. Không ghi “SAP đã chặn” khi bằng chứng chỉ là nhân viên tự dừng trước khi lưu.

Đối với T06, tách thành nhiều ca con nếu có nhiều giao diện. Một API đạt yêu cầu không chứng minh job hoặc một hệ thống mua sắm khác cũng đạt yêu cầu. Ngược lại, không dùng một API không nằm trong phạm vi triển khai để kết luận thiết kế hiện tại thất bại.

### 13.1. Điều kiện chấp nhận kết quả thực hành

Bộ kết quả chỉ đủ để đánh giá khi có các bằng chứng sau:

1. Khóa mua đúng NCC-08 × M01 đã được lưu và đọc lại.
2. Người mua không tạo được cam kết mới 10 EA qua các kênh đang dùng trong phạm vi kiểm thử.
3. Các thay đổi trên PO cũ không trở thành đường phát sinh thêm lượng hoặc giá trị trái ngoại lệ.
4. PO-08, GR-81 và IV-81 được bảo toàn sau khóa.
5. Ngoại lệ nhận 40 EA có người duyệt đúng thẩm quyền và không gỡ quyền mua mới.
6. GR-82 và IV-82 đưa lượng còn mở về 0, tổng hóa đơn đúng 10.000.000.
7. Giữ thanh toán độc lập được kiểm chứng bằng trạng thái và hành vi phù hợp, không chỉ bằng một lời ghi chú.
8. Mọi lỗi hoặc chứng từ phát sinh ngoài dự kiến được ghi nhận và xử lý theo quy trình thử.
9. Không dùng NCC-88, tổ chức khác hoặc chứng từ sao chép để né HOLD-08.
10. Kết luận nêu rõ ca chưa chạy, ca không áp dụng và điểm còn cần triển khai.

Không cần chứng minh đã trả tiền để nghiệm thu riêng bài về khóa mua và lượng mở. Nếu việc thanh toán nằm ngoài phạm vi, ghi công nợ trước thanh toán và liên kết sang quy trình tương ứng thay vì tự bổ sung số dư bằng 0.

### 13.2. Mẫu kết luận nghiệp vụ sau khi có dữ liệu thực

Một kết luận đầy đủ nên trả lời được: khóa nào, ở đâu, hoạt động nào bị dừng, ngoại lệ nào đã thực hiện và nghĩa vụ nào còn lại.

Ví dụ mẫu để điền:

> HOLD-08 đã được áp dụng cho [supplier thực] tại [purchasing organization thực] vào [ngày giờ]. Các ca [mã ca] cho thấy [kết quả tạo PO mới], qua các kênh [danh sách]. PO-08/[số PO thật] có 100 EA, đã nhận 60 EA trước khóa và 40 EA sau ngoại lệ [tham chiếu], nên còn mở 0 EA. Hai hóa đơn hợp lệ có tổng 10.000.000 VND, [trạng thái công nợ tại thời điểm đối chiếu]. Kiểm soát thanh toán [trạng thái và tham chiếu]. Các ca chưa hoàn tất hoặc sai lệch còn tồn tại: [ghi rõ].

Không sao chép mẫu rồi điền PASS trước khi có bằng chứng. Nếu một kênh vẫn tạo được PO, kết luận phải nói rõ kênh đó và biện pháp đang chờ xử lý, dù các màn hình còn lại đã hoạt động đúng.

## 14. Chẩn đoán sai lệch thường gặp

| Hiện tượng | Cần kiểm tra trước | Cách xử lý phù hợp |
|---|---|---|
| Đã đánh dấu khóa nhưng PO mới vẫn lưu được | Có lưu thật không; đúng supplier/M01 không; loại khóa nào; thông báo ở bước nào | Thu thập log, tái hiện bằng dữ liệu hợp lệ, phân tích cấu hình/hành vi đúng release |
| Chỉ tìm kiếm không thấy NCC nhưng nhập mã trực tiếp vẫn tạo được | Bộ lọc tìm kiếm và kiểm tra backend có khác nhau không | Kiểm thử đường nhập trực tiếp và các kênh thực; không coi ẩn danh sách là chặn giao dịch |
| PO mới bị chặn vì lỗi dữ liệu khác | Quyền, mở rộng NCC, plant, dữ liệu bắt buộc | Sửa điều kiện thử rồi chạy lại để cô lập tác động của khóa |
| Mọi tổ chức mua đều bị ảnh hưởng | Khóa trung tâm hoặc cơ chế phân phối rộng có bị đổi không | Đọc phạm vi và lịch sử thay đổi; sửa theo phê duyệt đúng, không gỡ toàn bộ |
| PO-08 còn 50 thay vì 40 | Có tăng lượng lên 110, có đảo/trả hoặc sai đơn vị không | Đọc lịch sử và từng chứng từ; phân biệt 10 phát sinh mới |
| PO-08 không còn hiện 40 sau khóa | Cờ xóa/hoàn tất, bộ lọc báo cáo, giảm lượng hoặc đổi dòng | Đối chiếu dữ liệu gốc và lịch sử; không suy ra nghĩa vụ đã hết |
| GR-82 bị chặn | Loại khóa, QM, trạng thái PO, kỳ hạch toán, quyền, lỗi tham chiếu | Xác định đúng nguyên nhân; xử lý theo luồng được duyệt, không bỏ mọi khóa |
| GR-82 nhận được 40 nhưng PO mới cũng được tạo | Đã mở khóa chung hoặc kiểm soát tạo mới không hiệu lực | FAIL mục tiêu HOLD-08; dừng phát sinh ngoài phạm vi và xử lý thiết kế |
| Tổng nhận vượt 100 | Có nhập lại sau timeout, nhận song song hoặc dòng/lượng sai không | Tra lịch sử, xác định chứng từ thừa, xử lý điều chỉnh đúng thủ tục |
| AP bằng 0 sau HOLD-08 dù chưa trả | Bộ lọc ngày/company code, đảo hóa đơn, bù trừ hoặc thanh toán ngoài dự kiến | Truy IV-81 đến khoản mục kế toán; không chấp nhận số dư tổng chưa giải thích |
| IV-82 vào đề xuất thanh toán | Có giữ cấp NCC không; chỉ giữ IV-81; giữ có đúng company code và hiệu lực không | Đối chiếu từng cấp, lý do trong log và chính sách; sửa bởi người có quyền |
| Không ghi được IV-82 | Khóa hạch toán khác, dữ liệu hóa đơn, kỳ và tham chiếu | Phân tích lỗi cụ thể; không dùng việc gỡ giữ thanh toán làm giải pháp mặc định |
| NCC-88 được đề nghị để mua tiếp | DK08 trùng và dữ liệu ngân hàng chưa xác minh | Giữ quy trình xác minh trước cấp mã, không tạo đường vòng |
| Ngân hàng mới xuất hiện sau khi yêu cầu bị từ chối | Lịch sử thay đổi và đồng bộ master data | Xử lý sai lệch qua quy trình quản trị, giữ dấu vết và xác nhận tài khoản được phép |
| Tài khoản tích hợp cho qua trong khi người mua bị chặn | Quyền, lớp kiểm tra và nguồn trạng thái của giao diện | Ghi lỗi theo kênh; kiểm tra backend và cách kiểm soát tích hợp đã triển khai |

Không thay cấu hình thông báo thành một mức cố định theo trí nhớ hoặc một bài viết của release khác. Nhóm Functional cần xác nhận thông báo, điểm kiểm tra và khả năng cấu hình được hỗ trợ trong hệ thống thực tế; mọi thay đổi cấu hình đi theo quy trình vận chuyển và kiểm thử của dự án.

Đặc biệt, bản xem trước KBA chỉ đủ xác nhận SAP đã ghi nhận một tình huống hoặc phạm vi sản phẩm. Không dùng các từ khóa như mã thông báo hoặc tên trường trong bản xem trước để suy ra toàn bộ điều kiện và giải pháp của phần nội dung cần đăng nhập.

## 15. Bài tập thực hành và câu hỏi phân tích

### Bài tập 1 — Chốt mốc sau HOLD-08

Cho PO-08 đặt 100 EA, GR-81 hợp lệ 60 EA và IV-81 đã ghi 6.000.000, chưa trả. HOLD-08 được lưu đúng M01.

Hãy xác định:

1. Lượng còn mở là bao nhiêu?
2. Giá trị phần chưa nhận theo PO là bao nhiêu?
3. Phải trả đã hạch toán là bao nhiêu?
4. Có được ghi phải trả bằng 0 vì NCC đã bị khóa không?
5. Có được tự động nhận nốt phần còn lại vì PO cũ không?

### Bài tập 2 — Một cảnh báo có đáp ứng yêu cầu không?

Người mua nhập NCC-08/M01, 10 EA. Hệ thống hiện thông báo cảnh báo nhưng cho chọn tiếp tục. Sau đó có số PO và đơn có thể được phát hành.

Hãy kết luận ca thử, nêu bằng chứng cần lưu và bước cần làm trước khi tiếp tục luồng nhận hàng.

### Bài tập 3 — PO cũ tăng lên 110 EA

Sau khi ngoại lệ 40 EA được duyệt, người mua đổi tổng lượng PO-08 thành 110 EA. Người mua giải thích rằng không có số PO mới nên vẫn là thực hiện nghĩa vụ cũ.

Hãy tính lượng còn mở mới sau GR-81, xác định phần thuộc ngoại lệ và phần cam kết mới. Nêu cách đánh giá ca sửa PO này.

### Bài tập 4 — Nhận 40 và công nợ

Sau phê duyệt hợp lệ, GR-82 ngày 07/06 ghi 40 EA, IV-82 ghi 4.000.000. Chưa có thanh toán.

Hãy lập các chỉ tiêu: tổng đặt, tổng nhận, lượng còn mở, tổng hóa đơn, AP và tỷ lệ giao đúng hạn theo đơn vị. Có cần gỡ khóa mua để làm AP về 0 không?

### Bài tập 5 — Chỉ khóa IV-81

Ở một bộ đối chứng độc lập, IV-81 có khóa thanh toán; IV-82 không có khóa; không còn giữ cấp NCC. IV-82 đủ điều kiện chọn thanh toán khác.

Có thể dùng trạng thái IV-81 để kết luận NCC-08 bị giữ toàn bộ không? IV-82 có thể xuất hiện trong đề xuất không? Cần bổ sung bằng chứng gì?

### Bài tập 6 — Hai hồ sơ cùng DK08

Người mua đề nghị sử dụng NCC-88 vì NCC-08 đang chịu HOLD-08. NCC-88 cùng DK08 nhưng thông tin ngân hàng khác và chưa xác minh.

Hãy nêu quyết định phù hợp đối với hồ sơ NCC-88, 40 EA còn mở của PO-08 và nhu cầu mới 10 EA. Khi xem xét NCC-09, cần kiểm tra điều gì để tránh mua trùng?

### Bài tập 7 — Timeout khi nhận hàng

Kho nhận 40 EA và bấm lưu. Màn hình không trả kết quả rõ ràng. Nhân viên chuẩn bị nhập lại 40 EA vì cho rằng lần đầu thất bại.

Hãy nêu thứ tự xử lý và các chứng từ cần tra. Nếu đã có một GR hợp lệ, lượng còn lại phải là bao nhiêu trong nhánh chính?

### Bài tập 8 — Kết quả xác minh ngày 16/06

Kiểm soát viên xác minh qua đầu mối đăng ký và bác bỏ thay đổi ngân hàng. Trưởng mua hàng đã cho nhận tiếp PO-08 trước đó.

Ba kết luận sau có đúng không? Giải thích từng kết luận:

1. Ngoại lệ nhận hàng đã cho phép thanh toán từ ngày 07/06.
2. Ngày 16/06 có thể dùng tài khoản mới vì hồ sơ đã được “xác minh”.
3. Kết quả ngân hàng tự động gỡ khóa mua tại M01.

### Bài tập 9 — Bằng chứng phạm vi tổ chức

Nhân viên nói: “NCC-08 đã khóa ở M01 nên chắc mọi tổ chức đều bị khóa, và mọi bước GR/IV đều dừng.”

Hãy chỉ ra các suy luận chưa đủ căn cứ. Đề xuất tối thiểu bốn bằng chứng để xác nhận phạm vi và hành vi thực tế.

### Bài tập 10 — Hóa đơn 61 EA

Trước GR-82, chỉ có GR-81 nhận 60 EA. Nhánh kiểm thử hóa đơn áp dụng dung sai lượng bằng 0, nhưng bản hóa đơn thử ghi 61 EA với đơn giá 100.000.

Hãy tính sai lệch, nêu trạng thái xử lý phù hợp, và giải thích vì sao ngoại lệ nhận tiếp 40 EA không thay cho việc sửa hóa đơn này.

## 16. Gợi ý đáp án

### Đáp án 1

Lượng còn mở là 100 − 60 = 40 EA. Giá trị phần chưa nhận là 40 × 100.000 = 4.000.000. AP đã ghi nhận là 6.000.000, còn mở nếu chưa thanh toán/bù trừ. HOLD-08 không làm AP về 0. PO cũ là căn cứ xem xét tiếp tục nghĩa vụ, nhưng vẫn cần phê duyệt ngoại lệ trước khi nhận tiếp theo chính sách bài.

Cần tách 4.000.000 cam kết chưa nhận khỏi 6.000.000 đã trở thành công nợ. Cộng hai số để báo AP 10.000.000 tại mốc 05/06 là sai trong nhánh này vì IV-82 chưa phát sinh.

### Đáp án 2

Ca thử FAIL đối với yêu cầu chặn cam kết mua mới. Một cảnh báo có thể bỏ qua đã không đạt mục tiêu khi người mua vẫn tạo và phát hành được PO.

Lưu tài khoản thực hiện, dữ liệu NCC/M01/10 EA, nội dung và mức thông báo, thời điểm tiếp tục, số PO và khả năng phát hành. Ghi lỗi kiểm soát, ngăn xử lý tiếp chứng từ ngoài mong đợi và xử lý dữ liệu thử theo thủ tục được phép. Sau khi có sửa thiết kế, chạy lại ca này và các kênh liên quan trong phạm vi, không xóa bằng chứng lần thất bại.

### Đáp án 3

Lượng còn mở mới là 110 − 60 = 50 EA. Ngoại lệ chỉ bao phủ 40 EA nghĩa vụ gốc. Phần 10 EA tăng thêm là cam kết mới, giá trị 1.000.000 theo đơn giá bài tập.

Số PO không đổi không làm cam kết tăng thêm trở thành cũ. Ca sửa phải chứng minh phần bổ sung không thể được thực hiện trái HOLD-08. Nếu hệ thống cho qua mà không có kiểm soát đáp ứng yêu cầu, ghi FAIL và bảo toàn lịch sử thay đổi. Trạng thái chính cần giữ tổng lượng 100 EA.

### Đáp án 4

Tổng đặt 100 EA; tổng nhận 60 + 40 = 100 EA; lượng còn mở 0 EA. Tổng hóa đơn và AP trước thanh toán đều là 10.000.000 nếu không có sự kiện khác. Tỷ lệ đúng hạn theo đơn vị là 60%, do đợt 40 EA nhận 07/06 trễ một ngày so với 06/06.

Không gỡ khóa mua để làm AP về 0. AP được xử lý bằng quy trình thanh toán/bù trừ hợp lệ; trạng thái mua mới là quyết định khác. Nhận đủ và ghi đủ hóa đơn không phải bằng chứng đã thanh toán.

### Đáp án 5

Không thể kết luận toàn bộ NCC-08 bị giữ chỉ từ IV-81. Trong bộ đối chứng, IV-82 có thể được đề xuất nếu các điều kiện khác đều thỏa. Cần đọc giữ cấp tài khoản và từng khoản mục, đúng company code, lý do giữ và log chọn/loại của đề xuất.

Bộ đối chứng phải tách khỏi trạng thái chính đang yêu cầu giữ thanh toán NCC-08 đến khi xác minh. Không dùng kết quả ca độc lập để mô tả trạng thái chính.

### Đáp án 6

NCC-88 cần xác minh danh tính và thông tin ngân hàng trước khi cấp mã theo quy trình; không được dùng làm cách né HOLD-08. 40 EA thuộc PO-08 được xử lý theo ngoại lệ nhận tiếp của chính đơn đó, không tự sao chép sang mã khác.

Nhu cầu mới 10 EA bị dừng ở NCC-08/M01. Có thể xem xét NCC-09 qua quy trình nguồn cung và phê duyệt riêng, sau khi xác nhận chưa tồn tại đơn thay thế cho cùng nhu cầu. Không mua lại cả 100 hoặc 40 EA khi PO-08 vẫn được thực hiện.

### Đáp án 7

Tra cứu lịch sử PO, chứng từ vật tư và log phù hợp trước khi nhập lại. Xác nhận lần lưu đầu có tạo chứng từ hay không, số lượng, dòng và trạng thái hợp lệ. Nếu đã có GR-82 đúng 40 EA, tổng nhận là 100 EA và lượng còn lại là 0; không nhập thêm 40.

Nếu có chứng từ thừa, ghi nhận nguyên nhân và xử lý theo thủ tục điều chỉnh/đảo được phép. Không lấy timeout của giao diện làm bằng chứng duy nhất rằng giao dịch chưa được lưu.

### Đáp án 8

Cả ba kết luận đều sai trong tình huống.

1. Ngoại lệ ngày 07/06 chỉ cho hoàn tất phần còn lại PO-08; giữ thanh toán vẫn độc lập.
2. Kết quả ngày 16/06 là bác bỏ tài khoản mới. Tiếp tục dùng tài khoản cũ đã xác minh, theo quyết định có thẩm quyền.
3. Xác minh ngân hàng không tự gỡ khóa mua tại M01. Việc tiếp tục hoặc gỡ HOLD-08 cần được quyết định và lưu riêng.

Requester không có quyền tự gỡ giữ chỉ vì yêu cầu của họ đã được xem xét xong.

### Đáp án 9

Khóa tại một tổ chức không đủ để suy ra khóa trung tâm. Khóa mua không đủ để suy ra mọi hoạt động GR, IV và thanh toán đều dừng. Khả năng xử lý còn phụ thuộc loại khóa, phạm vi và thiết kế của môi trường.

Bằng chứng cần có gồm dữ liệu NCC/BP tại đúng M01 sau khi lưu; trạng thái khóa trung tâm và cấp tổ chức liên quan; ca tạo PO mới đến điểm lưu/phát hành; lịch sử PO-08 và ca GR cũ được duyệt; trạng thái hạch toán và giữ thanh toán; kết quả của kênh tích hợp đang dùng. Nếu có tổ chức đối chứng hợp lệ, bổ sung ca phạm vi tại đó.

### Đáp án 10

Sai lệch là 61 − 60 = 1 EA, tương ứng 100.000. Bản hóa đơn thử cần được giữ ở nháp/xử lý lỗi theo thiết kế; nhánh chính chỉ hạch toán 60 EA = 6.000.000 cho IV-81.

Phê duyệt nhận tiếp 40 EA không sửa sự kiện đã nhận ở GR-81 và không làm hóa đơn 61 EA trở thành đúng. IV-82 riêng ghi 40 EA sau GR-82. Không cộng bản sai 6.100.000 vào bộ số liệu của nhánh chính.

## 17. Tài liệu tham khảo và cách sử dụng

Các nguồn dưới đây phục vụ đối chiếu khái niệm và hành vi SAP. Dữ liệu TM-08 là tình huống thực hành của bài, không được lấy từ các trang tài liệu sản phẩm. Khi triển khai, chọn tài liệu đúng sản phẩm và release đang sử dụng; không áp dụng nguyên xi một ví dụ giao diện của release khác.

- [SAP Help — Supplier Purchasing Organization](https://help.sap.com/docs/SAP_S4HANA_CLOUD/3c916ef10fc240c9afc594b346ffaf77/05db3c5876ac9144e10000000a4450e5.html): tra dữ liệu nhà cung cấp ở cấp tổ chức mua hàng và thuộc tính khóa tương ứng.
- [SAP Help — Manage Business Partner Master Data](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/74b0b157c81944ffaac6ebc07245b9dc/e28f3bd8baff43b7a63287cf47ea5f60.html): đối chiếu vai trò và dữ liệu BP của nhà cung cấp.
- [SAP KBA 1900006 — ME21N: Vendor block for PO creation](https://userapps.support.sap.com/sap/support/knowledge/en/1900006): bản xem trước về tình huống vẫn tạo được PO cho vendor/BP bị khóa hoặc đánh dấu xóa. Không suy ra giải pháp đầy đủ từ bản xem trước.
- [SAP KBA 2139026 — Goods Receipt allowed for blocked Vendor](https://userapps.support.sap.com/sap/support/knowledge/en/2139026): bản xem trước về hành vi GR/thanh toán sau một số thao tác khóa vendor.
- [SAP Help — Supplier Master Record trong Quality Management](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/2bc3ee8d1c83404e8cf62418640004f2/9417bf53d25ab64ce10000000a174cb4.html): phân biệt phạm vi kiểm soát chất lượng tại supplier master và Q-info record.
- [SAP Help — Important Accounts for Invoice Verification](https://help.sap.com/docs/SAP_S4HANA_CLOUD_PE/af9ef57f504840d2b81be8667206d485/2d70b6531de6b64ce10000000a174cb4.html): vai trò tài khoản nhà cung cấp và GR/IR trong ghi nhận hóa đơn.
- [SAP Help — Invoices for Purchase Orders](https://help.sap.com/docs/SAP_ERP/b704a8db767040a08100adc846218964/be5eb6531de6b64ce10000000a174cb4.html): đọc thêm về thứ tự nhận hàng/hóa đơn và chênh lệch giá.
- [SAP Help — Manage Payment Blocks](https://help.sap.com/docs/SAP_S4HANA_CLOUD/031c345485b84c8c94265be9ef61d3a8/fb5d2d65546b434e967c5f1193854380.html): kiểm soát thanh toán ở cấp tài khoản nhà cung cấp và hóa đơn mở.

Khi chuyển bài thành kịch bản kiểm thử của dự án, đính kèm bảng ánh xạ mã thật, danh sách ca áp dụng, kết quả thực thi và hồ sơ ngoại lệ PO-08. Người đánh giá phải đọc được phạm vi nào đã được chứng minh, phần nào vẫn là yêu cầu chờ triển khai và công nợ đang ở mốc nào.
