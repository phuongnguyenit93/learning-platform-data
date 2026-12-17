# Copy control cùng dữ liệu quyết định billing split

## 1. Mục tiêu và phạm vi bài học

Copy control quyết định cách chứng từ nguồn được dùng để tạo billing document: nguồn nào được tham chiếu, điều kiện nào phải đạt, lượng nào được lập hóa đơn, giá được sao chép hay tính lại, và dữ liệu được đưa vào header/item theo quy tắc nào. Billing split là kết quả khi các phần dữ liệu được lập hóa đơn không thể cùng nằm dưới một header theo các điều kiện đang áp dụng.

Trong chương **Billing và doanh thu** của SAP Functional, bài này tập trung vào quan hệ giữa cấu hình copy control, dữ liệu được xác định khi tạo billing và số lượng billing document sinh ra. Mục tiêu là giúp người học tìm đúng nguyên nhân trước khi thay dữ liệu hoặc điều chỉnh cấu hình.

Sau bài học, người học có thể:

- Xác định đúng quan hệ nguồn–đích trong copy control cho billing.
- Phân biệt copying requirement, data transfer, billing quantity và pricing type.
- Giải thích vì sao cùng khách hàng vẫn có nhiều hóa đơn, hoặc một delivery tạo nhiều billing document.
- Dùng split analysis để tìm trường khác biệt và truy ngược nguồn hình thành trường đó.
- Thiết kế tiêu chí tách hóa đơn có chủ đích và đánh giá việc gom hóa đơn có phù hợp nghiệp vụ không.
- Kiểm thử số lượng chứng từ cùng tính toàn vẹn về item, lượng, giá trị, tham chiếu và kết quả kế toán liên quan.

Các mã chứng từ, loại điều khoản, giá và tỷ lệ thuế trong bài là dữ liệu giả định. Bài không mô tả quy định hóa đơn hoặc thuế đang áp dụng cho một quốc gia. Các nhánh thực hành độc lập không được cộng dồn thành một lần billing.

## 2. Copy control làm gì trong chuỗi billing?

SAP định nghĩa copying control là cơ chế xác định dữ liệu được chuyển từ chứng từ có thể lập billing sang billing document mới như thế nào và theo điều kiện nào. Cơ chế này bao gồm nguồn được phép, điều kiện sao chép, dữ liệu header/item, lượng và cách xử lý giá. [SAP Help — Copying Control](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/dc6fb6535fe6b74ce10000000a174cb4.html)

### 2.1. Ba quan hệ nguồn–đích cần phân biệt

| Quan hệ | Ví dụ phạm vi nghiệp vụ | Điều cần xác định |
| --- | --- | --- |
| Sales document → billing document | Billing dựa trên order hoặc request phù hợp | Loại sales document, item category và target billing type |
| Delivery document → billing document | Billing dựa trên delivery | Loại delivery, item nguồn và target billing type |
| Billing document → billing document | Tạo chứng từ billing kế tiếp theo quy trình được cấu hình | Loại billing nguồn, đích, điều kiện và cách copy |

