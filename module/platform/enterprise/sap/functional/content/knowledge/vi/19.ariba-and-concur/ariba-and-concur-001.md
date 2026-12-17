# Phân định chứng từ và trách nhiệm giữa Ariba Sourcing, mua sắm Ariba, SAP Business Network và SAP S/4HANA

Một nhà cung cấp đã được chọn trong sự kiện sourcing chưa có nghĩa đơn mua đã được phát hành. Nhà cung cấp đã gửi ship notice chưa chứng minh bên mua đã nhận hàng. Hóa đơn có trạng thái gửi thành công trên mạng cũng chưa chứng minh SAP S/4HANA đã ghi nhận công nợ.

Bài thuộc phạm vi SAP Functional của chương **Mua sắm và công tác**, tập trung vào chuỗi mua sắm. Người học cần xác định chứng từ nào ghi nhận quyết định thương mại, chứng từ nào trao đổi với nhà cung cấp, chứng từ nào cập nhật kho và chứng từ nào tạo tác động kế toán. Việc kiểm chứng nối dữ liệu chủ, chứng từ mua, logistics và FI/AP; không dừng ở việc đọc một màn hình tích hợp.

## 1. Kết quả cần đạt và giới hạn

Sau bài học, người học có thể:

1. Phân biệt sourcing request, sourcing event, bid và award với PR, PO, receipt, invoice và payment.
2. Xác định nơi khởi tạo, nơi được sửa và nơi giữ bản phản ánh của từng đối tượng trong một mô hình cụ thể.
3. Tách nghiệp vụ của người mua, nhà cung cấp, kho, AP và nhóm tích hợp.
4. Nối các mã chứng từ giữa hệ thống mà không cộng trùng số lượng hoặc giá trị.
5. Phân loại lỗi nội dung, lỗi truyền tin, lỗi tạo chứng từ và lỗi phản hồi trạng thái.
6. Viết điều kiện nghiệm thu có bằng chứng tại cả nguồn và đích.

Bài dùng tên “mua sắm Ariba” cho các năng lực mua tác nghiệp, nhưng khi thiết kế phải ghi rõ sản phẩm thực tế: SAP Ariba Buying, SAP Ariba Buying and Invoicing, guided buying hoặc giải pháp khác được triển khai. Không suy ra chức năng invoicing chỉ từ chữ Ariba.

