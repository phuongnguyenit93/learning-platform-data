# Đối chiếu sổ cái với sổ chi tiết và các chiều tổ chức

Đối chiếu sổ cái không dừng ở câu hỏi “hai tổng có bằng nhau không?”. Người làm SAP Functional cần xác định hai báo cáo có cùng phạm vi, cùng thước đo và cùng thời điểm, sau đó kiểm tra số tiền đã được ghi vào đúng đối tác, tài khoản và chiều tổ chức hay chưa.

Một tổng khớp có thể che việc gán sai supplier hoặc profit center. Một tổng không khớp cũng có thể chỉ do một báo cáo lấy số dư cuối kỳ còn báo cáo kia chỉ lấy phát sinh tháng. Vì vậy, phải tìm bằng chứng trước khi sửa cấu hình hoặc tạo bút toán điều chỉnh.

Bài học này hướng dẫn một quy trình đối chiếu từ tổng đến chi tiết, phù hợp công việc kiểm chứng SAP về tài chính, chi phí, mua hàng, bán hàng và logistics. Các ca dùng số liệu giả định, có đủ điều kiện để tính toán và tách riêng đề bài với phần tự đối chiếu.

Sau khi học, bạn có thể:

- Chốt một bộ tham số thống nhất cho sổ cái và sổ chi tiết.
- Phân biệt số dư, phát sinh, khoản mục mở và giá trị theo ngày chốt.
- Đối chiếu AP/AR cùng các nguồn chi tiết khác với tài khoản G/L liên quan.
- Truy một chênh lệch qua company code, ledger, loại tiền và các chiều quản trị.
- Đọc entry view và general ledger view mà không cộng trùng dòng.
- Phân loại nguyên nhân, lập cầu nối chênh lệch và xác nhận kết quả sửa.

## 1. Phân biệt ba phép kiểm tra

| Phép kiểm tra | Câu hỏi chính | Điều chưa chứng minh được |
|---|---|---|
| Cân Nợ/Có | Chứng từ hoặc tập tài khoản có cân theo phạm vi thiết kế không? | Đúng đối tác, tài khoản, kỳ và chiều tổ chức |
| Đối chiếu tổng | Số dư/phát sinh của hai nguồn cùng phạm vi có khớp không? | Từng khoản mục và cách phân bổ chi tiết đều đúng |
| Đối chiếu chi tiết | Mỗi nghiệp vụ được nhận diện và phân bổ đúng không? | Chỉ đủ nếu tập dữ liệu kiểm tra bao phủ đúng phạm vi cần xác nhận |

Ví dụ, một hóa đơn 10 triệu bị ghi nhầm từ S100 sang S200. Cả hai supplier dùng cùng reconciliation account nên tổng AP và G/L vẫn có thể khớp. Muốn phát hiện, phải đối chiếu đối tác và chứng từ nguồn.

Ở chiều khác, G/L cuối tháng Có 95 triệu, còn danh sách chỉ gồm hóa đơn phát sinh trong tháng Có 50 triệu. Chênh 45 triệu chưa thể được gọi là “mất công nợ”; cần lấy số dư đầu kỳ, khoản thanh toán, credit memo và tiêu chí lựa chọn.

SAP S/4HANA dùng Universal Journal để tích hợp dữ liệu FI và CO, giảm lưu trữ trùng và nhu cầu đối chiếu kỹ thuật giữa hai cấu trúc độc lập. Kiến trúc ấy không thay việc xác nhận dữ liệu nguồn, phạm vi báo cáo và phân bổ nghiệp vụ đúng. [SAP Help: Universal Journal FAQ](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3eb1567cf97543c08087efb0936964e6/8b8e5695c4dc4749a706f9fa2f6bda92.html).

Không thiết kế một bước “ghi bút toán đồng bộ FI sang CO” chỉ vì hai báo cáo khác nhau. Hãy kiểm tra chúng có cùng tập journal entry, loại giá trị và đối tượng được chọn hay không.

## 2. Xác định “sổ chi tiết” đang nói đến điều gì

Có ít nhất hai nghĩa thường dùng:

- **Chi tiết G/L:** các dòng journal entry giải thích số dư hoặc phát sinh của một tài khoản.
- **Sổ phụ/nguồn nghiệp vụ:** supplier, customer, tài sản, vật tư hoặc đối tượng chi phí giải thích giá trị theo từng đối tượng chuyên môn.

Hai loại chi tiết không luôn có quan hệ một dòng tương ứng một dòng. Một dòng supplier có thể được phân tách theo nhiều profit center trong general ledger view. Một giao dịch logistics có thể sinh nhiều dòng kế toán; một số báo cáo chi tiết còn có dữ liệu kế hoạch hoặc thống kê ngoài phạm vi số đã ghi G/L.

| Phạm vi đối chiếu | Sổ chi tiết/nguồn cần đọc | Tài khoản hoặc thước đo G/L cần đối chiếu |
|---|---|---|
| Phải trả supplier | Số dư và khoản mục supplier | Reconciliation AP cùng các nhánh thay thế thuộc phạm vi |
| Phải thu customer | Số dư và khoản mục customer | Reconciliation AR cùng các nhánh thuộc phạm vi |
| Tài sản | Giá trị tài sản theo ledger/depreciation area và chỉ tiêu | Nguyên giá, hao mòn và các tài khoản liên quan đúng chỉ tiêu |
| Tồn kho | Giá trị theo vật tư/phạm vi định giá | Các tài khoản tồn kho đúng loại giá trị |
| GR/IR | Lịch sử nhận hàng và hóa đơn theo PO/item | Tài khoản GR/IR và khoản còn mở tương ứng |
| Chi phí | Giá trị thực tế theo cost center/order/WBS, khi áp dụng | Cùng tài khoản, loại giá trị và phạm vi ghi nhận |
| Chi tiết G/L | Dòng phát sinh trong kỳ | Số dư đầu cộng phát sinh ròng để giải thích số dư cuối |

Trong FI-AP/AR thông thường, giao dịch sổ phụ đồng thời cập nhật tài khoản reconciliation. Số dư của các đối tượng thuộc phạm vi cần khớp với tài khoản tổng hợp tương ứng. [SAP Help: Reconciliation Account for Account Type](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE_UPA/e55549ee96814207af9232a7688dd64a/d791d7531a4d414de10000000a174cb4.html?version=2022.3_UPA).

Không cộng số AP với số reconciliation để ra tổng nợ. Đó là hai cách nhìn cùng khoản phải trả, không phải hai nghĩa vụ độc lập.

## 3. Chốt bộ tham số đối chiếu trước khi lấy số

### 3.1. Phiếu phạm vi

Ghi các trường dưới đây cho cả hai phía:

