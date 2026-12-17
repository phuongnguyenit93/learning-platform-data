# Down payment, yêu cầu tạm ứng và cơ chế special G/L khi được sử dụng

## Mục tiêu và phạm vi

Trong công nợ phải trả, “đã có yêu cầu tạm ứng”, “đã ghi nhận chi tạm ứng” và “đã đối trừ tạm ứng với hóa đơn” là ba trạng thái khác nhau. Một yêu cầu đã có số chứng từ vẫn có thể chỉ là **noted item**, chưa làm tăng tài sản tạm ứng và chưa làm giảm tiền.

Bài này tập trung vào khoản trả trước cho **nhà cung cấp** trong SAP FI/AP. Người học sẽ đọc điều kiện nghiệp vụ, lần theo chứng từ, kiểm tra special G/L và giải thích số dư. Không áp dụng nguyên xi cho tạm ứng nhân viên, khoản đặt cọc bảo đảm, down payment khách hàng trong AR hoặc các quy trình chuyên ngành có cơ chế riêng.

Sau bài học, người học có thể:

- Phân biệt down payment request với down payment đã được hạch toán.
- Giải thích noted item và vì sao không cộng yêu cầu tạm ứng vào actual balance.
- Đọc vai trò special G/L indicator, target special G/L indicator và alternative reconciliation account.
- Theo dõi yêu cầu → chi tạm ứng → hóa đơn → đối trừ/chuyển khoản mục → thanh toán phần còn lại.
- Tính số dư tạm ứng và phải trả tại từng mốc, đồng thời kiểm tra trạng thái clearing riêng.
- Nhận diện lỗi do chọn sai line item type, sai indicator, sai tài khoản xác định tự động hoặc chưa thực hiện đối trừ.

Ca số chính dùng VND, không thuế, không withholding tax, không ngoại tệ, không chiết khấu, không phí ngân hàng và không đảo. Đây là các giả định học tập để nhìn rõ cơ chế, không phải hướng dẫn áp thuế hoặc trình bày báo cáo tài chính cho một doanh nghiệp cụ thể.

Logic được trình bày theo SAP S/4HANA. ECC, S/4HANA on-premise, Private Edition và Public Edition có thể khác về ứng dụng, quyền, luồng duyệt và khả năng xử lý từng phần. Mã indicator và account trong ví dụ phải được đối chiếu với cấu hình thực tế trước khi dùng trong môi trường thực hành.

## 1. Khi nào có nghiệp vụ down payment?

Down payment là khoản trả trước cho supplier theo thỏa thuận, trước khi nghĩa vụ cung cấp hàng hóa/dịch vụ được hoàn tất theo quy trình đang xét. Ví dụ, nhà cung cấp yêu cầu trả trước 30% để bắt đầu sản xuất thiết bị, hoặc hợp đồng dịch vụ quy định một khoản ứng trước trước ngày triển khai.

Việc có down payment phải xuất phát từ thỏa thuận và quy trình được cho phép. Không phải mọi invoice AP đều cần special G/L. Một hóa đơn đã nhận và được thanh toán một phần không tự trở thành down payment chỉ vì số tiền chi nhỏ hơn tổng hóa đơn.

| Tình huống | Cách nhận diện ban đầu |
|---|---|
| Trả trước để supplier bắt đầu cung cấp | Có thể là down payment theo thỏa thuận |
| Có yêu cầu chi ứng trước, chưa chi | Có thể tạo down payment request để theo dõi/lập lịch |
| Invoice 100 triệu đã post, chỉ trả 30 triệu | Cần xem quy trình partial payment/residual item của invoice; không tự gán là down payment |
| Chi tiền nhưng chưa phân bổ được nguồn | Phải xác định bản chất và quy trình; không dùng special G/L để che việc thiếu thông tin |
| Tiền đặt cọc bảo đảm hoàn lại theo điều kiện riêng | Cần phân loại riêng, không mặc định giống down payment mua hàng |
| Khoản ứng trước đã sử dụng cho invoice | Cần kiểm tra clearing/chuyển khoản mục, không chỉ xem tổng net |