Trong môi trường dùng transaction truyền thống, VTFA, VTFL và VTFF lần lượt liên quan ba quan hệ trên. Chọn transaction theo nguồn thực tế, không theo tên người dùng gọi chung là “invoice”. [SAP Help — Copy Control Mechanism in Sales and Distribution](https://help.sap.com/docs/SUPPORT_CONTENT/abap/3353525998.html?q=Output+Options+for+Field+Contents+Smartforms)

Trong SAP S/4HANA Cloud Public Edition, các configuration activity mang tên Define Copying Control for Sales Document to Billing Document, Delivery Document to Billing Document và Billing Document to Billing Document là cách tiếp cận phù hợp theo phạm vi được cung cấp. Không yêu cầu mở transaction hoặc sửa routine cổ điển nếu môi trường dùng cơ chế cấu hình và extensibility khác.

### 2.2. Nguồn được chọn chưa chắc đã được copy

Một nguồn xuất hiện trong danh sách cần billing không có nghĩa mọi item sẽ vào cùng một hóa đơn. Cần lần lượt hỏi:

1. Item có liên quan billing theo quy trình không?
2. Có đạt điều kiện tại thời điểm tạo billing không?
3. Quan hệ source type–target type và item category có được cấu hình không?
4. Copying requirement có cho phép sao chép không?
5. Lượng mở để billing được xác định thế nào?
6. Giá và các trường đích được xác định ra sao?
7. Sau các bước đó, item có tương thích với header của các item khác không?
8. Người dùng hoặc job có yêu cầu tạo riêng từng chứng từ nguồn không?

Nếu một item bị loại khỏi lần tạo do không đạt requirement, đó không phải cùng hiện tượng với hai item đều được billing nhưng nằm trên hai header khác nhau.

### 2.3. Sơ đồ kiểm tra

~~~mermaid
flowchart TD
    A["Nguồn dự kiến billing"] --> B["Kiểm tra billing relevance và trạng thái"]
    B --> C["Chọn quan hệ copy control nguồn–đích"]
    C --> D["Kiểm tra copying requirement"]
    D --> E["Xác định lượng và xử lý giá"]
    E --> F["Tạo dữ liệu header/item đích"]
    F --> G{"Có tương thích header và cách chạy không?"}
    G --> H["Gom item vào billing document phù hợp"]
    G --> I["Tạo header khác theo tiêu chí split"]
    H --> J["Kiểm tra item, lượng, giá trị và tham chiếu"]
    I --> J
~~~

Sơ đồ mô tả logic phân tích, không cam kết thứ tự nội bộ của từng chương trình. Điểm quan trọng là split phải được giải thích bằng dữ liệu đích và điều kiện xử lý thực tế.

## 3. Các thành phần copy control cần đọc

### 3.1. Copying requirement

Copying requirement kiểm tra điều kiện cho phép dùng một nguồn trong đích. Nó có thể liên quan trạng thái, loại nguồn hoặc quy tắc nghiệp vụ của quan hệ tương ứng. Khi requirement không đạt, phải đọc thông báo và dữ liệu đầu vào thay vì bỏ requirement để thử tạo hóa đơn.

Một requirement được dùng trong luồng khác không mặc nhiên phù hợp ca hiện tại. Không áp số routine từ ảnh hướng dẫn của self-billing, subscription hoặc third-party sales cho giao hàng tồn kho thông thường.

### 3.2. Data transfer

Data transfer xác định hoặc điều chỉnh dữ liệu đưa vào billing header/item. Một trường ở nguồn có thể:

- Được copy trực tiếp.
- Được xác định từ một nguồn dữ liệu khác.
- Được chuyển đổi hoặc chuẩn hóa theo logic.
- Không được đưa lên header.
- Được dùng để tạo tiêu chí gom/tách bổ sung.

Vì vậy, hai trường trông giống nhau ở delivery chưa chứng minh header billing giống nhau. Cũng không thể kết luận mọi khác biệt ở nguồn đều gây split; điều cần theo dõi là khác biệt đó có trở thành dữ liệu split-relevant trong billing hay không.

### 3.3. Billing quantity

Billing quantity xác định lượng cần lập billing, không phải số billing document cần tạo. Ví dụ quy tắc có thể căn cứ lượng nguồn hoặc lượng đã có trừ phần đã được lập hóa đơn theo luồng.

Trong third-party order processing, SAP mô tả một cấu hình dùng lượng hóa đơn nhà cung cấp trừ lượng đã billing cho khách. Ví dụ này cho thấy không được mặc định mọi quy trình đều billing theo lượng delivery. [SAP Learning — Billing the Customer in Third-Party Order Processing](https://learning.sap.com/courses/configuring-cross-application-processes-in-sap-s-4hana-sales-and-procurement/billing-the-customer-in-third-party-order-processing_bc5dda8c-5cc9-4b21-983a-0adfb94227f9)

Bài chính dùng delivery-related billing với lượng mở đã được xác nhận rõ trong dữ kiện. Không dùng công thức third-party cho bộ delivery của ca chính.

### 3.4. Pricing type

Pricing type kiểm soát cách xử lý pricing khi copy, chẳng hạn giữ yếu tố giá hay thực hiện xác định lại theo phạm vi của loại đó. SAP Learning mô tả trong billing dựa trên delivery, pricing type được xác định từ copy control ở cấp item. [SAP Learning — Introducing the Condition Technique](https://learning.sap.com/courses/configuring-pricing-in-sap-s-4hana-sales/introducing-the-condition-technique_dce0f313-dee6-470e-8851-3f1773cb5d45)

Đổi pricing type để xử lý một vấn đề gom hóa đơn có thể làm thay đổi giá, điều kiện hoặc thuế. Phải xác định nguyên nhân split trước; không xem pricing type là công tắc gom/tách chung.

### 3.5. Assignment và reference number

Cách xác định assignment/reference có thể đưa số nguồn riêng lẻ lên header billing. Khi mỗi delivery mang một số khác nhau và quy tắc copy số đó vào một trường header, hệ thống không thể lưu đồng thời hai giá trị khác nhau trong cùng một trường header.

Đây là quan hệ cần kiểm tra cả ở cấu hình và dữ liệu đích. Một yêu cầu “một invoice chứa nhiều delivery nhưng header phải chứa đúng số delivery duy nhất” đang có mâu thuẫn dữ liệu; cần đổi cách biểu diễn tham chiếu hoặc chấp nhận nhiều invoice.

### 3.6. Cấp header và cấp item

| Cấp cần đọc | Nội dung điển hình | Câu hỏi kiểm tra |
| --- | --- | --- |
| Quan hệ header nguồn–đích | Source type, target billing type, requirement, assignment/reference | Có đúng quan hệ đang được dùng không? |
| Item category nguồn trong quan hệ | Requirement, data transfer, billing quantity, pricing | Có entry phù hợp cho item thực tế không? |
| Header billing được tạo | Partner, ngày, tiền tệ, tham chiếu và dữ liệu bổ sung | Trường nào khác nhau giữa các nhóm? |
| Item billing được tạo | Vật tư, lượng, giá, tham chiếu nguồn và trường custom | Item có bị đưa một thuộc tính khác biệt lên header không? |

Copy control không được đánh giá chỉ bằng việc tồn tại một dòng header. Nếu item category thực tế khác dòng đang xem, người phân tích có thể đang kiểm tra một cấu hình không hề được thực thi.

## 4. Billing split, convergence và individual billing

### 4.1. Ba kết quả cần gọi đúng tên

| Kết quả | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Convergence | Nhiều nguồn được xử lý cùng nhau và item tương thích được gom | Ba delivery vào một invoice |
| Split | Những item không tương thích header phải tách | Một delivery tạo hai invoice do tiêu chí ở item được đưa lên header |
| Individual billing | Cách chạy yêu cầu tạo riêng theo nguồn dù dữ liệu có thể gom | Mỗi delivery một invoice do tùy chọn người dùng/job |

SAP mô tả cả việc gom nhiều nguồn, tạo riêng một-một và việc một nguồn sinh nhiều billing document. Kết quả còn phụ thuộc việc các nguồn có được billing cùng lúc hay không. [SAP Help — Billing Document Split and Convergence](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/e8ff2732c8bd412a9d52f5b64e75a8f9.html?locale=en-US&q=billing+split&state=PRODUCTION&version=2608.500)

Không gọi mọi trường hợp nhiều invoice là lỗi split. Nếu hai delivery được billing ở hai lần lưu độc lập, việc đã tạo hai invoice không chứng minh dữ liệu của chúng khác nhau.

### 4.2. Cùng khách hàng chưa đủ

“Cùng khách hàng” phải được làm rõ: cùng sold-to, ship-to, bill-to hay payer? Những vai trò có ý nghĩa khác nhau. Cùng payer cũng chưa đủ nếu các trường header liên quan khác nhau.

Câu kết luận có thể kiểm chứng là: “Các nguồn được chọn trong cùng một lần billing, không dùng tùy chọn tạo riêng, nhưng split analysis cho thấy payment terms khác nhau.” Câu “SAP tự tách dù cùng khách” thiếu thông tin để xác định nguyên nhân.

### 4.3. Item khác nhau có thể cùng một header

Hai item có vật tư khác, số lượng khác hoặc giá khác không tự bắt buộc có hai invoice. Một header có thể chứa nhiều item mang giá trị riêng.

Nếu một thuộc tính item được copy lên trường header split-relevant hoặc được dùng trong combination criteria, khác biệt item đó có thể dẫn đến split. Cần chỉ ra cơ chế chuyển dữ liệu, không quy lỗi chung cho việc “khác vật tư”.

## 5. Dữ liệu nào quyết định khả năng dùng chung một header?

### 5.1. Kiểm tra dữ liệu billing được tạo

Một billing header chỉ có một giá trị cho từng trường header. Khi các item dẫn đến các giá trị khác nhau ở trường cần dùng chung, hệ thống phải tạo header tương ứng theo quy tắc của billing.

Các trường cần xem thường bao gồm partner ở cấp header, tổ chức bán, tiền tệ, ngày billing, payment terms, tham chiếu và dữ liệu bổ sung. Danh sách thực tế phải dựa trên sản phẩm, cấu hình, routine và kết quả split analysis. Không dùng một danh sách học thuộc làm bằng chứng duy nhất cho mọi trường hợp.

SAP mô tả split analysis so sánh các header field và business partner field có giá trị khác nhau, giúp xác định dữ liệu ngăn việc gom các nguồn vào cùng billing document. [SAP Help — Split Analysis](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/07e8f92c62dd47458ca446d3e6818ffd.html?locale=en-us)

### 5.2. Ma trận điều tra dữ liệu

| Nhóm dữ liệu | Câu hỏi cần đặt | Sai lệch cần tránh |
| --- | --- | --- |
| Partner | Vai trò nào khác, lấy từ nguồn nào và có ở header không? | Chỉ so sold-to rồi bỏ qua payer |
| Tổ chức | Các nguồn có thuộc cùng tổ chức và target type thích hợp không? | Sửa sales organization chỉ để gom |
| Tiền tệ | Có cùng document currency và cách xử lý giá không? | Cộng hai tiền tệ thành một tổng |
| Ngày | Billing date và các ngày giá trị được xác định thế nào? | Lấy ngày chọn danh sách thay ngày thực trên đích |
| Thanh toán | Payment terms, fixed value date hoặc dữ liệu liên quan có khác không? | Chuẩn hóa tùy ý làm đổi hạn thanh toán |
| Shipping condition | Có được copy lên header và còn split-relevant không? | Nhầm khác điều kiện với khác ship-to |
| Reference/assignment | Có copy số từng nguồn vào một trường header không? | Muốn nhiều số riêng cùng nằm trong một trường đơn |
| Customer reference | Giá trị header/item nguồn nào được dùng? | Gán một PO khách tùy ý để ép gom |
| Combination criteria | Có routine tạo giá trị bổ sung không? | Bỏ qua trường không hiện trên UI |
| Custom field | Field được copy theo business scenario nào? | Thêm trường header mà không thử ảnh hưởng split |
| Tùy chọn tạo | Có individual billing hoặc chia job không? | Tìm field split khi cách chạy đã tạo riêng |

Không phải tất cả khác biệt trong các nhóm trên đều tác động giống nhau ở mọi luồng. Người phân tích phải chứng minh đường đi từ giá trị nguồn đến giá trị header đích trong trường hợp đang xét.

### 5.3. Reference number là ví dụ rõ về dữ liệu header

Giả định D-101 và D-102 có cùng payer, cùng ngày và các thuộc tính khác tương thích. Nếu copy control đưa delivery number lên reference number của billing header, hai giá trị D-101 và D-102 không thể cùng tồn tại trong trường đơn đó.

SAP nêu ví dụ chọn delivery number làm reference number trong copy control delivery-to-billing dẫn đến split; dùng quy tắc reference khác có thể loại nguyên nhân cụ thể đó. [SAP Help — Billing Document Split and Convergence](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/e8ff2732c8bd412a9d52f5b64e75a8f9.html?locale=en-US&q=billing+split&state=PRODUCTION&version=2608.500)

Loại nguyên nhân reference không đảm bảo cuối cùng chỉ có một invoice. Nếu payment terms hoặc payer vẫn khác, các khác biệt đó còn phải được giải quyết hoặc giữ tách theo nghiệp vụ.

### 5.4. Khác biệt ở nguồn và khác biệt hiệu lực ở đích

Dùng bảng truy vết:

| Thuộc tính | Nguồn A | Nguồn B | Quy tắc copy | Đích A | Đích B | Kết luận |
| --- | --- | --- | --- | --- | --- | --- |
| Shipping condition | S01 | S02 | Copy lên header | S01 | S02 | Có nguyên nhân tách trong ca |
| Shipping condition | S01 | S02 | Logic hợp lệ để trống trên header | Rỗng | Rỗng | Nguyên nhân này không còn trong ca |
| Reference | D-101 | D-102 | Copy số delivery | D-101 | D-102 | Hai header khác |
| Item material | M-A | M-B | Giữ ở item, không thêm tiêu chí header | Item M-A | Item M-B | Không kết luận split chỉ từ vật tư |

Bảng dùng giả định cho từng dòng. Nó không hướng dẫn xóa trường trên hệ thống thật. Quyết định thay đổi phải dựa trên mục đích dữ liệu và ảnh hưởng sau billing.

## 6. Phân biệt split với item không được billing

### 6.1. Bốn triệu chứng gần nhau nhưng khác nguyên nhân

| Triệu chứng | Câu hỏi đầu tiên | Nhóm điều tra |
| --- | --- | --- |
| Nguồn không xuất hiện trong due list | Có đúng phạm vi chọn, billing relevance và trạng thái không? | Điều kiện đưa vào danh sách |
| Nguồn được chọn nhưng không tạo item | Requirement, lượng mở hoặc lỗi copy là gì? | Điều kiện sao chép |
| Item đều được tạo nhưng vào nhiều invoice | Trường header/partner, custom criteria và cách chạy khác gì? | Split hoặc individual billing |
| Invoice đã tạo nhưng chưa post FI | Có lỗi chuyển kế toán/xác định tài khoản không? | Tích hợp FI sau tạo billing |

Một lỗi account determination khiến invoice chưa post FI không tự là nguyên nhân invoice split. Ngược lại, invoice split theo payment terms có thể tạo nhiều billing document hợp lệ mà mỗi chứng từ vẫn post FI thành công.

### 6.2. Kiểm tra số lượng mở trước khi kiểm tra nhóm

Giả định nguồn có 50 EA, đã billing hiệu lực 30 EA và theo quy tắc ca còn 20 EA. Việc target chỉ có 20 EA có thể đúng. Không gọi đó là “split mất 30 EA”.

Nếu có cancellation hoặc billing kế tiếp, đọc document flow và trạng thái hiệu lực. Công thức lượng mở phải theo billing relevance và copy control của luồng, không lấy tổng mọi dòng lịch sử với cùng dấu dương.

### 6.3. Một nguồn có thể có nhiều item không cùng điều kiện

Delivery D-X có item 10 đạt requirement, item 20 bị chặn bởi điều kiện hợp lệ. Nếu item 10 vào một invoice còn item 20 chưa được tạo, cần báo rõ item 20 chưa billing và nguyên nhân. Không suy một invoice nghĩa là cả delivery đã được billing đầy đủ.

Mục tiêu đối chiếu là từng source item được đưa vào đúng target item với lượng phù hợp, hoặc có lý do loại rõ ràng.

## 7. Mô hình nhóm để suy luận trước khi chạy

Để học và lập kỳ vọng, có thể coi mỗi item đủ điều kiện có một bộ giá trị header hiệu lực:

~~~text
Bộ giá trị nhóm của item
= Các thuộc tính header/partner cần dùng chung
+ Combination criteria bổ sung
+ Điều kiện tạo riêng của lần chạy
~~~

Các item có bộ giá trị tương thích mới có thể nằm chung một billing document trong cùng ngữ cảnh xử lý. Đây là mô hình tư duy, không phải thuật toán nội bộ hoặc danh sách field đầy đủ của SAP.

### 7.1. Trình tự lập kỳ vọng

1. Liệt kê source item thực sự được chọn.
2. Loại riêng các item chưa đủ điều kiện, kèm lý do.
3. Tính lượng mở theo đúng quy tắc.
4. Xác định pricing và các giá trị đích cần kiểm tra.
5. Lập bảng giá trị header hiệu lực, kể cả custom criteria.
6. Chia nhóm theo khác biệt thực sự có hiệu lực.
7. Xét tùy chọn individual billing và phạm vi job/lần chạy.
8. Tính net, tax và gross theo dữ kiện của từng nhóm.
9. Sau mô phỏng, dùng split analysis để đối chiếu kỳ vọng.

Nếu hai nhóm khác nhiều trường, sửa một trường không nhất thiết làm chúng nhập lại. Hãy lập lại bảng sau từng thay đổi có chủ đích, giữ các yếu tố khác ổn định.

### 7.2. Tính nhất quán của một tiêu chí tùy chỉnh

Nếu yêu cầu “một invoice cho mỗi sales order”, cùng một sales order cần cho cùng tiêu chí ổn định; hai sales order khác nhau phải cho khác tiêu chí trong phạm vi đó. Nhưng tiêu chí theo order không thể vượt những khác biệt khác cần tách, như payer hoặc điều khoản của ca.

Không tạo key tùy chỉnh chứa timestamp hiện tại nếu mục tiêu là gom theo order: mỗi lần gọi có thể nhận giá trị khác và tạo split không có ý nghĩa nghiệp vụ. Không làm mất thành phần tiêu chí đã tồn tại khi bổ sung tiêu chí mới.

## 8. Split analysis: đi từ kết quả về nguyên nhân

### 8.1. Khi có hai billing document thực tế

Chọn hai chứng từ được kỳ vọng có thể gom. Xác nhận chúng thuộc cùng mục tiêu phân tích, có nguồn và lần xử lý liên quan. Sau đó chạy split analysis theo ứng dụng được cung cấp.

SAP mô tả khả năng chọn hai billing document trong Manage Billing Documents hoặc dùng chức năng split analysis trong các ứng dụng display/change; kết quả hiển thị trường khác nhau và giá trị của mỗi bên. [SAP Help — Performing a Split Analysis](https://help.sap.com/docs/SAP_S4HANA_ONPREMISE/7b24a64d9d0941bda1afa753263d9e39/f41dc55398dd1f4be10000000a174cb4.html)

Bước tiếp theo không dừng ở “payment terms khác”. Phải truy về:

- Trường ở nguồn nào mang giá trị khác?
- Nó được copy hay được xác định lại?
- Có item business data khác header nguồn không?
- Routine/BAdI nào có thể thay đổi giá trị?
- Đây là dữ liệu đúng có chủ đích hay lỗi dữ liệu?
- Hai chứng từ có thật sự được tạo trong cùng lần có khả năng gom không?

### 8.2. Khi chưa muốn tạo chứng từ thật

Sử dụng mô phỏng hoặc temporary billing document theo ứng dụng/release hỗ trợ. Có thể xem kết quả dự kiến rồi so sánh hai nhóm để tìm nguyên nhân trước khi lưu.

SAP mô tả trong Create Billing Documents, temporary billing document có thể được dùng để xem và split analysis. Tài liệu cũng lưu ý thay đổi nguồn trong lúc người dùng đang xem temporary document không tự được áp vào final document khi lưu temporary đó. [SAP Help — Create Billing Documents](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/7dc3125477a98c24e10000000a4450e5.html?locale=en-US)

Vì vậy, sau khi sửa dữ liệu nguồn hoặc cấu hình, cần tái tạo/mô phỏng lại theo quy trình phù hợp. Không lưu một bản tạm cũ rồi kết luận thay đổi mới không có tác dụng.

### 8.3. Chọn cặp so sánh có mục đích

Nếu có bốn invoice, không cần bắt đầu bằng mọi cặp tùy ý. Chọn một nhóm chuẩn, so với nhóm khác theo giả thuyết, rồi bổ sung cặp khi cần.

| Cặp so sánh | Giả thuyết | Điều cần lưu |
| --- | --- | --- |
| Nhóm chuẩn với nhóm payment terms khác | Tách do thanh toán | Tên field, hai giá trị và nguồn |
| Nhóm chuẩn với nhóm payer khác | Tách theo partner | Vai trò partner và mã |
| Nhóm chuẩn với nhóm shipping condition khác | Tách do dữ liệu vận chuyển trên header | Giá trị đích và routine copy |
| Hai nhóm có visible field giống nhau | Có tiêu chí ẩn/custom hoặc cách chạy | Combination criteria, custom field và run context |

Split analysis là bằng chứng của dữ liệu khác biệt trong kết quả đang so. Để kết luận nguyên nhân cấu hình, vẫn cần nối tới đúng quan hệ copy control và logic thực sự được gọi.

### 8.4. Ảnh hưởng thay đổi cấu hình đối với chứng từ cũ

Cấu hình mới không tự gom lại các invoice đã lưu thành một invoice khác. Billing analysis hoặc mô phỏng lại có thể cho thấy kết quả tại thời điểm hiện tại khác lịch sử. Đừng đọc kết quả hiện tại như bằng chứng chính xác về mọi dữ liệu tại lúc invoice cũ được tạo.

SAP mô tả Billing Analysis có thể mô phỏng từ các preceding item hiện tại để xem ảnh hưởng của thay đổi Customizing, requirement và data transfer routine. [SAP Help — Billing Analysis](https://help.sap.com/docs/SAP_ERP/04ed152d92884a6da49c778a13aecb21/fba6c6535e601e4be10000000a174cb4.html)

## 9. Ca thực hành chính: sáu delivery trong cùng một lần billing

### 9.1. Dữ kiện chung

Doanh nghiệp đào tạo muốn billing sáu delivery cùng lúc. Ca sử dụng delivery-related billing, cùng target billing type F2 theo giả định. Mọi source item đã đủ điều kiện, lượng mở bằng lượng trong bảng; chưa có billing hoặc cancellation trước đó.

Các điều kiện được giữ chung:

- Sales organization S100, company code C100.
- Document currency VND.
- Billing date 25/11/2026.
- Cùng các partner liên quan khác theo giả định, chỉ payer được cho khác ở một dòng.
- Không có fixed value date, additional value days, khác biệt assignment hoặc customer reference gây split.
- Reference number hiệu lực trên header là REF-G cho tất cả nguồn trong nhánh cơ sở.
- Chưa có custom combination criteria hoặc custom header field khác nhau.
- Pricing giữ các giá trị net trong bảng; không có chiết khấu, cước hay repricing ngoài dữ kiện.
- Thuế minh họa bằng 10% net trên mỗi nhóm, không có làm tròn chênh lệch.
- Tỷ lệ 10% là dữ kiện số học đào tạo, không khẳng định thuế suất áp dụng thực tế.
- Sáu nguồn được chọn trong **cùng một lần** tạo; tùy chọn individual billing tắt.
- Theo thiết kế ca, payer, payment terms và shipping condition được đưa vào dữ liệu header và các khác biệt trong bảng có tác động split.
- Không có tiêu chí hoặc giới hạn bổ sung ngoài điều kiện đã nêu.

Z30 và Z45 lần lượt có nghĩa thanh toán 30 và 45 ngày theo định nghĩa đào tạo. S01 và S02 là hai shipping condition khác nhau; không cần suy chúng là mã chuẩn nào.

### 9.2. Bảng nguồn và giá trị header hiệu lực

| Delivery/item | Sales order nguồn | Vật tư | Lượng mở | Giá net/đơn vị | Net | Payer | Payment terms | Shipping condition |
| --- | --- | --- | ---: | ---: | ---: | --- | --- | --- |
| D1/10 | SO1 | M1 | 10 EA | 100.000 VND | 1.000.000 VND | P1 | Z30 | S01 |
| D2/10 | SO1 | M1 | 20 EA | 100.000 VND | 2.000.000 VND | P1 | Z30 | S01 |
| D3/10 | SO2 | M2 | 15 EA | 200.000 VND | 3.000.000 VND | P1 | Z30 | S01 |
| D4/10 | SO3 | M3 | 10 EA | 400.000 VND | 4.000.000 VND | P1 | Z45 | S01 |
| D5/10 | SO4 | M4 | 20 EA | 250.000 VND | 5.000.000 VND | P2 | Z30 | S01 |
| D6/10 | SO5 | M5 | 30 EA | 200.000 VND | 6.000.000 VND | P1 | Z30 | S02 |

Tất cả dòng có reference hiệu lực REF-G trong nhánh cơ sở. D1 và D2 cùng SO1 nhưng vẫn là hai source item của hai delivery. Không cộng lượng của các vật tư khác nhau thành một số EA dùng để đối chiếu một mã hàng.

### 9.3. Đề bài trước khi tự đối chiếu

1. Chia sáu nguồn thành các nhóm billing theo dữ kiện.
2. Tính net, tax và gross của mỗi nhóm.
3. Tính tổng net, tax, gross của toàn bộ nguồn.
4. Chọn các cặp invoice để kiểm tra payment terms, payer và shipping condition.
5. Giải thích vì sao D1, D2 và D3 có thể cùng một invoice dù khác sales order hoặc vật tư.
6. Giải thích vì sao D1 và D6 không gom theo nhánh cơ sở.
7. Nếu D3 không đạt requirement, xác định phần giá trị chưa được billing và kết quả của các nguồn còn lại.
8. Nếu không thấy field reference trên màn hình nguồn, nêu vì sao vẫn cần kiểm tra dữ liệu hiệu lực trên đích.

### 9.4. Tự đối chiếu nhóm cơ sở

| Nhóm billing dự kiến | Source item | Bộ giá trị được dùng để phân biệt | Net | Tax 10% | Gross |
| --- | --- | --- | ---: | ---: | ---: |
| I-A | D1/10, D2/10, D3/10 | P1, Z30, S01, REF-G | 6.000.000 | 600.000 | 6.600.000 VND |
| I-B | D4/10 | P1, Z45, S01, REF-G | 4.000.000 | 400.000 | 4.400.000 VND |
| I-C | D5/10 | P2, Z30, S01, REF-G | 5.000.000 | 500.000 | 5.500.000 VND |
| I-D | D6/10 | P1, Z30, S02, REF-G | 6.000.000 | 600.000 | 6.600.000 VND |
| Tổng | Sáu source item | Bốn nhóm | 21.000.000 | 2.100.000 | 23.100.000 VND |

Các nhóm I-A đến I-D là nhãn kết quả kỳ vọng, không phải số invoice SAP đã tạo. Khi thực hành hệ thống, ghi số thực tế và đối chiếu source item.

D1, D2 và D3 khác lượng, có hai vật tư và hai sales order, nhưng theo dữ kiện chúng không khác ở tiêu chí header hiệu lực. Do đó chúng cùng nhóm. D6 khác S02 so với S01, nên không nhập I-A trong nhánh này.

### 9.5. Cặp split analysis có mục đích

| Cặp | Khác biệt được cô lập trong dữ kiện | Kết luận mong đợi |
| --- | --- | --- |
| I-A với I-B | Z30 và Z45 | Điều khoản thanh toán khác |
| I-A với I-C | P1 và P2 | Payer khác |
| I-A với I-D | S01 và S02 | Shipping condition khác |
| D1 và D2 trong cùng I-A | Không có khác biệt header hiệu lực | Hai nguồn đã được gom, không có hai invoice để so trong kết quả cơ sở |

Trong hệ thống thật, split analysis có thể cho thêm khác biệt. Khi đó đối chiếu dữ kiện thực tế và chuỗi copy, không bỏ các trường khác để giữ bằng đáp án mẫu.

### 9.6. Kiểm tra bảo toàn giá trị và tham chiếu

~~~text
Tổng net nguồn
= 1 + 2 + 3 + 4 + 5 + 6 triệu
= 21.000.000 VND

Tổng net target
= 6 + 4 + 5 + 6 triệu
= 21.000.000 VND

Tổng tax = 2.100.000 VND
Tổng gross = 23.100.000 VND
~~~

Tổng đúng chưa chứng minh đủ tham chiếu. Cần kiểm tra mỗi source item xuất hiện đúng phạm vi, với lượng đúng và không bị billing hai lần. Chẳng hạn vô tình bỏ D1 1.000.000 và nhân đôi một item khác cùng giá trị vẫn có thể giữ tổng đúng nhưng sai nguồn.

### 9.7. Biến thể requirement: D3 chưa đủ điều kiện

Biến thể này bắt đầu lại từ dữ kiện cơ sở, nhưng D3 không được copy do requirement hợp lệ chưa đạt. Không có thay đổi dữ liệu của năm nguồn còn lại.

| Nhóm | Nguồn được billing | Net |
| --- | --- | ---: |
| I-A mới | D1, D2 | 3.000.000 VND |
| I-B | D4 | 4.000.000 VND |
| I-C | D5 | 5.000.000 VND |
| I-D | D6 | 6.000.000 VND |
| Tổng đã billing dự kiến | Năm nguồn | 18.000.000 VND |
| Chưa billing | D3 | 3.000.000 VND |

Tax dự kiến của năm nguồn là 1.800.000, gross 19.800.000 VND theo giả định. Vẫn có bốn nhóm, nhưng I-A chỉ còn 3.000.000. Đây là item chưa được copy, không phải tạo thêm một invoice 3.000.000 ở nơi khác.

Báo cáo lỗi phải nêu D3 chưa billing và requirement/message cụ thể. Không đánh dấu mọi nguồn hoàn tất chỉ vì đã có bốn invoice như nhánh cơ sở.

## 10. Các nhánh thay đổi độc lập của ca chính

Mỗi nhánh dưới đây quay lại dữ kiện cơ sở của mục 9. Không áp liên tiếp trừ khi có yêu cầu rõ. Các giá trị net giữ nguyên; khi thay cách nhóm, tax vẫn theo quy tắc số học đã cho.

### 10.1. Nhánh S: loại ảnh hưởng shipping condition một cách hợp lệ

Giả định sau đánh giá nghiệp vụ, dự án quyết định shipping condition không cần lưu như giá trị khác biệt trên billing header của phạm vi này. Logic được hỗ trợ làm giá trị hiệu lực của trường đó thống nhất/rỗng, còn nguồn giao hàng vẫn giữ dữ liệu vận hành đúng. Mọi tiêu chí khác giữ nguyên.

Khi đó D1, D2, D3 và D6 cùng P1/Z30/REF-G. Kết quả:

| Nhóm | Nguồn | Net | Tax | Gross |
| --- | --- | ---: | ---: | ---: |
| S-A | D1, D2, D3, D6 | 12.000.000 | 1.200.000 | 13.200.000 VND |
| S-B | D4 | 4.000.000 | 400.000 | 4.400.000 VND |
| S-C | D5 | 5.000.000 | 500.000 | 5.500.000 VND |
| Tổng | Sáu nguồn | 21.000.000 | 2.100.000 | 23.100.000 VND |

Có ba invoice dự kiến. D4 vẫn khác payment terms; D5 vẫn khác payer. Loại một nguyên nhân không xóa những nguyên nhân còn lại.

Quyết định này không hướng dẫn sửa shipping condition của delivery để đồng nhất hàng đã giao. Phạm vi là dữ liệu chuyển vào billing header, có kiểm tra ảnh hưởng output, báo cáo và các ứng dụng sau.

### 10.2. Nhánh R: reference header lấy số delivery

Nhánh R giữ mọi tiêu chí cơ sở, nhưng reference header của mỗi nguồn là chính số delivery: D1, D2, D3, D4, D5, D6.

Mỗi số khác nhau nên dự kiến có sáu invoice. D1 và D2 cùng SO1, cùng payer và terms vẫn tách do reference khác. Tổng net vẫn 21.000.000, tax 2.100.000 và gross 23.100.000 VND theo dữ kiện.

Nếu sau đó chỉ loại shipping condition mà reference vẫn là từng delivery, số invoice vẫn có thể là sáu. Không kết luận logic shipping condition không chạy chỉ vì số lượng invoice không giảm; cần đọc giá trị đích và nguyên nhân còn lại.

### 10.3. Nhánh O: thêm yêu cầu một invoice theo sales order

Nhánh O quay về reference REF-G và các trường của cơ sở, rồi thêm tiêu chí phân nhóm theo sales order nguồn ở cấp item.

| Nhóm | Nguồn | Sales order | Net |
| --- | --- | --- | ---: |
| O-A | D1, D2 | SO1 | 3.000.000 VND |
| O-B | D3 | SO2 | 3.000.000 VND |
| O-C | D4 | SO3 | 4.000.000 VND |
| O-D | D5 | SO4 | 5.000.000 VND |
| O-E | D6 | SO5 | 6.000.000 VND |
| Tổng | Sáu nguồn | Năm order | 21.000.000 VND |

Dự kiến năm invoice. D1 và D2 vẫn gom vì cùng SO1 và các tiêu chí khác tương thích. “Theo order” là tiêu chí bổ sung; nếu hai item cùng SO1 nhưng khác payer/terms có hiệu lực, chúng vẫn có thể phải tách thêm.

### 10.4. Nhánh I: individual billing

Mọi trường giữ như cơ sở nhưng cách chạy yêu cầu riêng từng delivery. Dự kiến sáu invoice tương ứng sáu nguồn, dù D1/D2/D3 có khả năng gom theo dữ liệu.

Nếu split analysis không cho thấy khác biệt cần tách giữa các nguồn tương thích, hãy kiểm tra tùy chọn app, job và ngữ cảnh tạo. Không sửa data transfer chỉ để bù một lựa chọn individual billing.

### 10.5. Nhánh J: chia thành hai lần billing

Lần 1 chỉ chọn D1 và D2, tạo một invoice net 3.000.000 VND. Lần 2 sau đó chỉ chọn D3, D4, D5 và D6; theo cơ sở, bốn nguồn này thuộc bốn nhóm khác nhau nên tạo bốn invoice.

Tổng lịch sử là năm invoice, không phải bốn như xử lý sáu nguồn cùng lần. D3 không tự chui vào invoice đã lưu ở lần 1. Đây là ảnh hưởng của phạm vi và thời điểm xử lý, không đủ chứng minh D1/D2 với D3 có tiêu chí split mới.

### 10.6. So sánh nhanh các nhánh

| Nhánh độc lập | Số invoice dự kiến | Nhóm lớn nhất | Tổng gross |
| --- | ---: | --- | ---: |
| Cơ sở | 4 | D1/D2/D3 | 23.100.000 VND |
| S: bỏ ảnh hưởng shipping condition theo logic hợp lệ | 3 | D1/D2/D3/D6 | 23.100.000 VND |
| R: reference theo từng delivery | 6 | Mỗi delivery riêng | 23.100.000 VND |
| O: thêm tiêu chí sales order | 5 | D1/D2 của SO1 | 23.100.000 VND |
| I: individual billing | 6 | Mỗi delivery riêng | 23.100.000 VND |
| J: hai lần tạo theo đề | 5 trong lịch sử | D1/D2 ở lần 1 | 23.100.000 VND |

Số invoice khác nhau nhưng tổng gross không đổi vì giả định giá, thuế và làm tròn giữ nguyên. Trong hệ thống thực tế, thay nhóm có thể ảnh hưởng các điều kiện giá/tổng hợp hoặc làm tròn; cần kiểm thử thay vì mặc định số tiền luôn bất biến.

## 11. Ca item-to-header: một delivery nhưng hai invoice

Ca P độc lập, dùng một delivery D-P có hai item. Các điều kiện chuẩn đều tương thích, target billing type, payer, ngày, tiền tệ và terms giống nhau. Không dùng individual billing.

| Source item | Vật tư | Net | Thuộc tính dự án tại item |
| --- | --- | ---: | --- |
| D-P/10 | M-P1 | 1.000.000 VND | PRJ-A |
| D-P/20 | M-P2 | 2.000.000 VND | PRJ-B |

Yêu cầu nghiệp vụ là tách invoice theo dự án. Logic được thiết kế đưa giá trị dự án vào tiêu chí phân nhóm header hiệu lực. Kết quả dự kiến là hai invoice: PRJ-A net 1.000.000 và PRJ-B net 2.000.000 VND.

Điều gây tách là thuộc tính dự án được dùng ở tiêu chí header, không phải bản thân việc hai vật tư khác nhau. Nếu giữ thuộc tính ở item phục vụ hiển thị mà không làm tiêu chí phân nhóm, kết quả có thể khác theo thiết kế.

Trường hợp này chứng minh số delivery không phải số invoice tối đa. Một source document có nhiều item và dữ liệu item có thể yêu cầu nhiều header.

## 12. Cách đọc cấu hình copy control có bằng chứng

### 12.1. Bắt đầu từ một source item thực tế

Trước khi mở cấu hình, ghi:

~~~text
Source document:
Source document type:
Source item:
Source item category:
Target billing type:
Billing relevance của item:
Trạng thái và lượng mở tại thời điểm thử:
Ứng dụng/job và tùy chọn tạo:
Ngày billing và các tham số đang dùng:
~~~

Đây là bộ khóa giúp tìm đúng entry. Không bắt đầu bằng một routine quen thuộc rồi cố gán nó cho mọi trường hợp.

### 12.2. Đọc từng lớp và ghi kết quả

| Lớp kiểm tra | Cần ghi lại | Ý nghĩa chẩn đoán |
| --- | --- | --- |
| Header relation | Source type, target type, requirement, reference/assignment | Xác nhận đường copy cấp chứng từ |
| Item relation | Item category, requirement, data transfer, quantity, pricing | Xác nhận xử lý của item thực tế |
| Logic mở rộng | Routine/BAdI/custom field có liên quan và phạm vi gọi | Tìm dữ liệu thay đổi ngoài copy trực tiếp |
| Dữ liệu nguồn | Header, item business data, partner, các trường custom | Xác định giá trị đầu vào thực |
| Dữ liệu đích mô phỏng | Header/partner/item và combination criteria khi truy xuất được | Chứng minh kết quả logic |
| Kết quả nhóm | Invoice nào chứa source item nào | Xác nhận ảnh hưởng split/convergence |

Không chỉ lưu ảnh routine number. Một số routine có thể được gán ở nơi không được dùng trong ca, hoặc cùng số trong các môi trường có logic/version khác. Hồ sơ cần có mô tả chức năng và bằng chứng thực thi phù hợp.

### 12.3. Thay đổi một yếu tố trong mỗi lần thử

Nếu cùng lúc đổi reference, pricing type, payer và custom logic, kết quả một invoice không cho biết yếu tố nào tạo thay đổi. Nó cũng khó phát hiện tác dụng phụ về số tiền.

Với ca R, giữ dữ kiện khác cố định, mô phỏng reference theo delivery, ghi kết quả sáu nhóm; sau đó quay về REF-G và mô phỏng lại. Đây là phép thử để cô lập nguyên nhân. Khi triển khai thật, việc thay đổi phải theo môi trường và quy trình vận chuyển cấu hình của dự án.

### 12.4. Phạm vi quan hệ copy có thể rộng

Một entry dùng chung cho nhiều luồng nghiệp vụ. Trước khi sửa, xác định:

- Những source type và item category nào dùng quan hệ đó.
- Loại billing nào chịu ảnh hưởng.
- Các routine có điều kiện tổ chức/loại chứng từ hay áp dụng chung.
- Các job hoặc API nào tạo billing thông qua quan hệ.
- Luồng credit/debit memo, cancellation hoặc intercompany liên quan cần thử lại không.
- Trường header nào được dùng ở output, kế toán, đối soát hoặc báo cáo.

Không dùng một delivery mẫu thành công làm bằng chứng cho tất cả luồng có dùng cấu hình.

## 13. Thiết kế logic tách hoặc gom có chủ đích

### 13.1. Viết yêu cầu bằng ngôn ngữ nghiệp vụ

Một yêu cầu tốt nên nêu:

~~~text
Trong phạm vi tổ chức và target billing type được chỉ định,
những source item có cùng payer, terms và các tiêu chí chuẩn tương thích
được phép gom theo sales order nguồn.
Mỗi source item phải giữ tham chiếu order/delivery.
Khác biệt khác còn hiệu lực vẫn phải tạo nhóm riêng.
Giá và thuế thực hiện theo quy tắc đã phê duyệt.
~~~

Yêu cầu “mỗi khách một hóa đơn” còn thiếu định nghĩa khách, kỳ, điều kiện thanh toán, tiền tệ, loại billing và thời điểm gom. Hãy bổ sung các yếu tố này trước khi chọn routine.

### 13.2. Cơ chế extensibility theo phạm vi Public Edition

SAP hỗ trợ BAdI **Custom Data Transfer for Billing Process Documents**, tên kỹ thuật SD_BIL_DATA_TRANSFER, cùng gán custom routine trong copy control. Giá trị item có thể được đưa vào BillingDocCombinationCriteria để tạo tiêu chí header; custom header field được copy cũng có thể ảnh hưởng split. Chỉ các trường và cách sửa được hỗ trợ mới nên dùng trong phạm vi đó. [SAP Help — How to Prevent or Force a Billing Document Split](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/329e4484e21f4e71b4c74f9e21edb813.html?locale=en-US&q=billing+split&state=PRODUCTION&version=2608.500)

Không chuyển đoạn ABAP của classic routine vào Custom Logic rồi mặc định các cấu trúc và quyền truy cập giống nhau. Xem tài liệu của enhancement tại môi trường đang dùng và dùng giao diện được phát hành.

### 13.3. Pseudocode để đặc tả, không phải mã chạy SAP

Ví dụ đặc tả một tiêu chí bổ sung theo order:

~~~text
Với từng source item đủ điều kiện:
    đọc sales order nguồn của item
    giữ các tiêu chí chuẩn còn hiệu lực
    tạo thành phần bổ sung ổn định: "ORDER=<mã order>"
    kết hợp với tiêu chí bổ sung sẵn có theo quy tắc đã thiết kế
    xác định bộ giá trị header cuối
    để quy trình billing phân nhóm theo dữ liệu hiệu lực
~~~

Đặc tả này chưa quyết định cấu trúc ABAP, routine number hoặc API. Người triển khai phải kiểm tra độ dài, encoding và cách kết hợp trong giao diện thực tế.

### 13.4. Tiêu chí ổn định và không va chạm

Ca giả định cần tách theo order và contract. Hai cách nối dữ liệu:

~~~text
Không có cấu trúc rõ:
    order = 12, contract = 345  → "12345"
    order = 123, contract = 45  → "12345"

Có cấu trúc đã định:
    "O=12|C=345"
    "O=123|C=45"
~~~

Hai cặp khác nhau có thể tạo chuỗi giống nhau nếu nối tùy ý. Đây là vấn đề thiết kế key nói chung. Cần quy tắc xử lý độ dài và ký tự phân cách, không dùng chuỗi tùy tiện có thể bị cắt mất phần cuối.

Các trường bổ sung cũng cần xử lý giá trị rỗng. Nếu rỗng có nghĩa “không thuộc dự án”, các item rỗng có thể cùng một nhóm theo thiết kế. Nếu mỗi item phải tách riêng khi thiếu dự án, cần nêu rõ căn cứ và cách nhận diện; không để kết quả phát sinh ngẫu nhiên.

### 13.5. Tách theo order không có nghĩa một invoice duy nhất cho mọi item của order

Ca Q độc lập có hai item cùng SO-Q, cùng payer và ngày nhưng payment terms hiệu lực lần lượt Z30 và Z45. Đã thêm tiêu chí theo SO-Q.

Cả hai item có cùng key order, nhưng vẫn khác terms. Theo giả định terms còn split-relevant, kết quả là hai invoice. Tiêu chí mới giúp tạo ranh giới bổ sung, không có quyền xóa sự không tương thích của trường khác.

### 13.6. Đánh giá trước khi loại một trường khỏi nguyên nhân split

Đối với mỗi trường, hỏi:

1. Trường đó mô tả thông tin pháp lý, thanh toán, giao dịch hay chỉ phân tích?
2. Một invoice gom có thể biểu diễn đúng thông tin cho mọi item không?
3. Nếu bỏ ở header, cần giữ chi tiết ở item, text hoặc cấu trúc khác không?
4. Output và hệ thống nhận sau billing có dùng trường không?
5. Điều khoản hoặc người chịu thanh toán có thay đổi không?
6. Có cách chuẩn hoặc cơ chế mở rộng được hỗ trợ không?
7. Tiêu chí nào vẫn cần bảo vệ tách chứng từ?
8. Bộ kiểm thử nào chứng minh không làm mất dữ liệu hoặc thay giá?

Với payment terms khác nhau của ca chính, không đơn giản ghi một giá trị chung chỉ để gom. Hai cam kết thanh toán phải được chủ nghiệp vụ giải quyết. Với payer khác nhau, việc thay payer làm thay người chịu thanh toán; đó là quyết định nghiệp vụ, không phải thao tác kỹ thuật thuần túy.

### 13.7. Custom field phục vụ hiển thị có thể vô tình thành tiêu chí

Một dự án thêm trường “mã nhóm chiến dịch” lên header billing để tiện báo cáo. Nếu trường được copy từ các nguồn và khác giá trị, nó có thể khiến số invoice thay đổi theo cơ chế dữ liệu header.

Ca thiết kế cần thử hai nguồn có mọi tiêu chí khác tương thích nhưng campaign khác nhau. Nếu yêu cầu chỉ là báo cáo theo item, đánh giá có cần đưa field lên header không. Chọn đúng cấp dữ liệu giúp tránh mất thông tin khi gom.

## 14. Pricing, lượng và số tiền khi thay cách nhóm

### 14.1. Số invoice đúng nhưng số tiền sai vẫn chưa đạt

Giả định nhánh O tạo đúng năm invoice nhưng net tăng từ 21.000.000 lên 21.300.000 VND sau khi đổi logic. Cần kiểm tra pricing type, pricing date, điều kiện, quantity basis và routine liên quan. Kết quả đúng về nhóm không làm phần tăng 300.000 trở thành chấp nhận được.

Ngược lại, tổng net vẫn 21.000.000 nhưng D3 bị billing nhầm 30 EA thay 15 và một item khác bị giảm tương ứng vẫn là lỗi lượng/tham chiếu.

### 14.2. Các điều kiện giá có thể phụ thuộc tập item

Trong thực tế, giá có thể có scale, điều kiện theo nhóm, header charge hoặc cách phân bổ. Đổi tập item cùng invoice có thể dẫn đến kết quả khác nếu quy tắc cho phép. Hãy kiểm thử với dữ liệu có các điều kiện này khi chúng tồn tại trong phạm vi.

Ca chính đã cố định giá net và thuế để cô lập split. Đừng lấy sự bất biến của tổng 23.100.000 trong bài làm cam kết mọi lần gom/tách không đổi số tiền.

### 14.3. Làm tròn phải kiểm tra theo cấp tính

Ca N độc lập dùng đơn vị tiền có hai chữ số thập phân và quy tắc làm tròn minh họa. Hai base amount đều 0,05; tỷ lệ thuế 10%.

~~~text
Nếu làm tròn từng dòng theo giả định:
    0,05 × 10% = 0,005 → 0,01 mỗi dòng
    Tổng thuế = 0,02

Nếu tính trên tổng rồi làm tròn theo giả định:
    (0,05 + 0,05) × 10% = 0,01
~~~

Ví dụ chỉ chứng minh cấp làm tròn có thể làm kết quả khác. Nó không mô tả một cấu hình thuế mặc định của SAP. Khi thay cách nhóm, dùng quy tắc thực tế để đặt kỳ vọng.

### 14.4. Kiểm tra tác động FI theo đúng sự kiện

Sau tạo billing, kiểm tra trạng thái chuyển kế toán khi phạm vi ca yêu cầu. Một billing document đã lưu không tự chứng minh journal entry đã được post thành công.

Trong luồng bán hàng đơn giản có định khoản phù hợp, gross, net và tax có quan hệ với khoản phải thu, doanh thu và thuế đầu ra. Tuy nhiên, tên/số tài khoản, sự kiện ghi nhận doanh thu hoặc cơ chế deferral phụ thuộc quy trình. Không gọi invoice split là revenue split theo cost component hoặc revenue recognition.

Bài kiểm tra grouping của billing. Khi hệ thống có Revenue Accounting, event-based revenue recognition hoặc cơ chế khác, đánh giá chúng bằng chứng từ và điều kiện riêng; không suy doanh thu đã được ghi nhận chỉ từ số invoice.

## 15. Quy trình chẩn đoán từ yêu cầu đến kết luận

### 15.1. Chốt kỳ vọng

Viết một câu cụ thể, ví dụ:

~~~text
Kỳ vọng D1/D2/D3 cùng một invoice trong một lần chạy,
vì payer P1, terms Z30, shipping condition S01 và reference REF-G giống nhau;
individual billing tắt và không có tiêu chí bổ sung khác.
~~~

Nếu không thống nhất kỳ vọng, một người có thể đang muốn gom theo payer trong khi người khác đã thiết kế một invoice mỗi order.

### 15.2. Xác minh đầu vào và cách chạy

Đọc source item, quantity mở, loại nguồn, target type, billing date, partner và các lựa chọn app/job. Kiểm tra nguồn có cùng nằm trong tập xử lý không.

Nếu chỉ có D1 được chọn, không cần sửa routine để làm D2 xuất hiện trong invoice. Cần sửa phạm vi chọn hoặc xử lý kế tiếp theo nhu cầu.

### 15.3. Mô phỏng và lấy bằng chứng split

Giữ kết quả trước thay đổi. Chọn cặp có ý nghĩa, lưu field và hai giá trị. Với nhiều khác biệt, liệt kê đủ thay vì chọn một trường dễ sửa nhất.

### 15.4. Truy ngược nguồn hình thành dữ liệu

Với mỗi khác biệt, xác định chuỗi:

~~~text
Dữ liệu chủ hoặc chứng từ nguồn
→ Giá trị header/item nguồn tại thời điểm tạo
→ Quan hệ copy control và routine
→ Header/item billing hiệu lực
→ Nhóm invoice thực tế
~~~

Dữ liệu chủ thay đổi sau đó không tự chứng minh chứng từ nguồn cũ đã nhận giá trị mới. Cần đọc chính chứng từ dùng trong lần billing.

### 15.5. Phân loại kết quả

| Loại kết quả | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| Đúng thiết kế | Payer khác phải tách trong ca | Giải thích và giữ kết quả |
| Dữ liệu nguồn sai | Terms bị nhập nhầm | Sửa nguồn qua quy trình phù hợp rồi thử lại |
| Cấu hình copy sai phạm vi | Reference theo delivery trái yêu cầu gom đã chốt | Đánh giá và sửa cấu hình đúng quan hệ |
| Logic custom tạo tiêu chí ngoài ý muốn | Key chứa timestamp hoặc nối sai | Sửa đặc tả/logic, kiểm thử phạm vi dùng chung |
| Cách chạy tạo riêng | Individual billing hoặc hai đợt độc lập | Điều chỉnh cách chạy cho lần xử lý phù hợp |
| Chưa billing item | Requirement không đạt | Xử lý điều kiện, không gọi là split |
| Lỗi sau tạo billing | Chưa post FI | Phân tích integration/accounting riêng |

### 15.6. Thay đổi và kiểm tra lại trong môi trường phù hợp

Sửa đúng nguyên nhân, mô phỏng lại với dữ kiện được kiểm soát và so sánh trước/sau. Nếu chứng từ thật đã tồn tại, việc xử lý cancellation/rebilling phải theo thẩm quyền và các phụ thuộc thực tế.

Không sửa trực tiếp dữ liệu bảng billing hoặc bỏ requirement để làm số invoice bằng kỳ vọng. Một kết quả mong muốn chỉ được chấp nhận khi dữ liệu, quy tắc và lịch sử chứng từ vẫn có thể giải thích.

## 16. Ma trận lỗi thường gặp

| Triệu chứng | Kiểm tra ưu tiên | Bằng chứng để kết luận |
| --- | --- | --- |
| Cùng sold-to nhưng hai invoice | Payer, terms, header field khác và cách chạy | Split analysis cùng source item |
| D1/D2 cùng dữ liệu nhưng tạo riêng | Individual billing, job và thời điểm tạo | Tham số và lịch sử lần chạy |
| Một delivery tạo hai invoice | Giá trị item được đưa lên header, custom criteria | Mapping source item → target header |
| Đổi shipping condition logic nhưng vẫn sáu invoice | Reference/assignment hoặc tiêu chí còn lại | Header hiệu lực trước/sau và split analysis |
| Không thấy khác biệt trên màn hình thường | Combination criteria, custom field và dữ liệu partner | Dữ liệu đích và logic được gọi |
| Nguồn không được copy | Requirement, item category, lượng mở | Message và đúng entry copy control |
| Chỉ kiểm tra header relation thấy đúng | Item category thực tế có entry và routine nào? | Chi tiết item relation |
| Số invoice tăng sau thêm custom field | Cấp copy của custom field | Giá trị header đích và business scenario |
| Kết quả phụ thuộc thứ tự chọn nguồn | Logic có trạng thái tích lũy hoặc key không ổn định? | Thử cùng dữ kiện với thứ tự khác |
| Số invoice đúng nhưng tổng net đổi | Pricing type, pricing date và điều kiện giá | Pricing analysis và giá trị item |
| Tổng tiền đúng nhưng thiếu nguồn | Item mapping, lượng và trùng tham chiếu | Đối chiếu từng source item |
| Mô phỏng sau sửa vẫn ra kết quả cũ | Bản temporary có được tạo lại không? | Thời điểm mô phỏng và dữ liệu đầu vào |
| Invoice đã tạo nhưng không post FI | Trạng thái chuyển kế toán và lỗi giá trị/tài khoản | Accounting status và thông báo |
| Chỉ một tiêu chí custom bị mất | Logic có ghi đè giá trị trước đó không? | Thiết kế key và dữ liệu sau từng bước |
| Muốn gom nhưng khác payer | Tính đúng của nghĩa vụ thanh toán | Quyết định nghiệp vụ, không chỉ routine |

### 16.1. Tránh sửa triệu chứng

Nếu reference khác do cấu hình chọn số delivery, đổi customer master không giải quyết đường copy đó. Nếu individual billing đang bật, thêm logic xóa header field không giải quyết cách chạy. Nếu requirement loại item, xóa combination criteria không làm item tự đạt điều kiện.

Một giả thuyết sửa cần trả lời: “Thay đổi này tác động đúng giá trị hoặc điều kiện đã gây kết quả không mong muốn như thế nào?” Sau đó dùng mô phỏng có kiểm soát để kiểm chứng.

### 16.2. Không suy kết quả từ một cặp duy nhất

Ca cơ sở có I-A, I-B, I-C và I-D. So I-A/I-B chỉ phát hiện khác payment terms theo dữ kiện. Nó không giải thích toàn bộ I-C và I-D.

Hồ sơ cần đủ các cặp để bao phủ từng nhóm và từng giả thuyết. Khi có tiêu chí liên quan nhau, kiểm tra bảng tổng hợp header hiệu lực để biết còn nguyên nhân nào chưa xử lý.

## 17. Hồ sơ chức năng và bằng chứng nghiệm thu

### 17.1. Mẫu yêu cầu thay đổi

~~~text
Vấn đề cụ thể:
Các nguồn và item bị ảnh hưởng:
Kết quả hiện tại:
Kết quả mong đợi và cơ sở nghiệp vụ:
Phạm vi tổ chức, source type, target type, item category:
Cách chạy được dùng:
Khác biệt được split analysis xác nhận:
Nguồn hình thành từng field khác:
Copy control/routine/custom field liên quan:
Thay đổi dự kiến:
Ảnh hưởng giá, thuế, tham chiếu, output và kế toán:
Các ca phải giữ tách:
Các ca phải gom:
Bằng chứng trước/sau và người nghiệm thu:
~~~

Một yêu cầu “bỏ split” không chỉ rõ những ca phải giữ tách. Cần ghi các ngoại lệ ngay trong yêu cầu để tránh logic gom rộng ngoài phạm vi.

### 17.2. Bảng mapping nguồn–đích

| Source item | Lượng mở kỳ vọng | Target invoice/item | Lượng thực tế | Net kỳ vọng/thực tế | Kết luận |
| --- | ---: | --- | ---: | --- | --- |
| D1/10 | 10 EA | Ghi số thực tế | Ghi kết quả | 1.000.000 / kết quả VND | Đạt hoặc chênh |
| D2/10 | 20 EA | Ghi số thực tế | Ghi kết quả | 2.000.000 / kết quả VND | Đạt hoặc chênh |
| D3/10 | 15 EA | Ghi số thực tế | Ghi kết quả | 3.000.000 / kết quả VND | Đạt hoặc chênh |
| D4/10 | 10 EA | Ghi số thực tế | Ghi kết quả | 4.000.000 / kết quả VND | Đạt hoặc chênh |
| D5/10 | 20 EA | Ghi số thực tế | Ghi kết quả | 5.000.000 / kết quả VND | Đạt hoặc chênh |
| D6/10 | 30 EA | Ghi số thực tế | Ghi kết quả | 6.000.000 / kết quả VND | Đạt hoặc chênh |

Bảng trên là khung của nhánh cơ sở, không phải bằng chứng một lần tạo đã chạy. Với biến thể requirement, D3 cần được đánh dấu chưa tạo và giữ lý do riêng.

### 17.3. Tiêu chí hoàn tất của một lần kiểm thử

- Tập source item đúng và không bị thay đổi ngoài dự kiến.
- Mỗi item đủ điều kiện được mapping đúng với lượng và giá trị phù hợp.
- Mỗi item chưa được copy có lý do truy xuất được.
- Nhóm invoice khớp tiêu chí header hiệu lực và cách chạy.
- Giá, thuế và tổng tiền theo đúng quy tắc của ca.
- Tham chiếu order/delivery còn đủ để truy ngược.
- Trạng thái billing và document flow phù hợp.
- Chuyển FI và output được kiểm tra nếu nằm trong phạm vi nghiệm thu.
- Không có item hoặc nghĩa vụ bị billing trùng sau thao tác tạo lại.
- Kết quả mô phỏng và chứng từ thật được phân biệt rõ.

Số lượng invoice là một chỉ tiêu trong tập này. Nó không thay kiểm tra toàn vẹn giao dịch.

### 17.4. Phối hợp giữa các vai trò

| Vai trò | Trách nhiệm trọng tâm |
| --- | --- |
| Chủ quy trình billing | Chốt cách gom/tách và điều kiện nghiệp vụ |
| SD functional | Truy nguồn dữ liệu, copy control, item category và document flow |
| Pricing/tax functional | Đánh giá repricing, condition và tính thuế theo cấu hình |
| Chủ dữ liệu khách hàng | Xác minh partner, payment terms và dữ liệu chủ liên quan |
| Developer/extensibility | Triển khai logic đúng giao diện, key ổn định và phạm vi gọi |
| FI/AR | Kiểm tra reference/assignment, hạn thanh toán và chứng từ kế toán khi liên quan |
| Output/tích hợp | Kiểm tra khả năng biểu diễn các nguồn trên invoice và dữ liệu nhận sau |

Nếu một thay đổi làm mất reference được dùng để tự động đối soát thanh toán, nhóm FI/AR cần đánh giá ảnh hưởng. Nếu invoice gom có nhiều order nhưng form chỉ in một order, cần xử lý form/dữ liệu hiển thị cùng thiết kế, không che phần nguồn còn lại.

## 18. Ma trận kiểm thử đề xuất

Các ca dưới đây là tiêu chí thiết kế, chưa phải báo cáo thực thi trên SAP. Dùng môi trường thử phù hợp và giữ các nhánh độc lập.

| Mã | Điều kiện | Kết quả cần chứng minh |
| --- | --- | --- |
| T01 | Sáu delivery cơ sở cùng lần chạy | Bốn nhóm, net 21 triệu, gross 23,1 triệu VND |
| T02 | Chỉ D1/D2/D3, điều kiện cơ sở | Một invoice net 6 triệu VND |
| T03 | D1 và D4 | Tách theo Z30/Z45 trong ca |
| T04 | D1 và D5 | Tách theo payer P1/P2 |
| T05 | D1 và D6 | Tách theo shipping condition S01/S02 |
| T06 | Nhánh S loại ảnh hưởng shipping condition hợp lệ | Ba invoice; nhóm D1/D2/D3/D6 net 12 triệu |
| T07 | Nhánh R reference theo delivery | Sáu invoice, không mất/trùng item |
| T08 | Nhánh O thêm tiêu chí SO | Năm invoice, D1/D2 cùng SO1 |
| T09 | Individual billing bật | Sáu invoice dù dữ liệu có thể gom |
| T10 | Nhánh J hai lần tạo | Năm invoice lịch sử, đúng tập từng lần |
| T11 | D3 không đạt requirement | D3 chưa billing 3 triệu; năm nguồn còn lại net 18 triệu |
| T12 | Thiếu item relation thực tế | Lỗi được nhận diện đúng source type/item category |
| T13 | Ca P item project khác được dùng trên header | Một delivery tạo hai invoice theo PRJ-A/PRJ-B |
| T14 | Ca Q cùng order nhưng terms khác | Vẫn tách dù tiêu chí order bằng nhau |
| T15 | Thêm tiêu chí mới khi đã có criteria cũ | Không ghi đè hoặc làm mất quy tắc trước |
| T16 | Key có giá trị rỗng/độ dài giới hạn/ký tự đặc biệt | Kết quả ổn định và không va chạm theo thiết kế |
| T17 | Đổi thứ tự chọn cùng tập nguồn | Nhóm nghiệp vụ nhất quán nếu không có yêu cầu phụ thuộc thứ tự |
| T18 | Sửa nguồn sau khi đã tạo temporary document | Mô phỏng lại dùng dữ liệu mới, không lưu bản tạm cũ làm kiểm chứng |
| T19 | Thay grouping trong dữ liệu có scale/header condition | Kiểm tra số tiền theo quy tắc thật, không chỉ số invoice |
| T20 | Invoice đã tạo nhưng transfer FI lỗi | Phân loại riêng lỗi FI và split, giữ đầy đủ trạng thái |

Bổ sung ca hồi quy theo phạm vi entry dùng chung: credit/debit memo, loại billing khác, tổ chức khác, custom item category hoặc giao diện tạo billing nếu chúng cùng chịu ảnh hưởng. Không tự mở rộng thử vào các luồng không liên quan khi chưa có căn cứ.

## 19. Bài tập tự luyện

Làm phần đề trước khi đọc đáp án. Bài 1–13 dùng ca chính hoặc nhánh được chỉ rõ; các ca P, Q và N là tình huống độc lập.

1. Copying requirement, billing quantity, pricing type và data transfer trả lời bốn câu hỏi khác nhau như thế nào?

2. Một delivery nằm trong due list nhưng item không được tạo do requirement chưa đạt. Có phải đó là billing split không? Cần ghi bằng chứng gì?

3. Theo ca cơ sở, chia sáu delivery thành nhóm và nêu số invoice dự kiến.

4. Tính net, tax và gross của I-A. Vì sao D3 có thể cùng invoice với D1/D2 dù thuộc SO2 và vật tư khác?

5. Tính tổng net, tax và gross của sáu nguồn. Vì sao tổng tiền đúng vẫn chưa chứng minh đủ source item?

6. Chọn cặp split analysis để cô lập khác payment terms, khác payer và khác shipping condition trong dữ kiện.

7. Trong nhánh S, sau khi loại ảnh hưởng shipping condition theo logic hợp lệ, còn bao nhiêu invoice? Vì sao D4 và D5 vẫn không vào nhóm D1/D2/D3/D6?

8. Trong nhánh R, reference header là số từng delivery. D1/D2 cùng SO1, cùng payer và terms có gom được theo dữ kiện không? Số invoice dự kiến là bao nhiêu?

9. Trong nhánh O, thêm tiêu chí sales order. Liệt kê các nhóm và giải thích vì sao không phải sáu invoice.

10. Individual billing có thể tạo cùng số invoice với một split theo reference không? Làm sao phân biệt hai nguyên nhân?

11. Nhánh J billing D1/D2 trước, rồi D3/D4/D5/D6 sau. Tính số invoice lịch sử và giải thích vì sao không bằng nhánh cơ sở.

12. Nếu D3 không đạt requirement trong biến thể đã nêu, tính tổng net, tax, gross dự kiến của phần đã billing và net chưa billing.

13. Một người đã loại shipping condition nhưng kết quả vẫn sáu invoice vì reference còn theo delivery. Có thể kết luận logic shipping condition không chạy không?

14. Ca P có một delivery, hai item net 1 và 2 triệu VND với project PRJ-A/PRJ-B được đưa vào tiêu chí header. Có bao nhiêu invoice? Điều gây tách là gì?

15. Ca Q cùng SO-Q nhưng payment terms hiệu lực Z30/Z45. Thêm key SO-Q có đảm bảo một invoice không? Giải thích.

16. Một logic tạo key bằng nối không phân cách: order 12, contract 345 và order 123, contract 45. Chỉ ra rủi ro và đề xuất cách đặc tả tốt hơn.

17. Sau khi đổi cấu hình, người dùng lưu temporary billing document đã tạo trước thay đổi rồi kết luận cấu hình không tác dụng. Điều cần sửa trong cách kiểm thử là gì?

18. Nhánh O tạo đúng năm invoice nhưng net thành 21.300.000 thay 21.000.000 VND. Phải kiểm tra nhóm dữ liệu nào trước khi nghiệm thu?

19. Invoice đã tạo nhưng chưa post FI do lỗi account determination. Điều đó có chứng minh billing split sai không? Nêu hai luồng kiểm tra cần tách.

20. Chủ nghiệp vụ yêu cầu “mỗi khách một hóa đơn”. Hãy viết các thông tin cần làm rõ để yêu cầu đủ kiểm thử, bao gồm những trường hợp vẫn cần tách.

## 20. Đáp án và cách tự đối chiếu

1. Requirement trả lời có được copy không; billing quantity trả lời lượng cần billing; pricing type trả lời cách xử lý giá; data transfer trả lời dữ liệu được đưa vào đích như thế nào. Chúng phối hợp nhưng không thay thế chức năng của nhau.

2. Chưa phải hiện tượng item đều được tạo nhưng tách header. Cần lưu source item, trạng thái, lượng mở, requirement/entry thực tế và message; ghi rõ item chưa billing.

3. Bốn nhóm: D1/D2/D3; D4; D5; D6. Các khác biệt trong ca lần lượt liên quan terms, payer và shipping condition so với nhóm chuẩn.

4. I-A net 6.000.000, tax 600.000, gross 6.600.000 VND. SO và vật tư không được dùng làm tiêu chí bổ sung trong cơ sở; mọi giá trị header hiệu lực của ba nguồn tương thích.

5. Net 21.000.000, tax 2.100.000, gross 23.100.000 VND. Cần mapping từng item vì bỏ một nguồn và nhân đôi nguồn khác cùng giá trị có thể giữ tổng mà sai giao dịch.

6. I-A/I-B cho terms, I-A/I-C cho payer, I-A/I-D cho shipping condition. Nếu hệ thống thật còn field khác, phải ghi đủ chứ không giữ một nguyên nhân mẫu.

7. Ba invoice. Nhóm D1/D2/D3/D6 net 12.000.000; D4 net 4.000.000 vẫn khác Z45; D5 net 5.000.000 vẫn khác payer P2.

8. Theo nhánh R, D1/D2 vẫn tách vì reference header D1 và D2 khác. Dự kiến sáu invoice cho sáu nguồn.

9. Năm nhóm: D1/D2 của SO1; D3 của SO2; D4 của SO3; D5 của SO4; D6 của SO5. D1/D2 cùng order và các tiêu chí khác tương thích nên không bắt buộc tách riêng.

10. Có. Cả hai có thể cho sáu invoice trong ca nhưng cơ chế khác nhau. Xem tham số app/job và ngữ cảnh tạo, cùng split analysis và giá trị reference đích, để xác định nguyên nhân thực.

11. Lần 1 một invoice D1/D2; lần 2 bốn invoice D3, D4, D5, D6; tổng lịch sử năm. D3 không được gom vào invoice đã lưu của lần trước chỉ vì dữ liệu tương thích.

12. Phần đã billing net 18.000.000, tax 1.800.000, gross 19.800.000 VND. D3 net 3.000.000 chưa billing. Cần giữ lý do không copy và không đánh dấu D3 hoàn tất.

13. Không. Reference riêng vẫn đủ tạo sáu nhóm. Kiểm tra field shipping condition hiệu lực và các khác biệt còn lại trước khi đánh giá logic.

14. Hai invoice theo project trong dữ kiện. Nguyên nhân là PRJ-A và PRJ-B trở thành tiêu chí header khác nhau, không phải chỉ do vật tư khác.

15. Không. Key order giống nhau nhưng terms còn khác và split-relevant theo ca. Tiêu chí bổ sung không xóa điều kiện header khác.

16. Hai cặp tạo cùng chuỗi 12345, gây va chạm và gom sai. Đặc tả thành phần rõ như O=12|C=345 và O=123|C=45, đồng thời kiểm tra độ dài, ký tự phân cách và cách giữ criteria đã có trong giao diện thực tế.

17. Tái tạo hoặc mô phỏng lại theo quy trình ứng dụng để sử dụng dữ liệu/cấu hình mới. Bản temporary cũ không phải bằng chứng kiểm thử thay đổi mới.

18. Xem pricing type, pricing date, quantity basis, condition/scale/header charge, thuế và routine tác động giá. Cần giải thích 300.000 VND chênh, không nghiệm thu chỉ vì đúng năm nhóm.

19. Không tự chứng minh. Một luồng kiểm tra việc tạo và nhóm billing bằng dữ liệu/copy control; luồng kia kiểm tra transfer FI, account determination và chứng từ kế toán. Cả hai có thể cùng tồn tại trong một hồ sơ nhưng phải nêu rõ kết quả từng phần.

20. Làm rõ customer role, tổ chức, target billing type, tiền tệ, ngày/kỳ gom, terms, reference, tập nguồn và cách chạy; nêu điều kiện theo order/dự án nếu có; xác định ca payer/terms hoặc thuộc tính bắt buộc khác vẫn tách; giữ lượng, giá trị và tham chiếu đủ; bổ sung kỳ vọng output và FI nếu trong phạm vi.

## 21. Tài liệu tham khảo

Các nguồn mô tả theo sản phẩm và release của trang tài liệu. Khi triển khai, dùng đúng cơ chế cấu hình và extensibility của môi trường; không chuyển nguyên số routine hoặc ví dụ thuộc self-billing/subscription sang quy trình khác.

1. [SAP Help — Copying Control](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/dc6fb6535fe6b74ce10000000a174cb4.html).
2. [SAP Help — Copy Control Mechanism in Sales and Distribution](https://help.sap.com/docs/SUPPORT_CONTENT/abap/3353525998.html?q=Output+Options+for+Field+Contents+Smartforms).
3. [SAP Learning — Billing the Customer in Third-Party Order Processing](https://learning.sap.com/courses/configuring-cross-application-processes-in-sap-s-4hana-sales-and-procurement/billing-the-customer-in-third-party-order-processing_bc5dda8c-5cc9-4b21-983a-0adfb94227f9).
4. [SAP Learning — Introducing the Condition Technique](https://learning.sap.com/courses/configuring-pricing-in-sap-s-4hana-sales/introducing-the-condition-technique_dce0f313-dee6-470e-8851-3f1773cb5d45).
5. [SAP Help — Billing Document Split and Convergence](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/e8ff2732c8bd412a9d52f5b64e75a8f9.html?locale=en-US&q=billing+split&state=PRODUCTION&version=2608.500).
6. [SAP Help — Split Analysis](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/07e8f92c62dd47458ca446d3e6818ffd.html?locale=en-us).
7. [SAP Help — Performing a Split Analysis](https://help.sap.com/docs/SAP_S4HANA_ONPREMISE/7b24a64d9d0941bda1afa753263d9e39/f41dc55398dd1f4be10000000a174cb4.html).
8. [SAP Help — Create Billing Documents](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/7dc3125477a98c24e10000000a4450e5.html?locale=en-US).
9. [SAP Help — Billing Analysis](https://help.sap.com/docs/SAP_ERP/04ed152d92884a6da49c778a13aecb21/fba6c6535e601e4be10000000a174cb4.html).
10. [SAP Help — How to Prevent or Force a Billing Document Split](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/329e4484e21f4e71b4c74f9e21edb813.html?locale=en-US&q=billing+split&state=PRODUCTION&version=2608.500).