```text
Môi trường và thời điểm trích xuất:
Company code:
Ledger / accounting principle:
Fiscal year và kỳ hoặc key date:
Loại tiền / currency type / display currency:
Thước đo: số dư đầu, phát sinh, số dư cuối hay open items:
Tài khoản và cách ánh xạ sổ phụ:
Trạng thái: posted / parked / noted / open / cleared:
Phạm vi thường, special G/L, alternative account:
Chiều tổ chức và nhóm phân cấp:
Bộ lọc, variant, quyền người chạy:
Quy ước dấu, đơn vị và làm tròn:
```

Nếu một báo cáo không hỗ trợ chọn ledger hoặc một chiều cần thiết, không gán ngầm rằng nó đại diện mọi ledger hoặc mọi chiều. Xác định ý nghĩa của nguồn dữ liệu, sau đó so với phần tương thích ở G/L hoặc lập cầu nối được giải thích.

### 3.2. Mỗi tham số có thể tạo một chênh lệch giả

| Tham số | Ví dụ lệch phạm vi |
|---|---|
| Company code | AP chỉ C100, G/L gồm C100 và C200 |
| Ledger | Một bên 0L, bên kia ledger khác hoặc cộng nhiều ledger |
| Ngày/kỳ | Một bên 30/06, bên kia dữ liệu đến 05/07 |
| Currency | Một bên VND company code currency, bên kia USD group currency |
| Chỉ tiêu | Một bên số dư cuối, bên kia chỉ phát sinh tháng |
| Trạng thái | Một bên đã ghi, bên kia gồm nháp hoặc noted item |
| Open item | Một bên mở tại ngày chốt, bên kia hiện đang mở |
| Special G/L | Một bên có ứng trước, bên kia chỉ công nợ thường |
| Nhóm đối tượng | Một bên toàn bộ supplier, bên kia chỉ một nhóm |
| Tổ chức | Một bên loại bỏ profit center trống hoặc nhóm đã thay đổi |
| Quyền | Người chạy chỉ được xem một phần company code/đối tượng |
| Đơn vị | Một bên VND, bên kia triệu VND hoặc làm tròn hàng nghìn |

Đầu tiên hãy ghi chênh lệch **quan sát được**, chưa gọi nó là lỗi hệ thống. Sau khi đồng nhất phạm vi, phần còn lại mới là chênh lệch cần điều tra sâu.

### 3.3. Số dư đầu, phát sinh và số dư cuối

Nếu quy ước Nợ dương, Có âm:

```text
Số dư cuối = Số dư đầu + Phát sinh Nợ − Phát sinh Có
Chênh lệch = Giá trị G/L đã chuẩn hóa − Giá trị chi tiết đã chuẩn hóa
```

Trong báo cáo quản lý AP dùng số Có công nợ là số dương, có thể trình bày:

```text
Phải trả cuối = Phải trả đầu + Hóa đơn tăng nợ
               − Credit memo giảm nợ − Thanh toán
```

Đây là hai quy ước dấu khác nhau cho cùng logic. Chọn một quy ước và ghi rõ; không lấy số Có dương từ báo cáo AP so trực tiếp với số Có âm của một tệp G/L rồi kết luận lệch gấp đôi.

Khi năm tài chính thay đổi, phải xác nhận số dư đầu/carryforward và cách báo cáo đưa nó vào chỉ tiêu. Đối với tài khoản P&L, cách chuyển số sang năm mới khác tài khoản bảng cân đối; không sao chép một công thức báo cáo mà bỏ ý nghĩa tài khoản.

## 4. Ngày chốt và trạng thái khoản mục

### 4.1. “Đang mở” khác “mở tại ngày chốt”

Một hóa đơn ghi ngày 20/06 và được clear ngày 05/07:

- Tại key date 30/06, hóa đơn vẫn là khoản mở.
- Khi chạy báo cáo hiện tại sau 05/07, hóa đơn có thể không nằm trong danh sách currently open.
- Dùng danh sách currently open để đối chiếu số dư 30/06 sẽ bỏ khoản này.

