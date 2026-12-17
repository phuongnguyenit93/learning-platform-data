# Đánh giá phạm vi Material Ledger hoặc actual costing theo môi trường triển khai

## 1. Mục tiêu: xác định được điều gì đang có và điều gì cần triển khai

Khi doanh nghiệp nói “hệ thống có Material Ledger”, người làm SAP Functional cần làm rõ họ đang nói về nền tảng quản lý giá trị vật tư, quy trình tính giá thực tế cuối kỳ hay một báo cáo giá. Ba ý này liên quan nhau nhưng không đồng nghĩa.

Bài thuộc chương Giá thành sản phẩm, tập trung vào cách khảo sát phạm vi Material Ledger và actual costing trong một môi trường triển khai cụ thể. Kết quả cần đạt là một bản đánh giá nối được yêu cầu nghiệp vụ với bằng chứng cấu hình, dữ liệu MM/PP/CO/FI, khả năng chạy kỳ và báo cáo đối chiếu.

Sau bài, người học có thể:

- Phân biệt Material Ledger, standard costing, moving average price và actual costing.
- Nhận diện các câu hỏi khác nhau giữa SAP ERP/ECC, S/4HANA on-premise/Private Edition và Public Edition.
- Xác định plant/valuation area, material, ledger, currency, kỳ và đầu ra nằm trong phạm vi.
- Chỉ ra bằng chứng còn thiếu trước khi kết luận “đã hoạt động”, “sẵn sàng” hoặc “chưa phù hợp”.
- Đề xuất một ca kiểm chứng có expected/observed rõ ràng, không tự thay cấu hình để thử.

### 1.1. Điều kiện sản phẩm không thay cho trạng thái hệ thống