SAP phân biệt Buying hỗ trợ procure-to-order với Buying and Invoicing có phạm vi procure-to-pay; hệ thống ERP có thể đảm nhiệm invoice/payment trong mô hình Buying. Vì vậy, tên sản phẩm và mô hình tích hợp là dữ kiện đầu vào của ma trận trách nhiệm. [Identifying the Procurement Process — SAP Learning](https://learning.sap.com/courses/exploring-end-to-end-business-processes-in-sap/identifying-the-areas-in-procurement_f5d58dec-c7fa-4a42-92aa-546934e4d244).

Bài không đưa SAP Concur vào luồng PO chỉ vì tên chương có công tác. Các đối tượng công tác/chi phí cần quy trình và thiết kế riêng. Không có dữ liệu thực hành riêng được cung cấp; tình huống AC19 dưới đây là dữ liệu học tập giả lập.

## 2. Bốn phạm vi, nhiều loại trách nhiệm

### 2.1. Không dùng một chữ “owner” cho mọi việc

Đối với mỗi đối tượng, cần trả lời năm câu:

| Loại trách nhiệm | Câu hỏi phải trả lời |
|---|---|
| Nghiệp vụ | Ai chịu trách nhiệm nội dung, quyết định và xử lý ngoại lệ? |
| Quyền thay đổi | Người dùng sửa hoặc hủy tại hệ thống nào? |
| Ghi nhận | Đối tượng gốc hay tác động kế toán/kho được tạo ở đâu? |
| Truyền và phản hồi | Thành phần nào chuyển thông điệp, trả lỗi hoặc đồng bộ trạng thái? |
| Kiểm chứng | Ai đọc nguồn/đích và kết luận đáp ứng yêu cầu? |

Một technical user có thể tạo PO trong S/4HANA qua giao diện nhưng không trở thành người phê duyệt mua. Nhóm tích hợp có thể chuyển thành công invoice mà không được quyền chấp nhận sai giá. Nhà cung cấp nhìn thấy PO trên mạng nhưng không sở hữu quyền sửa PO của bên mua.

### 2.2. Bản đồ đối tượng

| Đối tượng | Câu hỏi nghiệp vụ chính | Điều không được suy ra |
|---|---|---|
| Sourcing request | Nhu cầu nào cần tổ chức tìm nguồn? | Đã có PO cho nhà cung cấp |
| Sourcing event | Điều kiện, vòng chào và mốc thời gian nào áp dụng? | Đã nhận hàng hoặc đã phát sinh AP |
| Bid/response | Nhà cung cấp chào gì? | Chào giá đã được chọn và chuyển thành PO |
| Award | Phương án chọn nguồn nào đã được quyết định? | Follow-on document ở ERP đã tạo thành công |
| Purchase requisition — PR | Nội bộ đề nghị mua gì, cho ai và chi phí nào? | Nhà cung cấp đã nhận đơn |
| Purchase order — PO | Đơn mua nào đang có hiệu lực theo thiết kế? | Đã giao hoặc đã nhận đủ |
| Order confirmation — OC | Nhà cung cấp xác nhận/chào thay đổi gì đối với đơn? | PO bên mua tự động được sửa hợp lệ |
| Ship notice/ASN | Nhà cung cấp thông báo lô gửi nào? | Kho bên mua đã kiểm nhận đúng lượng thông báo |
| Receipt/GR hoặc nghiệm thu dịch vụ | Bên mua xác nhận thực nhận/nghiệm thu gì? | Hóa đơn đã được ghi sổ hoặc đã thanh toán |
| Supplier invoice | Nhà cung cấp yêu cầu thanh toán gì? | Mọi kiểm tra nội bộ và ghi sổ đều hoàn tất |
| Invoice reconciliation | Chênh lệch và phê duyệt hóa đơn được xử lý tới đâu? | FI open item/clearing đã có theo đúng kỳ |
| Accounting/payment documents | Công nợ, chi phí, kho và thanh toán được ghi thế nào? | Mọi hệ thống ngoài ERP đã nhận phản hồi mới nhất |

Bảng dùng các nhóm đối tượng để phân định. Tên app, tên status và loại chứng từ cụ thể phải đối chiếu theo sản phẩm/release.

### 2.3. SAP Business Network trong bài

SAP Business Network cho phép quan hệ giao dịch điện tử giữa bên mua và nhà cung cấp. Các bên có thể trao đổi PO, xác nhận, ship notice, invoice và payment advice theo các quy tắc được bật. Mạng vừa giữ tài liệu trao đổi vừa áp dụng kiểm tra/định tuyến; không chỉ là một hộp thư PDF. [About SAP Business Network — SAP Help](https://help.sap.com/docs/business-network-for-supply-chain/introduction-to-business-network/about-sap-business-network).

Trong AC19, bản PO hiển thị trên mạng là tài liệu bên mua đã phát hành qua tuyến được chỉ định. Nó không cho phép supplier sửa nội dung đơn mua của buyer. Bản invoice ở mạng là đầu vào cho tuyến invoice; việc ERP có tài liệu kế toán hay chưa phải được kiểm chứng riêng.

## 3. Chọn mô hình trước khi vẽ mũi tên

Không có một quy tắc “mọi PO luôn tạo ở S/4HANA” hoặc “mọi giao dịch luôn tạo ở Ariba” áp dụng cho mọi triển khai. Bài sử dụng hai nhánh độc lập để kiểm trách nhiệm.

### 3.1. Mô hình E: S/4HANA điều hành mua tác nghiệp

Giả định thiết kế E của tình huống:

- Nhu cầu mua và RFQ được quản lý ở S/4HANA.
- Sourcing thực hiện trên SAP Ariba Sourcing; kết quả được trả về theo tích hợp đã chọn.
- PO tác nghiệp được quản lý ở S/4HANA.
- SAP Business Network là kênh giao dịch với supplier.
- Kho và AP làm việc trên S/4HANA cho nhận hàng và ghi nhận invoice.
- Mua sắm Ariba không khởi tạo một PO thứ hai cho cùng nhu cầu này.

SAP có scenario Sourcing with SAP Ariba Sourcing 4BL: dữ liệu RFQ được đưa tới Sourcing, kết quả chọn nguồn trở về S/4HANA để hình thành quotation và PO hoặc purchase contract theo luồng hỗ trợ. Không dùng award làm bằng chứng duy nhất rằng chứng từ tiếp theo đã tồn tại. [Feature Overview — Sourcing with SAP Ariba Sourcing — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/997455bc92574742b4945f1f39ba5476.html).

Với phần trao đổi tác nghiệp, scope 42K mô tả PO/receipt đi từ S/4HANA ra mạng và OC/ASN/invoice đi từ supplier về S/4HANA, cùng payment advice theo phạm vi hỗ trợ. Điều này khác bài toán supplier dùng S/4HANA để xử lý sales order. [Feature Overview — Automation of Source-to-Pay with SAP Business Network — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/7a29e94495f64f3cb1bae215382b795e.html).

~~~mermaid
flowchart LR
    E1["S/4HANA: nhu cầu và RFQ"] --> E2["Ariba Sourcing: event, bids, award"]
    E2 --> E3["S/4HANA: follow-on và PO"]
    E3 --> E4["Business Network: giao dịch với supplier"]
    E4 --> E5["Supplier: OC, ASN, invoice"]
    E5 --> E4
    E4 --> E6["S/4HANA: nhận phản hồi và xử lý"]
    E6 --> E7["Kho/AP: GR, invoice, công nợ"]
~~~

Sơ đồ là ranh giới nghiệp vụ của nhánh E. Nó không khẳng định mọi giao diện dùng cùng định dạng hoặc mọi đối tượng phản hồi đều được hỗ trợ.

### 3.2. Mô hình A: mua sắm Ariba điều hành PR/PO

Giả định thiết kế A của tình huống:

- Người dùng tạo PR và xử lý approval trong SAP Ariba Buying and Invoicing.
- PO, change và cancel do mua sắm Ariba điều hành.
- PO được tích hợp sang S/4HANA và phát hành tới supplier qua tuyến đã cấu hình.
- Nhận hàng khởi tạo tại mua sắm Ariba; S/4HANA nhận tích hợp để ghi nhận tương ứng.
- Invoice đi qua mua sắm Ariba để reconciliation, rồi tích hợp sang S/4HANA.
- S/4HANA giữ tác động kế toán và xử lý thanh toán theo thiết kế của lab.

Đối với tích hợp PO từ SAP Ariba Procurement sang ERP được SAP Learning mô tả, PO/change/cancel phải bắt đầu ở Ariba; quyền sửa trực tiếp tại ERP cần được kiểm soát. Quy tắc này được dùng cho nhánh A, không áp đặt lên nhánh E. [Understanding Purchase Order Transaction Integration — SAP Learning](https://learning.sap.com/courses/configuring-sap-ariba-procurement-transaction-data-integration/understanding-purchase-order-transaction-integration_bea0986e-eec6-45c4-90de-7d1cd2f319e5).

~~~mermaid
flowchart LR
    A1["Ariba: PR và approval"] --> A2["Ariba: PO gốc"]
    A2 --> A3["S/4HANA: PO tích hợp"]
    A2 --> A4["Business Network và supplier"]
    A5["Ariba: receipt gốc"] --> A6["S/4HANA: material/accounting effects"]
    A4 --> A7["Ariba: invoice và reconciliation"]
    A7 --> A8["S/4HANA: invoice/AP/payment"]
~~~

Trình tự xác nhận ERP trước khi PO được gửi supplier, điều kiện commit và thông điệp phản hồi phải được ghi trong thiết kế chi tiết. Hai mũi tên rời trên hình không cho phép tự chọn thứ tự phát hành.

### 3.3. Guided buying và hợp đồng cần phân định riêng

Giao diện để nhân viên yêu cầu mua không đủ để suy ra hệ thống sở hữu PO. Một mô hình guided buying đưa nhu cầu sang S/4HANA cần có bảng chứng từ riêng; không lấy bảng quyền sửa PO của mô hình A áp sang chỉ vì màn hình yêu cầu mang thương hiệu Ariba.

Sourcing award, Ariba Contracts workspace và purchasing contract/outline agreement của ERP cũng không phải một đối tượng. Nếu triển khai Contracts, phải bổ sung nguồn điều khoản, phê duyệt, xuất hợp đồng, hiệu lực và quan hệ với PO release. AC19 không giả định có Contracts workspace.

### 3.4. Phiếu chốt mô hình

~~~text
Pattern ID và phạm vi mua:
Sản phẩm, deployment, release và realm:
Nhu cầu/PR khởi tạo ở:
RFQ/event/award khởi tạo ở:
Follow-on từ award:
PO create/change/cancel tại:
Receipt/service acceptance khởi tạo tại:
Invoice intake/reconciliation tại:
FI posting và payment tại:
Tuyến supplier và trading relationship:
Middleware/gateway/API package:
Nguồn từng status và tần suất phản hồi:
Luồng không hỗ trợ hoặc bị loại khỏi scope:
~~~

Không đủ các mục trên thì chưa thể nghiệm thu “tích hợp thành công” chỉ bằng một PO gửi được.

## 4. Phân định dữ liệu chủ và khóa liên kết

### 4.1. Một supplier có nhiều mã theo ngữ cảnh

Trong tình huống, cùng doanh nghiệp supplier có các định danh học tập:

| Hệ thống/ngữ cảnh | Mã giả lập |
|---|---|
| Sourcing supplier record | SRC-SUP-19 |
| Procurement supplier record | BUY-SUP-19 |
| Network supplier account | NET-SUP-19 |
| S/4HANA business partner/supplier | BP-1901 |
| Buyer network account | NET-BUY-19 |

NET-SUP-19 là nhãn trong bài, không phải định dạng ANID thực tế. Khi làm thật, dùng chính ID và loại ID của môi trường, không biến tên supplier thành khóa kỹ thuật.

Nhiệm vụ của master-data owner là chứng minh mapping và phạm vi company/purchasing organization. Supplier dự event không tự chứng minh đã được mở vai trò supplier mua hàng, công nợ và quan hệ mạng cho đúng buyer.

### 4.2. Mapping cần có ngữ nghĩa

| Nhóm | Ví dụ phải kiểm trong AC19 |
|---|---|
| Organization | Company C190, purchasing organization O190, plant P190 |
| Người dùng | Requester, approver, buyer, receiver và account assignment |
| Supplier | Source ID, target ID, network account, invoicing party |
| Material/category | MAT-19, commodity/category và mô tả |
| Đơn vị | EA ở cả nguồn và đích, không tự hiểu BOX là EA |
| Giá | VND, price unit 1 EA, số lẻ và cách làm tròn |
| Địa điểm | Ship-to plant/address và bill-to theo thiết kế |
| Kế toán | Account assignment/cost object hoặc stock material, tax mapping nếu có |
| Liên kết | RFQ/item, event/line, award/line, PO/item/version và references |

Cùng tổng tiền không chứng minh mapping đúng. Một PO giao nhầm plant vẫn sai dù quantity và unit price khớp. Chọn đúng network account nhưng sai invoicing party cũng có thể làm công nợ ghi sai đối tượng.

### 4.3. Nguồn dữ liệu chủ không mặc định cho mọi nhóm

Trong lab, S/4HANA là nguồn của company, plant và supplier dùng cho ghi sổ. Sourcing owner chịu trách nhiệm nội dung event. Supplier enablement owner chịu trách nhiệm trading relationship và tuyến network. Đây là quyết định của AC19; dự án thật cần ghi cụ thể nguồn nào phát hành loại dữ liệu nào, trường nào được quản lý cục bộ.

Đừng sửa cùng một địa chỉ ở ba nơi rồi chờ “đồng bộ tự biết”. Ghi chiều tích hợp, khóa, ngày hiệu lực và quy tắc trường nào được phép ghi đè.

## 5. Tình huống AC19: một nhu cầu, hai nhánh độc lập

### 5.1. Dữ kiện chung

AC19 mua vật tư gián tiếp phục vụ vận hành, dùng để kiểm phân định trách nhiệm; không phải tình huống product sourcing cho direct materials.

| Dữ kiện | Giá trị |
|---|---|
| Company/plant | C190/P190 |
| Vật tư | MAT-19 |
| Supplier được chọn | SUP-19, với mapping ở mục 4 |
| Quantity đề nghị | 100 EA |
| Unit price được chọn | 1.200.000 VND/EA |
| Price unit | 1 EA |
| Giá trị PO | 120.000.000 VND |
| Lượng supplier thông báo gửi lần đầu | 60 EA |
| Lượng kho xác nhận thực nhận | 58 EA |
| Invoice hợp lệ của nhánh bình thường | 58 EA × 1.200.000 = 69.600.000 VND |
| Opening stock trước lần nhận | 0 |
| Thuế/FX/freight/discount | Không xét trong phép tính chính |
| Thanh toán | Chưa thực hiện ở checkpoint chính |

Không có receipt, invoice hoặc adjustment khác. Không cộng kết quả của nhánh E và A với nhau.

### 5.2. Các mã chứng từ học tập

| Loại | Nhánh E | Nhánh A |
|---|---|---|
| Nhu cầu/PR | E-PR-19 | A-PR-19 |
| RFQ/event/award nếu dùng | E-RFQ-19 / E-EVT-19 / E-AWD-19 | Không tạo mới trong ca A cơ sở |
| PO nguồn | E-PO-19 ở S/4HANA | A-PO-19 ở Ariba |
| PO ERP | E-PO-19 | A-ERPPO-19 |
| PO tham chiếu trên network | E-NETPO-19 | A-NETPO-19 |
| Ship notice | E-ASN-19 | A-ASN-19 |
| Receipt nguồn | E-GR-19 ở S/4HANA | A-RCPT-19 ở Ariba |
| Material document ERP | E-MATDOC-19 | A-MATDOC-19 |
| Invoice supplier | E-INV-19 | A-INV-19 |
| Invoice reconciliation | Không dùng Ariba reconciliation ở ca E | A-IR-19 |
| Invoice ERP/FI | E-ERPINV-19 / E-FI-19 | A-ERPINV-19 / A-FI-19 |

Các mã chỉ phục vụ diễn giải. App thật có thể hiển thị một số ID chung hoặc khác cấu trúc; không yêu cầu tạo chứng từ bằng các số này.

### 5.3. Câu hỏi kiểm chính

Tại checkpoint, ở từng nhánh độc lập:

~~~text
PO quantity: 100 EA.
Supplier ASN quantity: 60 EA.
Actual received quantity: 58 EA.
Net invoiced quantity: 58 EA.
Invoice amount và AP của fixture: 69.600.000 VND.
Stock quantity trước các issue khác: 58 EA.
Chưa có payment/clearing.
~~~

PO, network copy, receipt và invoice không phải bốn lần mua 100 hoặc 58 EA. Chúng mô tả các sự kiện và bản thể hiện khác nhau của cùng chuỗi.

Nếu invoice 60 EA được dùng để kiểm ngoại lệ, đó là clone riêng E-EX, không phải hóa đơn thứ hai được cộng thêm vào nhánh bình thường.

## 6. Sourcing: từ lựa chọn nguồn đến chứng từ tiếp theo

### 6.1. Chuỗi kiểm của nhánh E

Buyer nhận nhu cầu E-PR-19 và xác định cần tìm nguồn. Sourcing manager quản lý event E-EVT-19, điều kiện tham gia, thời hạn và việc đánh giá. Supplier gửi responses; sourcing owner lập phương án award theo thẩm quyền.

Giả sử ba chào giá có cùng quantity và đơn vị:

| Supplier | Đơn giá VND/EA | Tổng cho 100 EA | Ghi nhận trong lab |
|---|---:|---:|---|
| SUP-18 | 1.180.000 | 118.000.000 | Không đạt tiêu chí giao hàng của đề |
| SUP-19 | 1.200.000 | 120.000.000 | Được chọn theo đánh giá đã phê duyệt |
| SUP-20 | 1.240.000 | 124.000.000 | Đáp ứng nhưng không được chọn |

Đề quy định SUP-19 thắng; không tự đổi award sang SUP-18 chỉ vì giá thấp hơn. Người học cần evidence quyết định và điều kiện áp dụng, không phát minh thêm chất lượng hoặc lead time.

Award E-AWD-19 xác định supplier, line, quantity và giá được chọn. Việc chuyển kết quả phải đọc thêm target quotation/follow-on, số PO hoặc contract và phản hồi lỗi. Trong tích hợp RFQ/award, SAP phân biệt việc tổ chức event/award với việc hệ thống bên ngoài tạo PO, contract hoặc scheduling agreement. [RFQ and Award Integration with SAP Ariba Sourcing — SAP Help](https://help.sap.com/docs/ARIBA_SOURCING/f2ab1e5180264bf686bcef6de607e263/rfq-and-award-integration-with-sap-ariba-sourcing?locale=en-us).

### 6.2. Gate bàn giao award

~~~text
Nguồn: event/award ID và version.
Supplier và supplier mapping.
Line được chọn, quantity/UoM.
Unit price, price unit, currency.
Điều kiện/attachments trong scope.
Loại follow-on được thiết kế.
RFQ/item reference.
Kết quả gửi và target reference.
Người chịu trách nhiệm nếu follow-on lỗi.
~~~

Nếu E-AWD-19 đã hoàn tất nhưng S/4HANA chưa có E-PO-19, kết luận đúng là award đã có, chuỗi follow-on chưa hoàn tất. Không yêu cầu supplier giao hàng dựa trên trạng thái award trong ca này.

Nếu follow-on là purchase contract, không đổi nhãn contract thành PO. Cần bước mua tác nghiệp sử dụng hợp đồng theo thiết kế trước khi có đơn phát hành.

### 6.3. Award không ghi nhận thực hiện mua

Ở checkpoint ngay sau award và trước PO/GR/invoice của AC19:

- Chưa có quantity thực nhận từ event.
- Chưa có AP từ event.
- Tổng chào 120.000.000 không được báo cáo là tiền đã trả.
- “Sourcing saving” nếu có là chỉ tiêu cần baseline riêng, không phải mặc nhiên một khoản thu hoặc giảm chi phí đã ghi sổ.

Người kiểm chứng ghi rõ business decision đã hoàn tất đến đâu. Không dùng toàn bộ bid/award values cộng vào actual spend khi báo cáo đã bao gồm PO/invoice cho cùng nhu cầu.

## 7. Mua sắm Ariba: đề nghị, approval và PO

### 7.1. Nhánh A có PR và PO nguồn riêng

Requester tạo A-PR-19 cho 100 EA, 1.200.000 VND/EA, đúng ship-to và account assignment/stock treatment của fixture. Approver chịu trách nhiệm nhu cầu/ngân sách theo policy đã cấu hình. Buyer xử lý điều kiện mua và phát hành A-PO-19.

Trước khi công nhận PO sang ERP thành công, kiểm:

1. A-PR-19 được duyệt ở đúng version.
2. A-PO-19 được sinh theo nguồn đã duyệt.
3. PO có target A-ERPPO-19, đúng supplier/plant/items.
4. Không có target error đang treo.
5. Điều kiện phát hành tới network theo thiết kế đã đáp ứng.
6. Supplier nhận được đúng version của đơn.

Một số ID nguồn có thể thay đổi theo thao tác, vì vậy đối chiếu quan hệ thực tế thay cho giả định PR number phải trùng PO number.

### 7.2. Ba loại approval khác nhau

| Approval | Người chịu trách nhiệm trong lab | Chưa chứng minh |
|---|---|---|
| Award approval | Sourcing approver | PO đã được phát hành |
| PR/PO approval | Requester/buyer approvers theo thiết kế | ERP đã nhận hoặc supplier đã xác nhận |
| Invoice exception approval | AP/receiver/buyer theo loại chênh lệch | Payment đã hoàn tất |

Không cho rằng một approver “đã duyệt mua” nên có thể duyệt mọi chênh lệch invoice. Một thay đổi price/quantity sau approval cần xem có khởi động lại phê duyệt hay không theo policy; giữ before/after và người quyết định.

### 7.3. Catalog và giá thỏa thuận

Trong AC19, PO phải là 100 EA với price unit 1 EA. Nếu catalog nguồn dùng BOX nhưng mapping đích thành EA mà bỏ conversion, lỗi nằm ở dữ liệu/biểu diễn điều kiện mua; không chữa bằng cách thay lượng GR cho tổng tiền khớp.

Các câu hỏi kiểm:

- Đây là catalog item, non-catalog hay line từ nguồn khác?
- Giá có hiệu lực cho ngày/organization này không?
- Supplier chọn ở catalog có trùng supplier được map trên PO?
- Có điều khoản hoặc charge nào chỉ ở header, không được phản ánh ở line đích?
- Hình thức mua theo quantity hay amount?

SAP có tích hợp amount-based PO với cách biểu diễn amount thành quantity và unit price bằng 1 trong một số scenario. Vì vậy, một trường quantity ở ERP không luôn mang ý nghĩa “số chiếc” của nhánh AC19. Trước khi dùng dữ liệu đó làm kiểm physical stock, phải xác nhận loại line và mapping. [Understanding Purchase Order Transaction Integration — SAP Learning](https://learning.sap.com/courses/configuring-sap-ariba-procurement-transaction-data-integration/understanding-purchase-order-transaction-integration_bea0986e-eec6-45c4-90de-7d1cd2f319e5).

### 7.4. PO nguồn và PO phản ánh

Đối với A-PO-19, buyer sửa tại Ariba theo quy tắc nhánh A. Người có quyền ERP không tự sửa giá A-ERPPO-19 thành một giá khác để vượt lỗi giao diện.

Đối với E-PO-19, buyer sửa tại S/4HANA theo quy tắc nhánh E. Không mở một PR/PO mới ở Ariba để “sửa giúp” cùng đơn.

Khi target PO thiếu dữ liệu bắt buộc, trước hết xác định dữ liệu cần được sửa ở nguồn, mapping hay master của đích. Sau sửa, dùng quy trình gửi lại được hỗ trợ và đọc kết quả; không tạo thêm PO thủ công mà bỏ liên kết với nguồn.

## 8. SAP Business Network: supplier nhìn thấy và phản hồi gì?

### 8.1. PO tới supplier

Trong mỗi nhánh, network document phải nối về đúng PO nguồn/version, buyer account và supplier account.

Trading relationship, quyền người dùng supplier, routing method và quy tắc buyer ảnh hưởng chứng từ supplier có thể gửi. Không lấy việc supplier đăng nhập được làm bằng chứng trading relationship và routing cho buyer đã đúng. SAP Learning mô tả việc supplier chấp nhận quan hệ giao dịch và các nhóm chứng từ được buyer cho phép trao đổi. [Managing Transactions — SAP Learning](https://learning.sap.com/courses/sap-business-network-for-procurement-buyer-account-overview/managing-transactions_c5b41bcd-d5ee-4de9-9a80-a9573fd1301f).

Evidence tối thiểu của AC19:

~~~text
Buyer account và supplier account:
PO nguồn/target/network reference:
PO version đang có hiệu lực:
Quantity/price/UoM/ship-to trên network:
Routing status và timestamp:
Supplier truy cập đúng đơn:
Có lỗi hoặc bản thay đổi chưa nhận không:
~~~

### 8.2. Order confirmation không phải thay PO một cách tự do

Supplier xác nhận 100 EA theo đơn là một phản hồi. Nếu supplier đề xuất ngày khác hoặc quantity/price khác, buyer phải xử lý tác động theo thiết kế và thẩm quyền.

Ví dụ clone OC-CHANGE của AC19: supplier đề xuất chỉ giao 90 EA. Evidence cần giữ request/response và quyết định buyer. Chưa có quyết định và cập nhật PO hợp lệ thì không tự sửa PO nguồn thành 90 chỉ từ text “confirmed” trên một báo cáo.

SAP có các rule về confirmation trước ship notice và điều kiện fulfillment. Không giả định supplier luôn được tạo mọi tài liệu ở mọi thứ tự; kiểm rule thực tế của buyer và group/line trong scope. [Order Confirmation and Ship Notice Rules — SAP Help](https://help.sap.com/docs/business-network-for-procurement/business-network-buyer-administration/order-confirmation-and-ship-notice-rules).

### 8.3. ASN 60 khác GR 58

ASN E-ASN-19 hoặc A-ASN-19 thông báo 60 EA. Kho kiểm nhận 58 EA. Chênh 2 EA phải giữ rõ giữa supplier declaration và buyer actual receipt.

Tại checkpoint:

~~~text
Thông báo gửi: 60 EA.
Thực nhận: 58 EA.
Chưa có bằng chứng nhận thêm: 2 EA.
PO còn chưa nhận theo lượng: 100 - 58 = 42 EA.
~~~

Không đổi GR thành 60 để khớp ASN. Cũng không tự giảm ASN xuống 58 để che dấu chênh lệch. Owner kho/buyer làm việc với supplier theo quy trình; tích hợp owner hỗ trợ kiểm line references nếu dữ liệu bị map sai.

ASN có thể làm phát sinh đối tượng logistics trung gian trong scenario được hỗ trợ. Điều đó không thay bằng chứng material movement/receipt thực tế. Trong AC19 không cộng ASN quantity vào tồn.

### 8.4. Thông điệp và attachment

Nếu supplier đính kèm packing list hoặc invoice PDF, người học kiểm đúng file gắn với đúng document/version. PDF không thay dữ liệu có cấu trúc mà hệ thống dùng để tạo hoặc đối chiếu line.

Không coi thiếu attachment là lỗi mạng trong mọi trường hợp: có thể sai rule, quyền, định dạng, dung lượng, scope giao diện hoặc chưa được gửi từ nguồn. Ghi yêu cầu nghiệp vụ cụ thể và kết quả nguồn/đích trước khi phân công sửa.

## 9. Nhận hàng và dịch vụ: chọn một nơi khởi tạo

### 9.1. Nhánh E: kho ghi nhận tại S/4HANA

WH-19 xác nhận 58 EA của E-PO-19. E-MATDOC-19 là bằng chứng material movement theo scope ERP của bài; receipt gửi ra mạng là phản ánh cho supplier.

Đối chiếu quantity phải đi từ chứng từ kho đã ghi nhận, có plant/item/date và các reversals nếu có. Không lấy network PO status thay material document để chứng minh tồn.

### 9.2. Nhánh A: receipt khởi tạo ở Ariba

Receiver ghi A-RCPT-19 accepted quantity 58 EA theo fixture. Tích hợp tạo A-MATDOC-19 ở S/4HANA. Một lần nhận thực tế được biểu diễn bởi receipt nguồn và material document đích.

SAP mô tả receipt integration theo cả chiều Ariba → ERP và ERP → Ariba, đồng thời khuyến nghị chọn một hệ thống tạo receipt để tránh ghi nhận hai lần. Trong nhánh A, kiểm receipt nguồn và target status; trong nhánh E, dùng nguồn ERP. [Understanding Goods Receipt Transaction Integration — SAP Learning](https://learning.sap.com/courses/configuring-sap-ariba-procurement-transaction-data-integration/understanding-goods-receipt-transaction-integration_de25d537-93bd-4ee5-9307-f86f3a86c239).

Nếu A-RCPT-19 đã lưu nhưng A-MATDOC-19 chưa tạo, kết luận là có receipt nguồn và có ngoại lệ tích hợp/đích. Không kết luận ERP đã có 58 EA chỉ vì màn hình nguồn hiển thị received.

### 9.3. Ca nhập trùng

Trong clone A-DUP, người dùng ERP định tạo GR 58 vì thấy target chưa cập nhật. Trước thao tác, phải kiểm:

1. Receipt nguồn đã có target reference hoặc đang chờ xử lý?
2. Target đã commit nhưng phản hồi thất lạc?
3. Thông điệp retry đã được xếp hàng?
4. Có tài liệu 58 EA tương ứng nhưng report lọc sai plant/date?
5. Quyền và quy trình có cho phép GR trực tiếp ở ERP trong nhánh này không?

Nếu tự tạo GR rồi thông điệp cũ được xử lý tiếp, có thể thành 116 EA cho một lần nhận. Cách xử lý đúng cần owner và source references; không tự âm một lượng ở report để che duplicate.

### 9.4. Service entry không phải goods stock receipt

Nếu đổi case sang dịch vụ, phải chốt service model, PO/item và nơi tạo/duyệt service entry sheet hoặc acceptance. Không gán EA tồn kho cho mọi service line.

Supplier tạo service sheet trên mạng chưa đồng nghĩa bên mua đã nghiệm thu hoặc ERP đã ghi nhận. Ca dịch vụ cần expected riêng theo loại tích hợp; AC19 vật tư không được dùng để tuyên bố ca dịch vụ đã PASS.

## 10. Invoice, reconciliation, FI và payment

### 10.1. Nhánh E: invoice tới S/4HANA

Supplier invoice E-INV-19 là 58 EA × 1.200.000 = 69.600.000 VND. AP kiểm nguồn, supplier/invoicing party, PO/receipt allocation và điều kiện invoice.

Expected của nhánh bình thường là có E-ERPINV-19 và E-FI-19 đúng số tiền/currency/creditor. Chưa payment nên không có bằng chứng đã chi tiền. Invoice không tạo thêm 58 EA stock.

Không bắt buộc invoice amount bằng toàn PO 120.000.000 vì đây là invoice một phần. Phần chưa nhận 42 EA không phải amount invoice sai trong ca này.

### 10.2. Nhánh A: invoice và reconciliation trước ERP

Supplier gửi A-INV-19 qua tuyến network của fixture. AP xử lý invoice/reconciliation A-IR-19 ở Ariba, rồi giao dịch tích hợp sang S/4HANA.

SAP mô tả invoice vào Ariba từ network hoặc được tạo trực tiếp, sau reconciliation xuất sang ERP theo invoice integration đã cấu hình. Export payment request và phản hồi của ERP là phần tích hợp cần phân biệt với ngân hàng đã thanh toán. [Understanding Invoice Transaction Integration — SAP Learning](https://learning.sap.com/courses/configuring-sap-ariba-procurement-transaction-data-integration/understanding-invoice-transaction-integration_ab0a8b8d-9e8c-42ea-8aac-904c3f087f32).

Người học đọc riêng A-INV-19, A-IR-19, target A-ERPINV-19 và A-FI-19. Một reconciliation approved không tự thay nội dung chứng từ đích nếu ERP reject vì thiếu master hoặc kỳ không phù hợp.

### 10.3. Clone E-EX: invoice 60 khi mới nhận 58

Đây là ca độc lập. Đề giả định môi trường thử cho phép post invoice 60 EA với payment block do quantity variance; không coi đây là default của mọi tenant.

~~~text
Invoice quantity: 60 EA.
Invoice amount: 72.000.000 VND.
Actual receipt: 58 EA.
Unresolved quantity difference: 2 EA.
Stock không tăng từ invoice.
AP theo invoice posted của fixture: 72.000.000 VND.
Payment block còn hiệu lực.
Chưa có payment/clearing.
~~~

Expected cần đọc actual posted lines và block reason. Nếu môi trường thật chặn trước posting, người kiểm ghi actual khác fixture và xác nhận lại control design; không ghi AP 72.000.000 khi không có accounting document.

Không chuyển trạng thái network thành Paid để giải quyết quantity variance. Kho xác nhận thực nhận; buyer giải quyết điều kiện giao hàng; AP quản lý invoice/block; tích hợp chỉ sửa lỗi truyền/mapping nếu có.

### 10.4. Một invoice có nhiều bản thể hiện

A-INV-19 trên network, invoice ở Ariba và A-ERPINV-19 không phải ba yêu cầu thanh toán độc lập 69.600.000. Chúng phải được nối về một supplier invoice của fixture.

Supplier gửi lại PDF hoặc retry message không tự cho phép tạo invoice mới. Duplicate checks cần dùng khóa nghiệp vụ được thiết kế cùng target references, thay cho chỉ so message ID hoặc tên file.

### 10.5. Paid cần bằng chứng đúng tầng

Với AC19, điều kiện kiểm payment là FI/AP payment/clearing và phản hồi tương ứng trong scope. Không chạy thanh toán ngân hàng thật để hoàn thành bài học.

Network có routing status và document status riêng. Trạng thái Approved không có nghĩa đã trả tiền; việc hiển thị Paid/Partially Paid còn phụ thuộc thông tin buyer gửi và ý nghĩa trong scenario. Nếu thiếu remittance, phải hỏi nguồn payment tại buyer thay cho suy ngược từ một tile. [Invoice Status Levels — SAP Help](https://help.sap.com/docs/business-network-for-trading-partners/business-network-invoicing/invoice-status-levels-dd32e3cdf0181014b311e168b7ea6d6b).

Payment advice là thông tin cần liên kết với payment được ghi nhận; không dùng một advice chưa đối chiếu làm bằng chứng mọi hóa đơn đã được clearing đầy đủ.

## 11. Ma trận trách nhiệm theo mô hình

### 11.1. Quy ước

Bảng dưới dùng:

- **Quyết định:** người chịu trách nhiệm nghiệp vụ và phê duyệt theo thẩm quyền.
- **Thao tác nguồn:** nơi người dùng tạo/thay đổi đối tượng.
- **Đích kiểm:** đối tượng hoặc trạng thái phải đọc để xác nhận tác động.
- **Hỗ trợ:** bên cung cấp dữ liệu hoặc xử lý lỗi trong phạm vi của mình.

Các nhãn role trong AC19 là nhãn học tập. Dự án phải map sang chức danh, nhóm quyền và người trực vận hành.

### 11.2. Nhánh E

| Đối tượng/việc | Quyết định | Thao tác nguồn | Đích kiểm | Hỗ trợ |
|---|---|---|---|---|
| Nhu cầu E-PR-19 | Requester/approver | S/4HANA | PR và approval/version | Buyer, master-data owner |
| E-RFQ-19 | Buyer | S/4HANA | Sourcing request/event liên kết | Sourcing manager, integration |
| Event/bids/award | Sourcing manager/approver | Ariba Sourcing | Award/version và kết quả follow-on | Supplier, buyer |
| PO E-PO-19 | Buyer/approver | S/4HANA | PO/version và network copy | Integration, supplier enablement |
| OC/ASN | Supplier chịu nội dung phản hồi | Supplier/network route | Document và target updates trong scope | Buyer, logistics, integration |
| GR 58 | Kho/receiver | S/4HANA | Material document và receipt phản ánh | Buyer, integration |
| Invoice 58 | AP; owner chênh lệch theo loại | Network intake → S/4HANA | Invoice ERP, FI/AP, block nếu có | Supplier, buyer, kho |
| Payment/clearing | FI/AP payment owner | S/4HANA và kênh payment của thiết kế | Payment/clearing và status phản hồi | Treasury, integration |
| Lỗi transport/mapping | Integration service owner | Công cụ quản trị được giao | Message và business target readback | Business owner xác nhận nội dung |

“Mua sắm Ariba” không có quyền tạo PO bổ sung trong nhánh E cơ sở. Nếu dự án đưa thêm buying vào nhu cầu khác, cần tách pattern/organization scope; không tự dùng nó như đường dự phòng cho E-PO-19.

### 11.3. Nhánh A

| Đối tượng/việc | Quyết định | Thao tác nguồn | Đích kiểm | Hỗ trợ |
|---|---|---|---|---|
| PR A-PR-19 | Requester/approver | Buying and Invoicing | PR/version và approval | Buyer, master-data owner |
| PO/change/cancel | Buyer/approver | Buying and Invoicing | A-ERPPO-19 và network version | Integration, supplier |
| OC/ASN | Supplier chịu nội dung | Supplier/network route | Tài liệu, references và target theo scope | Buyer, logistics |
| Receipt A-RCPT-19 | Receiver | Buying and Invoicing | A-MATDOC-19 và status receipt | Kho, integration |
| Invoice intake | Supplier/AP theo nguồn invoice | Network/Ariba theo thiết kế | A-INV-19 và nguồn tham chiếu | Supplier enablement |
| Reconciliation A-IR-19 | AP và exception owners | Buying and Invoicing | Approval/exception state, export result | Buyer, receiver |
| ERP invoice/FI | FI/AP chịu tính đúng khi ghi sổ | Tích hợp tới S/4HANA | A-ERPINV-19/A-FI-19 | Integration, master-data owner |
| Payment/clearing | FI/AP payment owner | S/4HANA trong fixture | Open item, payment/clearing/status | Treasury, integration |
| Sourcing mới | Không nằm trong A cơ sở | Chưa triển khai trong ca này | NOT RUN cho sourcing của nhánh A | Sourcing owner nếu mở rộng |

Không dùng kỹ thuật viên sở hữu kết nối thay cho approver invoice. Cũng không giao AP sửa supplier mapping chỉ để một invoice đang lỗi đi qua mà không có quy trình dữ liệu chủ.

### 11.4. Ma trận quyền tạo, sửa, hủy cần chi tiết tới hành động

Một hàng “PO thuộc Ariba” chưa đủ. Thiết kế phải nêu ít nhất:

~~~text
Create PO:
Change price/quantity/date:
Cancel PO hoặc item:
Close for receiving:
Close for invoicing:
Reopen:
Receipt/reversal:
Invoice/credit/cancellation:
Manual fallback nếu có:
Ai duyệt và ai thực hiện:
Hệ thống nguồn cho từng hành động:
Cách phản hồi trạng thái:
~~~

Nguồn close status có thể là lựa chọn riêng của tích hợp; không suy từ nguồn create PO rằng mọi closure luôn đi cùng chiều. Chỉ dùng một chiều điều hành đã chốt cho từng hành động để tránh vòng cập nhật.

## 12. Trạng thái phải đọc theo nhiều trục

### 12.1. Năm trục của AC19

| Trục | Ví dụ câu hỏi | Bằng chứng |
|---|---|---|
| Nội dung/phiên bản | PO nào đang có hiệu lực, 100 hay 90 EA? | Source version, change history và target content |
| Phê duyệt nghiệp vụ | Award/PR/invoice exception đã được ai duyệt? | Approval record đúng object/version |
| Truyền nhận | Thông điệp đi qua chặng nào, có lỗi không? | Message IDs, timestamps và log |
| Chứng từ đích/tác động | Đã tạo PO, material document hoặc FI document chưa? | Target references và actual lines |
| Payment/đối soát | Công nợ còn mở, bị block hay đã clearing? | AP item, payment/clearing references |

Một status chữ “Success” phải gắn với trục và chặng. Gửi message thành công không tự chứng minh target business document đã được tạo; target đã có document nhưng phản hồi về nguồn lỗi cũng là một tình huống khác.

### 12.2. Một chuỗi trạng thái minh họa

Với A-PO-19:

~~~text
A-PR-19 đã approved.
A-PO-19 đã sinh và được export.
Gateway nhận message.
S/4HANA tạo A-ERPPO-19.
Phản hồi target được nguồn nhận.
Network nhận đúng PO/version theo tuyến phát hành.
Supplier có thể xem đơn.
Supplier gửi OC.
Buyer xử lý nội dung OC theo controls.
~~~

Đây là các checkpoint kiểm, không phải danh sách status chuẩn để tìm nguyên văn trên mọi app. Mỗi release có tên và khả năng phản hồi khác nhau.

Nếu gateway báo delivered nhưng target reject do supplier chưa mở purchasing organization, nhóm integration giữ trace lỗi; master-data owner sửa dữ liệu theo quy trình; buyer xác nhận lại PO vẫn đúng trước gửi lại. Không gọi toàn ca PASS tại bước delivered.

### 12.3. Snapshot và độ trễ

Cần giữ:

- Business document date và posting date nếu có.
- Source creation/change timestamp.
- Message sent/received/processed timestamp theo từng chặng.
- Target commit timestamp hoặc log phù hợp.
- Status update timestamp và extraction time.
- Timezone của mỗi nguồn.

Ví dụ ERP đã có A-FI-19 lúc 10:00 nhưng report network chụp 09:58. Hai snapshot khác thời điểm chưa chứng minh lỗi mapping. Ghi độ trễ được chấp nhận và kiểm lại sau thời điểm mục tiêu; không âm thầm đổi cutoff để kết quả đẹp.

Nếu vượt ngưỡng thiết kế mà status vẫn cũ, đó là ngoại lệ cần owner. Không dùng lời giải thích “eventual consistency” để bỏ qua mọi cập nhật bị mất.

## 13. Đối chiếu chứng từ và số liệu

### 13.1. Hai đường đối chiếu song song

**Đường quyết định và giao dịch:**

~~~text
Nhu cầu → RFQ/event/award nếu có
→ PO nguồn/version
→ PO target/network
→ OC/ASN
→ receipt/acceptance
→ invoice/reconciliation
→ ERP invoice/FI
→ payment/clearing.
~~~

**Đường dữ liệu:**

~~~text
Supplier/organization/item keys
→ quantity/UoM
→ unit price/price unit/currency
→ dates/addresses/account assignment
→ tax/charges nếu có
→ actual posting/status.
~~~

Đúng quan hệ ID nhưng sai UoM vẫn sai. Đúng amount nhưng nối invoice sang PO khác cũng sai.

### 13.2. Ledger liên kết của AC19

Một bảng đối chiếu thực hành có thể có các cột sau:

| Nhóm cột | Nội dung |
|---|---|
| Scope | Pattern, buyer system, realm, company, plant |
| Supplier | Source supplier, ERP supplier, buyer/supplier network account |
| Sourcing | RFQ/item, sourcing request/event/award/line/version nếu có |
| PO | Source ID/item/version, ERP PO/item, network reference/version |
| Receipt | Source receipt/line, material document/year/item, reversal reference |
| Invoice | Supplier number/date, network ID, Ariba invoice/IR nếu có, ERP invoice/year |
| FI/AP | Company, accounting document/fiscal year/line, currency, block/clearing |
| Trace | Business correlation key, message IDs, processing time |
| Kết quả | Expected, actual, gap, owner và trạng thái kiểm |

Không bắt buộc mọi hệ thống dùng cùng một correlation ID; bài yêu cầu có đường liên kết kiểm chứng được qua các chặng.

### 13.3. Một–nhiều không có nghĩa là nhân số lượng

Có thể xảy ra:

- Một sourcing event có nhiều lines và nhiều supplier.
- Một award được chia thành nhiều follow-on documents.
- Một PR có nhiều PO hoặc một PO chứa nhiều PR references theo thiết kế.
- Một PO có nhiều receipts, invoices, changes và credit documents.
- Một invoice có nhiều FI lines.
- Một business message có nhiều retry attempts.

Vì vậy, không join toàn bộ các bảng bằng supplier ID rồi cộng header amount.

Trong AC19 bình thường:

~~~text
Một invoice supplier: 69.600.000 VND.
Network invoice và ERP invoice biểu diễn cùng invoice.
Nếu invoice nối ra ba FI lines,
header 69.600.000 vẫn chỉ là một header amount,
không thành 208.800.000.
~~~

Khi báo cáo invoice spend, chọn measure từ invoice source phù hợp và net credits/cancellations theo scope. Khi kiểm AP, lấy đúng vendor line/currency. Khi kiểm stock quantity, lấy material movements thực tế; không cộng PO/ASN/invoice quantities vào stock.

### 13.4. Bridge số lượng của AC19

~~~text
Ordered: 100 EA.
Announced shipped: 60 EA.
Actually received: 58 EA.
Remaining ordered but not yet received: 42 EA.

Net invoiced: 58 EA.
Received not yet invoiced tại checkpoint: 0 EA.
Invoiced not received tại checkpoint: 0 EA.

Stock opening: 0 EA.
Posted receipt: +58 EA.
Không có issue/reversal khác.
Stock ending: 58 EA.
~~~

Hai lượng “remaining ordered 42” và “ASN so với receipt chênh 2” trả lời hai câu khác nhau; không cộng thành 44 để nói supplier còn nợ giao trên PO.

Nếu closing indicators hoặc tolerance được áp dụng, phải ghi ý nghĩa của open quantity theo report. Bài không ép mọi report hiển thị open 42 khi thiết kế đã đóng phần dư; cần nối về facts 100/58 và quyết định closure.

### 13.5. Bridge amount và tác động kế toán

Ở nhánh bình thường, invoice amount và AP của fixture là 69.600.000 VND. Chưa có tax/FX/freight nên không cần bridge gross-net trong phép tính này.

PO amount 120.000.000 là giá trị đơn mua; không phải AP toàn bộ tại checkpoint. Award amount 120.000.000 cũng không cộng thêm vào AP hoặc invoice spend.

Để kiểm inventory value/expense/GRIR thật, cần bổ sung price control, valuation, account assignment và history. Bài phân định chứng từ không tự quy mọi invoice amount vào inventory. Mục tiêu tối thiểu là chỉ ra FI lines nào đã phát sinh, source nào tạo chúng và supplier line nào ghi công nợ.

Nếu mở rộng tax hoặc FX, giữ document currency/company currency, tax lines, net/gross và tỷ giá theo source. Không dùng một amount VND của AC19 để nghiệm thu mapping nhiều tiền tệ.

## 14. Phân loại lỗi và giao đúng người xử lý

### 14.1. Triage theo nơi lỗi đầu tiên

| Tình huống | Kiểm trước | Owner chính trong AC19 |
|---|---|---|
| Không có event từ RFQ | Source export, routing, required fields | Integration và sourcing owner |
| Award có nhưng không có follow-on | Award export, target validation, loại follow-on | Buyer/Sourcing và integration |
| PR approved nhưng PO chưa có | Approval/version, ordering state, export/target result | Procurement owner và integration |
| PO tới sai supplier account | Master mapping, buyer/supplier relationship | Master-data/supplier enablement |
| Network PO đúng nhưng supplier không truy cập | Supplier account/user/routing | Supplier admin và enablement |
| OC có đề xuất giá khác | Source OC và thẩm quyền change PO | Buyer |
| ASN 60, GR 58 | Biên nhận thực tế và line references | Kho/buyer; integration khi mapping sai |
| Receipt nguồn có, ERP chưa có | Target errors, commit, retry, mapping | Integration và receiver |
| ERP có receipt đôi | Source attempts, manual entry, target references | Kho/receiver và integration |
| Invoice gửi nhưng chưa có ERP document | Intake/reconciliation/export/target errors | AP và integration |
| Invoice đúng amount, sai creditor | Supplier/invoicing party mapping | AP và master-data |
| Invoice posted nhưng payment-blocked | Block reason, approval, matching evidence | AP và exception owner |
| ERP paid, network status chưa đổi | Payment/status export và cutoff | FI/AP và integration |
| Report amount nhân ba | Join grain và measure | Report owner |

“Integration” trong bảng không được hiểu là người sửa mọi business value. Nhóm kỹ thuật cần business owner xác nhận nội dung sau khi sửa mapping hoặc replay.

### 14.2. Mẫu incident đủ để hành động

~~~text
Pattern và environment/release:
Business impact:
Object nguồn/version:
Object đích/reference nếu có:
Buyer/supplier/organization scope:
Expected:
Actual:
Checkpoint lỗi đầu tiên:
Message IDs và thời điểm:
Business validation error đầy đủ:
Có target commit chưa:
Có manual fallback/retry trước đó không:
Quantity/amount/UoM/currency liên quan:
Owner nghiệp vụ:
Owner tích hợp/master/report:
Bước tiếp theo và tiêu chí đóng:
Evidence:
~~~

Không gửi chỉ một ảnh “Failed”. Cũng không đưa credentials hoặc toàn payload nhạy cảm vào mô tả; dùng dữ liệu tối thiểu và vị trí evidence theo quyền dự án.

### 14.3. Retry an toàn về nghiệp vụ

Trước khi retry một PO, receipt hoặc invoice:

1. Xác định đối tượng và version đang cần xử lý.
2. Đọc target bằng khóa nghiệp vụ/references để xem đã commit chưa.
3. Kiểm source queue, retry đang chờ và manual fallback.
4. Phân biệt lỗi transport với lỗi validation.
5. Sửa tại nguồn dữ liệu hoặc cấu hình được chỉ định.
6. Dùng chức năng resend/reprocess được hỗ trợ.
7. Đọc lại target content, quantity/amount và status phản hồi.
8. Xác nhận chỉ có số lượng business documents dự kiến.

Nếu target đã có A-FI-19 nhưng ack thất lạc, tạo một invoice mới để lấy “success” có thể gây công nợ đôi. Message ID mới không chứng minh giao dịch nghiệp vụ mới hợp lệ.

### 14.4. Explained chưa đồng nghĩa resolved

Chênh ASN 60/GR 58 đã được giải thích bằng biên nhận thực tế chưa có nghĩa supplier đã xử lý thiếu 2. Cần action và owner theo nghiệp vụ.

Một lỗi đã biết nguyên nhân mapping nhưng invoice vẫn chưa sang ERP là explained, chưa resolved. Incident chỉ đóng khi expected/actual và bằng chứng sau xử lý đạt tiêu chí đã chốt.

Ngược lại, hai systems có document IDs khác không phải lỗi nếu quan hệ được thiết kế và đọc lại đúng. Không ép trùng số ID chỉ để report dễ nhìn.

## 15. Change, cancel và correction sau khi đã có giao dịch

### 15.1. Đổi đơn trước và sau fulfillment

Clone CHANGE-19 bắt đầu từ PO 100 EA nhưng yêu cầu mới là 90 EA. Đây là nhánh riêng, không tự đổi số liệu nhánh bình thường.

Trước khi đổi:

- Xác nhận PO nguồn và version.
- Đọc đã gửi supplier chưa, OC/ASN/receipt/invoice tới đâu.
- Kiểm quantity đã nhận/invoice, không chỉ open quantity trên một màn hình.
- Xác định approval cần chạy lại và rule tích hợp change.
- Xác định cách supplier nhận và phân biệt version mới.

Nhánh A phải bắt đầu change tại Ariba theo thiết kế; nhánh E bắt đầu tại S/4HANA. Có receipt 58 không có nghĩa được phép xóa toàn PO. Target có thể không chấp nhận mọi change/cancel sau các giao dịch sau đó; cần kiểm supported action và readback, không ghi PASS chỉ vì source cho bấm nút.

### 15.2. Cancel PO không phải đảo GR và invoice

Giả sử PO đã nhận 58 EA và invoice 69.600.000. Một yêu cầu “hủy phần còn lại” cần phân định:

| Ý định | Cần kiểm |
|---|---|
| Ngừng mua phần chưa giao | Change/closure/cancel phần mở theo controls và supplier communication |
| Hàng thực tế chưa nhận nhưng đã GR nhầm | Receipt correction/reversal theo nguồn của pattern |
| Hàng đã nhận rồi trả supplier | Material return và các chứng từ tài chính liên quan theo quy trình |
| Invoice sai | Credit/cancellation/correction theo invoice source và trạng thái |
| Payment sai hoặc cần thu hồi | Quy trình FI/payment riêng |

Không dùng cancel PO như hành động xóa toàn bộ chứng cứ đã phát sinh. Giữ original/correction references và trạng thái supplier đã nhận bản sửa.

### 15.3. Sửa tại nguồn không có nghĩa xóa lịch sử

Nếu supplier invoice sai, không sửa một report export để giống expected. Nếu lỗi price unit ở source PO, owner xác định cách sửa được hỗ trợ và tác động tới các chứng từ sau đó.

Bộ evidence correction phải có:

~~~text
Original object và version:
Lý do và người duyệt:
Đối tượng được sửa/hủy tại hệ thống nguồn:
Target corrections và references:
Net quantity/amount sau correction:
Supplier communication/status:
FI/open item/clearing effects nếu có:
Exceptions còn lại:
~~~

Không xóa mapping cũ khỏi hồ sơ nếu nó cần để giải thích chứng từ lịch sử. Nếu đổi supplier account cho tương lai, phải chốt hiệu lực và cách xử lý các giao dịch đang mở.

## 16. Kiểm soát chức năng và phân quyền

### 16.1. Một vai trò nghiệp vụ có thể cần nhiều quyền đọc

Buyer cần đọc award, PO và supplier response; không nhất thiết được post GR hoặc FI invoice. AP cần đọc receipt evidence; không vì vậy được xác nhận đã nhận thêm 2 EA. Kho cần đọc PO/ASN; không được thay creditor.

Một bài kiểm quyền phải dùng tài khoản đại diện role. Dùng admin làm mọi bước chỉ chứng minh hệ thống có thể chạy, chưa chứng minh phân công vận hành đúng.

### 16.2. Điểm kiểm soát của AC19

| Điểm kiểm soát | Expected của bài |
|---|---|
| Chọn nguồn PO | Một pattern cụ thể cho từng chuỗi |
| Create/change/cancel | Thực hiện tại nguồn được chỉ định |
| Supplier mapping | Đúng record, company/purchasing scope và network account |
| Release tới supplier | Chỉ version được phép phát hành |
| Actual receipt | Do người có trách nhiệm nhận xác nhận |
| Invoice variance | Owner đúng loại chênh lệch và approval evidence |
| Posting | Có target reference, accounting result và period/currency phù hợp |
| Retry | Có kiểm target commit và duplicate risk theo giao dịch |
| Payment status | Nối về payment/clearing của buyer trong scope |
| Reporting | Không cộng bản nguồn và bản phản ánh như giao dịch mới |

Cấu hình chi tiết phải dựa trên product/deployment/release của môi trường. AC19 không yêu cầu bật mọi rule chỉ vì bài liệt kê nó.

### 16.3. Capability phải được xác nhận theo đúng đường tích hợp

Các đường API, add-on, gateway package và các loại service/item không mặc nhiên tương đương. Khi mở rộng receipt-based invoices, service sheets, non-PO invoice, attachments hoặc returns, cần kiểm tài liệu và restriction đúng phiên bản.

Nếu tài liệu tổng quan chưa đủ rõ hoặc một trang mô tả capability không nhất quán với restriction, không biến điều chưa xác minh thành expected chắc chắn. Ghi điểm cần xác nhận, dùng guide/release note đúng scenario và môi trường thử để chốt. Không dùng kết quả vật tư của AC19 để tuyên bố mọi dịch vụ, thuế hoặc receipt-reference variants đã hỗ trợ.

### 16.4. Manual fallback cần có điều kiện kết thúc

Nếu vận hành có quy trình tạo thủ công khi interface gián đoạn, thiết kế phải nêu:

1. Ai phê duyệt fallback và scope giao dịch nào được phép.
2. Cách đánh dấu target thủ công liên quan source nào.
3. Cách ngăn message cũ tiếp tục tạo trùng.
4. Cách khôi phục source status và audit trail.
5. Cách xử lý invoice/receipt đã tạo sai trước đó.
6. Tiêu chí kết thúc fallback và trở về luồng chuẩn.

Không tự tạo đường dự phòng chỉ vì giao diện đang chờ. Trong ca A cơ sở, chưa có fallback được phê duyệt nên người học chỉ thu thập evidence và xử lý theo owner.

## 17. Runbook kiểm chứng end-to-end

### 17.1. Trước chạy

~~~text
Case/clone ID:
Pattern E hay A:
Environment/product/release:
Organization/supplier/material mapping:
Business roles và quyền:
Source của PR/PO/receipt/invoice/payment:
Integration route và supported document types:
Opening data, prior documents và cutoff:
Expected checkpoints:
Exception controls và expected state:
Evidence location:
~~~

Đọc nguồn dữ liệu hiện tại trong đúng phạm vi được giao. Không chọn một PO đã có giao dịch lẫn nhiều lần test rồi áp opening 0 của AC19.

### 17.2. Trong khi chạy nhánh E

1. Xác minh nhu cầu và RFQ sources.
2. Đọc event/award và supplier line được chọn.
3. Kiểm follow-on E-PO-19 trên S/4HANA.
4. Đọc version/content trên network.
5. Kiểm supplier OC/ASN nếu nằm trong ca.
6. Post hoặc đọc GR 58 bằng role được giao theo kịch bản.
7. Kiểm material document/stock facts.
8. Xử lý invoice 58 theo scope AP.
9. Đọc invoice/FI/AP actual, không chỉ simulation.
10. Đối chiếu phản hồi và checkpoint chưa payment.

Các hành động thật chỉ thực hiện trên sandbox/test và dữ liệu đã được dự án cho phép. Bài đưa cấu trúc kiểm, không tự yêu cầu gửi đơn hoặc invoice tới đối tác thật.

### 17.3. Trong khi chạy nhánh A

1. Xác minh A-PR-19 và approval/version.
2. Đọc A-PO-19 nguồn và A-ERPPO-19 target.
3. Kiểm phát hành đúng version tới network/supplier.
4. Đọc supplier documents theo rule của ca.
5. Ghi/readback receipt nguồn 58.
6. Xác nhận A-MATDOC-19 và quantity tại ERP.
7. Đọc invoice A-INV-19/reconciliation A-IR-19.
8. Kiểm export và target invoice/FI.
9. Đối chiếu AP/status phản hồi.
10. Kiểm không có PO/GR/invoice thủ công trùng.

Không nhảy từ bước 5 thẳng sang kết luận ERP đã nhận hàng. Cũng không gộp approval ở bước 1 với invoice reconciliation ở bước 7.

### 17.4. Evidence pack

| Nhãn | Nội dung cần giữ |
|---|---|
| E-PATTERN | Phiếu mô hình, source-of-change và phạm vi |
| E-MASTER | Mapping tổ chức, supplier, item/UoM, accounting dimensions |
| E-SOURCE | PR/RFQ/event/award/PO nguồn và version liên quan |
| E-APPROVAL | Người duyệt, thời điểm và object/version |
| E-NETWORK | PO/OC/ASN/invoice, account và routing/document status |
| E-RECEIPT | Receipt nguồn, target material document, quantity và corrections |
| E-INVOICE | Invoice/reconciliation/ERP references và exception result |
| E-FI | AP/GL/payment/clearing trong scope |
| E-TRACE | Message/correlation IDs, chặng xử lý và errors |
| E-RECON | Bảng liên kết, quantity/amount bridge và cutoff |
| E-RESULT | Expected/actual, outcome, exception owner và việc còn lại |

Đây là nhãn evidence của bài, không phải SAP object types.

### 17.5. Kết luận theo từng checkpoint

- **PASS:** đủ điều kiện, actual đúng expected và có evidence nguồn/đích cần thiết.
- **FAIL:** đủ điều kiện nhưng content, control, target effect hoặc report sai.
- **BLOCKED:** thiếu dữ liệu/quyền/capability/kỳ hoặc điều kiện cần thiết để kiểm.
- **NOT RUN:** chưa thực hiện.

Một ca có award PASS và follow-on FAIL không được ghi toàn bộ end-to-end PASS. Một ca chưa triển khai payment không được gắn nhãn payment FAIL; dùng NOT RUN hoặc ngoài scope theo kế hoạch.

## 18. Ma trận kiểm thử đề xuất

Đây là kế hoạch kiểm, chưa phải kết quả đã thực thi trên tenant.

| ID | Ca kiểm | Expected trọng tâm |
|---|---|---|
| T01 | Chốt pattern | Xác định E/A và nguồn từng đối tượng |
| T02 | Supplier mapping | Sourcing/Buying/Network/ERP IDs nối đúng |
| T03 | Organization/UoM | C190/P190, 100 EA, price unit 1 |
| T04 | Award nhánh E | SUP-19, 120.000.000 và approval đúng |
| T05 | Award có, follow-on lỗi | Không kết luận PO đã tạo; có error/owner |
| T06 | Contract follow-on | Không gọi contract là PO đã phát hành |
| T07 | PR approval nhánh A | Đúng object/version; chưa thay target result |
| T08 | PO A → ERP | Source và target khớp content, references |
| T09 | Network phát hành | Đúng supplier account và PO version |
| T10 | Supplier user | Chỉ truy cập giao dịch đúng buyer/account scope |
| T11 | PO change E | Sửa tại S/4HANA và supplier nhận version đúng |
| T12 | PO change A | Sửa tại Ariba; ERP target được cập nhật |
| T13 | Sửa trực tiếp ERP ở A | Quyền/control theo thiết kế; không làm lệch nguồn |
| T14 | OC có thay đổi | Giữ supplier proposal và buyer decision |
| T15 | ASN 60/GR 58 | Không tăng receipt để khớp ASN |
| T16 | Receipt E | Material document nguồn ERP và phản ánh đúng |
| T17 | Receipt A | Receipt nguồn 58 và target material document 58 |
| T18 | Receipt target chậm | Readback/commit check trước retry hoặc fallback |
| T19 | Receipt duplicate | Một lần nhận không thành 116 EA |
| T20 | Amount-based/service extension | Có fixture và semantic mapping riêng |
| T21 | Invoice bình thường | 58 EA, 69.600.000, đúng creditor/currency |
| T22 | Reconciliation A | Không nhầm approved với target FI đã có |
| T23 | E-EX invoice 60 | Theo fixture posted-blocked; stock vẫn 58 |
| T24 | Invoice bị chặn trước commit | Không ghi AP nếu không có actual posting |
| T25 | Invoice retry | Không tạo công nợ đôi từ cùng supplier invoice |
| T26 | Credit/cancellation | Original/correction references và net effects đúng |
| T27 | Payment chưa có | Không coi Approved hoặc Sent là đã trả |
| T28 | ERP paid/status trễ | Đối chiếu payment và status export/cutoff |
| T29 | Report join | Không cộng network/ERP copies hoặc nhân FI lines |
| T30 | PO closure | Source/action/status direction đã chốt |
| T31 | Late status/cutoff | Snapshot và timezone giải thích được |
| T32 | Quyền role | Buyer/receiver/AP thực hiện đúng phạm vi |
| T33 | Manual fallback | Có phê duyệt, liên kết và ngăn xử lý trùng |
| T34 | End-to-end readback | Sources, targets, business effects và gaps đầy đủ |

Các ca extension chưa chuẩn bị dữ liệu phải ghi BLOCKED/NOT RUN; không suy PASS từ ca quantity-based goods của AC19.

## 19. Bài tập tự thực hành

### 19.1. Quy ước

Các câu độc lập. Dùng AC19 và pattern được ghi ở câu. Không có giao dịch khác ngoài dữ kiện. Khi đề không cho target result, người học không tự bổ sung rằng target đã thành công.

### 19.2. Đề bài

**A — Award chưa thành PO.** E-AWD-19 đã được phê duyệt cho SUP-19, 100 EA, giá 1.200.000. Message log cho biết lỗi target supplier. S/4HANA chưa có PO. Hãy viết kết luận từng checkpoint, owner và bước tiếp theo.

**B — Thay PO tại đâu?** A-PO-19 đã có A-ERPPO-19. Supplier muốn giao 90 EA thay 100, chưa có receipt/invoice. Một người dùng có quyền ERP đề nghị sửa target trực tiếp. Hãy xác định nơi xử lý change và evidence cần kiểm sau đó.

**C — Quantity nào là thực nhận?** PO 100 EA, ASN 60, material document đã ghi nhận 58 và không có issue/reversal. Tính stock ending, lượng chưa nhận trên cơ sở quantity và chênh ASN–receipt. Có thể dùng invoice 60 để tăng stock lên 60 không?

**D — Receipt timeout.** A-RCPT-19 ghi 58 EA. Nguồn hiện timeout, gateway không có final response. Người dùng không biết target đã commit chưa. Hãy viết thứ tự xử lý trước khi retry.

**E — Approved nhưng chưa target.** A-IR-19 được duyệt 69.600.000. Export tới ERP bị reject vì dữ liệu kế toán thiếu. AP report ERP không có invoice/FI document. Có được ghi ERP AP 69.600.000 và đánh invoice integration PASS không?

**F — Join nhân amount.** Một invoice 69.600.000 nối với một network copy và ba FI lines. Report cộng 69.600.000 ở mỗi dòng ra 208.800.000. Hãy xác định lỗi, nguồn measure và điều kiện để kết luận posting thật có sai hay không.

**G — Posted-blocked.** Clone E-EX đã có invoice/FI document 72.000.000, stock 58 EA, payment block đang hiệu lực. Người vận hành định loại invoice khỏi liability vì chưa trả. Hãy nêu amount AP theo fixture, quantity stock và evidence cần đọc.

**H — Trạng thái thanh toán.** ERP có payment/clearing hợp lệ cho invoice trong scope, nhưng network vẫn Approved ở snapshot cũ. Hãy phân định owner dữ liệu payment và owner đồng bộ trạng thái. Có cần post invoice thêm để thay đổi status không?

### 19.3. Tự đối chiếu

| Câu | Checkpoint |
|---|---|
| A | Award decision đã hoàn tất; follow-on chưa hoàn tất. Buyer/master-data/integration xác định supplier mapping và target validation, sửa theo nguồn được giao rồi reprocess/readback. Không có stock/AP từ award. |
| B | Change tại Ariba của pattern A, theo approval/control. Kiểm target PO, source/target version, quantity 90 và network/supplier nhận đúng bản. Không sửa riêng ERP target. |
| C | Stock 58 EA; chưa nhận 42 EA trên cơ sở PO 100; chênh ASN–receipt 2 EA. Invoice không tạo receipt. Không cộng 42 và 2 thành lượng chưa nhận 44. |
| D | Đọc target theo source/business references, kiểm commit và queued retries/manual fallback, phân loại error rồi dùng supported reprocess. Sau đó đối chiếu một material receipt 58, không phải 116. |
| E | Ariba reconciliation approved không chứng minh ERP AP. Target integration chưa đạt; ghi FAIL hoặc trạng thái phù hợp theo điều kiện ca. Sửa missing data với owner, gửi lại và đọc target invoice/FI trước kết luận. |
| F | Sai grain/measure của report. Header invoice giữ 69.600.000; AP cần đúng vendor line/currency. Kiểm source/target references trước khi sửa posting; báo cáo sai không tự chứng minh kế toán sai. |
| G | AP của fixture 72.000.000 khi actual invoice đã posted; stock vẫn 58 EA. Đọc FI/AP line, creditor/currency và block reason. Block không xóa liability. |
| H | FI/AP chịu evidence payment/clearing; integration chịu tuyến status với business owner xác nhận nội dung. Đối chiếu timestamps/status export. Không tạo invoice mới. |

### 19.4. Viết một kết luận thực hành hoàn chỉnh

Ví dụ cho câu C:

~~~text
Pattern: E.
PO quantity: 100 EA.
ASN quantity: 60 EA.
Material receipt actual: 58 EA.
Stock opening/ending: 0/58 EA, không có movement khác.
Remaining chưa nhận theo quantity: 42 EA.
ASN–receipt difference: 2 EA.
Invoice chưa dùng để thay receipt quantity.
Owner chênh lệch: kho/buyer làm việc với supplier.
Integration chỉ kiểm mapping nếu source/target line không khớp.
Evidence: PO/item/version, ASN/item và material document/year/item.
~~~

Mẫu kết luận dùng facts và references; không chỉ ghi “sai do tích hợp” hoặc “đã nhận hàng” mà thiếu số liệu.

### 19.5. Câu hỏi giải thích

1. Vì sao supplier được mời dự event chưa đủ để tạo PO/FI với supplier đó?
2. Vì sao không thể dùng một ma trận “PO luôn ở ERP” cho cả E và A?
3. Vì sao source PO version quan trọng khi supplier nhận change?
4. Vì sao routing success khác business approval?
5. Vì sao một receipt nguồn và một material document đích có thể chỉ là một lần nhận?
6. Vì sao invoice reconciliation không thay target accounting readback?
7. Vì sao bid/award/PO/invoice amounts không được cộng làm actual spend?
8. Vì sao retry cần kiểm commit trước?
9. Vì sao closure, cancel, receipt reversal và invoice credit là các hành động khác nhau?
10. Vì sao capability dịch vụ cần fixture riêng?

Trả lời bằng một object, một owner và một bằng chứng tương ứng; tránh chỉ liệt kê tên sản phẩm.

## 20. Nghiệm thu và bàn giao

### 20.1. Điều kiện hoàn tất ca

Một ca được nghiệm thu khi:

1. Pattern và product/release được chốt.
2. Nguồn tạo/sửa/hủy của từng object đã có owner.
3. Dữ liệu chủ và supplier/network mapping đủ cho scope.
4. Quyết định sourcing và follow-on nối được nếu có.
5. PR/PO approvals gắn đúng object/version.
6. PO source/ERP/network và supplier response được nối.
7. Receipt quantity không bị thay bằng ASN hoặc invoice quantity.
8. Invoice/reconciliation/ERP/FI không bị cộng như nhiều giao dịch.
9. Block, approval, posted và paid được phân biệt.
10. Retry/correction giữ references và không tạo trùng.
11. Quantity/amount bridge có cutoff/currency/UoM.
12. Những bước chưa chạy hoặc chưa hỗ trợ được ghi đúng.

Không yêu cầu mọi pattern sử dụng cả bốn sản phẩm cho mọi chứng từ. Mục tiêu là chứng từ và trách nhiệm rõ trong mô hình đã triển khai, cùng bằng chứng tác động ở đích.

### 20.2. Mẫu bàn giao

~~~text
Case/clone:
Pattern:
Environment/product/deployment/release:
Buyer realm/system và network account:
Supplier IDs/network account:
Organization/material/UoM/currency:
Source của PR/RFQ/event/award:
Source của PO/change/cancel/close:
Source của receipt/service acceptance:
Invoice intake/reconciliation:
ERP invoice/FI/payment scope:
Source/target/network document references và versions:
Quantity bridge:
Amount/AP bridge:
Message/correlation references:
Approval/block/posting/payment states:
Expected vs actual:
PASS / FAIL / BLOCKED / NOT RUN theo checkpoint:
Exceptions và owner:
Evidence:
Việc tiếp theo:
~~~

Sourcing owner bàn giao quyết định chọn nguồn; buyer bàn giao đơn mua và changes; supplier chịu nội dung phản hồi gửi; receiver chịu thực nhận; AP/FI chịu invoice/liability/payment; integration owner chịu tuyến và trace. End-to-end process owner tập hợp kết quả, không thay chuyên trách của từng bước.

## 21. Tài liệu tham khảo

Chọn tài liệu đúng product, deployment, release và integration pattern. Các mã AC19, role, amount và status giả định trong bài là dữ liệu học tập, không phải bằng chứng tenant đã thực thi.

- [Identifying the Procurement Process — SAP Learning](https://learning.sap.com/courses/exploring-end-to-end-business-processes-in-sap/identifying-the-areas-in-procurement_f5d58dec-c7fa-4a42-92aa-546934e4d244): phân biệt các năng lực Buying, Buying and Invoicing và ERP.
- [RFQ and Award Integration with SAP Ariba Sourcing — SAP Help](https://help.sap.com/docs/ARIBA_SOURCING/f2ab1e5180264bf686bcef6de607e263/rfq-and-award-integration-with-sap-ariba-sourcing?locale=en-us): event/award và dữ liệu cho follow-on.
- [Feature Overview — Sourcing with SAP Ariba Sourcing — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/997455bc92574742b4945f1f39ba5476.html): luồng sourcing 4BL và phạm vi.
- [Feature Overview — Automation of Source-to-Pay with SAP Business Network — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/7a29e94495f64f3cb1bae215382b795e.html): trao đổi tác nghiệp giữa S/4HANA và network theo 42K.
- [About SAP Business Network — SAP Help](https://help.sap.com/docs/business-network-for-supply-chain/introduction-to-business-network/about-sap-business-network): quan hệ buyer/supplier và nhóm tài liệu trao đổi.
- [Understanding Purchase Order Transaction Integration — SAP Learning](https://learning.sap.com/courses/configuring-sap-ariba-procurement-transaction-data-integration/understanding-purchase-order-transaction-integration_bea0986e-eec6-45c4-90de-7d1cd2f319e5): nguồn PO/change/cancel và tích hợp PO từ Ariba Procurement.
- [Understanding Goods Receipt Transaction Integration — SAP Learning](https://learning.sap.com/courses/configuring-sap-ariba-procurement-transaction-data-integration/understanding-goods-receipt-transaction-integration_de25d537-93bd-4ee5-9307-f86f3a86c239): chiều receipt và nơi khởi tạo.
- [Understanding Invoice Transaction Integration — SAP Learning](https://learning.sap.com/courses/configuring-sap-ariba-procurement-transaction-data-integration/understanding-invoice-transaction-integration_ab0a8b8d-9e8c-42ea-8aac-904c3f087f32): invoice/reconciliation và xuất sang ERP.
- [Managing Transactions — SAP Learning](https://learning.sap.com/courses/sap-business-network-for-procurement-buyer-account-overview/managing-transactions_c5b41bcd-d5ee-4de9-9a80-a9573fd1301f): trading relationship và giao dịch network.
- [Order Confirmation and Ship Notice Rules — SAP Help](https://help.sap.com/docs/business-network-for-procurement/business-network-buyer-administration/order-confirmation-and-ship-notice-rules): quy tắc phản hồi/fulfillment của supplier.
- [Invoice Status Levels — SAP Help](https://help.sap.com/docs/business-network-for-trading-partners/business-network-invoicing/invoice-status-levels-dd32e3cdf0181014b311e168b7ea6d6b): routing/document status và thông tin payment được phản ánh.

Tài liệu sản phẩm giải thích cơ chế và phạm vi. Kết luận thực hành của mỗi dự án vẫn cần documents, actual target effects, timestamps và owner xác nhận.