Trong quy trình mua hàng có hỗ trợ, thông tin tạm ứng có thể được ghi ở PO và tiếp tục theo dõi qua yêu cầu, chi ứng, nhận hàng và hóa đơn. SAP mô tả down payment information ở header hoặc item của PO tùy chức năng được dùng. Thông tin đó là đầu vào quản lý, chưa phải bằng chứng tiền đã được chi. [SAP Learning — Executing Purchase Order with Down Payment](https://learning.sap.com/courses/detailing-down-payments-execution/executing-purchase-order-with-down-payment_c218cd52-d184-416e-aebe-ff9f6064b701).

## 2. Phân biệt bốn đối tượng chính

| Đối tượng | Mục đích | Ảnh hưởng actual trong ca đơn giản | Cần kiểm tra |
|---|---|---|---|
| Down payment agreement/information | Ghi thỏa thuận, tỷ lệ, số tiền, hạn ứng | Chưa tự làm thay đổi tiền hay số dư tạm ứng | Hợp đồng/PO và điều kiện đã được chấp nhận |
| Down payment request | Yêu cầu/lập lịch khoản ứng | Noted item; không cập nhật account balance | Supplier, company code, amount, due date, target indicator, trạng thái |
| Down payment đã hạch toán | Ghi nhận chi ứng trước | Tăng khoản ứng trước qua special G/L và ghi đối ứng tiền/bank clearing | FI posted, indicator thực tế, alternative reconciliation account |
| Down payment clearing/transfer | Sử dụng khoản ứng cho công nợ phù hợp | Giảm khoản ứng trước và xử lý đối ứng trên supplier account | Khoản ứng và invoice nào được chọn, số tiền áp dụng, clearing links |

Supplier invoice là một đối tượng khác: nó ghi nhận khoản phải trả cho hàng hóa/dịch vụ theo luồng FI hoặc MM phù hợp. Việc đã trả trước không có nghĩa được bỏ qua invoice hoặc luôn chỉ nhập invoice bằng phần tiền còn phải chi.

### 2.1. Down payment request là noted item

SAP mô tả down payment request là chứng từ phục vụ việc post down payment hoặc xử lý chương trình thanh toán, không cập nhật account balance. Request lưu các thông tin như target special G/L indicator, due date và block phục vụ xử lý tiếp. [SAP Help — Down Payment Requests, SAP S/4HANA on-premise](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/0627d253913e4608e10000000a174cb4-1436.html?locale=en-US).

Do đó, sau khi tạo request 30 triệu:

```text
Giá trị yêu cầu được theo dõi:          30.000.000 VND
Tài sản tạm ứng actual phát sinh:              0 VND
Phải trả thương mại actual phát sinh:          0 VND
Chi tiền actual chỉ từ thao tác tạo request:   0 VND
```

Không mô tả request bằng cặp Nợ tạm ứng/Có ngân hàng, vì đó là bút toán của sự kiện chi tạm ứng, không phải request.

### 2.2. Có chứng từ nhưng không cập nhật số dư là có thể đúng

Noted item có thể xuất hiện trong line item list và được quản lý theo trạng thái mở/đã xử lý. SAP nêu rằng noted item chỉ cập nhật một dòng thông tin, không có offsetting entry theo cách của bút toán kép thông thường; payment program có thể truy cập để xử lý tiếp. [SAP Learning — Managing the Application View for Special General Ledger Transactions](https://learning.sap.com/courses/configuring-additional-settings-in-financial-accounting-in-sap-s-4hana/managing-the-application-view-for-special-general-ledger-transactions).

Đừng báo lỗi “chứng từ một dòng không cân” chỉ vì request không có một dòng bank đối ứng. Trước hết kiểm tra thuộc tính noted item. Cũng không kết luận “không có chứng từ FI nào” nếu hệ thống đã tạo đối tượng request có thể mở và xem trong journal entry/document display.

Request noted item khác invoice parked. Request là một loại đối tượng có mục đích thống kê/nhắc việc riêng; parked invoice là trạng thái lưu trước khi post của quy trình invoice. Việc cả hai chưa làm phát sinh actual balance theo cách mong đợi không biến chúng thành cùng một đối tượng.

### 2.3. Down payment thực tế có ảnh hưởng kế toán

Khi khoản ứng được post, supplier special G/L line và tài khoản tạm ứng liên quan được cập nhật. Trong ca không thuế, bút toán khái quát là:

| Vai trò tài khoản | Nợ | Có |
|---|---:|---:|
| Supplier — special G/L / khoản ứng trước | Số ứng | 0 |
| Ngân hàng hoặc bank clearing phù hợp | 0 | Số ứng |

Dòng supplier special G/L và alternative reconciliation account là hai góc nhìn tích hợp của cùng một nghiệp vụ, không phải hai khoản ứng phải cộng lại.

SAP mô tả down payment made được post vào alternative reconciliation account thay vì tài khoản phải trả thương mại thông thường; ví dụ chuẩn dùng special G/L indicator A cho down payments. [SAP Learning — Posting Down Payments](https://learning.sap.com/courses/detailing-down-payments-execution/posting-down-payments_f9ea6c30-1577-42f9-83ad-b1e5227dc16b).

Nếu payment process dùng bank clearing, Có bank clearing chưa đồng nghĩa sao kê ngân hàng đã được đối chiếu. Bài này kiểm tra hạch toán AP; việc ngân hàng đã thực hiện giao dịch và việc đối chiếu sao kê cần có bằng chứng của bước ngân hàng tương ứng.

## 3. Special G/L làm gì trong chuỗi này?

### 3.1. Giữ chi tiết supplier, tách vai trò tài khoản G/L

Nghiệp vụ invoice thông thường được theo dõi trên supplier subledger và reconciliation account phải trả của supplier. Khoản ứng trước cần được nhận diện riêng theo loại nghiệp vụ. Special G/L cho phép giữ chi tiết theo supplier nhưng dẫn tới alternative reconciliation account theo quy tắc đã cấu hình.

Mô hình đọc:

```text
Supplier + company code
  ├─ Invoice thông thường
  │    → Reconciliation account phải trả thông thường
  └─ Down payment có special G/L phù hợp
       → Alternative reconciliation account cho khoản ứng
```

“Special” không có nghĩa một công ty khác, một supplier khác hay một ledger khác. Không tạo thêm supplier chỉ để tách số dư ứng trước nếu quy trình đã dùng special G/L trên cùng supplier.

SAP Help trình bày down payments được theo dõi trên các special G/L accounts riêng theo loại, với cách post, clearing hoặc transfer được xác định trong hệ thống. [SAP Help — Processing Down Payments in the SAP System, SAP S/4HANA on-premise 2023](https://help.sap.com/docs/PRODUCT_ID/3cb1182b4a184bdd93f8d62e3f1f0741/0927d253913e4608e10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=2023.latest).

### 3.2. Indicator của request khác target indicator

Trong ví dụ chuẩn của bài:

| Giá trị minh họa | Được dùng để chỉ gì? |
|---|---|
| Special G/L indicator F của request | Noted item yêu cầu tạm ứng |
| Target special G/L indicator A trên request | Chỉ cách post khoản tạm ứng trong bước sau |
| Special G/L indicator A trên khoản ứng đã post | Down payment thực tế, có ảnh hưởng số dư |

Các giá trị F/A là ví dụ chuẩn thường gặp. Luôn đọc cấu hình và chức năng ứng dụng thực tế; không đổi một field từ F sang A chỉ vì muốn request trở thành khoản đã trả.

Đặc biệt, **target** không phải indicator mà request đang hiển thị. Request có thể hiển thị F, trong khi target là A. Khi chi ứng, dòng được tạo dùng target phù hợp để xác định tài khoản cho khoản ứng.

SAP KBA cho Public Edition giải thích rằng ứng dụng Manage Supplier Down Payment Requests tạo request line với F và yêu cầu target thuộc loại Down Payment; nhập F làm target có thể gây lỗi “not defined for down payments”. Phải phân biệt giá trị indicator với loại nghiệp vụ của indicator, không chọn một ký tự chỉ vì trông quen thuộc. [SAP Support — KBA 3169465](https://userapps.support.sap.com/sap/support/knowledge/en/3169465).

### 3.3. Không phải mọi special G/L đều là noted item

Trong cấu hình, special G/L có thể có hành vi khác nhau. Thuộc tính “noted item” mới là điều kiện cho nhánh không cập nhật balance. Một khoản down payment thực tế là special G/L nhưng có bút toán actual.

SAP cho phép xác định thuộc tính từng special G/L indicator, bao gồm noted item, target indicator, loại transaction và cảnh báo liên quan. Vì vậy câu “special G/L chỉ là thống kê” không dùng được chung. [SAP Help — Creating Own Special G/L Transactions, SAP S/4HANA on-premise](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/0cedd353ca9f4408e10000000a174cb4.html).

Bài này chỉ đi sâu hai nhánh: request noted item và down payment actual. Các special G/L khác như bảo lãnh hoặc hối phiếu cần cách đọc riêng theo phạm vi triển khai.

## 4. Điều kiện cấu hình và dữ liệu cần đối chiếu

### 4.1. Account determination có nhiều chiều

Alternative reconciliation account không được quyết định chỉ bằng supplier hoặc chỉ bằng ký tự A. SAP mô tả các cấp xác định gồm chart of accounts, account type, special G/L indicator và reconciliation account thông thường. Các reconciliation account khác nhau có thể dẫn tới alternative accounts khác nhau. [SAP Learning — Defining Account Determination](https://learning.sap.com/courses/detailing-down-payments-execution/defining-account-determination_bf9935d7-e75f-4c1a-8d54-52e85362af9e).

Ví dụ bằng tên vai trò, không phải mã G/L để nhập:

| Thành phần | Giá trị minh họa |
|---|---|
| Chart of accounts | Chart đang gán cho company code thực hành |
| Account type | Supplier/vendor |
| Special G/L indicator | Indicator cho loại ứng trước được phép |
| Normal reconciliation account | Phải trả supplier theo master data |
| Kết quả alternative account | Ứng trước cho supplier theo loại nghiệp vụ |
| Khi có thuế | Còn phải xác nhận tax/tax clearing phù hợp |

Không sửa reconciliation account trong supplier master chỉ để mỗi lần post ứng đi vào một tài khoản khác. Với cơ chế special G/L đang dùng, hãy kiểm tra quy tắc xác định alternative account và indicator đúng.

### 4.2. Phiếu kiểm tra Functional

| Nhóm | Cần xác nhận | Bằng chứng |
|---|---|---|
| Thỏa thuận | Có yêu cầu ứng, số tiền/tỷ lệ, ngày đến hạn, căn cứ | Hợp đồng/PO/hồ sơ được duyệt |
| Supplier | Đúng supplier và company code | Company code data, trạng thái supplier |
| G/L thông thường | Reconciliation account của supplier | Master data được cấp quyền xem |
| Special G/L | Loại request/actual, noted item, target được phép | Mô tả indicator và cấu hình liên quan |
| Tài khoản thay thế | Mapping phù hợp normal recon và indicator | Account determination, kết quả simulation/post |
| Request | Amount, currency, due date, block, reference, PO/item nếu có | Request document và trạng thái |
| Thanh toán | Method, dữ liệu ngân hàng, lịch xử lý, chỉ tiêu special G/L được phép | Payment proposal/log và chứng từ thanh toán |
| Clearing | Khoản ứng nào, invoice nào, phần số tiền nào | Open items, chứng từ và thông tin clearing |
| Báo cáo | Normal items, special G/L, noted items và mốc chốt | Bộ lọc hiển thị, cột indicator, currency/ledger |

Đối chiếu theo quyền được cấp. Nếu thiếu quyền xem cấu hình, vẫn có thể thu thập source document và account movements, rồi gửi đúng khóa cho người phụ trách cấu hình. Không coi thiếu quyền là bằng chứng hệ thống không có mapping.

### 4.3. Request cần dữ liệu để xử lý tiếp

Có thể tạo request từ luồng theo dõi PO hoặc nhập thủ công theo chức năng được triển khai. SAP mô tả Monitor Purchase Order Down Payments và Manage Supplier Down Payment Requests là các điểm vào; dữ liệu tạm ứng có sẵn trên PO có thể được chuyển sang request. [SAP Learning — Creating Down Payment Request](https://learning.sap.com/courses/detailing-down-payments-execution/creating-down-payment-request_af888f72-e67c-4389-a033-db42e73aa397).

Việc tạo request không thay thế phê duyệt chi. Luồng duyệt, block và quyền post phụ thuộc phạm vi tổ chức triển khai. Đọc đúng trạng thái của request và điều kiện release trước khi chờ payment program chọn nó.

Ở Public Edition, tài liệu Best Practices minh họa Manage Supplier Down Payment Requests với App ID F1688, các dữ liệu như supplier, amount, target special G/L indicator và due date. Giá trị mẫu theo một country scope không phải bộ giá trị dùng chung cho mọi công ty. [SAP Help — Create Down Payment Request, J60, Public Edition 2608](https://help.sap.com/docs/s4hana-cloud-best-practices/accounts-payable-j60-no/create-down-payment-request-32c87494bdf047b6b879ed2312f68065?locale=en-US&state=PRODUCTION&version=2608).

## 5. Ca chính: ứng 30 triệu, invoice 100 triệu

### 5.1. Dữ kiện và quy ước

Company code V100 có supplier S-ADV. Theo thỏa thuận được chấp nhận, doanh nghiệp ứng trước 30.000.000 VND cho dịch vụ trị giá 100.000.000 VND. Khi dịch vụ được nghiệm thu và invoice được post, khoản ứng sẽ được áp dụng vào công nợ của chính supplier này.

Các giả định riêng của ca:

- Không có số dư đầu kỳ hoặc giao dịch khác trên các tài khoản đang minh họa.
- Không thuế, không withholding tax, không tỷ giá, chiết khấu hoặc phí.
- Invoice được ghi nhận đầy đủ 100.000.000 VND, đối ứng chi phí phù hợp sau khi dịch vụ đủ điều kiện ghi nhận theo tình huống.
- Dùng nhánh AP đơn giản; không có GR/IR trong ca chính.
- Request được chi đầy đủ một lần; không có thanh toán từng phần của request.
- Các bước ghi nhận tiền đều được post thành công; ví dụ dùng một vai trò “Ngân hàng/tiền chi” đã được xác nhận, không mô tả chi tiết bank clearing.
- Không đảo hoặc refund; khoản ứng được dùng toàn bộ cho invoice.
- Các số chứng từ dưới đây là nhãn giả lập, không dự đoán number range thực tế.

“Normal supplier” trong bảng là vai trò phải trả thông thường; “supplier special G/L” là vai trò khoản ứng trước. Chúng thuộc cùng supplier, được phân biệt bằng loại khoản mục và reconciliation account liên quan.

### 5.2. Mốc T1 — Tạo yêu cầu ứng 30 triệu

Request R1 có khóa V100 / 1700000101 / 2026. Amount 30.000.000 VND, due date đã nhập, request indicator F và target A theo cấu hình ví dụ. Thuộc tính là noted item.

| Chỉ tiêu sau T1 | Kết quả từ ca |
|---|---:|
| Giá trị request đang theo dõi | 30.000.000 |
| Tài sản tạm ứng actual | 0 |
| Phải trả supplier actual | 0 |
| Tiền đã chi do ca này | 0 |
| Chi phí dịch vụ actual | 0 |

Không cộng request 30 triệu vào tổng tài sản hoặc công nợ chỉ vì nó xuất hiện như một open item. Nó là căn cứ/lịch xử lý cho bước tiếp theo, không phải invoice mua dịch vụ và không phải chứng từ chi tiền.

Mẫu kết luận:

> Đã có request R1 dạng noted item cho 30 triệu; chưa có chứng từ chi tạm ứng trong phạm vi mốc T1, nên chưa có số dư tạm ứng actual phát sinh từ request này.

### 5.3. Mốc T2 — Ghi nhận chi ứng 30 triệu

Payment/down payment document P1 có khóa V100 / 1500000102 / 2026, tham chiếu R1, được post với indicator A và alternative reconciliation account phù hợp.

| Bút toán P1 | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Supplier special G/L — ứng trước | 30.000.000 | 0 |
| Ngân hàng/tiền chi | 0 | 30.000.000 |

Sau T2:

| Chỉ tiêu | Kết quả |
|---|---:|
| Tài sản tạm ứng | Nợ 30.000.000 |
| Phải trả thông thường | 0 |
| Tiền chi lũy kế | 30.000.000 |
| Chi phí dịch vụ | 0 |

Trong nhánh chi đủ request của ví dụ, R1 được xử lý/cleared bởi bước thanh toán phù hợp. Nhưng khoản ứng special G/L 30 triệu vẫn cần được theo dõi để sử dụng cho invoice tương lai. **Request đã cleared không có nghĩa khoản ứng đã được đối trừ với invoice.**

Không ghi ngay Nợ chi phí 30 triệu chỉ từ việc chi ứng trong ca này. Dịch vụ chưa được ghi nhận bằng invoice ở T2, và bản chất số tiền đang là khoản ứng trước theo điều kiện đã nêu.

### 5.4. Mốc T3 — Post invoice đủ 100 triệu

Invoice I1 có FI V100 / 1900000103 / 2026, posted:

| Bút toán I1 | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Chi phí dịch vụ phù hợp | 100.000.000 | 0 |
| Normal supplier — phải trả | 0 | 100.000.000 |

Trước khi dùng khoản ứng để xử lý invoice:

| Vai trò | Số dư phần phát sinh |
|---|---:|
| Tạm ứng special G/L | Nợ 30.000.000 |
| Phải trả thông thường | Có 100.000.000 |
| Chi phí | Nợ 100.000.000 |
| Tiền chi lũy kế | 30.000.000 |

Về phép tính của thỏa thuận, còn 70 triệu cần chi thêm nếu dùng toàn bộ khoản ứng. Nhưng về dữ liệu kế toán tại T3, vẫn đang có hai vai trò tách riêng: tạm ứng 30 và phải trả 100. Không ghi báo cáo thành “invoice chỉ 70 triệu” và không coi khoản ứng đã tự clearing chỉ vì cùng supplier.

Nếu chỉ mở normal items, người dùng có thể chỉ thấy 100 triệu phải trả. Nếu chỉ mở special G/L, có thể chỉ thấy 30 triệu ứng trước. Cần giữ cả hai góc nhìn khi giải trình.

### 5.5. Mốc T4 — Chuyển/áp dụng khoản ứng 30 triệu

Trong nhánh chuyển khoản ứng sang normal supplier account của ví dụ, tác động kế toán khái quát:

| Bút toán chuyển/đối trừ C1 | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Normal supplier — giảm phần phải trả thuần | 30.000.000 | 0 |
| Supplier special G/L — giảm ứng trước | 0 | 30.000.000 |

Không có dòng ngân hàng ở sự kiện này. Đây là bước sử dụng khoản đã chi, không phải chi thêm 30 triệu.

SAP mô tả transfer posting cho down payment là xử lý khoản ứng và post cùng số tiền sang customer/vendor account; clearing có thể được thực hiện thủ công hoặc qua payment program theo nhánh phù hợp. [SAP Help — Processing Down Payments in the SAP System, SAP ERP 6.0 EHP7](https://help.sap.com/docs/SAP_ERP_SPV/72b431fb78a649da9c8b46951e64fb88/0927d253913e4608e10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=6.17.30).

Sau tác động T4:

| Vai trò | Kết quả |
|---|---:|
| Tạm ứng còn lại | 0 |
| Phải trả thông thường thuần | Có 70.000.000 |
| Chi phí | Nợ 100.000.000 |
| Tiền chi lũy kế | Vẫn 30.000.000 |

Cần đọc trạng thái khoản mục cụ thể. Một nhánh chuyển khoản mục có thể để invoice Có 100 triệu và normal debit item Nợ 30 triệu cùng tồn tại trước bước normal-item clearing/thanh toán. Tổng thuần là 70 triệu **không có nghĩa invoice gốc bị sửa amount thành 70 triệu**, cũng không chứng minh mọi khoản mục đã chuyển sang trạng thái cleared.

Trong một nhánh khác, ứng dụng/manual clearing hoặc payment run có thể chọn invoice và down payment cùng lúc. Khi đó số bước/chứng từ hiển thị có thể khác, nhưng vẫn cần chứng minh khoản ứng đã được dùng đúng một lần và tiền còn chi là phần phù hợp.

### 5.6. Mốc T5 — Chi phần còn lại 70 triệu và hoàn tất xử lý khoản mục

Với điều kiện toàn bộ khoản ứng đã được áp dụng đúng, thanh toán phần còn lại có tác động:

| Bút toán tiền chi còn lại | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Normal supplier | 70.000.000 | 0 |
| Ngân hàng/tiền chi | 0 | 70.000.000 |

Sau khi các khoản mục liên quan được clearing theo quy trình:

| Chỉ tiêu cuối ca | Kết quả |
|---|---:|
| Khoản ứng còn mở | 0 |
| Phải trả thông thường thuần | 0 |
| Chi phí dịch vụ | 100.000.000 |
| Tiền chi lũy kế | 30.000.000 + 70.000.000 = 100.000.000 |
| Request | Đã xử lý ở bước phù hợp, không cộng vào actual |
| Trạng thái invoice/down payment | Xác nhận bằng clearing document/date, không chỉ tổng bằng 0 |

Không chi lại toàn bộ 100 triệu ở T5 rồi mới tìm khoản ứng sau. Nếu bỏ qua khoản ứng, tổng tiền chi có thể thành 130 triệu. Việc hệ thống tự động trừ ứng hay không phụ thuộc nhánh và thiết lập; người kiểm tra phải xem proposal, khoản mục được chọn và kết quả post.

### 5.7. Bảng xuyên suốt ca

Đơn vị: triệu VND; cột tiền chi là số dương biểu thị tổng chi lũy kế, không phải số dư ngân hàng.

| Mốc | Request thông tin | Tạm ứng actual | Phải trả thông thường thuần | Chi phí actual | Tiền chi lũy kế |
|---|---:|---:|---:|---:|---:|
| T1: chỉ request | 30 | 0 | 0 | 0 | 0 |
| T2: chi ứng | Đã được xử lý theo nhánh | Nợ 30 | 0 | 0 | 30 |
| T3: post invoice | Không cộng actual | Nợ 30 | Có 100 | Nợ 100 | 30 |
| T4: chuyển/áp dụng ứng | Không cộng actual | 0 | Có 70 | Nợ 100 | 30 |
| T5: chi còn lại và clearing | Không cộng actual | 0 | 0 | Nợ 100 | 100 |

Đây là phần phát sinh của một ca độc lập. Trên hệ thống thật, cần cộng cả số dư đầu kỳ, nghiệp vụ khác và reversal trong đúng phạm vi trước khi so với số dư tài khoản tổng.

## 6. Phân biệt các nghĩa của “cleared”

Từ “đã clear” phải gắn với đối tượng cụ thể.

| Đối tượng được nói là cleared | Câu hỏi cần trả lời |
|---|---|
| Request noted item | Yêu cầu nào đã được xử lý bởi payment/cancellation hoặc nhánh khác? |
| Down payment special G/L | Khoản ứng nào đã được chuyển/áp dụng, còn phần nào chưa dùng? |
| Invoice/normal supplier items | Invoice đã được ghép với khoản chuyển ứng, payment hoặc credit nào? |
| Bank clearing | Dòng tiền đã được đối chiếu với sao kê/nghiệp vụ ngân hàng nào? |

Một request có trạng thái cleared có thể do đã chi đủ, xử lý residual, hủy yêu cầu hoặc thao tác khác theo nhánh. Trạng thái đó không tự chứng minh supplier đã nhận tiền, không tự chứng minh hàng đã nhận và không tự chứng minh invoice đã được thanh toán hết.

SAP KBA về reversal supplier down payment request cho thấy request có thuộc tính noted item, còn chứng từ reversal có thể có thuộc tính clearing document. Vì vậy ngay cả nhãn “clearing document” cũng phải được giải thích bằng quan hệ nguồn, không suy thành chi tiền. [SAP Support — KBA 3107652](https://userapps.support.sap.com/sap/support/knowledge/en/3107652).

Đối với chứng từ actual, tổng số dư bằng 0 vẫn khác bằng chứng về clearing của từng item. Khi cần xác nhận hoàn tất, ghi clearing document/date và các item được liên kết, cùng mốc báo cáo.

## 7. Các cách xử lý và giới hạn nền tảng

### 7.1. Chi thủ công hoặc qua payment program

SAP hỗ trợ post down payment thủ công hoặc bằng payment program trong phạm vi áp dụng. [SAP Help — Posting Down Payments, SAP S/4HANA on-premise](https://help.sap.com/docs/PRODUCT_ID/3cb1182b4a184bdd93f8d62e3f1f0741/98ecd353ca9f4408e10000000a174cb4.html).

Trong SAP GUI ở ECC và các hệ thống S/4HANA cho phép giao dịch truyền thống, các điểm vào quen thuộc gồm F-47 cho supplier down payment request, F-48 cho down payment và F-54 cho xử lý chuyển/clearing khoản ứng; việc clearing normal supplier items có thể cần bước tương ứng như F-44 hoặc kết hợp trong thanh toán. Không biến chuỗi mã này thành trình tự bắt buộc cho mọi nền tảng.

Trong Fiori, các ứng dụng thường liên quan là Manage Supplier Down Payment Requests, Post Outgoing Payments, Manage Automatic Payments và Clear Outgoing Payments – Manual Clearing, theo chức năng được cấp quyền. SAP mô tả quy trình Public Edition có thể dùng Post Outgoing Payments hoặc Manage Automatic Payments để post khoản ứng dựa trên request. [SAP Help — Down Payments, Public Edition 2608](https://help.sap.com/docs/SAP_S4HANA_CLOUD/031c345485b84c8c94265be9ef61d3a8/80371815bbfb4a69a9cc061ca6aedc33.html?locale=en-US&state=PRODUCTION&version=2608.500).

Khi thực hành, mục tiêu là tìm đúng nghiệp vụ và bằng chứng; không ép phải có mọi giao dịch hoặc mọi tile trong danh sách trên.

### 7.2. Payment program không tự chọn mọi request

Trước khi chờ thanh toán tự động, kiểm tra due date, block, supplier/company code, payment method, dữ liệu thanh toán và các indicator được cấu hình cho phạm vi chương trình. Xem proposal và exception log để biết item được chọn hay bị loại vì lý do nào.

SAP nêu việc pay down payment requests và clear down payments trong automatic payment run cần cấu hình các special G/L indicators tương ứng cho company code; tài liệu học minh họa F/A trong phạm vi của nó. Đây là thiết lập có chủ đích, không phải cứ có request là payment program sẽ chi. [SAP Learning — Executing a Down Payment Clearing](https://learning.sap.com/courses/detailing-down-payments-execution/executing-a-down-payment-clearing_b5ed8c87-4a44-43e2-8116-507febd0afad).

Proposal không phải chứng từ chi tiền posted. Payment document posted cũng cần được phân biệt với việc file thanh toán đã được ngân hàng chấp nhận. Nếu người dùng hỏi “đã trả chưa”, phải nói rõ đang xác nhận bước hạch toán hay bước ngân hàng.

### 7.3. Có thể clearing thủ công hoặc cùng thanh toán phần còn lại

Đối với manual clearing/payment, phải chọn cả invoice phù hợp và down payment actual. Nếu bộ lọc chỉ có normal items, khoản ứng special G/L có thể không xuất hiện.

SAP ERP mô tả việc chọn thêm special G/L indicators của down payment khi xử lý open items cùng invoice, và có thể clearing toàn bộ hoặc một phần khoản ứng. Đây là hướng dẫn cho nhánh SAP ERP tương ứng; cách chọn trên Fiori có tên line item type riêng. [SAP Help — Clearing Down Payment Open Items Manually, SAP ERP 6.0 EHP6](https://help.sap.com/docs/SAP_ERP_SPV/72b431fb78a649da9c8b46951e64fb88/d9ecd353ca9f4408e10000000a174cb4.html?version=6.06.33).

Không chọn request noted item thay cho khoản down payment actual để đối trừ invoice. Request mô tả việc cần ứng; khoản ứng thực tế mới là số đã được hạch toán cần sử dụng.

### 7.4. Khi tạm ứng gắn với PO/MM

Tạm ứng không thay thế GR hoặc invoice verification. Trong nhánh PO stock có định giá, GR vẫn ghi nhận tồn kho/GR/IR theo điều kiện, invoice vẫn ghi nhận công nợ; khoản ứng được xử lý riêng theo tính năng tích hợp.

SAP mô tả có thể ghi down payment trong PO và xử lý down payment clearing trong Invoice Verification; nhánh được hỗ trợ có thể tạo down payment clearing document cùng invoice document. Không suy rằng mọi invoice MM tự động trừ mọi khoản ứng cùng supplier. [SAP Learning — Creating Purchase Orders with Down Payments](https://learning.sap.com/courses/detailing-procurement-of-direct-materials/creating-purchase-orders-with-down-payments_c2ead69a-8fbd-4c62-9432-a8b8a2409b52).

Cần giữ PO/item reference khi có yêu cầu phân bổ. Cùng supplier có thể nhận nhiều khoản ứng cho nhiều hợp đồng; phép cộng net theo supplier chưa chứng minh đã dùng đúng khoản ứng cho đúng đơn mua.

Đối với kiến trúc đặc thù như Central Finance/Central Payment, nơi tạo request, nơi thanh toán và nơi clearing có thể khác hệ thống nguồn. SAP có phạm vi tích hợp riêng và giới hạn đối với clearing trong invoice nguồn; không áp đường đi của một hệ thống đơn vào kiến trúc đó. [SAP Help — Down Payment Integration with MM, Central Finance](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/26c2d5e366bc44c1a98f2a9212a0c49d/cc53adeb906148a4bdc22e8fbd60bf0b.html).

## 8. Xử lý từng phần: số tiền và trạng thái phải đọc cùng nhau

### 8.1. Chỉ chi một phần request

Tình huống độc lập: request 30.000.000 VND, mới chi 18.000.000 VND, chưa có invoice. Trong nhánh Fiori hỗ trợ partial payment của request, có thể giữ request gốc và payment từng phần cùng mở.

SAP Help cho S/4HANA on-premise 2025 FPS02 mô tả nhập Allocated Amount để xử lý một phần request, hoặc dùng Residual Amount theo nhánh khác; chức năng được nêu là Fiori-only, không có cùng hành vi trong SAP GUI. Vì vậy không dùng trạng thái dự kiến của một nhánh để áp cho mọi giao dịch. [SAP Help — Handling of Partial Down Payments](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f5d3e1005efd4e86acf9a65abf428082/b174f311f2f94a9081415ab51dc8832b.html?locale=en-US&state=PRODUCTION&version=2025.002).

Trong tình huống đã cho:

| Chỉ tiêu | Cách đọc |
|---|---|
| Giá trị request ban đầu | 30.000.000, thông tin yêu cầu |
| Tạm ứng actual | 18.000.000, nếu chứng từ chi đã post đúng |
| Phần còn dự kiến chi | 12.000.000 theo yêu cầu và liên kết của ca |
| Chi phí hoặc invoice actual | Chưa phát sinh trong dữ kiện |
| Có cộng 30 + 18 thành tài sản tạm ứng không? | Không |

Nếu request còn mở, không kết luận “chưa chi gì”. Nếu request gốc đã cleared theo lựa chọn residual hoặc xử lý khác, cũng không kết luận “đã chi đủ 30 triệu”. Mở chứng từ payment và các item kế tiếp để xác nhận số thực post, trạng thái và phần còn cần xử lý.

### 8.2. Chỉ dùng một phần khoản ứng cho invoice

Tình huống độc lập: đã ứng 30 triệu actual, invoice đủ điều kiện là 20 triệu. Chỉ áp dụng 20 triệu cho invoice này.

| Vai trò sau khi áp dụng đúng 20 triệu | Phần còn lại theo ca |
|---|---:|
| Khoản ứng chưa dùng | Nợ 10.000.000 |
| Phải trả thuần của invoice 20 triệu | 0 |
| Tiền chi thêm chỉ từ thao tác đối trừ | 0 |

Số 10 triệu còn lại không tự trở thành chi phí và không tự được hoàn lại bằng tiền. Cần xác định dùng cho invoice tương lai hay xử lý hoàn ứng theo thỏa thuận. Trạng thái và cấu trúc item sau partial clearing phụ thuộc chức năng; không giả định original item amount luôn được sửa trực tiếp xuống 10 triệu.

Không chọn đối trừ toàn bộ 30 triệu chỉ để làm một tài khoản bằng 0 khi invoice mới có 20 triệu. Bản chất khoản còn lại phải được giữ rõ.

### 8.3. Thuế, ngoại tệ và reversal nằm ngoài phép tính giản lược

Khi nghiệp vụ có thuế hoặc withholding tax, down payment và clearing có thể có thêm dòng tax/tax clearing và quy tắc theo localization. Khi có ngoại tệ, document currency và company-code currency có thể không cho cùng kết quả đối trừ số học đơn giản do tỷ giá.

Trước khi mở rộng ca, xác nhận các yếu tố này rồi xem simulation và FI posted. Không dùng tổng gross/net không đồng nhất để kết luận mapping special G/L bị sai.

Hủy request không đồng nghĩa hoàn tiền của khoản ứng actual. Ngược lại, refund supplier là một sự kiện tiền và công nợ khác cần chứng từ thực tế. Nếu muốn đảo chứng từ đã clearing, phải theo điều kiện và quy trình reset/reversal của nguồn; không xóa lịch sử hoặc nhập bút toán ngược để bỏ qua quan hệ.

## 9. Quy trình kiểm chứng từ request tới invoice

### Bước 1 — Khóa phạm vi và thỏa thuận

Ghi hệ thống/tenant, company code, supplier, tiền tệ, mốc chốt, số hợp đồng/PO và số tiền được phép ứng. Xác định đây thực sự là down payment supplier chứ không phải trả một phần invoice đã có.

Nếu có nhiều PO hoặc nhiều khoản ứng cùng supplier, ghi rõ khoản nào thuộc thỏa thuận nào. Không chọn tất cả debit items chỉ vì tổng vừa khớp invoice.

### Bước 2 — Mở request và đọc bản chất

Ghi đủ company code/document number/fiscal year cùng item khi cần. Kiểm tra amount, due date, block, request indicator, target indicator và thuộc tính noted item.

Phân biệt “request đã lưu/post” với “payment đã post”. Nếu có số request nhưng không có actual down payment document, chỉ báo trạng thái request; chưa khẳng định tiền đã đi.

### Bước 3 — Mở payment/down payment actual

Từ request, payment run hoặc supplier line item list, mở chứng từ chi ứng. Kiểm tra:

- Đúng supplier/company code và reference tới request/thỏa thuận.
- Trạng thái posted, ngày post, amount và tiền tệ.
- Special G/L indicator thực tế của khoản ứng.
- Alternative reconciliation account được post.
- Dòng bank/bank clearing và số tiền đối ứng.
- Chứng từ đảo, payment failure hoặc xử lý tiếp nếu có trong phạm vi.

Số request và số payment là hai khóa khác nhau. Không yêu cầu chúng bằng nhau, nhưng phải lần theo được quan hệ nếu quy trình dự kiến có tham chiếu.

### Bước 4 — Mở invoice đầy đủ

Kiểm tra invoice đã posted hay còn park, nguồn FI hay MM và amount đầy đủ của hóa đơn. Với MM, mở cả invoice MM/year và FI follow-on; kiểm tra PO item khi được dùng.

Invoice được post không tự chứng minh down payment đã được sử dụng. Xem có chứng từ clearing/transfer tương ứng hoặc chức năng tích hợp nào đã thực hiện bước đó không.

### Bước 5 — Mở chứng từ áp dụng/chuyển ứng và normal-item clearing

Xác định số tiền được áp dụng và down payment actual nào bị giảm. Kiểm tra normal supplier line đối ứng, invoice reference và clearing document/date của các item liên quan.

Nếu có chuyển ứng sang normal debit item, xem item đó đã được chọn cùng invoice/payment ở bước nào. Tránh kết luận hoàn tất chỉ từ số dư net.

### Bước 6 — So ba bảng khác vai trò

| Bảng/nhóm thông tin | Mục tiêu đối chiếu |
|---|---|
| Request/noted items | Còn yêu cầu nào cần xử lý; không tính actual balance |
| Actual supplier items | Khoản ứng còn lại, invoice, payment, chuyển khoản mục và clearing |
| G/L/bank liên quan | Alternative recon, normal recon, bank clearing/tiền và đối chiếu theo phạm vi |

Dùng cùng ledger, currency type và mốc post khi so actual. Không cộng noted item vào G/L, không cộng special G/L và reconciliation-account view như hai khoản riêng của cùng một nghiệp vụ.

Phiếu kết luận có thể dùng:

```text
Supplier/company code: ...
Thỏa thuận/PO/item: ...
Mốc chốt và tiền tệ: ...
Request: khóa ..., noted item ..., target ..., trạng thái ...
Down payment actual: khóa ..., amount ..., special G/L ..., G/L ...
Invoice: khóa ..., posted amount ..., nguồn ...
Ứng đã áp dụng: amount ..., chứng từ/liên kết ...
Ứng actual còn lại: ...
Phải trả normal thuần: ...
Khoản mục đã cleared: ...; khoản mục còn mở: ...
Bước ngân hàng đã xác minh đến đâu: ...
```

Đây là bộ bằng chứng để giải thích số dư, không phải yêu cầu tạo thêm chứng từ.

## 10. Chẩn đoán sai lệch thường gặp

| Quan sát | Nguyên nhân cần kiểm tra | Hành động xác minh |
|---|---|---|
| Request có số nhưng G/L không tăng tạm ứng | Đúng là noted item | Mở thuộc tính, không tạo bút toán bổ sung chỉ để làm tăng balance |
| Không thấy request trong supplier list | Bộ lọc bỏ noted items hoặc sai mốc/trạng thái | Bật loại item phù hợp, kiểm tra company code/năm |
| Có chi ứng nhưng không thấy khi clearing invoice | Bộ lọc chỉ normal items; indicator không được chọn; sai supplier/tiền tệ; khoản ứng đã xử lý | Mở payment actual và line item type/special G/L selection |
| Payment program không chọn request | Due date, block, method, dữ liệu master hoặc thiết lập special G/L | Xem proposal/exception log cụ thể |
| Request F nhưng target F báo lỗi | Nhầm request indicator với target down payment | Kiểm tra loại indicator và ứng dụng hỗ trợ |
| Post vào tài khoản ứng khác dự kiến | Sai mapping, normal recon, indicator hoặc nhánh ứng | Đối chiếu đầy đủ các chiều account determination |
| Request đã cleared nhưng vẫn còn tài sản ứng | Có thể đúng: đã chi nhưng chưa dùng cho invoice | Lần theo down payment actual và chứng từ áp dụng |
| Invoice vẫn Có đủ amount dù đã ứng | Chưa chuyển/clearing, hoặc invoice amount gốc vẫn được giữ | So special G/L và normal items; đọc clearing links |
| Net supplier bằng 0 nhưng còn open items | Các khoản chưa được clearing hoặc đã bù net trong báo cáo | Kiểm tra clearing document/date của từng item |
| Tiền chi vượt dự kiến | Chưa dùng khoản ứng khi thanh toán invoice hoặc chi trùng | Đối chiếu actual payment documents và proposal |
| Chỉ mới hủy request nhưng muốn hết khoản ứng | Đang nhầm đối tượng yêu cầu và payment actual | Kiểm tra payment/refund/reversal thực tế |

Không thay target, mapping hoặc reconciliation account trên production chỉ để loại một thông báo. Trước hết xác định đúng nghiệp vụ và bằng chứng. Nếu thuộc cấu hình, tái hiện trên môi trường test với dữ liệu được phép và phối hợp người phụ trách để sửa đúng phạm vi.

Bài này chưa yêu cầu thực hiện payment, clearing hoặc thay cấu hình trên một hệ thống thật. Người học có thể hoàn thành bằng việc đọc chứng từ mẫu và tính ảnh hưởng đã cung cấp.

## 11. Bài tập độc lập

### 11.1. Dữ kiện

Các số sau độc lập với ca 100/30 triệu và các tình huống phần 8. Company code V400, supplier S-TRAIN, VND; không số dư đầu kỳ, thuế, phí, ngoại tệ, chiết khấu, reversal hoặc giao dịch khác.

Tại cuối ngày 12/12/2026, có bằng chứng:

| Mã | Chứng từ và trạng thái |
|---|---|
| R1 | Request V400/1700040001/2026, 24.000.000, noted item F, target A; đã được xử lý bởi khoản chi đủ bên dưới |
| P1 | Down payment V400/1500040002/2026, posted: Nợ supplier special G/L/ứng trước 24.000.000; Có ngân hàng 24.000.000 |
| I1 | Invoice V400/1900040003/2026, posted: Nợ chi phí 80.000.000; Có normal supplier 80.000.000 |
| C1 | Chuyển/áp dụng một phần khoản ứng, V400/1900040004/2026, posted: Nợ normal supplier 18.000.000; Có supplier special G/L/ứng trước 18.000.000 |
| Thanh toán còn lại | Chưa phát sinh |
| Clearing | Bộ dữ liệu chỉ xác nhận các dòng C1 đã post; chưa cung cấp đủ clearing document/date của toàn bộ normal items |

Yêu cầu:

1. R1 có làm tăng actual asset hoặc giảm tiền 24 triệu không? Vì sao?
2. Tại mốc chốt, tạm ứng actual còn bao nhiêu, normal supplier thuần còn bao nhiêu, chi phí bao nhiêu và tiền đã chi bao nhiêu?
3. Nếu đã xét cả khoản ứng còn lại theo thỏa thuận, còn cần chi thêm bao nhiêu để hoàn thành nghĩa vụ 80 triệu trong ca? Số đó có bằng normal AP hiện tại không?
4. Cần thao tác kế toán gì về mặt ảnh hưởng để áp dụng hết khoản ứng còn lại? Việc này có tạo thêm dòng bank không?
5. Sau khi áp dụng hết, nếu thanh toán phần còn lại đúng và clearing phù hợp, tổng tiền chi cả ca là bao nhiêu?
6. Có đủ dữ kiện nói mọi normal item đã cleared không?
7. Một báo cáo chỉ có normal items đang hiển thị Có 62 triệu. Có thể từ đó kết luận doanh nghiệp phải chuyển khoản ngay 62 triệu không?
8. Nếu có người đề xuất cộng R1 và P1 thành 48 triệu tạm ứng, bạn chỉ ra nhầm lẫn nào?

Tình huống phụ riêng: request 30 triệu, chỉ chi 18 triệu bằng nhánh Fiori partial payment được hỗ trợ, chưa có invoice. Request còn mở. Có thể kết luận chưa chi gì hoặc phải chi lại toàn bộ 30 triệu không?

### 11.2. Phần tự đối chiếu

**Câu 1.** Không. R1 là noted item, lưu yêu cầu và căn cứ xử lý. P1 mới là chứng từ actual ghi khoản ứng và đối ứng tiền. Trạng thái request được xử lý không biến request thành một khoản chi thứ hai.

**Câu 2.** Phần phát sinh actual tại mốc chốt:

| Chỉ tiêu | Phép tính | Kết quả |
|---|---|---:|
| Tạm ứng actual | Nợ 24.000.000 − Có 18.000.000 | Nợ 6.000.000 |
| Normal supplier | Có 80.000.000 − Nợ 18.000.000 | Có 62.000.000 |
| Chi phí | Từ I1 | Nợ 80.000.000 |
| Tiền chi lũy kế | Từ P1 | 24.000.000 |

Để kiểm tra số học theo phần phát sinh: Nợ chi phí 80 triệu + Nợ ứng còn lại 6 triệu = Có normal supplier 62 triệu + Có tiền đã ghi 24 triệu = 86 triệu. Đây là kiểm tra cân của dữ kiện, chưa chứng minh trạng thái clearing.

**Câu 3.** Còn 56.000.000 VND cần chi thêm trong điều kiện ca: 80.000.000 − 24.000.000. Normal AP tại mốc hiện tại là 62 triệu vì còn 6 triệu ứng chưa chuyển/áp dụng. Không coi 56 triệu là amount gốc của invoice, cũng không bỏ qua bước xử lý phần ứng còn lại.

**Câu 4.** Ảnh hưởng cần có cho phần 6 triệu: Nợ normal supplier 6.000.000 và Có supplier special G/L 6.000.000 theo nhánh clearing/transfer được phép. Tạm ứng actual về 0, normal supplier thuần còn Có 56.000.000. Không có chi tiền mới chỉ từ sự kiện áp dụng khoản ứng.

**Câu 5.** Chi tiếp 56 triệu; tổng 24 + 56 = 80 triệu. Sau các bước clearing phù hợp, khoản ứng và normal payable của ca được xử lý hết. Chứng từ và trạng thái cụ thể phải được kiểm tra thực tế.

**Câu 6.** Chưa đủ. Dữ kiện xác nhận C1 posted, không cung cấp đầy đủ clearing document/date của toàn bộ normal items. Số dư thuần và trạng thái từng khoản mục là hai phép kiểm tra khác nhau.

**Câu 7.** Không. Cần xem special G/L actual 6 triệu còn lại và xác nhận việc áp dụng, khoản mục được chọn cùng điều kiện thanh toán. Chỉ normal-items view có thể làm bỏ sót phần ứng chưa dùng.

**Câu 8.** Đã cộng thông tin yêu cầu với actual payment của cùng quá trình. Tạm ứng actual ban đầu là 24 triệu từ P1, không phải 48 triệu; sau C1 còn 6 triệu.

**Tình huống phụ.** Cả hai kết luận đều không đúng theo dữ kiện. Actual đã chi là 18 triệu; phần còn dự kiến theo yêu cầu là 12 triệu nếu không có điều chỉnh khác. Request còn mở phù hợp với nhánh partial payment đã cho; phải xem liên kết và amount actual trước khi lập lần chi tiếp.

## 12. Điểm cần giữ khi làm việc với down payment

- Xác nhận bản chất khoản ứng và phạm vi supplier/company code trước khi chọn special G/L.
- Tách request noted item khỏi down payment actual.
- Đọc request indicator và target indicator riêng.
- Kiểm tra alternative reconciliation account bằng đủ các chiều xác định.
- Giữ amount invoice đầy đủ và theo dõi việc áp dụng khoản ứng riêng theo quy trình.
- Chọn đúng normal items, special G/L và noted items khi xem báo cáo hoặc xử lý open items.
- Phân biệt request cleared, down payment cleared, invoice cleared và bank clearing.
- Đối chiếu tiền đã chi bằng chứng từ actual, không bằng tổng request.
- Khi chỉ dùng một phần, giữ rõ khoản ứng còn lại và phần nghĩa vụ còn cần thanh toán.
- Kết luận theo cùng mốc chốt, tiền tệ và bằng chứng có thể mở lại.

Một hồ sơ được giải thích tốt phải trả lời được: **đã yêu cầu bao nhiêu, đã hạch toán chi bao nhiêu, đã dùng bao nhiêu cho invoice nào, còn ứng bao nhiêu và còn cần chi thêm bao nhiêu**. Special G/L giúp giữ các vai trò này rõ ràng khi quy trình sử dụng nó; người kiểm tra vẫn cần lần theo chứng từ và trạng thái để chứng minh từng bước.