SAP nêu Material Ledger là bắt buộc từ S/4HANA, trong khi actual costing vẫn là lựa chọn. Tài liệu cài đặt còn phân biệt kích hoạt, chuẩn bị production startup và chuyển đổi dữ liệu khi nâng cấp. Nguồn: [SAP Help – Installation: Actual Costing/Material Ledger](https://help.sap.com/docs/SAP_S4HANA_ON-PREMI-SE/af9ef57f504840d2b81be8667206d485/97f1d353ca9f4408e10000000a174cb4.html).

Vì vậy, câu “đây là S/4HANA” chưa đủ để kết luận rằng mọi plant đang tính periodic unit price, mọi material tham gia actual costing hoặc kỳ đã có bút toán revaluation.

Để kết luận, cần tách bốn câu hỏi:

| Câu hỏi | Ví dụ bằng chứng |
|---|---|
| Sản phẩm/release có chức năng phù hợp không? | Tài liệu đúng edition, release và scope |
| Phạm vi tổ chức đã được cấu hình chưa? | Valuation area, ledger/currency và actual costing setting |
| Material và dữ liệu giao dịch có tham gia đúng không? | Price determination, price control, movements và consumption |
| Chức năng đã được vận hành và đối chiếu chưa? | Run đúng kỳ, log, kết quả tính và chứng từ closing nếu có |

Một app tile xuất hiện trên launchpad chỉ hỗ trợ trả lời về khả năng truy cập. Nó không chứng minh cả bốn tầng trên.

### 1.2. Phạm vi ví dụ và nguồn tham chiếu

Bài dùng các ca **giả định độc lập**. Không có dữ liệu môi trường thực tế, không có kết quả SAP đã được quan sát và không có yêu cầu kích hoạt hay chạy đóng kỳ.

Nguồn tham chiếu gồm SAP ERP 6.0 EHP8, các trang S/4HANA và tài liệu Public Edition 2608, cùng tài liệu Universal Parallel Accounting theo phiên bản ghi trên từng liên kết. Các tên app hoặc bước xử lý được dẫn là ví dụ đúng phạm vi nguồn; khi triển khai phải mở tài liệu khớp hệ thống đang dùng. Khả năng của một release hoặc scope item không tự chứng minh tenant cụ thể đã được cấu hình tương tự.

## 2. Phân biệt các khái niệm trước khi đánh giá phạm vi

### 2.1. Material Ledger và actual costing

Trong kiến trúc S/4HANA từ 1610 được SAP mô tả, Material Ledger và actual costing được tách thành các ứng dụng khác nhau. Material Ledger quản lý giá trị tồn kho theo standard price hoặc moving average price, tích hợp Universal Journal và hỗ trợ nhiều currency/valuation. Actual costing xác định giá thực tế theo kỳ, có dữ liệu xử lý riêng và sử dụng bối cảnh currency/valuation tương ứng. Nguồn: [SAP Help – Multi-Currency Material Ledger and Actual Costing](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE_UPA/cd100ef6721d4f9f96df2960a0601f64/bcd6cc5340487214e10000000a174cb4.html?version=2022.3_UPA).

Cách đặt câu hỏi thực tế:

- Material Ledger: Giá trị vật tư được ghi nhận theo tổ chức, currency và valuation nào?
- Actual costing: Chênh lệch nào được tập hợp, phân bổ và đưa vào giá thực tế của material cho kỳ đang xét?
- Revaluation: Kết quả tính có được dùng để điều chỉnh inventory, consumption hoặc WIP trong phạm vi đã chọn không?

Không ghép các câu hỏi thành một checkbox “ML = Yes”.

### 2.2. Standard cost estimate và periodic actual price

| Nội dung | Standard cost estimate | Actual costing theo kỳ |
|---|---|---|
| Câu hỏi chính | Chi phí dự kiến của sản phẩm là bao nhiêu? | Chi phí thực tế được quy về material của kỳ là bao nhiêu? |
| Dữ liệu quan trọng | Cấu trúc kế hoạch, giá/rate và costing controls | Giao dịch, lượng tiêu thụ thực tế, chênh lệch và kết quả closing |
| Vai trò giá | Có thể tạo cơ sở standard price theo quy trình cập nhật | Tính actual price/periodic unit price và đầu ra revaluation được chọn |
| Bằng chứng cần xem | Estimate, itemization và component split kế hoạch | Actual costing run, material price analysis và chứng từ đóng kỳ |

Bảng là cách phân biệt phục vụ khảo sát. Một doanh nghiệp có thể dùng cả hai: standard price làm cơ sở ổn định trong kỳ và actual costing để phân tích/định giá cuối kỳ.

SAP mô tả actual costing dùng standard price làm preliminary valuation trong kỳ, thu thập price/exchange rate differences, rồi xác định periodic unit price cuối kỳ. Chi phí có thể được roll up theo lượng tiêu thụ vật tư thực tế. Nguồn: [SAP Help – Actual Costing, Public Edition 2608](https://help.sap.com/docs/SAP_S4HANA_CLOUD/7f47a6d9441c46ac86c96fd27f6015f0/4cc57871cfca4755a96d3929f16d9e38.html?version=2608.500).

### 2.3. Moving average price không phải tên khác của periodic unit price

Moving average price là cách định giá cập nhật theo các giao dịch liên quan trong kỳ; periodic unit price là kết quả actual costing của một kỳ hoặc run phù hợp. Cùng có yếu tố bình quân không làm chúng trở thành cùng một giá.

Trong tài liệu ERP, SAP phân biệt standard price S với moving average price V và nêu khác biệt về cách xử lý chênh lệch. Standard price và moving average price có thể tồn tại trong các thiết kế có hoặc không có Material Ledger theo phạm vi ERP được mô tả. Nguồn: [SAP Help – Price Control with and Without the Material Ledger](https://help.sap.com/docs/SAP_ERP/56f7319a9048445eb86221af73cab72b/d3f0d353ca9f4408e10000000a174cb4.html).

Người khảo sát cần ghi riêng:

~~~text
Price control:
Price determination:
Giá đang đọc:
Kỳ và ledger/currency:
Trạng thái run:
Kết quả chỉ để phân tích hay đã post closing:
~~~

Không nhìn một cột “average price” rồi suy ra actual costing đã chạy.

### 2.4. Actual order cost khác actual material price

Production order có actual debits/credits và có thể có variance/settlement. Actual costing của material dùng luồng giá trị và lượng giữa các material để phân bổ chênh lệch theo kỳ.

Một order có actual cost report đầy đủ chưa chứng minh material đã có periodic unit price. Ngược lại, periodic unit price của material không phải toàn bộ actual costs riêng của một order đơn lẻ, đặc biệt khi nhiều nguồn nhập hoặc nhiều lệnh cùng tạo ra material trong một kỳ.

Đây là lý do phạm vi đánh giá phải ghi “đối tượng quản lý chi phí” và “đối tượng định giá” thành hai nội dung riêng.

## 3. Ma trận môi trường triển khai

### 3.1. Bắt đầu bằng nhận diện hệ thống

Trước khi tìm menu cấu hình, điền:

| Thuộc tính | Giá trị cần xác nhận |
|---|---|
| Dòng sản phẩm | SAP ERP/ECC hay SAP S/4HANA |
| Mô hình triển khai | On-premise, Cloud Private Edition hay Cloud Public Edition |
| Release và mức cập nhật | Phiên bản hiện hành của môi trường được khảo sát |
| Tình huống dự án | Greenfield, conversion, rollout plant mới hay bổ sung actual costing |
| Kiến trúc parallel accounting | Có/không UPA hoặc chưa xác định |
| Country/region và scope | Phạm vi được triển khai trong tenant |
| Hệ thống khảo sát | Development/test/quality/production và quyền đang có |

Không suy mô hình triển khai từ việc người dùng truy cập qua trình duyệt. SAP GUI for HTML, Fiori launchpad hoặc một tile quen thuộc không tự xác định sản phẩm/release.

### 3.2. So sánh định hướng

| Môi trường | Điểm khởi đầu khi khảo sát | Không được suy tự động |
|---|---|---|
| SAP ERP/ECC | Kiểm tra Material Ledger đã được dùng ở valuation area nào, actual costing và các business function liên quan | Quy tắc “ML bắt buộc trong S/4HANA” cũng áp cho mọi ECC |
| S/4HANA on-premise/Private Edition | Xác nhận nền tảng ML, actual costing riêng, startup/conversion và phạm vi plant/material | Actual costing đã chạy chỉ vì hệ là S/4HANA |
| S/4HANA có UPA | Thêm ledger vào thiết kế, giá, cost rate, run và đối chiếu | Một run hoặc một ledger đại diện mọi ledger |
| Public Edition | Xác nhận release, scope item, configuration environment, apps/catalogs và country/region | Có scope trên tài liệu là tenant đã active hoặc mọi chức năng classic đều dùng được |

Đây là ma trận định hướng khảo sát, không phải bảng đầy đủ về feature availability.

### 3.3. SAP ERP/ECC: khảo sát cấu hình thực tế và business function

Tài liệu ERP mô tả các lựa chọn price control có/không Material Ledger. Vì vậy với một hệ ECC, phải tìm bằng chứng cài đặt và phạm vi đang dùng, không áp giả định từ S/4HANA.

Một số khả năng trong ERP phụ thuộc business function. Ví dụ tài liệu EA-FIN liệt kê các mở rộng như alternative valuation run, revaluation of consumption và value flow monitor. Nguồn: [SAP Help – EA-FIN: Product Cost Controlling](https://help.sap.com/docs/SAP_ERP_SPV/d99f293899c64e8aa5c5f57aa1bbf8f7/0a4fd353c6244308e10000000a174cb4.html).

Phiếu khảo sát ECC nên ghi:

- Release/EHP và các business function liên quan được xác nhận.
- Company code, valuation area và currency/valuation đang dùng.
- Actual costing có active không, từ kỳ nào.
- Nhóm material nào có price determination phù hợp.
- Quy trình closing và report thật sự đang vận hành.
- Các custom report/interface có phụ thuộc kiến trúc dữ liệu cũ không.

Không lấy một test script Public Edition làm tài liệu thao tác trực tiếp cho ECC.

### 3.4. S/4HANA on-premise/Private Edition: tách kiến trúc bắt buộc và phạm vi tùy chọn

Với nền tảng ML trong S/4HANA, các câu hỏi vẫn cần kiểm tra gồm:

- Valuation area mới đã hoàn tất điều kiện vận hành chưa?
- Actual costing có được chọn và đã productive trong phạm vi cần dùng chưa?
- Material đang ở price determination nào?
- Currency/valuation và ledger có nhất quán với thiết kế FI không?
- Conversion có còn bước dữ liệu hoặc đối chiếu chưa hoàn tất không?

SAP Learning lưu ý sau khi tạo plant mới phải kiểm tra ML active và trạng thái productive của valuation area trong bối cảnh được hướng dẫn. Nguồn: [SAP Learning – Defining and Assigning Plants](https://learning.sap.com/courses/cross-functional-customizing-in-sap-s-4hana-materials-management/defining-and-assigning-plants).

“Bắt buộc” là yêu cầu kiến trúc; nó không phải bằng chứng plant mới đã được rollout hoàn chỉnh. Một dự án Private Edition cũng cần biết có dùng UPA hay không trước khi sao chép tài liệu closing từ hệ khác.

### 3.5. Public Edition: xác nhận scope, ứng dụng và điều kiện của tenant

Trong nội dung Public Edition, actual costing được mô tả ở scope item **33Q**. Tài liệu 33Q nêu price determination 3 cho material tham gia và có các bước run phù hợp. Nguồn: [SAP Help – Change Material Price Determination for Material Ledger, scope 33Q](https://help.sap.com/docs/s4hana-cloud-best-practices/actual-costing-33q-in/change-material-price-determination-for-material-ledger).

Việc đánh giá nên dựa trên ba lớp:

1. Release và scope được hỗ trợ cho country/region của dự án.
2. Scope/configuration đã được triển khai trong tenant.
3. Material, ledger/run và dữ liệu giao dịch đã đáp ứng điều kiện.

Không chỉ kiểm tra business role của người dùng. Không thấy tile có thể là vấn đề quyền; thấy tile không chứng minh scope đã có dữ liệu và đã vận hành closing.

Trong Public Edition 2608, app Edit Actual Costing Runs mô tả ledger-specific runs và Single Period Run. Nguồn: [SAP Help – Edit Actual Costing Runs](https://help.sap.com/docs/SAP_S4HANA_CLOUD/7f47a6d9441c46ac86c96fd27f6015f0/c8f1d353ca9f4408e10000000a174cb4.html). Không suy ra mọi run type được tài liệu UPA của một release khác mô tả đều đã có trong tenant Public Edition đang khảo sát.

### 3.6. UPA là một chiều thiết kế cần xác minh riêng

Trong phạm vi UPA mà SAP mô tả, nhiều quy trình được tính và post theo ledger; actual costing sử dụng ledger runs, có loại periodic hoặc year-to-date theo điều kiện và release tương ứng. Ledger-specific cost rates và material prices làm thay đổi khóa đối chiếu. Nguồn: [SAP Help – Universal Parallel Accounting](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE_UPA/e55549ee96814207af9232a7688dd64a/9dcffed7a95741f9abe0db8bfd8a7f81.html?locale=en-US&state=PRODUCTION&version=2025.1_UPA).

Vì vậy khi UPA đã được xác nhận:

- Ghi ledger trong yêu cầu, dữ liệu mẫu và bằng chứng run.
- Kiểm tra cost rate calculation và actual costing run type có phù hợp nhau không.
- Đối chiếu theo ledger/currency, không gom các giá trị khác nguyên tắc kế toán thành một tổng.
- Không mặc định những CO version hoặc classic planning transaction của mô hình cũ còn được dùng giống trước.

Nếu chưa rõ UPA, ghi “chưa xác định kiến trúc parallel accounting”; không điền Có chỉ vì company code có nhiều ledger.

Việc chuyển sang UPA có bộ precheck và điều kiện riêng cho ML/actual costing. Đây là một đánh giá migration, không phải bật một cờ để thử trong lúc khảo sát. Nguồn: [SAP Help – Migration Prechecks for Material Ledger and Actual Costing](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE_UPA/e6dc248da76544f0adc51da1adcd731b.html).

## 4. Xác định yêu cầu nghiệp vụ trước khi chọn actual costing

### 4.1. Một yêu cầu phải chỉ rõ đầu ra

“Muốn giá thành chính xác hơn” chưa đủ để chốt phạm vi. Tách thành các kết quả cần có:

| Yêu cầu cụ thể | Cần đánh giá |
|---|---|
| Xem tồn kho theo company code currency và một currency báo cáo | Thiết kế ML/currency và báo cáo; chưa tự yêu cầu actual costing |
| Có standard price ổn định trong kỳ | Standard costing/price update và theo dõi chênh lệch |
| Tính giá thực tế bình quân cuối kỳ cho material | Phạm vi actual costing, price determination và run |
| Đẩy chênh lệch từ nguyên liệu lên bán thành phẩm/thành phẩm | Actual quantity structure và multilevel value flow |
| Điều chỉnh consumption/COGS theo actual cost | Chính sách revaluation, account assignment và reporting |
| Định giá WIP theo actual cost | Dữ liệu lượng WIP, quy trình sản xuất và điều kiện release/scope |
| Phân tích actual cost theo material/labor/overhead | Actual cost component split và dữ liệu/mapping phù hợp |
| Có giá theo các nguyên tắc kế toán khác nhau | Ledger/valuation/currency và kiến trúc parallel accounting |

Bảng là cách phân tích yêu cầu, không phải lời khẳng định chức năng nào cũng sẵn có trong mọi hệ.

### 4.2. Khi chỉ cần ML và quy trình standard costing hiện có

Một doanh nghiệp giả định cần:

- Hai currency để xem giá trị tồn kho.
- Standard price để đo variance sản xuất.
- Phân tích price difference hàng tháng.
- Chưa cần tính PUP hoặc revalue consumption.

Kết luận hợp lý ở giai đoạn khảo sát là kiểm tra nền tảng ML, cấu hình currency, nguồn standard price và báo cáo variance. Không mặc định actual costing là một điều kiện bổ sung chỉ vì có hai currency.

Đầu ra đánh giá có thể ghi: “Nhu cầu hiện tại chưa chứng minh cần periodic actual costing; sẽ kiểm tra ML/currency và báo cáo đang dùng. Quyết định bổ sung actual costing phụ thuộc yêu cầu PUP, cost rollup hoặc revaluation được xác nhận.”

### 4.3. Khi actual costing đáng được khảo sát sâu

Các dấu hiệu nghiệp vụ để mở đánh giá gồm:

- Chênh lệch mua và tỷ giá cần theo đến các cấp sản xuất.
- Có nhiều cấp bán thành phẩm và muốn hiểu actual material cost xuyên cấp.
- Muốn tách phần chênh lệch thuộc tồn cuối kỳ và phần đã tiêu thụ.
- Cần đối chiếu actual COGS với báo cáo lợi nhuận theo phạm vi kế toán được duyệt.
- Có yêu cầu actual cost component và khả năng đóng kỳ tương ứng.

Những dấu hiệu này chưa đủ để quyết định triển khai. Cần cân đối dữ liệu đầu vào, thời gian closing, trách nhiệm xử lý sai lệch và phạm vi hỗ trợ của môi trường.

### 4.4. Những kỳ vọng cần làm rõ

| Phát biểu ban đầu | Câu hỏi làm rõ trong hồ sơ |
|---|---|
| “Actual costing cho giá thật ngay sau mỗi movement” | Cần giá theo giao dịch hay giá actual theo kỳ? |
| “Bật actual costing sẽ sửa BOM/routing sai” | Dữ liệu master và actual postings đã được kiểm chứng chưa? |
| “Mọi variance sẽ bằng 0 sau closing” | Chênh lệch nào được phân bổ, còn not allocated/not distributed hoặc ngoài scope không? |
| “PUP sẽ tự thành giá chuẩn kỳ sau” | Có muốn cập nhật giá kỳ sau không, theo quy trình nào? |
| “Số actual của material là chi phí riêng của từng order” | Báo cáo cần theo material/period hay theo order? |
| “Nhiều ledger nghĩa là actual costing mọi ledger” | Ledger nào thực sự trong phạm vi run và posting? |

Tách yêu cầu giúp thiết kế được một ca kiểm chứng thay vì chỉ tìm một app để chạy.

## 5. Phạm vi phải được mô tả theo nhiều chiều

### 5.1. Company code, valuation area và plant

Không chỉ viết “áp dụng toàn công ty”. Lập danh sách valuation area/plant cần đánh giá, liên hệ với company code và luồng cung ứng.

| Valuation area/plant | Company code | Vai trò | ML đã xác nhận | Actual costing đã xác nhận |
|---|---|---|---|---|
| P-A, giả định | C100 | Mua và sản xuất | Chưa xác định | Chưa xác định |
| P-B, giả định | C100 | Sản xuất cấp tiếp | Chưa xác định | Chưa xác định |
| P-C, giả định | C200 | Phân phối | Chưa xác định | Chưa xác định |

Hai plant có luồng chuyển bán thành phẩm cần được khảo sát cùng mối quan hệ giá trị. Không cộng giá trị nhận ở plant B với chi phí của cùng material ở plant A rồi gọi đó là tổng chi phí chuỗi cung ứng.

Nếu môi trường dùng valuation area theo một cấp khác với giả định plant, ghi đúng cấu hình tổ chức trước khi thiết kế test. Không suy mọi bối cảnh ERP đều giống ví dụ plant-level.

### 5.2. Material, valuation type và price determination

Price control và price determination là hai thông tin khác nhau. Trong mô hình S/4HANA được SAP mô tả, price determination 2 là transaction-based; periodic actual costing của material yêu cầu price determination 3 và standard price S. Nguồn: [SAP Help – Price Control and Material Price Determination](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/5af1d353ca9f4408e10000000a174cb4.html).

Bảng khảo sát một material:

| Thuộc tính | Ví dụ cần ghi |
|---|---|
| Material và plant/valuation area | Mã đầy đủ, không chỉ tên sản phẩm |
| Valuation type nếu có | Giá trị cụ thể hoặc không dùng |
| Price control | S/V theo material và kỳ/bối cảnh áp dụng |
| Price determination | 2/3 theo dữ liệu quan sát |
| Actual costing của valuation area | Active/productive hoặc chưa xác nhận |
| Ledger/currency/valuation | Phạm vi đang đọc |
| Kỳ bắt đầu tham gia | Có bằng chứng lịch sử hay chưa |
| Run selection | Có nằm trong object list của kỳ hay không |

Một material 3/S là dấu hiệu điều kiện tham gia, chưa chứng minh run của kỳ đã tính thành công hoặc đã có closing posting. Ngược lại, một material 2/S không tự trở thành actual-costed chỉ vì plant có actual costing active.

Nếu có split valuation, special stock, material không quản lý giá trị hoặc luồng đặc biệt, đánh giá điều kiện và hỗ trợ cho chính luồng đó. Không mở rộng kết luận từ một stock material thông thường sang mọi đối tượng.

### 5.3. Ledger, currency và valuation view

Ba chiều này cần tách:

- **Ledger:** bối cảnh sổ kế toán/quy trình ledger-specific theo kiến trúc.
- **Currency:** loại tiền và currency type của giá trị.
- **Valuation:** cách nhìn giá trị như legal hoặc các valuation khác nếu được dùng.

Hai giá trị cùng có nhãn VND không chắc cùng ledger hoặc valuation. Một báo cáo có nhiều currency cũng không tự chứng minh có group valuation hay loại bỏ lợi nhuận nội bộ.

Hồ sơ nên có khóa:

~~~text
Company code/valuation area
+ Material/valuation type nếu có
+ Fiscal year/period
+ Ledger nếu áp dụng
+ Currency type/currency
+ Valuation view
+ Actual costing run
~~~

Không dịch currency type thành ledger chỉ vì chúng cùng xuất hiện trên màn hình.

### 5.4. Phạm vi thời gian

Cần xác định:

- Đánh giá kỳ hiện tại, kỳ đã đóng hay kỳ bắt đầu triển khai.
- Nguồn opening stock/values và chênh lệch đầu vào.
- Cách xử lý backposting và chứng từ đến muộn.
- Tình trạng order/WIP giữa các kỳ.
- Run loại periodic hay cumulative nếu môi trường có hỗ trợ.
- Đầu ra cần so với tài chính kỳ nào.

Một run tháng 3 được tính lại sau khi có chứng từ bổ sung không được coi là cùng snapshot với kết quả trước đó. Khi đối chiếu, lưu cả thời điểm lấy dữ liệu và trạng thái run.

### 5.5. Phân tích, tính giá và ghi sổ là các mức phạm vi khác nhau

| Mức đầu ra | Bằng chứng cần có |
|---|---|
| Chỉ xem dữ liệu giá trị/chênh lệch | Báo cáo và giao dịch nguồn |
| Đã tính actual price | Run/kỳ, trạng thái tính và kết quả settlement theo mô hình áp dụng |
| Đã post closing | Closing documents và các tham số revaluation |
| Đã revalue consumption | Đầu ra consumption và account assignment phù hợp |
| Đã dùng giá cho kỳ sau | Bằng chứng cập nhật giá kỳ sau theo quy trình được chọn |

Trong Public Edition, revaluation of consumption có thể phân bổ về original account assignment hoặc collective account assignment theo cấu hình movement types và account determination. Nguồn: [SAP Help – Revaluation of Consumption](https://help.sap.com/docs/r/7f47a6d9441c46ac86c96fd27f6015f0/2608.500/en-US/adf0d353ca9f4408e10000000a174cb4.html).

Do đó một requirement “điều chỉnh giá vốn” cần nói rõ điều chỉnh về tài khoản/đối tượng nào, trong ledger nào và báo cáo nào dùng để xác nhận. Không chỉ kiểm tra đã có số PUP.

## 6. Dữ liệu và phụ thuộc từ các phân hệ

### 6.1. Sơ đồ phạm vi khảo sát

~~~mermaid
flowchart TD
    E["Edition, release, scope và kiến trúc ledger"] --> S["Phạm vi company code / valuation area / material"]
    S --> M["ML và các điều kiện actual costing"]
    MM["MM: receipts, invoice, transfer và price differences"] --> A["Actual quantity và value flow"]
    PP["PP: goods issue, confirmation, receipts, WIP và settlement"] --> A
    CO["CO: activity quantities, rates, overhead và variances"] --> A
    M --> A
    A --> R["Actual costing run đúng kỳ / ledger"]
    R --> P["Actual price và component analysis"]
    R --> F["Closing / revaluation theo lựa chọn"]
    P --> V["Đối chiếu expected và observed"]
    F --> V
    FI["FI: account determination, currencies và journal entries"] --> V
~~~

Đây là sơ đồ khảo sát đề xuất. Nó giúp nhận diện người cung cấp bằng chứng, không mô tả một thứ tự closing dùng chung cho mọi release.

### 6.2. MM: lượng nhập, hóa đơn và chênh lệch

Những câu hỏi cần có câu trả lời:

- Receipt thuộc material/plant/kỳ nào?
- Có invoice variance, exchange-rate variance hoặc follow-up cost không?
- Các movement có cập nhật quantity/value đúng không?
- Có chuyển kho/chuyển plant, return hoặc backposting không?
- Stock coverage và lượng còn cuối kỳ có giải thích được không?

Không chỉ lấy purchase order price rồi gọi đó là actual cost của material. Số actual theo kỳ còn phụ thuộc dữ liệu đã phát sinh, đã được ghi nhận và có thuộc phạm vi phân bổ hay không.

### 6.3. PP và cost object: sản xuất, WIP và settlement

Cần xác định order/cost collector nào tạo material, quantities nào đã tiêu thụ/nhập thành phẩm, trạng thái order và cách xử lý variance/WIP.

Event-Based Production Cost Posting 3F0 có thể tính/post WIP và order balance dựa trên business events; đối với material receiver, price differences được nối sang ML/actual costing theo luồng được mô tả. Đây là cơ chế production accounting, không thay thế actual costing run theo kỳ. Nguồn: [SAP Help – 3F0: Event-Based Production Cost Posting](https://help.sap.com/docs/SAP_S4HANA_CLOUD/2bba750d1e124e1ea2a039bb1cd9b6c5/1171ebffae444d9fa9072364aae1b070.html?locale=en-US&state=PRODUCTION&version=2602.500).

Khi nhận một yêu cầu “đang dùng event-based nên không cần cuối kỳ”, hãy phân biệt:

1. Thời điểm ghi nhận WIP/variance của cost object.
2. Công việc hoàn tất/correct/postprocess các dữ liệu của kỳ.
3. Tính actual material price và revaluation theo scope.

Có event-based không tự giải quyết chứng từ thiếu, backposting hoặc run actual costing chưa thực hiện.

### 6.4. WIP cần một nhánh kiểm chứng riêng

Trong Public Edition 2608, SAP mô tả WIP quantity documents cho actual costing khi muốn revalue WIP từ luồng event-based. Các điều kiện gồm actual costing scope 33Q và price determination phù hợp. Nguồn: [SAP Help – WIP Quantity Calculation for Actual Costing: Event-Based Order and PCC](https://help.sap.com/docs/SAP_S4HANA_CLOUD/4032610758dc437089f0c28320eec93f/61edff69df0848a593f609feff78f8d4-86.html).

Bằng chứng WIP cần gồm quantity/status, job hoặc bước tạo dữ liệu thích hợp và kết quả revaluation. Không dùng việc order có WIP amount để suy rằng actual costing đã có đủ quantity structure cho WIP.

### 6.5. CO: actual activity rate và đường đưa chênh lệch

Actual cost rate calculation của cost center và actual costing của material là hai công việc cần phối hợp. Nếu chênh lệch plan/actual rate đã được revalue ở order và đồng thời được đưa vào material qua một đường khác, phải xác định thiết kế để tránh diễn giải hoặc tính hai lần.

SAP Public Edition mô tả các cách revalue activity, trong đó khi actual costing 33Q được dùng, một cách là xử lý chênh lệch giữa cost center và material qua actual costing run. Nguồn: [SAP Help – Run Actual Cost Rate Calculation – Cost Centers](https://help.sap.com/docs/SAP_S4HANA_CLOUD/4032610758dc437089f0c28320eec93f/ad684145bb694cacad1e4d0b50d0fd50.html?version=latest).

Phiếu phạm vi nên ghi: có đưa activity variance vào actual costing không, quantity consumption đã được cập nhật theo yêu cầu chưa, rate theo ledger/kỳ nào và ai xác nhận kết quả.

### 6.6. FI và báo cáo lợi nhuận

Để chốt phạm vi posting, cần đối chiếu:

- Inventory và price difference accounts liên quan.
- Consumption/COGS accounts và CO assignment.
- Ledger/currency của journal entries.
- Opening, receipts, consumption và ending balance.
- Cost component/COGS split nếu yêu cầu báo cáo lợi nhuận theo nhóm chi phí.

Không coi actual component report và FI account split là cùng một cấu hình. Một bên giải thích nguồn chi phí; bên kia còn liên quan cách ghi sổ và cách báo cáo chọn dữ liệu.

### 6.7. Actual cost component split không tự có chỉ vì có planned split

Tài liệu ERP mô tả actual cost component split có điều kiện kích hoạt riêng, dùng phân tích actual costs xuyên cấp và yêu cầu ML/actual costing/price determination phù hợp. Dữ liệu kỳ đã phát sinh trước khi kích hoạt không tự được tạo lại theo cách split đó. Nguồn: [SAP Help – Actual Cost Component Split](https://help.sap.com/docs/SAP_ERP_SPV/56f7319a9048445eb86221af73cab72b/c7f0d353ca9f4408e10000000a174cb4.html).

Khi khảo sát hệ khác edition, dùng nguyên tắc “kiểm tra điều kiện và thời điểm bắt đầu” rồi đọc tài liệu đúng hệ. Không sao nguyên menu kích hoạt ERP sang Public Edition.

Nếu yêu cầu báo cáo nguyên liệu, năng lượng, lao động và overhead nhưng chỉ có planned component split, kết luận là còn thiếu bằng chứng actual split và mapping; chưa được ghi “đã đáp ứng”.

## 7. Ca số giả định: có ML, có actual price và có posting là ba trạng thái khác nhau

### 7.1. Dữ kiện

Ca M-ACT01 giả định một material mua ngoài tại plant P100, kỳ 01/2027, một ledger và VND. Standard price là 100.000 VND/EA.

| Nghiệp vụ | Quantity | Giá trị preliminary theo standard |
|---|---:|---:|
| Tồn đầu | 100 EA | 10.000.000 VND |
| Nhập trong kỳ | 100 EA | 10.000.000 VND |
| Tiêu thụ trong kỳ | 150 EA | 15.000.000 VND |
| Tồn cuối | 50 EA | 5.000.000 VND |

Hóa đơn của 100 EA nhập trong kỳ làm phát sinh **2.000.000 VND chênh lệch mua tăng** so với preliminary receipt value. Không có ngoại tệ, return, scrap, WIP, multi-level transfer, negative stock, chênh lệch cũ hoặc khoản không phân bổ được. Toàn bộ 2.000.000 thuộc tập chi phí có thể phân bổ của ca.

Đây là mô hình học tập đơn giản; công thức không thay thế logic xử lý mọi trường hợp SAP.

### 7.2. Expected actual price khi đủ điều kiện phân bổ

~~~text
Lượng khả dụng = 100 + 100 = 200 EA

Giá trị preliminary khả dụng = 10.000.000 + 10.000.000
                             = 20.000.000 VND

Giá trị sau chênh lệch được phân bổ = 20.000.000 + 2.000.000
                                  = 22.000.000 VND

Expected periodic unit price = 22.000.000 / 200
                             = 110.000 VND/EA
~~~

Chênh lệch một EA = 10.000 VND.

| Đích nhận chênh lệch trong ca | Quantity | Preliminary | Chênh lệch | Giá trị sau phân bổ |
|---|---:|---:|---:|---:|
| Tiêu thụ | 150 EA | 15.000.000 | 1.500.000 | 16.500.000 |
| Tồn cuối | 50 EA | 5.000.000 | 500.000 | 5.500.000 |
| **Tổng** | **200 EA** | **20.000.000** | **2.000.000** | **22.000.000** |

Phép chia chỉ đúng với các giả định đã loại trừ yếu tố phức tạp của ca. Trong thực tế còn phải xét lượng/value flow, stock coverage, status và các phần không distributed/allocated.

### 7.3. Ba môi trường có thể cho ba kết luận khác nhau

| Trạng thái giả định | Có thể nói | Không được nói |
|---|---|---|
| ML có mặt, actual costing không trong scope vận hành | Có dữ liệu preliminary và chênh lệch cần phân tích | Đã có PUP 110.000 do SAP tính |
| Actual costing đã tính ra 110.000 nhưng chưa post closing | Có kết quả tính theo run và kỳ đã xác nhận | Inventory/consumption trong FI chắc chắn đã đổi |
| Actual costing và closing/revaluation đã thực hiện theo thiết kế ca | Có thể đối chiếu actual result với chứng từ điều chỉnh | Mọi ledger, material hoặc kỳ khác cũng đã được xử lý |

Nếu chỉ có một bảng tính tay 110.000, đây là **expected**. Muốn ghi vào observed phải có kết quả thật của run tương ứng.

### 7.4. Đối chiếu posting theo mô hình ca

Nếu thiết kế giả định chọn revalue cả ending inventory và toàn bộ consumption về tài khoản phù hợp, expected điều chỉnh về mặt kinh tế là:

~~~text
Tăng inventory cuối kỳ:       500.000 VND
Tăng consumption kỳ:        1.500.000 VND
Tổng chênh lệch được xử lý:  2.000.000 VND
~~~

Có thể minh họa bằng một bút toán tổng hợp:

~~~text
Nợ Inventory                  500.000
Nợ Consumption              1.500.000
    Có Price differences    2.000.000
~~~

Đây là bút toán khái niệm của tình huống, không phải cam kết SAP tạo đúng một chứng từ với các tài khoản trên. Account determination, currency/ledger, original/collective assignment và lựa chọn closing quyết định chứng từ thực tế. Nếu chỉ chọn một phần revaluation hoặc còn giá trị ngoài scope, không ép mọi account về 0 theo ví dụ.

### 7.5. Giá kỳ sau là một quyết định khác

Tính được PUP 110.000 cho tháng 1 không tự chứng minh standard price tháng 2 sẽ là 110.000. Nếu doanh nghiệp muốn dùng actual price làm cơ sở giá kỳ sau, phải xác định quy trình cập nhật, ngày hiệu lực và bằng chứng riêng.

Cũng không diễn giải PUP thành giá của từng giao dịch trong tháng 1 trước closing. Preliminary valuation và kết quả cuối kỳ có vai trò khác nhau.

## 8. Ca nhiều cấp: theo chênh lệch để tránh đếm hai lần

### 8.1. Dữ kiện độc lập

Ca này không dùng số của M-ACT01. Một chuỗi giả định có raw material RM-X và bán thành phẩm SF-X:

- Nhập 100 KG RM-X, preliminary price 10.000 VND/KG.
- Chênh lệch mua của RM-X là 100.000 VND; không tồn đầu.
- Tiêu thụ 60 KG RM-X để sản xuất hoàn tất 30 EA SF-X.
- Không có activity, overhead, scrap hoặc WIP trong ca.
- SF-X preliminary cost là 20.000 VND/EA vì mỗi EA cần 2 KG RM-X.
- Bán 20 EA SF-X, còn 10 EA.
- RM-X còn 40 KG.
- Mọi chênh lệch đều phân bổ được; không có luồng khác.

Actual costing có thể dùng actual material consumption để đưa phần chênh lệch lên cấp sản phẩm tiếp theo, thay vì dừng toàn bộ ở nguyên liệu. Nguồn: [SAP Help – Actual Costing](https://help.sap.com/docs/SAP_S4HANA_CLOUD/7f47a6d9441c46ac86c96fd27f6015f0/4cc57871cfca4755a96d3929f16d9e38.html?version=2608.500).

### 8.2. Expected phân bổ

~~~text
RM-X actual price = (1.000.000 + 100.000) / 100 KG
                  = 11.000 VND/KG

RM-X ending stock: 40 × 11.000 = 440.000
RM-X transferred to SF-X: 60 × 11.000 = 660.000

SF-X actual price = 660.000 / 30 EA
                  = 22.000 VND/EA

SF-X ending stock: 10 × 22.000 = 220.000
SF-X COGS: 20 × 22.000 = 440.000
~~~

Bảng chênh lệch cuối cùng:

| Đích cuối | Preliminary | Chênh lệch được nhận | Actual theo giả định |
|---|---:|---:|---:|
| RM-X còn 40 KG | 400.000 | 40.000 | 440.000 |
| SF-X còn 10 EA | 200.000 | 20.000 | 220.000 |
| SF-X đã bán 20 EA | 400.000 | 40.000 | 440.000 |
| **Tổng đích cuối** | **1.000.000** | **100.000** | **1.100.000** |

660.000 của RM-X tiêu thụ vào SF-X là chi phí trung gian đã nằm trong actual SF-X. Không cộng 660.000 thêm lần nữa vào 1.100.000 tổng đích cuối.

### 8.3. Điều ca này giúp đánh giá

Nếu yêu cầu chỉ dừng ở báo cáo variance RM-X, chưa chắc cần phạm vi rollup đầy đủ. Nếu yêu cầu là actual COGS của SF-X và tồn bán thành phẩm, phải khảo sát actual quantity structure qua cả hai material.

Khi một plant chỉ mua RM-X còn plant khác sản xuất SF-X, test cần thể hiện thêm luồng tổ chức đó. Không kết luận cross-plant flow đã hoạt động chỉ từ một ca cùng plant.

## 9. Quy trình khảo sát có bằng chứng

### 9.1. Bước 1 — Chuyển yêu cầu thành câu hỏi kiểm chứng

Ví dụ một requirement:

> Cần xác định actual cost cuối kỳ của thành phẩm và phần chênh lệch đã nằm trong tồn kho/COGS của ledger địa phương.

Tách thành câu hỏi:

1. Ledger địa phương nào và company code nào?
2. Material/valuation area nào, có các cấp nguyên liệu/bán thành phẩm nào?
3. Kỳ nào và đơn vị tiền tệ nào?
4. Chênh lệch cần gồm material, FX, activity hay overhead?
5. Chỉ phân tích hay có posting inventory/consumption/WIP?
6. Báo cáo nào và chứng từ nào dùng để chứng minh?

Nếu thông tin còn thiếu, bản đánh giá phải ghi “chưa đủ để chốt phạm vi”; không điền bằng giả định không được xác nhận.

### 9.2. Bước 2 — Kiểm kê môi trường bằng thao tác đọc

Dùng thông tin hệ thống, tài liệu triển khai và display chức năng phù hợp để xác nhận:

- Product/deployment/release.
- UPA hoặc kiến trúc parallel valuation đang dùng.
- Country/region và scope đã triển khai.
- ML/actual costing ở các valuation area trong phạm vi.
- Ledger/currency và lựa chọn material.
- Lịch sử run, job và báo cáo.

Nếu chỉ có quyền đọc một số màn hình, đánh dấu phần nào đã đọc trực tiếp và phần nào do người phụ trách cung cấp. Không suy “không có chức năng” từ việc tài khoản khảo sát thiếu quyền.

### 9.3. Bước 3 — Phân loại mức bằng chứng

Dùng các trạng thái dễ kiểm chứng:

| Trạng thái | Ý nghĩa |
|---|---|
| Đã xác nhận | Có bằng chứng trực tiếp hoặc hồ sơ đã được owner xác nhận |
| Chưa xác định | Chưa có dữ liệu đủ để kết luận |
| Ngoài phạm vi | Requirement đã loại trừ rõ |
| Không đáp ứng hiện tại | Có bằng chứng điều kiện cần chưa thỏa |
| Cần test | Điều kiện thiết kế có vẻ phù hợp nhưng chưa có kết quả vận hành |

“Chưa xác định” khác “Không active”. “Có thể hỗ trợ theo tài liệu” khác “Đã đáp ứng trong hệ”.

### 9.4. Bước 4 — Xem một kỳ và một chuỗi material mẫu

Chọn một ca có thể giải thích đầy đủ:

- Một receipt có chênh lệch được xác nhận.
- Một material có ending inventory.
- Một consumption hoặc một cấp sản phẩm tiếp theo.
- Một ledger/currency/kỳ đã chốt.
- Một run và log tương ứng.

Tập mẫu ban đầu nên nhỏ để đối chiếu lượng–giá trị rõ. Sau khi chứng minh được logic của tập mẫu, mới mở thêm WIP, cross-plant, nhiều ledger hoặc luồng đặc biệt theo requirement.

Đây là chiến lược kiểm chứng; không có yêu cầu tạo giao dịch mới trong production.

### 9.5. Bước 5 — Đọc kết quả giá và value flow

Material Price Analysis có thể trình bày beginning inventory, receipts, consumption, ending inventory và các chênh lệch; actual price cần được đọc cùng trạng thái xử lý của run. Trong Public Edition, báo cáo cũng phụ thuộc currency/valuation/ledger và actual cost component split nếu muốn xem component. Nguồn: [SAP Help – Material Price Analysis](https://help.sap.com/docs/SAP_S4HANA_CLOUD/7f47a6d9441c46ac86c96fd27f6015f0/a787d353c6244308e10000000a174cb4.html).

Phiếu đối chiếu tối thiểu:

| Dòng | Expected | Observed | Bằng chứng |
|---|---:|---:|---|
| Opening quantity/value | | Chưa quan sát | Số dư cùng khóa kỳ/currency |
| Receipts preliminary | | Chưa quan sát | Material/FI documents |
| Differences có thể phân bổ | | Chưa quan sát | Invoice/settlement/value flow |
| Actual price | | Chưa quan sát | Run và material price result |
| Ending inventory | | Chưa quan sát | Price analysis và FI nếu đã post |
| Consumption revaluation | | Chưa quan sát | Tham số closing và journal entry |
| Chênh lệch còn lại | | Chưa quan sát | Monitor/log và giải thích phạm vi |

Không sao expected sang observed để hoàn thiện bảng. Không có hệ thống hoặc quyền thì để đúng là chưa quan sát.

### 9.6. Bước 6 — Phân tích giá trị chưa phân bổ

Not Distributed và Not Allocated có ý nghĩa khác nhau theo value flow và trạng thái xử lý. Chúng cần được điều tra thay vì tự gộp thành “lỗi làm tròn”.

Material Value Flow Monitor được dùng để phân tích chênh lệch còn lại, cách xử lý và rollup, cùng trạng thái material price determination. Nguồn: [SAP Help – Monitor Material Value Flow, scope 33Q](https://help.sap.com/docs/SAP_S4HANA_CLOUD_BEST_PRACTICES/d3908f8cd7032821a1abf236b582d299/264adfb288204402a61cc99d16396f2f.html?locale=en-US&state=PRODUCTION&version=2608).

Hướng điều tra đề xuất:

- Đúng kỳ/run/ledger chưa?
- Material có được select và xử lý đầy đủ không?
- Có stock coverage, lượng bất thường hoặc khoản ngoài scope không?
- Có cost object, activity rate hoặc settlement chưa hoàn tất không?
- Chênh lệch đang chờ multilevel allocation hay không thể phân bổ theo điều kiện?
- Đã post closing hay chỉ tính kết quả?

Không đặt tiêu chí “mọi price difference account phải bằng 0” cho toàn doanh nghiệp khi chưa xác định chính sách và các luồng ngoài actual costing. Với ca mẫu lý tưởng đã giả định phân bổ hết, có thể kỳ vọng phần chênh lệch của riêng ca đó được giải thích toàn bộ.

### 9.7. Bước 7 — Đánh giá khả năng vận hành closing

Một scope chức năng chỉ hữu ích khi có người và lịch vận hành:

| Nội dung | Câu hỏi |
|---|---|
| MM cut-off | Ai xác nhận receipt/invoice/backposting của kỳ? |
| PP/cost object | Ai xác nhận order, WIP và settlement đúng trạng thái? |
| CO activity | Ai xác nhận actual cost rates và đường đưa variance? |
| Actual costing | Ai quản lý run, log và phần chưa phân bổ? |
| FI | Ai đối chiếu posting inventory/consumption theo ledger/currency? |
| Reporting | Ai xác nhận giá trị actual xuất hiện đúng trong báo cáo sử dụng? |
| Reopen/correction | Khi chứng từ muộn xuất hiện, xử lý theo quy trình nào? |

Không cần thêm bước duyệt giả định vào công việc đọc. Nhưng bản thiết kế productive closing phải xác định owner và hành động có quyền hạn thực tế.

### 9.8. Bước 8 — Ghi ranh giới thay đổi

Đánh giá phạm vi không cần chạy production startup, thay price determination hoặc post closing. SAP cảnh báo production startup có các bước không đảo ngược; thay price determination cũng có tác động lớn đến dữ liệu material. Nguồn: [SAP Help – Installation: Actual Costing/Material Ledger](https://help.sap.com/docs/SAP_S4HANA_ON-PREMI-SE/af9ef57f504840d2b81be8667206d485/97f1d353ca9f4408e10000000a174cb4.html), [SAP Help – Actual Costing: FAQ](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c56f622a2edf491b9f1b596b55587009/7983787263a7480483f3ae8b88d438da.html).

Nếu phát hiện cần thay đổi, đầu ra của giai đoạn này là đề xuất cụ thể: đối tượng, điều kiện cần, kỳ bắt đầu, test plan, phụ thuộc migration và bằng chứng nghiệm thu. Các bước thiết lập được thực hiện trong một công việc triển khai có phạm vi riêng.

## 10. Các tình huống triển khai và kết luận có giới hạn

Các tình huống dưới đây độc lập. Chúng minh họa cách viết kết luận; không mô tả một hệ thống thật.

### 10.1. Tình huống A — ECC, yêu cầu bổ sung báo cáo currency

Dữ kiện được cung cấp:

- Hệ SAP ERP/ECC, release đã được ghi nhận.
- Chưa có bằng chứng ML active ở plant được hỏi.
- Nghiệp vụ muốn xem tồn kho theo một currency báo cáo khác.
- Chưa yêu cầu PUP hoặc revaluation actual.

Kết luận phù hợp:

> Chưa đủ bằng chứng về cấu hình hiện tại. Yêu cầu tập trung vào currency và báo cáo tồn kho; chưa có cơ sở chốt periodic actual costing là bắt buộc cho mục tiêu này. Cần khảo sát thiết kế currency/valuation, cấu hình valuation area, các report đang dùng và khả năng phù hợp của release ECC.

Không kết luận “ECC không có actual costing”. Không áp cấu hình S/4HANA như thể nó là bản nâng cấp cấu hình trực tiếp cho ECC.

### 10.2. Tình huống B — S/4HANA Private Edition, chỉ dùng standard costing

Dữ kiện giả định đã được owner xác nhận:

- ML vận hành tại plant P200.
- Actual costing chưa active trong phạm vi này.
- Material mẫu là price determination 2, price control S.
- Có standard cost estimate và price difference account.
- Nghiệp vụ mới hỏi có thể tính actual price hàng tháng không.

Kết luận phù hợp:

> Nền tảng ML và standard costing đã được xác nhận cho P200. Actual costing chưa thuộc phạm vi vận hành hiện tại. Yêu cầu tính actual price hàng tháng cần một đánh giá bổ sung về activation/productive start, lựa chọn material, currency/valuation, closing dependencies và test plan. Không thể lấy standard estimate hoặc price difference report làm bằng chứng PUP đã được tính.

Không dùng CKMM để chuyển material mẫu sang 3/S chỉ để kiểm tra có thêm tab nào. Đề xuất thay đổi cần bao gồm kỳ bắt đầu và các dữ liệu lịch sử liên quan.

### 10.3. Tình huống C — Public Edition có 3F0 nhưng chưa có bằng chứng 33Q

Dữ kiện:

- Public Edition, release đã xác nhận.
- 3F0 được dùng cho production accounting.
- Người dùng thấy WIP/variance documents của production order.
- Chưa có bằng chứng scope 33Q, material 3/S hoặc actual costing run.

Kết luận phù hợp:

> Đã có bằng chứng production cost posting theo event-based trong phạm vi order mẫu. Chưa có đủ bằng chứng actual costing của material theo kỳ. Cần xác nhận 33Q và cấu hình trong tenant, điều kiện material, ledger/run và đầu ra actual price. Nếu WIP actual revaluation là yêu cầu, thêm kiểm tra WIP quantity flow.

Đừng gán nhãn “actual costing đã triển khai” chỉ vì chứng từ order chứa actual cost.

### 10.4. Tình huống D — Có ledger run nhưng chỉ một ledger

Dữ kiện giả định:

- Môi trường hỗ trợ ledger-specific actual costing theo tài liệu release tương ứng.
- Ledger 2L có run tháng 2 và kết quả đã được xác nhận.
- 0L tiếp tục theo thiết kế standard costing của doanh nghiệp.
- Chưa có yêu cầu revaluation actual ở 0L.

Kết luận phù hợp:

> Actual costing đã được xác nhận cho phạm vi run tháng 2/ledger 2L và các material được kiểm tra. Không mở rộng kết luận sang 0L. Hai ledger có mục đích đã được nêu riêng, nên việc một ledger chưa có actual costing run không tự là lỗi.

Trong Public Edition, SAP mô tả khả năng dùng local ledger cho actual costing trong khi leading ledger cho standard costing. Nguồn: [SAP Help – Edit Actual Costing Runs](https://help.sap.com/docs/SAP_S4HANA_CLOUD/7f47a6d9441c46ac86c96fd27f6015f0/c8f1d353ca9f4408e10000000a174cb4.html).

### 10.5. Tình huống E — Conversion hoặc UPA migration

Dữ kiện:

- Dự án chuyển từ kiến trúc hiện hữu sang hệ/kiến trúc mới.
- Đang có actual costing runs, dữ liệu nhiều kỳ và report tùy chỉnh.
- Nghiệp vụ muốn dùng quy trình tương tự sau migration.

Kết luận phù hợp:

> Phạm vi chức năng mong muốn cần được đối chiếu với điều kiện migration của release đích. Phải khảo sát dữ liệu mở, run history, ledger/currency, các hạn chế hỗ trợ và prechecks trước khi chốt kế hoạch. Không sao chép nguyên transaction sequence hoặc bảng dữ liệu cũ sang kiến trúc đích.

Đánh giá migration tách khỏi việc dùng actual costing trong một hệ đã productive. Một kế hoạch có phần đối chiếu dữ liệu trước/sau và khả năng đọc lịch sử là cần thiết để kết luận nghiệp vụ đã liên tục.

## 11. Thực hành tự chứa: lập phạm vi và chỉ ra bằng chứng còn thiếu

### 11.1. Đề bài

Công ty giả định Sao Bắc có hai plant P510 và P520 thuộc company code C510, dùng SAP S/4HANA Cloud Public Edition. Hồ sơ dự án xác nhận release là 2608 và có hai ledger 0L, 2L.

Yêu cầu được owner nghiệp vụ xác nhận:

- Tháng 04/2027 cần tính actual price cho một nhóm material của P510 ở ledger 2L.
- Muốn phân tích chênh lệch mua theo material.
- Muốn revalue ending inventory và consumption của nhóm này ở 2L.
- 0L tiếp tục theo standard costing, ngoài scope actual costing của bài.
- P520 chưa triển khai vào nhóm thử nghiệm.
- Không yêu cầu WIP, actual activity variance hoặc actual cost component split trong lần thử đầu.

Bằng chứng giả định đã có:

| Mục | Dữ kiện |
|---|---|
| Scope | Hồ sơ tenant xác nhận 33Q đã triển khai cho phạm vi dự án liên quan P510 |
| Price control/determination | Material MAT-T1 tại P510 là S/3 |
| Run | Có object list ledger 2L, kỳ 04/2027 chứa MAT-T1 |
| Quantity/value | Các dòng dưới đây đã được owner xác nhận thuộc cùng material/ledger/currency |
| Trạng thái xử lý | Chưa có log settlement, chưa có bằng chứng post closing |
| Báo cáo | Người dùng mở được app actual costing; chưa trích kết quả actual price |
| Consumption mapping | Chưa xác nhận movement types và account assignment cho revaluation |
| Currency | VND, một currency được chọn cho ca đối chiếu này |

Dữ kiện MAT-T1 của riêng bài thực hành:

- Tồn đầu 40 EA theo 200.000 VND/EA: 8.000.000 VND.
- Nhập thêm 60 EA theo preliminary price 200.000: 12.000.000 VND.
- Có price difference tăng 1.000.000 VND liên quan receipts; toàn bộ có thể phân bổ theo giả định tính tay.
- Tiêu thụ 70 EA; tồn cuối 30 EA.
- Không có luồng khác, negative stock, chênh lệch cũ, ngoại tệ hoặc khoản không phân bổ được.

Nhiệm vụ:

1. Viết phạm vi theo company code, plant, material, ledger, kỳ và đầu ra.
2. Chỉ ra điều gì đã xác nhận và điều gì còn cần bằng chứng.
3. Tính expected PUP, ending inventory adjustment và consumption adjustment theo giả định.
4. Đánh giá nhận xét “đã có actual costing thành công vì material là 3/S và mở được app”.
5. Đánh giá nhận xét “phải chạy thêm cho 0L và P520 để scope được hoàn thành”.
6. Nêu ca kiểm chứng cần có trước khi kết luận consumption revaluation đã đáp ứng.

Lập câu trả lời trước khi đọc phần tự đối chiếu. Không thực hiện activation, đổi price determination hoặc post closing cho bài thực hành này.

### 11.2. Tự đối chiếu — phạm vi

| Chiều | Phạm vi đúng theo đề |
|---|---|
| Môi trường | Public Edition 2608 |
| Company code | C510 |
| Plant | P510 |
| Material | Nhóm đã được duyệt; ca mẫu MAT-T1 |
| Ledger | 2L |
| Kỳ | 04/2027 |
| Currency đối chiếu | VND trong ca |
| Đầu ra | Actual price, phân tích purchase difference, revalue ending inventory và consumption |
| Ngoài phạm vi | 0L, P520, WIP, activity variance, actual component split trong lần thử này |

Không kết luận P520 không có ML hoặc không thể dùng actual costing. Đề chỉ xác nhận P520 nằm ngoài nhóm thử nghiệm.

### 11.3. Tự đối chiếu — trạng thái bằng chứng

Đã xác nhận theo hồ sơ giả định:

- Edition/release, ledger và scope dự án.
- 33Q trong tenant theo dữ kiện owner cung cấp.
- MAT-T1 S/3 và có trong run selection của kỳ/ledger.
- Bộ lượng và giá trị để tính expected.

Còn thiếu:

- Log/trạng thái settlement và actual price result.
- Bằng chứng post closing cùng lựa chọn revaluation.
- Consumption movement mapping/account assignment.
- Journal entries và đối chiếu báo cáo ở 2L.
- Kết quả chứng minh toàn bộ chênh lệch của tập mẫu đã được giải thích.

Mở được app và material S/3 là điều kiện hỗ trợ; chưa đủ để ghi “actual costing đã thành công”.

### 11.4. Tự đối chiếu — phép tính expected

~~~text
Tổng quantity khả dụng = 40 + 60 = 100 EA
Preliminary value = 8.000.000 + 12.000.000 = 20.000.000
Value có thể phân bổ = 20.000.000 + 1.000.000 = 21.000.000

Expected PUP = 21.000.000 / 100 = 210.000 VND/EA
Chênh lệch một EA = 210.000 − 200.000 = 10.000 VND
~~~

| Đích | Preliminary value | Expected adjustment | Expected actual value |
|---|---:|---:|---:|
| Ending inventory 30 EA | 6.000.000 | +300.000 | 6.300.000 |
| Consumption 70 EA | 14.000.000 | +700.000 | 14.700.000 |
| **Tổng** | **20.000.000** | **+1.000.000** | **21.000.000** |

Các số trên là expected theo giả định phân bổ hết; observed phải để chưa xác định cho đến khi có run result và chứng từ phù hợp.

### 11.5. Tự đối chiếu — kết luận và ca kiểm chứng

Mẫu kết luận:

> Scope thử nghiệm là MAT-T1 và nhóm material được duyệt tại P510, ledger 2L, kỳ 04/2027. Điều kiện scope/material/selection đã được ghi nhận theo dữ kiện đề. Chưa đủ bằng chứng hoàn thành actual costing hoặc consumption revaluation vì thiếu settlement result, closing documents và consumption mapping. Expected PUP là 210.000 VND/EA; expected adjustments là 300.000 tồn kho và 700.000 consumption. 0L và P520 nằm ngoài scope đã xác nhận.

Ca kiểm chứng consumption nên truy được:

~~~text
Goods issue gốc 70 EA
→ movement type và account assignment
→ consumption alternative/revaluation theo cấu hình
→ run cùng kỳ/ledger
→ closing document
→ consumption/COGS account và CO object theo thiết kế
→ báo cáo đúng 2L
~~~

Nếu movement type không cho revaluation về original assignment mà hệ dùng collective account, phải đối chiếu với requirement. Số tiền tổng đúng chưa đủ nếu đích nhận không đúng mục đích được duyệt.

## 12. Mẫu bản đánh giá phạm vi

### 12.1. Tóm tắt quyết định

~~~text
Tên phạm vi:
Ngày đánh giá:
Owner nghiệp vụ:
Môi trường/edition/release:
Kiến trúc ledger/UPA:
Company code:
Valuation area/plant:
Material và valuation type nếu có:
Ledger/currency/valuation:
Kỳ và thời điểm bắt đầu:

Yêu cầu đầu ra:
- ML/currency reporting:
- Actual price:
- Inventory revaluation:
- Consumption/COGS revaluation:
- WIP revaluation:
- Activity variances:
- Actual component split:

Đã xác nhận:
Chưa xác định:
Không đáp ứng hiện tại:
Ngoài phạm vi:
Cần test:

Bằng chứng cấu hình:
Bằng chứng material:
Bằng chứng giao dịch/run:
Bằng chứng FI/reporting:
Phụ thuộc closing/migration:
Ca kiểm chứng và expected:
Tiêu chí nghiệm thu:
Đề xuất bước tiếp theo:
~~~

Mẫu này là công cụ tài liệu hóa, không yêu cầu tất cả đầu ra phải nằm trong scope. Với mục không cần, ghi ngoài phạm vi cùng lý do nghiệp vụ.

### 12.2. Bảng requirement–evidence–gap

| Requirement | Phạm vi cụ thể | Bằng chứng hiện có | Gap | Bước tiếp theo |
|---|---|---|---|---|
| Xem tồn theo currency | Plant/ledger/currency | Report và cấu hình | Chưa có reconciliation | Đối chiếu một material |
| Tính PUP | Material/kỳ/run | Selection và master data | Thiếu result/log | Xem kết quả run mẫu |
| Revalue consumption | Movement/account assignment | Thiếu/chưa xác nhận | Chưa biết đích nhận | Kiểm tra mapping và chứng từ |
| Actual component | Material/structure | Planned split | Thiếu actual scope | Đánh giá điều kiện actual split |
| WIP actual | Order/kỳ | WIP amount | Thiếu quantity/job result | Thiết kế ca WIP phù hợp |

Một bước tiếp theo tốt nêu rõ sẽ lấy bằng chứng nào để giải quyết gap. “Kiểm tra lại ML” quá rộng để bàn giao.

### 12.3. Tiêu chí hoàn thành theo từng mức

| Mức hoàn thành | Tiêu chí đề xuất |
|---|---|
| Đánh giá hiện trạng | Có bản đồ môi trường, scope và gap được ghi rõ |
| Thiết kế chức năng | Requirement nối đến điều kiện cấu hình/dữ liệu và test |
| Kiểm chứng tính giá | Expected–observed khớp hoặc chênh lệch được giải thích |
| Kiểm chứng posting | Có chứng từ và reconciliation theo đúng ledger/currency/kỳ |
| Sẵn sàng vận hành | Có owner, lịch closing, xử lý sai lệch và phạm vi nghiệm thu |

Không ghi “đã triển khai actual costing” chỉ vì đã hoàn tất mức đánh giá hiện trạng.

## 13. Các suy luận dễ dẫn đến sai phạm vi

| Suy luận | Cách phát biểu chính xác hơn |
|---|---|
| S/4HANA có ML nên actual costing đã active | Kiểm tra actual costing riêng theo valuation area và material |
| Có price difference nghĩa là actual price đã tính | Chênh lệch là dữ liệu đầu vào; cần run result |
| Có 3/S nghĩa là kỳ đã đóng | Cần selection/status/result và posting của kỳ |
| Có CKMLCP nghĩa là quy trình mọi hệ giống nhau | Cùng tên app/transaction vẫn phải kiểm tra edition/release/run model |
| Có nhiều currency nghĩa là có nhiều ledger | Currency và ledger là hai chiều riêng |
| Có 3F0 nghĩa là không cần periodic actual costing | Event-based production accounting và material actual price là hai lớp |
| Actual component split giống planned split | Cần điều kiện và dữ liệu actual riêng |
| Tính được PUP nghĩa là đã revalue inventory/COGS | Cần closing options và chứng từ |
| PUP tự là standard price kỳ sau | Cần quy trình price update riêng được xác nhận |
| Mọi price difference cuối kỳ phải bằng 0 | Cần giải thích scope, phân bổ và khoản còn lại |
| Một plant đã được kiểm tra đại diện toàn landscape | Kết luận giới hạn theo tập đối tượng có bằng chứng |
| Mọi inventory valuation đều là actual costing | Phải phân biệt mục đích và phương pháp định giá |

Đặc biệt, inventory costing cho mục đích commercial/tax-based balance sheet valuation là một phạm vi khác. Public Edition 2608 mô tả valuation alternatives và costing variant theo ledger cho mục đích này. Không gọi mọi điều chỉnh giá trị bảng cân đối là actual costing run. Nguồn: [SAP Help – Inventory Costing](https://help.sap.com/docs/SAP_S4HANA_CLOUD/7f47a6d9441c46ac86c96fd27f6015f0/e149d153c9684608e10000000a174cb4.html?version=2608.500).

## 14. Kết quả cần đạt

Một đánh giá phạm vi tốt cho phép người đọc hiểu:

- Môi trường nào và khả năng nào đang được đối chiếu.
- Tổ chức, material, ledger/currency và kỳ nào thuộc scope.
- Requirement cần ML reporting, actual price hay posting/revaluation.
- Điều kiện nào đã có bằng chứng và điều kiện nào còn thiếu.
- Các dữ liệu MM/PP/CO/FI nào phải hoàn tất để kết quả có ý nghĩa.
- Ca mẫu có expected gì và observed được lấy từ đâu.
- Kết luận dừng ở đánh giá, kiểm chứng hay vận hành productive.

Với ca M-ACT01, expected PUP là **110.000 VND/EA**, phân bổ chênh lệch **500.000 VND vào tồn cuối** và **1.500.000 VND vào consumption**. Với bài thực hành MAT-T1, expected PUP là **210.000 VND/EA**. Các số này chỉ minh họa logic của hai ca độc lập.

Kết luận cuối của một hệ thống thực tế phải dựa trên bằng chứng đúng môi trường và phạm vi. Khi một chiều chưa xác định, hãy ghi đúng khoảng trống đó; đây là đầu vào để chọn bước khảo sát hoặc triển khai tiếp theo, không phải lý do tự bật actual costing để tìm câu trả lời.