Ứng dụng line item cho phép lựa chọn trạng thái và ngày chốt theo khả năng của từng báo cáo. Ví dụ, Manage Supplier Line Items có các tiêu chí Company Code, Open Items, Open on Key Date và Item Type trong quy trình SAP mô tả. [SAP Help: View Supplier Line Items](https://help.sap.com/docs/s4hana-cloud-best-practices/accounts-payable-j60-at/view-supplier-line-items?locale=en-US&state=PRODUCTION&version=2608).

Cần kiểm tra không chỉ posting date mà cả clearing date và trạng thái phù hợp với ngày chốt. Chứng từ bị clear sau ngày chốt vẫn có thể cần xuất hiện trong tập mở tại ngày chốt.

### 4.2. Ngày trích xuất cũng phải được lưu

Hai tệp cùng ghi key date 30/06 nhưng được trích khác thời điểm vẫn có thể khác nếu có bút toán được nhập sau và ghi hồi về kỳ 06 hoặc có xử lý thay đổi liên quan. Không xóa tệp cũ rồi chỉ ghi rằng báo cáo “tự hết lệch”.

Lưu thời điểm chạy, variant và tập chứng từ liên quan. Nếu cần làm lại vì dữ liệu thay đổi sau lần đối chiếu, ghi lý do và phiên bản kết quả mới.

Ngày chốt phục vụ xác định dữ liệu của một thời điểm; nó không đồng nghĩa ngày người dùng chạy báo cáo. SAP phân biệt các khái niệm ngày lựa chọn và ngày trình bày trong các ứng dụng báo cáo. [SAP Help: Date Fields for Data Selection](https://help.sap.com/docs/SAP_S4HANA_CLOUD/6b39bd1d0e5e4099a5b65d835c29c696/b654c6dfd40b4e41890a5bb98a496eec.html?locale=en-US&source=redirect).

### 4.3. Khoản mục mở Nợ phải được tính cùng khoản mở Có

Trong AP, partial payment có thể để cả hóa đơn Có và payment Nợ ở trạng thái mở. Nếu chỉ cộng hóa đơn, số đó không phải số dư ròng công nợ. Credit memo hoặc khoản trả thừa cũng cần được đọc theo dấu phù hợp.

Do đó, một báo cáo tuổi nợ hoặc danh sách hóa đơn chưa thanh toán cần được hiểu đúng chỉ tiêu trước khi đối chiếu. Cột “tổng hóa đơn” và cột “số dư ròng” có thể trả lời hai câu hỏi khác nhau.

## 5. Chọn báo cáo và cấp chi tiết phù hợp

### 5.1. Từ số dư đến dòng phát sinh

Trong hệ thống có các ứng dụng tương ứng, có thể bắt đầu bằng Trial Balance để đọc số dư Nợ/Có theo kỳ và ledger, rồi truy xuống dòng G/L. Trial Balance có mục tiêu và cách trình bày khác báo cáo tài chính sử dụng hierarchy hoặc contra node; không coi mọi subtotal của hai báo cáo là chỉ tiêu tương đương. [SAP Help: Trial Balance](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/5fd7a355a1d07b43e10000000a4450e5.html).

Với Display Line Items in General Ledger (F2217), đọc đúng ledger, tài khoản và các bộ lọc. Ứng dụng không hiển thị balances carried forward như các dòng phát sinh thông thường; vì vậy, tổng các dòng kỳ hiện tại không tự bằng số dư cuối đã bao gồm đầu kỳ. Có thể phân tích theo profit center hoặc segment trong phạm vi dữ liệu được cung cấp. [SAP Help: Display Line Items in General Ledger](https://help.sap.com/docs/r/0fa84c9d9c634132b7c4abb9ffdd8f06/latest/en-US/bd874158706b9144e10000000a4450e5.html).

Quy trình thực hành:

1. Lưu số dư đầu, phát sinh Nợ/Có và số dư cuối của tài khoản.
2. Đọc các dòng của đúng kỳ, dùng chúng giải thích phần phát sinh.
3. Nối lại số dư đầu để kiểm tra số dư cuối.
4. Nếu cần giải thích số dư đầu, mở kỳ/năm trước hoặc nguồn carryforward thích hợp thay vì tìm dòng đầu kỳ trong danh sách không cung cấp nó.

### 5.2. Entry view và general ledger view

Entry view thể hiện các dòng được nhập hoặc chuyển từ phân hệ nguồn. General ledger view theo ledger có thể thể hiện dòng đã split và các dòng clearing bổ sung. [SAP Help: Document Display](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/651d8af3ea974ad1a4d74449122c620e/e950d7531a4d424de10000000a174cb4-760.html).

Không gộp toàn bộ dòng của hai view vào một bảng rồi cộng tiền. Đó là các góc nhìn liên quan của cùng nghiệp vụ, không phải hai tập phát sinh cần cộng.

Khi đối chiếu:

- Dùng entry view để đọc cấu trúc nguồn và tài khoản đối tác được nhập.
- Dùng general ledger view để kiểm tra phân bổ theo ledger, profit center hoặc segment.
- So tổng sau khi đưa về cùng đối tượng và độ chi tiết.
- Lưu quan hệ một-nhiều khi một dòng nguồn được tách thành nhiều dòng G/L.

Số dòng khác nhau chưa chứng minh thiếu hoặc trùng chứng từ. Trước khi đếm dòng, phải xác định độ chi tiết của hai nguồn.

### 5.3. Không nối dữ liệu bằng số chứng từ đơn lẻ

Trong cùng hệ thống/client, khóa chứng từ FI cần company code, document number và fiscal year. Khi nối dòng, còn cần định danh dòng và ngữ cảnh view/ledger của dữ liệu đang dùng. Nếu gom nhiều hệ thống, phải giữ định danh nguồn.

Một số chứng từ nguồn như PO, material document hoặc billing có hệ thống số riêng. Dùng liên kết nghiệp vụ và thông tin tham chiếu được cung cấp; không giả định số FI bằng số tài liệu nguồn.

Một phép nối nhiều-nhiều có thể làm số tiền nhân lên dù dữ liệu SAP gốc đúng. Ví dụ, gắn giá trị đầu hóa đơn 30 triệu vào hai dòng G/L split rồi cộng cột giá trị đầu sẽ cho 60 triệu. Cần giữ giá trị đầu ở cấp đầu chứng từ hoặc phân tích đúng các số tiền dòng thay vì cộng lặp.

## 6. Các chiều tổ chức cần đối chiếu

### 6.1. Mỗi chiều trả lời một câu hỏi khác nhau

| Chiều/đối tượng | Câu hỏi được hỗ trợ | Lưu ý khi đối chiếu |
|---|---|---|
| Company code | Bộ sổ độc lập đang xét thuộc đơn vị nào? | Không gộp đơn vị khác rồi gọi là số dư một company code |
| Controlling area | Phạm vi tổ chức của kế toán quản trị nào? | Không dùng thay company code khi so số tài chính |
| Profit center | Trách nhiệm quản trị/lợi nhuận thuộc phần nào? | Kiểm tra gán thực tế, hiệu lực và quy tắc suy diễn |
| Segment | Báo cáo theo bộ phận được phân loại thế nào? | Kiểm tra nguồn suy diễn và độ đầy đủ của dữ liệu |
| Cost center | Chi phí được giao cho đơn vị chịu trách nhiệm nào? | Không phải mọi dòng bảng cân đối đều có cost center |
| Internal order/WBS | Chi phí được tập hợp cho công việc/dự án nào? | Giữ đúng phạm vi thực tế, thống kê, phân bổ và settlement |
| Plant/phạm vi định giá | Dữ liệu logistics và giá trị thuộc phạm vi vận hành nào? | Không mặc định mọi dòng FI có plant hoặc plant thay được company code |
| Trading partner | Giao dịch nội bộ liên quan đơn vị đối tác nào? | Không mặc định số gross nội bộ đã được loại trừ hợp nhất |

Company code, controlling area và profit center có vai trò tổ chức khác nhau. Profit center phục vụ cấu trúc quản trị; segment có thể được suy diễn từ gán profit center theo thiết kế. [SAP Learning: Organizational Units for Cost Center Accounting](https://learning.sap.com/courses/configuring-cost-center-accounting/describing-the-organizational-units-on-which-cost-center-accounting-is-based_c2f992a3-b04f-4bf0-ad28-55c5fa7fdc3b), [Creating Profit Centers and Segments](https://learning.sap.com/courses/basics-of-customizing-for-financial-accounting-gl-ap-ar-in-sap-s-4hana/creating-profit-centers-and-segments).

Không có một quy tắc duy nhất rằng mọi chiều đều có thể cộng lên nhau thành một cây đơn giản. Một tài khoản có thể phân tích theo profit center, một chiều khác theo cost center; hai phân tổ đó cần cùng tập phát sinh nhưng không cộng chung các subtotal thành tổng mới.

### 6.2. Giữ cả giá trị trống

Giả sử G/L có chi phí 100 triệu, chia theo profit center:

| Profit center | Số tiền |
|---|---:|
| PC_A | 60 triệu |
| PC_B | 30 triệu |
| Trống/chưa được gán trong dữ liệu đang xét | 10 triệu |
| Tổng | 100 triệu |

Nếu xuất báo cáo chỉ chọn PC_A và PC_B, tổng còn 90 triệu. Khoản thiếu 10 triệu cần được khoanh vào nhóm trống, sau đó xác định đó là điều kiện được phép hay lỗi phân bổ. Không gán tùy ý vào PC_A chỉ để bảng hết chênh.

Tương tự, khi cộng các nút phân cấp, chỉ cộng một cấp không chồng lấn. Cộng cả nút cha 100 triệu lẫn hai nút con tổng 100 triệu sẽ thành 200 triệu do cách cộng, không phải do kế toán ghi đôi.

### 6.3. Không mặc định mọi profit center phải tự cân

Document splitting có thể phân tách dòng và tạo điều kiện zero balance theo các đặc tính được cấu hình. Nó không có nghĩa mọi hệ thống, ledger hoặc mọi chiều đều tự động có báo cáo tài chính đầy đủ theo profit center. Cần biết các đặc tính và quy tắc thực sự áp dụng. [SAP Help: Document Splitting](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/a8aaa72cb39a48528b39b61623c15baa/4911c9cc2a934a18e10000000a42189b.html).

Nếu kiểm tra số dư Nợ/Có theo segment, hãy xem mục tiêu thiết kế có yêu cầu cân theo segment không, các tài khoản clearing phát sinh có thuộc phạm vi báo cáo không và có loại bỏ dòng trống hay không.

Một bộ số cân theo profit center vẫn có thể gán sai trách nhiệm. Zero balance là kiểm tra cấu trúc, không phải chứng minh chi phí thực sự thuộc đúng bộ phận.

## 7. Ca thực hành: giải thích chênh lệch công nợ tại ngày chốt

### 7.1. Phạm vi và dữ kiện

Mọi mã và số tiền dưới đây là giả định học tập. Các tài khoản không phải mã SAP mặc định.

Phạm vi cần xác nhận:

```text
Company code: C100
Ledger G/L cần đối chiếu: 0L
Ngày chốt: 30/06/2026
Loại tiền: company code currency, VND
Đơn vị bảng số liệu: triệu VND
Đối tượng: công nợ supplier thường
Reconciliation account thường: R_AP
Trạng thái: các khoản đã ghi, mở tại ngày chốt
```

Các báo cáo sổ phụ của ca được xác nhận có phạm vi dữ liệu tương thích với ledger 0L. Không có thuế, tỷ giá, đánh giá lại, reclassification, chiết khấu, noted item, số nháp hoặc nghiệp vụ khác ngoài dữ kiện.

S100 và S200 đều dùng R_AP cho khoản thường. Ngày 31/05, số dư đầu của chúng lần lượt Có 40 và Có 20 triệu. Hai số dư đầu là hai hóa đơn riêng O100 và O200 chưa thanh toán.

| Ngày | Chứng từ | Supplier | Nghiệp vụ | Tăng/giảm công nợ thường |
|---|---|---|---|---:|
| Trước kỳ 06 | O100 | S100 | Hóa đơn còn mở đầu kỳ | Có 40 |
| Trước kỳ 06 | O200 | S200 | Hóa đơn còn mở đầu kỳ | Có 20 |
| 10/06 | I100 | S100 | Hóa đơn dịch vụ | Có 30 |
| 15/06 | I200 | S200 | Hóa đơn dịch vụ | Có 20 |
| 20/06 | C200-CR | S200 | Credit memo, chưa clear | Nợ 5 |
| 25/06 | P100 | S100 | Partial payment cho I100, chưa clear | Nợ 10 |
| 05/07 | P200 | S100 | Thanh toán đủ và clear riêng O100 | Nợ 40, thuộc kỳ 07 |

Không có ghi hồi tố hoặc giao dịch khác sau lần trích xuất. Ngày 30/06, các khoản thường trong kỳ 06 và hai số dư đầu vẫn mở. Khi chạy báo cáo hiện tại sau 05/07, O100 và payment P200 đã được clear với nhau; không thay đổi phương pháp partial payment của I100/P100.

Ngoài phạm vi công nợ thường:

- C100 có một khoản ứng trước thực tế special G/L Nợ 8 triệu ngày 25/06, được ghi qua supplier vào tài khoản tổng hợp khác R_ADV.
- Company code C200 có công nợ thường Có 12 triệu tại 30/06, hoàn toàn độc lập với C100.
- Không có số tiền nào của hai dòng bổ sung này được gộp vào R_AP của C100.

### 7.2. Đề bài

Tính số dư công nợ thường C100 tại 30/06. Sau đó giải thích bốn kết quả sau, không sửa bút toán chỉ để đưa các số về bằng nhau:

1. G/L R_AP của C100/0L tại 30/06: Có 95 triệu.
2. Báo cáo supplier currently open sau 05/07, chỉ khoản thường C100: Có ròng 55 triệu.
3. Báo cáo supplier tại 30/06 gộp khoản thường và ứng trước: Có ròng 87 triệu.
4. Báo cáo G/L công nợ thường tại 30/06 gộp C100 và C200: Có 107 triệu.

Một người khác xuất riêng phát sinh kỳ 06 của R_AP, tính Có ròng 35 triệu và kết luận G/L thiếu 60 triệu. Hãy chỉ ra điều kiện còn thiếu trong phép so sánh này.

### 7.3. Tính số dư theo supplier và tài khoản

Dùng số Có công nợ là dương trong phần tính này:

```text
S100 tại 30/06 = 40 + 30 − 10 = 60 triệu Có
S200 tại 30/06 = 20 + 20 − 5 = 35 triệu Có
Tổng công nợ thường = 60 + 35 = 95 triệu Có
```

Cầu nối số dư:

| Thành phần | Số tiền |
|---|---:|
| Công nợ thường đầu kỳ | Có 60 |
| Hóa đơn tăng trong kỳ | Có 50 |
| Credit memo | Nợ 5 |
| Partial payment | Nợ 10 |
| Phát sinh ròng kỳ 06 | Có 35 |
| Công nợ thường cuối kỳ | Có 95 |

Số dư đầu Có 60 cộng phát sinh ròng Có 35 giải thích số dư cuối Có 95. Danh sách chỉ có dòng kỳ 06 không thiếu 60 triệu; nó đang không bao gồm số dư đầu trong chỉ tiêu đã chọn.

Về khoản mục mở tại 30/06:

```text
Tổng hóa đơn mở Có = 40 + 20 + 30 + 20 = 110 triệu
Tổng khoản mở Nợ = 5 + 10 = 15 triệu
Số dư mở ròng = Có 110 − Nợ 15 = Có 95 triệu
```

Không gọi 110 triệu là số dư ròng phải trả. Không ghi thêm Nợ/Có 15 triệu vào R_AP vì các khoản giảm nợ đã có trong ca.

### 7.4. Lập cầu nối từng báo cáo

| Số quan sát | Nguyên nhân khác phạm vi | Cầu nối về chỉ tiêu cần xác nhận |
|---|---|---|
| 55 triệu currently open | Loại O100 đã được clear ngày 05/07 khỏi trạng thái mở hiện tại | Bổ sung lại 40 triệu còn mở tại 30/06: 55 + 40 = 95 |
| 87 triệu gộp special G/L | Gộp công nợ thường Có 95 và ứng trước Nợ 8 | Tách ứng trước để so riêng R_AP: 87 + 8 = 95 |
| 107 triệu gộp company code | Có thêm C200 12 triệu | Giới hạn C100: 107 − 12 = 95 |
| 35 triệu phát sinh kỳ 06 | Chỉ lấy biến động kỳ, chưa có đầu kỳ | Cộng số dư đầu: 35 + 60 = 95 |

Mỗi dòng là một phép so sánh độc lập từ dữ kiện. Không cộng tất cả 40, 8, 12 và 60 vào cùng một báo cáo vì chúng không phải những lỗi đồng thời của một tệp.

Kết luận: số R_AP Có 95 triệu khớp công nợ thường C100 tại 30/06 trong phạm vi được giao. Các số khác được giải thích bằng tiêu chí chọn. Việc giải thích này chưa xác nhận mọi chi tiết tổ chức của I100 đều đúng; cần kiểm tra tiếp ở phần sau.

## 8. Ca chiều tổ chức: tổng khớp nhưng phân bổ sai

### 8.1. Dữ kiện phân bổ của I100

Chỉ xét hóa đơn I100 trị giá 30 triệu của ca trước, không cộng thêm một hóa đơn mới.

Thiết kế đã xác nhận:

| Đối tượng | Gán hợp lệ tại ngày ghi |
|---|---|
| Cost center CC_A | Profit center PC_A, segment SEG_A |
| Cost center CC_B | Profit center PC_B, segment SEG_B |

Chứng từ dịch vụ đã duyệt yêu cầu phân bổ Nợ chi phí 18 triệu cho CC_A và 12 triệu cho CC_B. Cấu hình document splitting của ca được kiểm thử để phân bổ dòng supplier theo các chiều tương ứng với dòng chi phí. Không có thuế hoặc dòng bổ sung khác trong mô hình hiển thị rút gọn này.

Người nhập đã ghi ba dòng chi phí:

| Dòng | Số tiền Nợ | Cost center nhập | Kết quả chiều trên chứng từ |
|---|---:|---|---|
| 1 | 18 triệu | CC_A | PC_A / SEG_A |
| 2 | 2 triệu | CC_A, nhập sai; đáng ra CC_B | PC_A / SEG_A |
| 3 | 10 triệu | CC_B | PC_B / SEG_B |

Dòng supplier ở entry view Có 30 triệu. Trong general ledger view, dòng công nợ được split thành Có 20 triệu PC_A/SEG_A và Có 10 triệu PC_B/SEG_B theo dữ liệu đã ghi.

### 8.2. Kiểm tra tổng và từng chiều

| Phạm vi | Đúng theo chứng từ nguồn đã duyệt | Thực tế đã ghi | Chênh thực tế − đúng |
|---|---:|---:|---:|
| Toàn hóa đơn | 30 triệu | 30 triệu | 0 |
| PC_A / SEG_A | 18 triệu | 20 triệu | +2 triệu |
| PC_B / SEG_B | 12 triệu | 10 triệu | −2 triệu |

Hóa đơn cân và tổng AP/G/L của nó vẫn khớp 30 triệu. Hai chênh lệch +2 và −2 triệt tiêu ở tổng nhưng phản ánh sai trách nhiệm chi phí.

Trong dữ kiện này, splitting đã làm theo các dòng chi phí nhận được. Nguyên nhân được chứng minh là chọn sai cost center cho dòng 2 triệu, không phải hệ thống làm mất 2 triệu hoặc tỷ lệ split tự nhiên bị sai. Nếu dữ kiện master hoặc quy tắc suy diễn khác, cần điều tra chúng; không kết luận trước khi đọc dòng thực tế.

### 8.3. Một dòng sổ phụ có thể khớp nhiều dòng G/L

Đối chiếu phần công nợ của I100:

```text
Entry/sổ phụ: Supplier S100 Có 30 triệu
General ledger view:
    R_AP / PC_A Có 20 triệu
    R_AP / PC_B Có 10 triệu
Tổng cùng phạm vi: Có 30 triệu
```

Đây là quan hệ một-nhiều, không phải hai công nợ mới. Khi xuất dữ liệu, không nhân giá trị đầu 30 triệu lên mỗi dòng split rồi cộng thành 60 triệu.

Trong mô hình rút gọn của ca, entry view có ba dòng chi phí và một dòng supplier; general ledger view có thể hiện ba dòng chi phí và hai dòng công nợ đã split. Số dòng khác nhau phù hợp thiết kế; mục tiêu là số tiền và phân bổ đúng, không phải số dòng bằng nhau.

### 8.4. Cách xác nhận sau sửa

Dùng quy trình sửa chứng từ nguồn hoặc đảo/ghi lại được phép cho nghiệp vụ, thời điểm và trạng thái hiện tại. Không giả định mọi trường trên chứng từ đã ghi đều sửa trực tiếp được.

Điều kiện cần chứng minh sau sửa:

- Tổng hóa đơn và công nợ vẫn là 30 triệu, không có hóa đơn trùng.
- Chi phí thực tế thuộc CC_A 18 triệu và CC_B 12 triệu.
- Profit center/segment của các dòng tương ứng đúng thiết kế.
- Dòng reconciliation trong general ledger view phân bổ theo kết quả đúng.
- Các chứng từ đảo/sửa có liên kết và tác động ròng được giải thích.
- Tổng 95 triệu của ca công nợ chỉ thay đổi nếu phương án sửa tạo chênh lệch kỳ hoặc trạng thái cần lập cầu nối; không bỏ qua tác động thời điểm.

Khi kiểm thử lại, giữ cùng phạm vi báo cáo. Nếu chứng từ sửa được ghi ở một kỳ khác, phải giải thích cả kỳ gốc và kỳ sửa theo quy trình, thay vì tuyên bố số tháng cũ đã tự thay đổi.

## 9. Áp dụng sang tài sản, logistics và chi phí

### 9.1. Tài sản: so cùng chỉ tiêu và cơ sở định giá

Không lấy nguyên giá so với net book value. Với một ca đơn giản có nguyên giá 100 triệu và hao mòn lũy kế 30 triệu, giá trị còn lại là 70 triệu. Số 70 triệu không thể khớp riêng tài khoản nguyên giá 100 triệu nếu bỏ tài khoản hao mòn.

Cần chốt company code, ledger, depreciation area, kỳ và loại tiền; đồng thời chọn số **đã ghi** nếu mục tiêu là đối chiếu G/L đã ghi sổ. Giá trị khấu hao kế hoạch hoặc dự báo không phải cùng thước đo với khấu hao đã ghi. SAP Asset Balances phân biệt các nhóm chỉ tiêu planned/posted và cho phép giới hạn các tham số liên quan. [SAP Help: Asset Balances](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ee6ff9b281d8448f96b4fe6c89f2bdc8/725caef5864849e9b47ac9bd65dfc2d5.html?q=CDS+views).

Lập bảng cầu nối:

| Chỉ tiêu | Nguồn chi tiết | G/L tương ứng |
|---|---|---|
| Nguyên giá | Tài sản theo chỉ tiêu acquisition/production cost đã ghi | Tài khoản nguyên giá thuộc phạm vi |
| Hao mòn lũy kế | Chỉ tiêu đã ghi theo loại khấu hao và cơ sở định giá | Tài khoản hao mòn tương ứng |
| Giá trị còn lại | Nguyên giá trừ hao mòn và các điều chỉnh áp dụng | Kết hợp đúng các tài khoản/chỉ tiêu |

Nếu tổng tài sản khớp nhưng một asset class hoặc profit center lệch, tiếp tục truy tài sản và chứng từ. Không thực hiện một bút toán tổng để che sai phân loại chi tiết.

### 9.2. Tồn kho: thống nhất loại giá trị và phạm vi định giá

Số lượng tồn kho không thể so trực tiếp với số dư tiền. Cần xác định báo cáo giá trị nào, loại tồn nào, phạm vi định giá và tài khoản nào được dùng.

Một giá trị “100 chiếc × 200.000 VND” chỉ là kỳ vọng hợp lệ nếu giả định giá và cách định giá của ca thực sự phù hợp. Nếu có nhiều mức giá, chênh lệch, điều chỉnh cuối kỳ hoặc loại tồn đặc biệt, phải lập cầu nối theo thiết kế thay vì nhân toàn bộ số lượng với một mức giá tùy chọn.

Khi nhận chênh lệch logistics–FI, kiểm tra:

- Chứng từ vật tư và chứng từ kế toán liên quan.
- Ngày ghi, kỳ và phần giá trị có hoặc không thuộc tài khoản đang so.
- Plant/phạm vi định giá, material, loại tồn và loại tiền.
- Các điều chỉnh định giá nằm trong hoặc ngoài số chi tiết.
- Những bước nguồn đã hoàn tất và những bước kế toán còn lỗi, nếu ứng dụng có trạng thái như vậy.

Không tạo movement mới để “bù” giá trị khi chưa biết chứng từ cũ đã ghi những gì.

### 9.3. GR/IR: số dư khác không có thể có lý do nghiệp vụ

Ca giả định độc lập: nhận 60 chiếc giá 100.000 VND, đã có hóa đơn 40 chiếc cùng giá; không thuế, chênh lệch, trả hàng hoặc nghiệp vụ khác.

```text
GR có giá trị: 60 × 100.000 = 6.000.000 VND
Invoice đối ứng: 40 × 100.000 = 4.000.000 VND
GR/IR còn Có: 2.000.000 VND
```

Số dư phù hợp 20 chiếc đã nhận chưa có hóa đơn trong giả định. Mục tiêu không phải đưa mọi PO/item về zero bất kể trạng thái giao hàng; mục tiêu là giải thích đúng phần còn mở, phát hiện sai giá/lượng và xử lý những mục cần hành động.

Nếu tổng GR/IR bằng không nhưng một PO còn Có 2 triệu và một PO khác còn Nợ 2 triệu, hai khoản có thể đang bù nhau ở tổng. Cần đối chiếu theo PO/item và chứng từ liên quan, không đóng cả hai chỉ vì tổng tài khoản zero.

### 9.4. Chi phí: chọn cùng dữ liệu thực tế

Với cost center/order/WBS, xác định đang nhìn actual, plan, commitment hay chỉ tiêu thống kê. Không cộng mọi loại giá trị rồi so với actual expense G/L.

Cũng cần biết báo cáo có bao gồm phân bổ, reposting hoặc settlement trong kỳ hay không. Một khoản chi phí ban đầu ghi tại cost center rồi được phân bổ đi có thể xuất hiện ở nhiều giai đoạn của luồng; cộng các góc nhìn mà không phân biệt gửi/nhận sẽ làm sai tổng.

Universal Journal hỗ trợ tích hợp FI/CO, nhưng kiểm tra nghiệp vụ vẫn phải dùng cùng tài khoản, kỳ, ledger, loại tiền và tập đối tượng. Tổng chi phí công ty khớp chưa chứng minh từng cost center được giao đúng.

## 10. Quy trình khoanh vùng chênh lệch

### Bước 1: Ghi nhận hiện tượng bằng con số

Lưu hai số, đơn vị, dấu và tiêu chí chọn. Ví dụ: “G/L R_AP C100/0L tại 30/06 Có 95 triệu; supplier export Có 55 triệu, currently open sau 05/07”. Cách viết này có dữ kiện để tìm nguyên nhân; câu “sổ cái bị lệch 40 triệu” chưa đủ.

### Bước 2: Kiểm tra cùng thước đo và phạm vi

So phiếu phạm vi của hai báo cáo. Kiểm tra key date, số dư đầu, ledger, currency và các nhánh khoản mục trước khi tìm lỗi cấu hình sâu. Nếu khác, chạy lại hoặc lập cầu nối có thể kiểm chứng.

Không đổi tiêu chí để số tình cờ bằng nhau. Mọi bộ lọc được thay phải có lý do theo mục tiêu đối chiếu.

### Bước 3: Tách đến nhóm nhỏ nhất có ý nghĩa

Đi từ company code → ledger → tài khoản → loại khoản mục → đối tác/nguồn → chiều tổ chức → chứng từ/dòng, tùy trường hợp.

Giữ cả các dòng âm, trống và ngoài nhóm. Nếu một phần bị loại khỏi phép cộng, ghi thành một hàng cầu nối rõ ràng.

### Bước 4: Đối chiếu chứng từ và nguồn

Đọc số chứng từ đầy đủ, trạng thái, ngày, tài khoản, đối tác và các chiều đã ghi. Theo liên kết về PO, invoice, billing, asset hoặc đối tượng chi phí.

Nếu dùng file xuất, kiểm tra phép nối, dòng tổng/subtotal, đơn vị, dữ liệu bị cắt do giới hạn xuất và các cột tiền khác nhau. Không suy lỗi SAP từ một bảng Excel đã nối sai.

### Bước 5: Phân loại nguyên nhân

| Nhóm | Bằng chứng thường gặp | Hướng hành động |
|---|---|---|
| Khác tiêu chí báo cáo | Số khớp sau khi dùng đúng key date/phạm vi | Lưu variant và hướng dẫn chọn; không tạo bút toán |
| Khác chỉ tiêu | Số dư cuối so với phát sinh, gross so với net | Lập cầu nối và dùng đúng thước đo |
| Mapping/khai thác dữ liệu | Nối lặp, thiếu khóa, cộng subtotal | Sửa logic dữ liệu và kiểm tra lại tập gốc |
| Sai dữ liệu đầu vào | Chọn sai supplier/cost center như ca I100 | Sửa chứng từ theo quy trình và phòng ngừa tái diễn |
| Sai master/derivation | Gán hoặc hiệu lực không đúng thiết kế | Sửa master/quy tắc; đánh giá chứng từ đã ghi |
| Thiếu bước xử lý | Chứng từ nguồn hoặc tác vụ cần thiết còn chờ/lỗi | Xử lý đúng bước với kiểm soát tránh trùng |
| Cấu hình/phân quyền | Khác nơi quản lý, mapping tài khoản hoặc quyền che dữ liệu | Giao nhóm tương ứng với khóa và log cụ thể |
| Nghi ngờ bất nhất kỹ thuật | Phạm vi đã thống nhất nhưng dấu vết không giải thích được | Bảo toàn bằng chứng và dùng công cụ hỗ trợ đúng phiên bản |

Không chọn nhóm cuối chỉ vì chưa tìm được nguyên nhân trong vài phút. Cần có bằng chứng đã loại trừ các khác biệt thông thường.

### Bước 6: Chọn cách sửa theo nguyên nhân

Một sai lệch báo cáo không cần bút toán. Một hóa đơn sai đối tác không được chữa chỉ bằng bút toán tổng vào một tài khoản khác. Một dòng sai chiều có thể cần chỉnh nguồn hoặc đảo/ghi lại, tùy khả năng và trạng thái của quy trình.

Sửa cấu hình hoặc master cũng không có nghĩa toàn bộ chứng từ cũ tự thay đổi. Phải xác định tác động lên dữ liệu đã ghi và quy trình điều chỉnh cần dùng. Khi kỳ hoặc chứng từ đã có xử lý tiếp, phối hợp đúng chủ quy trình và giữ liên kết.

### Bước 7: Kiểm thử lại và đóng có điều kiện

Chạy lại cùng phép đối chiếu sau sửa; nếu phạm vi hoặc thời điểm thay đổi thì ghi cầu nối. Xác nhận:

- Chênh lệch cần xử lý đã được giải thích hoặc khắc phục.
- Từng đối tượng và chiều liên quan đúng, không chỉ tổng.
- Không có chứng từ nguồn, công nợ, tồn kho hoặc chi phí trùng.
- Tác động kỳ gốc/kỳ sửa và các khoản còn mở được trình bày rõ.
- Hồ sơ lưu số chứng từ, bằng chứng và người chịu trách nhiệm.

Một ngoại lệ được giải thích không nhất thiết là lỗi đã sửa. Ví dụ, GR/IR còn mở do chưa nhận hóa đơn có thể được chấp nhận với chủ sở hữu và việc theo dõi phù hợp, trong khi sai supplier vẫn cần hành động.

## 11. Hồ sơ đối chiếu và bàn giao

Một bộ bằng chứng gọn nên có:

```text
Mã đối chiếu / quy trình:
Môi trường, ngày chạy và phiên bản dữ liệu:
Company code, ledger, năm/kỳ, key date:
Loại tiền, đơn vị, quy ước dấu:
Tài khoản và nguồn chi tiết:
Variant/bộ lọc của từng báo cáo:
Số G/L:
Số chi tiết:
Chênh lệch ban đầu:
Cầu nối do phạm vi/chỉ tiêu:
Chênh lệch chưa giải thích:
Các chứng từ/dòng và chiều tổ chức liên quan:
Nguyên nhân đã xác nhận:
Người xử lý / hành động:
Điều kiện kiểm thử lại:
Kết quả sau xử lý / ngoại lệ còn theo dõi:
```

Ví dụ kết luận của ca chính:

> Công nợ thường C100 tại 30/06/2026 là Có 95 triệu VND và khớp R_AP trong ledger 0L theo phạm vi được chọn. Khoản 40 triệu đã clear ngày 05/07 giải thích khác biệt với currently open. Hóa đơn I100 còn lỗi phân bổ 2 triệu từ PC_B sang PC_A; tổng khớp chưa đủ đóng lỗi chiều tổ chức.

Kết luận này tách điều đã đạt và ngoại lệ cần xử lý. Không ghi “đã đối chiếu xong toàn bộ tài chính” chỉ từ một tài khoản hoặc một ca mẫu.

Chỉ đặt ngưỡng làm tròn hoặc chấp nhận chênh lệch khi dự án đã xác định rõ cơ sở và giới hạn. Không dùng một ngưỡng số tiền để bỏ qua sai đối tác, sai company code hoặc sai chiều có ý nghĩa nghiệp vụ.

## 12. Bài tập tự thực hành

Các bài độc lập, không cộng dữ kiện với ca tháng 06 trừ khi nhắc trực tiếp. Mọi số liệu là giả định học tập.

### Bài 1: Số dư và phát sinh

Tài khoản AP có số dư đầu Có 80 triệu, hóa đơn trong kỳ Có 45 triệu, credit memo Nợ 5 triệu và thanh toán Nợ 30 triệu. Không có nghiệp vụ khác.

Tính phát sinh ròng và số dư cuối. Một tệp chi tiết chỉ lấy kỳ hiện tại có Có ròng 10 triệu. Tệp đó có thiếu 80 triệu không?

### Bài 2: Key date

Hóa đơn 22 triệu ghi ngày 18/09, được clear ngày 07/10. Đối chiếu cần số mở tại 30/09 nhưng tệp xuất sau 07/10 dùng currently open nên không có hóa đơn.

Nêu cách giải thích chênh lệch và tiêu chí cần dùng. Có nên tạo hóa đơn mới 22 triệu để sổ chi tiết khớp ngày 30/09 không?

### Bài 3: Khác phạm vi special G/L

Tại một company code, công nợ thường Có 70 triệu, ứng trước thực tế special G/L Nợ 9 triệu ở tài khoản khác. Báo cáo supplier gộp có Có ròng 61 triệu.

Nếu G/L chỉ lấy công nợ thường Có 70 triệu, hãy lập cầu nối. Muốn đối chiếu toàn bộ nhóm cần lấy thêm gì?

### Bài 4: Tổng khớp, chiều sai

Một dịch vụ 50 triệu đúng ra thuộc PC_A 30 triệu và PC_B 20 triệu. Thực tế được ghi PC_A 34 triệu và PC_B 16 triệu.

Tính chênh từng chiều và tổng. Việc tổng bằng 50 triệu có đủ để đóng ca không? Nêu một bằng chứng để tìm nguyên nhân.

### Bài 5: Nhân số khi nối dữ liệu

Sổ phụ có một hóa đơn 40 triệu. G/L view có hai dòng công nợ split 25 và 15 triệu. Người phân tích nối số tiền đầu hóa đơn 40 triệu vào cả hai dòng, rồi cộng ra 80 triệu.

Dữ liệu nào cần được cộng để đối chiếu số tiền? Quan hệ một-nhiều cần được giữ thế nào?

### Bài 6: Tài sản

Một tập tài sản có nguyên giá đã ghi 200 triệu, hao mòn lũy kế đã ghi 60 triệu. Báo cáo khác cho khấu hao kế hoạch lũy kế 65 triệu.

Tính giá trị còn lại theo số đã ghi. Có thể dùng số kế hoạch 65 triệu để kết luận G/L thiếu hao mòn 5 triệu ngay không? Cần đồng nhất tham số nào?

### Bài 7: Giá trị trống và phân cấp

Báo cáo G/L có PC_A 45 triệu, PC_B 35 triệu và profit center trống 20 triệu. Nút cha nhóm ALL có tổng 100 triệu.

Một người bỏ giá trị trống rồi báo chi tiết chỉ có 80 triệu. Người khác cộng ALL với hai PC và giá trị trống thành 200 triệu. Hãy giải thích cả hai sai lệch và cách cộng đúng.

### Bài 8: Chọn hành động cho ca I100

Trong ca I100, ba dòng chi phí thực tế là 18 CC_A, 2 CC_A và 10 CC_B; quy tắc suy diễn đúng theo master, splitting theo đúng các dòng này. Chứng từ nguồn được duyệt yêu cầu 18 CC_A và 12 CC_B.

Có nên thay tỷ lệ splitting toàn hệ thống để sửa riêng hóa đơn này không? Hãy nêu nguyên nhân và điều kiện xác nhận sau sửa.

## 13. Tự đối chiếu đáp án

### Bài 1

```text
Phát sinh ròng Có = 45 − 5 − 30 = 10 triệu
Số dư cuối Có = 80 + 10 = 90 triệu
```

Tệp phát sinh kỳ hiện tại có Có ròng 10 triệu phù hợp dữ kiện. Nó không cung cấp số dư đầu 80 triệu trong chỉ tiêu đang lấy. Cần cộng số dư đầu hoặc dùng báo cáo có số dư cuối; không tạo bút toán 80 triệu để bù.

### Bài 2

Hóa đơn còn mở tại 30/09 dù hiện đã clear. Dùng open on key date 30/09 hoặc tập dữ liệu tái hiện đúng trạng thái tại ngày đó. Khoản 22 triệu bị loại vì dùng currently open giải thích chênh lệch. Không tạo hóa đơn mới: nghiệp vụ đã có và sẽ bị ghi trùng.

### Bài 3

Tổng gộp Có 61 bằng công nợ thường Có 70 trừ ứng trước Nợ 9. Để so riêng công nợ thường: 61 + 9 = 70 triệu. Để đối chiếu cả nhóm, lấy tài khoản công nợ thường và tài khoản alternative reconciliation của ứng trước với đúng dấu và cùng phạm vi; không so số gộp với chỉ một tài khoản.

### Bài 4

PC_A lệch +4 triệu; PC_B lệch −4 triệu; tổng lệch 0. Chưa đủ đóng ca vì trách nhiệm bị phân bổ sai. Cần đọc dòng nguồn, cost center/đối tượng được nhập, hiệu lực master và quy tắc suy diễn để xác định dữ liệu đầu vào hay cấu hình sai.

### Bài 5

Cộng các dòng G/L split 25 + 15 = 40 triệu, so với giá trị hóa đơn ở cấp hóa đơn 40 triệu. Không cộng cột giá trị đầu 40 lặp lại trên mỗi dòng sau nối. Giữ khóa hóa đơn và quan hệ đến nhiều dòng, hoặc tổng hợp G/L về cấp hóa đơn trước khi đối chiếu.

### Bài 6

Giá trị còn lại theo số đã ghi là 200 − 60 = 140 triệu. Số kế hoạch 65 triệu là thước đo khác, chưa chứng minh G/L thiếu 5 triệu. Cần chọn chỉ tiêu posted phù hợp và thống nhất company code, ledger/accounting principle, depreciation area, kỳ/ngày và currency. Nếu vẫn chênh sau đó, tiếp tục kiểm tra chứng từ hoặc kết quả xử lý liên quan.

### Bài 7

Bỏ giá trị trống loại 20 triệu khỏi phạm vi nên chỉ còn 80 triệu. Cộng ALL với chi tiết cộng hai lần cùng tập phát sinh nên ra 200 triệu. Tổng đúng là 45 + 35 + 20 = 100 triệu, hoặc chỉ lấy ALL 100 triệu. Sau đó điều tra vì sao 20 triệu có profit center trống và có phù hợp thiết kế không.

### Bài 8

Dữ kiện chứng minh dòng 2 triệu chọn sai cost center; splitting đang phản ánh đúng dữ liệu thực tế. Không sửa tỷ lệ dùng chung để che lỗi một hóa đơn. Dùng quy trình sửa/đảo/ghi lại phù hợp, giữ tổng 30 triệu, đưa phân bổ về CC_A/PC_A 18 và CC_B/PC_B 12, kiểm tra reconciliation split, segment và không có hóa đơn trùng. Nếu sửa ở kỳ khác, lập cầu nối thời điểm.

## 14. Phiếu kiểm tra trước khi ký xác nhận

- Hai nguồn có cùng môi trường, company code, ledger và cơ sở định giá không?
- Cùng key date/kỳ, loại tiền, đơn vị và quy ước dấu chưa?
- Tôi đang so số dư với số dư hay phát sinh với phát sinh?
- Số dư đầu/carryforward có được tính đúng không?
- Khoản đã clear sau ngày chốt có được đưa vào phạm vi lịch sử đúng không?
- Các khoản mở Nợ, credit memo, special G/L và tài khoản thay thế có được xử lý đúng không?
- Dữ liệu entry view, general ledger view và nguồn nghiệp vụ có bị cộng trùng hoặc nối sai không?
- Tôi có giữ giá trị trống và tránh cộng cả nút cha lẫn nút con không?
- Tổng đã khớp thì đối tác, cost center, profit center và segment liên quan đã đúng chưa?
- Ngoại lệ còn lại có nguyên nhân, người chịu trách nhiệm và điều kiện đóng rõ chưa?

Một kết quả đối chiếu có giá trị khi người khác có thể chạy lại cùng phạm vi, giải thích được chênh lệch và truy đến chứng từ. Điều đó giúp nhóm sửa đúng dữ liệu hoặc quy trình cần sửa, đồng thời bảo toàn những kết quả kế toán đã đúng.
