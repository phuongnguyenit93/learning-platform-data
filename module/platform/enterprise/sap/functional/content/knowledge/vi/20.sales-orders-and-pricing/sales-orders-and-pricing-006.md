# Thiết lập incompletion, block và các điều kiện cho phép xử lý tiếp

## 1. Xác định đúng bước đang bị dừng

Một sales order lưu được chưa chắc được tạo delivery. Có delivery chưa chắc được post goods issue (PGI). Có billing document chưa chắc đã có journal entry tại FI. Ngược lại, một dòng còn trong incompletion log không nhất thiết chặn mọi bước tiếp theo.

Nhiệm vụ của SAP Functional là xác định:

- Dữ liệu nào còn thiếu hoặc chưa hợp lệ.
- Control nào đang giữ giao dịch.
- Control nằm ở header, item, schedule line hay chứng từ tiếp theo.
- Chính xác bước nào bị ảnh hưởng.
- Điều kiện và người có quyền xác nhận để xử lý tiếp.
- Bằng chứng sau khi bổ sung dữ liệu hoặc release control.

Đầu ra không phải chỉ là “gỡ block”. Cần một ma trận giải thích được **tại sao được phép hoặc chưa được phép thực hiện một bước cụ thể**.

Bài thuộc chương “Đơn bán và giá bán”, tập trung sales document, delivery và billing trong SAP S/4HANA. Không thay thế cấu hình Credit Management, Trade Compliance, warehouse hoặc FI đầy đủ. Các miền đó được đưa vào như các control độc lập cần kiểm tra khi liên quan.

Sau bài, người học có thể:

1. Phân biệt incompletion, validation error, manual block, credit block và approval.
2. Thiết kế yêu cầu dữ liệu theo đúng cấp và bước xử lý.
3. Giải thích quan hệ field → status group → incompletion procedure → assignment.
4. Kiểm tra hiệu lực delivery/billing blocks theo đối tượng và cấu hình.
5. Xác định điều kiện tạo delivery, PGI, billing và FI riêng.
6. Lập ca kiểm thử âm/dương, kiểm tra nhiều control cùng tồn tại và bàn giao xử lý.

Các mã Z, giá trị, thời điểm và vai trò trong bài là dữ kiện đào tạo độc lập. Chúng không tự tồn tại ở hệ thống thật và không phải yêu cầu thay production configuration.

## 2. Incompletion, block và validation là những cơ chế khác nhau

### 2.1. Incompletion: dữ liệu cần cho một mục đích chưa đủ

Incompletion kiểm tra tính đầy đủ theo quy tắc được cấu hình và tạo log/status tương ứng. Một field có thể cần cho billing nhưng chưa cần cho delivery. Vì thế “complete” phải đi kèm đối tượng và bước.

SAP mô tả các loại incompleteness như general, delivery, billing, price, goods movements, picking/putaway và packing. Chúng cho phép biểu diễn mức độ sẵn sàng theo từng hoạt động. [SAP — Understanding the Main Concepts of Incompleteness](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition-sales-configuration/understanding-the-main-concepts-of-incompleteness_a533af33-a6e6-444e-8a6c-ca1eca40ad6e)

Ví dụ trong một cấu hình được thiết kế như vậy: thiếu payment terms làm order chưa đủ cho billing nhưng vẫn đủ dữ liệu giao hàng. Không biến ví dụ này thành quy tắc cố định rằng payment terms luôn chỉ ảnh hưởng billing ở mọi doanh nghiệp.

### 2.2. Block: chủ đích chưa cho thực hiện hành động

Block có thể được đặt để chờ kiểm tra thương mại, chất lượng, chứng từ giao, tín dụng hoặc phê duyệt. Dữ liệu có thể đầy đủ nhưng block vẫn còn hợp lệ.

Ví dụ:
- Hàng tặng phải được người phụ trách duyệt trước khi giao.
- Một item đang tranh luận về giá nên tạm chưa billing.
- Chưa có xác nhận điều kiện giao nên hold một schedule line.
- Credit check không được chấp thuận, cần quyết định của credit controller.

Bổ sung field thiếu không tự chứng minh block được phép xóa. Ngược lại, xóa block không tự bổ sung dữ liệu.

### 2.3. Validation: nội dung phải đúng, không chỉ có giá trị

Một field có chuỗi “TBD” có thể vượt một kiểm tra đơn giản về blank, nhưng chưa phải thông tin hợp lệ. Incompletion không nên bị dùng như cam kết rằng mọi nội dung đã đúng pháp lý hoặc thương mại.

Cần phân biệt:
- Field bắt buộc trên giao diện.
- Incompletion rule theo document/process.
- Validation về giá trị, tổ hợp hoặc quyền.
- Master-data/defaulting/determination.
- Approval hoặc compliance check.

Một lỗi sold-to không tồn tại, currency không được phép hoặc tổ hợp tổ chức sai có thể bị validation chặn trước cả khi tạo được document. Không gọi mọi error message là incompletion.

### 2.4. Bảng phân loại nhanh

| Hiện tượng | Cơ chế cần kiểm tra | Hành động đúng hướng |
|---|---|---|
| Field nằm trong incompletion log | Procedure, field và status group | Bổ sung nguồn dữ liệu đúng; kiểm status sau lưu |
| Field có giá trị nhưng không hợp lệ | Validation/master/determination | Sửa giá trị hoặc nguồn theo quy trình |
| Delivery block có reason | Block ở đúng cấp và hiệu lực | Xác minh lý do, approval và quyền release |
| Credit status chưa approved | Credit Management/decision | Chuyển đúng người kiểm tra/release/recheck |
| Approval đang chờ | Workflow/approval reason | Hoàn tất quyết định hoặc rework theo workflow |
| Confirmed quantity bằng 0 | Supply/ATP và control có liên quan | Kiểm quantity/date/check, không tự gọi là block |
| Billing đã có, FI chưa có | Posting status/interface/account determination | Kiểm giai đoạn FI, không quay lại xóa order block tùy ý |

## 3. “Lưu được” và “xử lý tiếp được” cần kiểm thử riêng

### 3.1. Không có một chính sách save áp dụng mọi loại chứng từ

Hệ thống có thể cho lưu một document incomplete để bộ phận khác bổ sung, hoặc không cho lưu trong loại chứng từ/kênh đó. Hành vi phụ thuộc setting, validation, document type và cách tạo.

Không khẳng định incompletion luôn là warning và luôn save được. Cũng không coi thông báo warning là bằng chứng chắc chắn giao dịch đã được commit. Kiểm document number, response và việc đọc lại.

Nếu tạo qua API/BAPI/import, cần kiểm response/messages, target ID và trạng thái thực. UI có thể có dialog cho người dùng, trong khi interface không xử lý tương tác như vậy. SAP có ghi nhận tình huống incomplete documents không lưu được qua một số SD interfaces theo setting/phiên bản tương ứng; phải xác minh giao diện thực tế. [SAP — Incomplete Sales Documents via BAPI](https://userapps.support.sap.com/sap/support/knowledge/en/3559999)

### 3.2. Chuỗi xử lý có nhiều cửa kiểm tra

```mermaid
flowchart LR
    A["Nhập / nhận sales document"] --> B["Validation và lưu"]
    B --> C["Sẵn sàng tạo delivery"]
    C --> D["Delivery: picking / packing / PGI"]
    D --> E["Sẵn sàng tạo billing"]
    E --> F["Billing sẵn sàng post FI"]
    F --> G["Journal entry và công nợ"]
    B --> H["Luồng order-related billing<br/>khi item được thiết kế như vậy"]
    H --> E
```

Sơ đồ là mô hình học tập. Một số quy trình có bước khác hoặc không đi qua goods delivery, như service, credit request hoặc billing plan. Luôn dùng document flow thực.

### 3.3. Các câu hỏi cần tách trong báo cáo

| Câu hỏi | Bằng chứng |
|---|---|
| Document đã lưu chưa? | ID, timestamp, readback/response |
| Dữ liệu đủ cho delivery chưa? | Delivery incompletion và prerequisites |
| Có block hiệu lực cho delivery không? | Header/item/schedule controls, credit/compliance/approval |
| Có quantity đến hạn và còn mở không? | Schedule dates, confirmed/due/open quantities |
| Delivery đã có chưa? | Follow-on ID và status |
| PGI được phép/đã thực hiện chưa? | Delivery completeness, warehouse status, material document |
| Billing được phép/đã tạo chưa? | Billing relevance, source/status/date/block/log |
| FI đã post chưa? | Billing posting status và accounting document |

“Ready” là điều kiện cho phép thử/thực hiện bước, không phải bằng chứng bước đã thành công. “Đã release” cũng chưa là “đã giao”, “đã bill” hoặc “đã thu tiền”.

## 4. Thiết kế incompletion từ yêu cầu nghiệp vụ

### 4.1. Bắt đầu bằng ma trận field–bước

Trước configuration, viết yêu cầu bằng ngôn ngữ nghiệp vụ:

| Field/thông tin | Vì sao cần | Cấp dữ liệu | Bước cần dừng nếu thiếu | Ai cung cấp |
|---|---|---|---|---|
| Customer reference | Theo dõi trao đổi khách | Header trong ca | Chỉ nhắc bổ sung, không chặn delivery/billing trong chính sách ca | Sales |
| Điều khoản thanh toán | Lập billing theo thỏa thuận | Header hoặc item đúng thiết kế | Billing | Sales/FI owner |
| Địa điểm giao theo điều khoản | Xác nhận nơi giao của item | Item trong ca | Delivery của phần liên quan | Sales/logistics |
| Thông tin chứng từ kho cần cho xuất | Thực hiện goods movement | Delivery trong ca | PGI | Warehouse/logistics |
| Nội dung kiểm tra riêng sản phẩm | Theo quy trình chất lượng | Đúng object/feature | Theo thiết kế được phê duyệt | Quality/product owner |

Bảng là yêu cầu đào tạo, chưa chứng minh mọi field được cung cấp cho incompletion configuration của edition đang dùng. Phải kiểm supported fields và semantics thực.

Không chọn một field chỉ vì dễ thấy trên màn hình. Cùng description có thể tồn tại ở header và item với quan hệ đề xuất/kế thừa. Kiểm dữ liệu thực được dùng ở bước tiếp theo.

### 4.2. Procedure, status group và assignment

```text
Đối tượng nghiệp vụ
  → xác định procedure được gán đúng cấp
  → kiểm các fields của procedure
  → field thiếu sinh incompletion theo logic được hỗ trợ
  → status group của field xác định các trạng thái liên quan
  → bước tiếp theo kiểm status và prerequisites tương ứng
```

Trong mô hình cấu hình:
- **Procedure** tập hợp những fields cần kiểm.
- **Status group** liên kết tình trạng thiếu với các loại trạng thái/bước xử lý.
- **Assignment** quyết định procedure áp dụng cho object nào.
- **Log** cho người xử lý thấy trường/đối tượng còn thiếu.
- **Actual status/message** cho biết kết quả tại giao dịch.

Status group khác user status profile hoặc workflow approval status. Không dùng tên “status” chung để thay các cơ chế này.

### 4.3. Đúng cấp trước khi đúng mã

Các assignments cần khảo sát theo phạm vi:
- Sales header: thường gắn với sales document type.
- Sales item: gắn với item category.
- Sales schedule line: gắn với schedule line category.
- Partner/text và các đối tượng liên quan: theo chức năng hỗ trợ.
- Delivery header/item: các procedures ở delivery, không chỉ procedure của order.

Một procedure tạo cho sales item không được gán thay procedure sales header. SAP có hướng dẫn về lỗi gán item procedure vào sales document type; correction là dùng đúng object assignment. [SAP — Assigning an Incompleteness Procedure to the Correct Object](https://userapps.support.sap.com/sap/support/knowledge/en/2685830)

Đừng sao chép mã procedure có cùng số từ nhóm khác rồi coi chúng cùng ý nghĩa. Giữ group/object, code và version.

### 4.4. Field, screen navigation và warning

Với mỗi field, xác minh:
- Field/table/structure được hỗ trợ trong context.
- Cấp header/item/schedule thực.
- Cách hệ thống xác định “thiếu”.
- Status group và ảnh hưởng mong đợi.
- Warning/dialog behavior khi được chức năng hỗ trợ.
- Navigation về nơi người dùng nhập/điều chỉnh.
- Giá trị gốc lấy từ master, source interface hay người dùng.
- Quyền nhập và khả năng field xuất hiện ở app đang dùng.

Warning không thay status group và không tự quyết toàn bộ save behavior. Nếu log dẫn tới một màn hình người dùng không có field/quyền, cần thiết kế đường hoàn tất phù hợp.

Không gắn một field không được hỗ trợ vào cấu hình bằng cách sửa trực tiếp bảng. Nếu cần custom validation/extension, xác định released capability đúng edition và kiểm thử riêng.

### 4.5. Đầy đủ không đồng nghĩa “đúng giá trị”

Trong phép kiểm tra đơn giản, nonblank có thể chỉ chứng minh có dữ liệu. Các trường hợp cần chất lượng nội dung:
- Payment term code tồn tại nhưng khác thỏa thuận.
- Địa chỉ là địa chỉ cũ.
- Customer reference lặp hoặc không phải reference thật.
- Pricing có amount nhưng dùng sai đơn vị hoặc record.
- Một checkbox “approved” do người không có thẩm quyền nhập.

Muốn chặn nội dung sai cần cơ chế validation/approval/master governance phù hợp. Đừng bắt người dùng nhập “N/A” để đóng log khi giá trị chưa được xác nhận.

### 4.6. Cấu hình qua công cụ đúng môi trường

On-premise/private edition có thể dùng IMG và các transactions/configuration views phù hợp; Public Cloud dùng configuration environment như CBC hoặc Implementation Activities theo landscape. Tên và khả năng thay đổi khác nhau theo release.

Mô tả bài theo chức năng, không yêu cầu transaction GUI phải có ở mọi tenant. Chỉ cấu hình trong môi trường/quyền được giao; việc học bằng ma trận và evidence không yêu cầu đổi production.

Trước thay đổi, ghi requirement, scope, procedure/status group/assignment hiện có, impact và test cases. Sau thay đổi, lưu version/transport hoặc artifact tương ứng và kiểm lại một ca hợp lệ không nên bị chặn.


## 5. Delivery block và billing block: kiểm tra cả reason lẫn hiệu lực

### 5.1. Ghi rõ block nằm ở đâu

Một block cần ít nhất năm thuộc tính:

```text
Object: sales order / item / schedule / delivery / billing
Level: header / item / schedule line / billing plan date
Reason code và description
Nguồn đặt: default / master / manual / workflow / feature khác
Bước bị ảnh hưởng và điều kiện release
```

Không chỉ ghi “order blocked”. Hai schedule lines của cùng một item có thể khác block; header có thể trống nhưng một item vẫn billing blocked.

### 5.2. Header delivery block phải có hiệu lực với delivery type

Trong cơ chế chuẩn được SAP mô tả, header delivery block cần assignment với delivery type tương ứng. Schedule-line delivery block có hiệu lực ở cấp schedule dù không có assignment header đó.

Vì vậy, thấy code ở header chưa đủ chứng minh mọi delivery type bị chặn; phải kiểm assignment và loại đích. [SAP — Blocking Sales Orders](https://help.sap.com/docs/SAP_ERP/78e0627c34ef43879d72718e21ea517b/0865b65334e6b54ce10000000a174cb4.html)

Một test âm nên cố tạo đúng delivery type dự kiến trong môi trường học và kiểm message/log. Nếu vẫn tạo được, đó là dấu hiệu kiểm soát cần điều tra, không phải lý do báo “code block không quan trọng”.

Nếu block chỉ nằm trên một schedule line, đừng xóa cả header hoặc mọi dòng. Xác minh phần quantity nào được hold, phần nào không và chính sách partial delivery.

### 5.3. Delivery block có thể ảnh hưởng confirmations tùy reason/config

Một số delivery blocking reasons có thể chặn hoặc trì hoãn confirmation. Một số khác chỉ giữ giao hàng mà không xóa quantity đã xác nhận.

Khi release loại block có confirmation control, có thể cần hoặc có hành vi kiểm tra availability lại theo chức năng. Không đảm bảo quantity cũ vẫn còn, vì supply/demand đã thay đổi. SAP có hướng dẫn riêng về delivery block kèm confirmation block và việc kiểm lại availability khi bỏ nó. [SAP — Setting a Delivery Block](https://help.sap.com/docs/help/7c970ac43a804ff8a58625379ad0bd4c/507bbb53707db44ce10000000a174cb4.html)

Do đó, sau release phải kiểm:
- Confirmed quantity/date hiện tại.
- Block đã hết ở đúng dòng chưa.
- Nhu cầu và trạng thái giao còn mở.
- Có control khác vừa được xác định lại không.
- Due-list selection có phù hợp không.

Không nhập tay confirmed quantity để giả lập kết quả ATP khi không có cơ sở nghiệp vụ/quyền.

### 5.4. Billing block phải được kiểm với billing type

Billing block ở sales document có thể nằm header hoặc item theo chức năng. Hiệu lực còn cần kiểm cấu hình áp cho billing type đang dùng.

SAP có tài liệu về trường hợp code được chọn trong order nhưng billing vẫn được tạo vì assignment block–billing type chưa đúng. Không kết luận chỉ từ field có giá trị. [SAP — Sales Order Can Be Billed Despite a Billing Block](https://help.sap.com/docs/SUPPORT_CONTENT/sd/3362915249.html?locale=en-US)

Test theo đúng loại billing cần kiểm soát. Không đổi sang loại khác để vượt block. Pro forma hoặc chứng từ không accounting-relevant có mục đích khác; sự tồn tại của nó không chứng minh commercial invoice hoặc AR đã được phép.

### 5.5. Source và automatic reapplication

Blocks có thể được:
- Đề xuất từ sales document type hoặc schedule category.
- Đề xuất từ customer/master data theo chức năng.
- Đặt bằng tay do người có quyền.
- Đặt hoặc quản lý bởi approval, down payment, compliance hoặc logic tích hợp.
- Sao chép hay xác định lại khi document được tạo/thay đổi theo thiết kế.

Nếu xóa rồi block xuất hiện lại, kiểm nguồn và trigger. Đừng lặp thao tác xóa hàng loạt. Có thể hệ thống đang giữ đúng rule, hoặc một integration/extension đang ghi lại trạng thái.

### 5.6. Billing plan và down payment là control riêng khi có

Một billing plan date có thể có billing block; down-payment processing có thể điều khiển delivery block theo trạng thái thanh toán và các jobs/features tương ứng.

Không giả định xóa billing plan hoặc đổi item/schedule category sẽ tự bỏ block. SAP nêu các hành vi riêng của billing-plan controls, kể cả priority khi schedule category cũng có delivery block. [SAP — Billing Plan Functions](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/b46fb6535fe6b74ce10000000a174cb4.html)

Nếu không dùng billing plan/down payment, ghi ngoài scope. Không đưa mọi block vào một trường header để che các đối tượng quản lý riêng.

## 6. Những control không được thay bằng việc xóa block trên order

### 6.1. Credit block

Credit status cần được đọc theo SAP Credit Management và thiết kế của hệ thống. Header delivery block trống không chứng minh credit được chấp thuận. Tăng credit limit hoặc thay master cũng chưa chắc làm một quyết định/document status đang tồn tại tự đổi.

Khi dùng documented credit decision, dùng quy trình và vai trò credit controller phù hợp. SAP mô tả chức năng kiểm tra/release/reject trong Manage Documented Credit Decisions cho môi trường được hỗ trợ. [SAP — Releasing Credit-Blocked Documents](https://userapps.support.sap.com/sap/support/knowledge/en/3449933)

Không xóa một delivery reason để thay quyết định tín dụng. Cũng không giả định một lần release bảo đảm mọi recheck tương lai đều pass: quantity/value/date và trigger có thể đổi. Lưu decision ID, phạm vi, người duyệt và actual credit status sau xử lý.

### 6.2. Approval workflow

Approval là một vòng đời riêng. Document có thể đủ dữ liệu nhưng đang chờ người duyệt, bị khóa sửa hoặc không được follow-on theo workflow.

Cần xác minh approval reason, workflow instance, processors, status và đường rework/withdrawal. Một approval reason được xác định nhưng không có workflow/approver khớp có thể làm document bị giữ mà không ai nhận. SAP mô tả yêu cầu đồng bộ cấu hình reason, logic và active workflow. [SAP — Setting Up Sales Document Approval Workflows](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/709aae2194ab45cd9867515282da7351.html)

Không đổi amount xuống dưới ngưỡng để né approval. Nếu dữ liệu cần sửa, dùng rework/withdraw theo chức năng và thẩm quyền, rồi đánh giá việc gửi duyệt lại.

### 6.3. Trade compliance, product và customer status

Một document có thể bị hạn chế bởi product marketability, trade compliance, customer/product blocks hoặc các checks khác. Không quy mọi lỗi giao hàng thành incompletion.

Chỉ đội/bộ phận có trách nhiệm xử lý miền đó mới quyết định cách xác nhận hợp lệ. Bài yêu cầu nhận diện đối tượng/status và evidence, không hướng dẫn bỏ qua compliance rule.

### 6.4. Rejection khác temporary hold

Reason for rejection thể hiện không tiếp tục thực hiện item theo quy trình tương ứng. Nó không phải code “tạm chờ” để làm worklist hết đỏ.

Nếu mục đích là tiếp tục sau kiểm tra, dùng control phù hợp. Nếu khách hủy hoặc từ chối item, xử lý rejection theo quyền và đánh giá follow-on documents. Các hạn chế thay/xóa rejection phụ thuộc loại quy trình và việc đã có procurement/delivery/billing.

Không dùng reject để đóng một order đã có lỗi FI rồi coi là correction. Cũng không xóa rejection để mở lại khi chain follow-on chưa được đánh giá.

### 6.5. Billing block khác posting block và output issue

| Control/vấn đề | Thời điểm | Điều cần chứng minh |
|---|---|---|
| Billing block ở source | Trước tạo billing theo scope | Được phép tạo billing type phù hợp chưa? |
| Incomplete billing document | Billing đã có nhưng dữ liệu chưa đủ | Những fields/pricing nào cần hoàn tất? |
| Posting block hoặc FI interface error | Billing chưa post FI | Journal entry có hay chưa, vì sao? |
| Output chưa gửi | Chứng từ có thể đã tạo/post | Output status, recipient/channel và quyền gửi |
| FI payment/collection status | Sau AR posting | Không đồng nhất với billing readiness |

Một invoice PDF hoặc billing number không tự chứng minh AR đã post. Tài liệu SAP phân biệt “To be posted”, “Incomplete” và các lý do chưa tạo journal entry như posting block, pricing/account determination hoặc authorization error. [SAP — Manage Billing Documents](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/d2185b549a8c8e4ce10000000a4450e5.html?locale=en-US)

## 7. Điều kiện cho phép xử lý tiếp

### 7.1. Mô hình quyết định theo một hành động

```text
Cho phép thử/thực hiện hành động S khi:
  giao dịch thuộc phạm vi hợp lệ cho S
  VÀ dữ liệu cần cho S đã đầy đủ/hợp lệ
  VÀ các block/approval/check có hiệu lực cho S đã được giải quyết
  VÀ quantity/date/status và chứng từ nguồn đáp ứng
  VÀ copy/control/integration và quyền phù hợp
```

Đây là checklist suy luận, không phải một expression chuẩn của SAP. Một số prerequisites được kiểm tại các thời điểm khác nhau. Phải xem log của hành động thực.

### 7.2. Tạo delivery

Kiểm tra tối thiểu trong sell-from-stock:
- Item/schedule category có delivery relevance đúng.
- Plant/shipping data và loại delivery phù hợp.
- Quantity còn mở, có thể giao và đến hạn theo selection/scheduling.
- Incompletion ảnh hưởng delivery đã được xử lý.
- Header/item/schedule block có hiệu lực và checks độc lập đã đạt.
- Material/customer status và policies giao từng phần phù hợp.
- Chưa có follow-on làm phần quantity đó không còn due.
- Quyền và copy control cho phép.

SAP nêu prerequisites ở header và item/schedule, gồm block, due scheduling, completeness và material availability/status. [SAP — Prerequisites for Processing Deliveries](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c7894a248ca14f74aca67f97528e5ad7/571bbf53d25ab64ce10000000a174cb4.html)

Không nhầm requested date với mọi ngày dùng trong delivery due selection. Không đổi date để che supply chưa có hoặc chưa được khách chấp thuận.

### 7.3. Picking, packing và PGI

Delivery đã tạo có completeness và statuses riêng. Có thể order complete nhưng delivery còn thiếu batch/serial/warehouse hoặc dữ liệu khác được yêu cầu theo quy trình.

Kiểm tra:
- Picking/packing và warehouse execution khi applicable.
- Delivery incompletion theo chức năng.
- Stock và inventory prerequisites.
- Trade/credit/shipping holds ở delivery nếu có.
- Movement, posting date/period và authorization.
- Material document/accounting impact sau PGI theo thiết kế.

SAP mô tả incompletion ở delivery có thể kiểm soát picking, packing, goods issue và billing. Đừng chỉ xem log order rồi bỏ qua delivery. [SAP — Incomplete Deliveries](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c7894a248ca14f74aca67f97528e5ad7/d61abf53d25ab64ce10000000a174cb4.html)

### 7.4. Tạo billing

Kiểm tra đúng nguồn:
- Delivery-related, order-related hoặc billing plan theo item.
- Billing-relevant quantity/value và trạng thái nguồn.
- Date/selection và copy control.
- Billing incompletion, pricing/tax/partners cần thiết.
- Header/item/plan-date billing block có hiệu lực.
- Approval/checks riêng của quy trình.
- Chưa bill phần đó hoặc cancellation/correction được xử lý đúng.

Không yêu cầu một service order-related phải có PGI stock nếu thiết kế không có. Ngược lại, không billing goods trước khi đáp ứng prerequisites delivery-related chỉ vì source có net value.

### 7.5. Post FI và xác nhận công nợ

Sau billing, kiểm posting status và accounting document. Không bỏ qua lỗi account determination, pricing, period hoặc authorization chỉ vì billing block source đã trống.

Với commercial invoice accounting-relevant của bài, điều kiện chốt gồm journal entry đúng source, company/currency/amount và không bị reversal ngoài dự kiến. Một status tổng quát “Completed” cần đọc theo loại document: pro forma có thể complete mà không cần FI.

Hạch toán AR chưa đồng nghĩa đã thu tiền. Cash receipt/clearing là bước khác, ngoài phép tính readiness ban đầu.


## 8. Đặc tả đào tạo cho incompletion và blocks

### 8.1. Phạm vi chung

Các bảng sau là **yêu cầu và cấu hình giả lập**, không phải code chuẩn có sẵn:

- System S4-TRAIN, company CL10, sales area S100/D10/00.
- Sales document type ZOR; delivery type ZLF; commercial billing type ZIV.
- Customer C100; plant PL10 cho hàng vật lý.
- Currency VND; không tax, freight, FX, discount hoặc rounding trong phép tính.
- ZOR cho lưu incomplete document trong các trường hợp đã mô tả; hard validations nền tảng đều đạt.
- Chỉ những controls nêu ở ca được coi là chưa đạt. Prerequisites khác được giả định đã có.
- Goods items dùng delivery-related billing, cần PGI theo thiết kế ca.
- Service item dùng order-related billing, acceptance và ngày billing của nó đã đạt.
- Partial delivery và billing theo các phần hợp lệ được phép trong ca.
- Không có billing plan, down payment, BOM hoặc third-party procurement ở ca chính.
- Các bước “release” trong lời giải giả định có approval/quyền tương ứng; bài không tự cấp quyền thao tác thật.

### 8.2. Status groups theo nghĩa nghiệp vụ của bài

| Mã giả lập | Khi field thiếu | Delivery readiness | Billing readiness |
|---|---|---|---|
| ZG | General incomplete, cần follow-up dữ liệu | Không bị chặn bởi riêng field này | Không bị chặn bởi riêng field này |
| ZD | General và delivery incomplete | Chặn phần/object liên quan | Không tạo thêm billing block riêng từ field này; vẫn có prerequisites nguồn |
| ZB | General và billing incomplete | Không bị chặn bởi riêng field này | Chặn phần/object liên quan |
| ZDB | General, delivery và billing incomplete | Chặn | Chặn |

“Không bị chặn bởi riêng field” không có nghĩa được phép bỏ qua mọi control khác. Những mã ZG/ZD/ZB/ZDB chỉ là nhãn phân tích của bộ bài; không sao chép chúng vào SAP rồi mặc định có cùng flags.

Group chỉ thể hiện cách bài phân loại dữ liệu. Việc một field thiếu ở header ảnh hưởng phạm vi nào và partial processing ra sao cần kiểm thử actual document/edition.

### 8.3. Procedures và assignments giả lập

| Procedure | Object | Field/thông tin của ca | Group |
|---|---|---|---|
| ZH | Sales header của ZOR | Customer reference | ZG |
| ZH | Sales header của ZOR | Payment terms | ZB |
| ZI | Goods item category ZSTD | Incoterms location dùng cho giao item | ZD |
| ZS | Schedule category ZP | Các fields ngày/lượng mà ca yêu cầu | ZD |
| ZDH | Delivery header ZLF | Thông tin xuất kho đã được xác định theo policy ca | Goods-movement incompletion trong ca |
| ZDI | Delivery item category phù hợp | Dữ liệu kho cần cho PGI trong ca | Goods-movement incompletion trong ca |

ZSRV service item không bị yêu cầu Incoterms location của goods item trong đặc tả. Không tạo validation bắt service phải có dữ liệu giao stock chỉ để mọi dòng giống nhau.

Các fields của ZDH/ZDI được mô tả bằng nghĩa nghiệp vụ. Khi triển khai, configuration owner phải xác minh field/structure và chức năng supported của quy trình kho; không tự đặt một technical field không có bằng chứng.

### 8.4. Block reasons và hiệu lực của ca

| Mã giả lập | Đặt ở | Ý nghĩa | Hiệu lực được quy định |
|---|---|---|---|
| D1 | Header sales order | Chờ xác nhận thương mại trước giao | Được assign cho ZLF, chặn tạo goods delivery |
| D2 | Một schedule line | Chờ duyệt giao phần quantity này | Chặn phần schedule đó; không chặn confirmation trong ca |
| B1 | Service item | Chờ duyệt billing dịch vụ | Được assign cho ZIV; chặn billing item30 |
| P1 | Billing document | Hold chuyển accounting trong ca | Billing có thể đã tồn tại nhưng chưa post FI |
| Credit hold | Đối tượng credit decision/status | Chưa được credit controller chấp thuận | Chặn goods delivery trong ca; là control riêng với D1 |

D1 không được định nghĩa là billing block. B1 không được định nghĩa là delivery block. P1 không nằm trong incompletion procedure của sales order. Tên có chữ “hold” không làm ba control này tương đương.

### 8.5. Người xử lý theo vai trò

| Dữ liệu/control | Owner chính của ca | Bằng chứng để hoàn tất |
|---|---|---|
| Customer reference | Sales administration | Reference thực hoặc kết luận xử lý được duyệt, không nhập giả |
| Payment terms | Sales owner phối hợp FI/commercial | Điều khoản đã xác nhận và dữ liệu document đúng |
| Incoterms location item | Sales/logistics owner | Đúng nơi giao theo thỏa thuận |
| D1 | Người duyệt thương mại được giao | Quyết định cho giao và lý do, lưu history |
| D2 | Người duyệt phần giao liên quan | Chấp thuận phần schedule/quantity đó |
| Credit | Credit controller | Credit decision/release/recheck hợp lệ |
| B1 | Người duyệt billing dịch vụ | Acceptance/approval theo yêu cầu ca |
| Delivery/PGI data | Warehouse/logistics | Dữ liệu và trạng thái kho hoàn tất |
| P1/FI posting | SD billing/FI theo phân công | Lý do hold đã giải quyết; journal entry được kiểm tra |

Một người có thể giữ nhiều vai trò nếu tổ chức phân quyền như vậy, nhưng bài không mặc định người nhập order có quyền quyết định mọi release.

## 9. Tình huống chính: một đơn có nhiều điều kiện chưa đạt

### 9.1. Dữ liệu đơn SO-TRAIN-06

| Item | Hàng/dịch vụ | Quantity | Giá | Order value |
|---|---|---:|---:|---:|
| 10 | MAT-A, goods ZSTD | 100 EA | 200.000/EA | 20.000.000 |
| 20 | MAT-B, goods ZSTD | 50 EA | 100.000/EA | 5.000.000 |
| 30 | SRV-C, service ZSRV | 2 DAY | 1.500.000/DAY | 3.000.000 |
| **Tổng** | **Giá trị trước thuế trong ca** | **Không cộng EA và DAY** | | **28.000.000 VND** |

Tại thời điểm kiểm tra 15/07/2026:

- Item10 có hai phần đã xác nhận/đến hạn: 60 EA và 40 EA.
- D2 đặt trên phần schedule 40 EA.
- Item20 có 50 EA xác nhận/đến hạn.
- D2 của ca không làm reset confirmed quantity.
- Header có D1, assignment D1–ZLF đã đúng.
- Credit status đang hold.
- Customer reference thiếu.
- Payment terms thiếu.
- Incoterms location của item20 thiếu; item10 đã đủ.
- Item30 có B1.
- Chưa tạo delivery, PGI, billing hoặc FI document.
- Prerequisites khác như shipping data, supply, acceptance dịch vụ và dates đã đủ theo giả định.

Bảng quantity trên là phân bổ nghiệp vụ của ca, không yêu cầu raw API schedule fields luôn có cùng layout. Không cộng order quantity100 với hai confirmed portions60+40 thành200.

### 9.2. Phân tích từng issue tại T0

| Issue | Cấp/đối tượng | Ảnh hưởng riêng |
|---|---|---|
| Customer reference thiếu | Header, ZG | General incomplete, follow-up; không tự chặn delivery/billing trong ca |
| Payment terms thiếu | Header, ZB | Chặn billing trong scope order |
| Location item20 thiếu | Item20, ZD | Chặn delivery item20 |
| D1 | Header | Chặn goods delivery ZLF của order |
| D2 | Schedule40 của item10 | Chặn phần40 EA |
| Credit hold | Credit status/decision | Chặn goods delivery |
| B1 | Item30 | Chặn service billing ZIV |

Có bảy issues, nhưng không có nghĩa bảy sales orders hoặc bảy liabilities. Một document có nhiều issues; reporting cần case/detail rõ cấp.

T0 chưa có goods delivery vì D1 và credit hold đều còn hiệu lực. Việc item10 đã có 60 EA không chịu D2 chưa đủ cho phép giao khi header/credit control còn giữ.

Billing cũng chưa được tạo: payment terms thiếu; item30 còn B1; goods delivery-related chưa có source đạt. Order value28 triệu chưa phải AR.

### 9.3. T1 — Bổ sung location và release D1

Giả định logistics xác nhận location item20 và dữ liệu được cập nhật hợp lệ. Người duyệt thương mại cho release D1. Credit hold, D2, missing payment terms, B1 và missing customer reference vẫn còn.

Kết luận:
- Item20 không còn delivery incompletion do location.
- D1 đã được gỡ theo evidence.
- Goods delivery vẫn chưa được phép vì credit hold.
- Chưa có lý do kết luận 150 EA hàng vật lý đã giao.
- Billing vẫn chưa được phép theo các control còn lại.

“Đã xử lý hai issues” là kết quả đúng; “đơn đã sẵn sàng toàn bộ” là sai.

### 9.4. T2 — Credit được chấp thuận; D2 còn giữ40 EA

Giả định credit controller thực hiện quyết định hợp lệ, actual credit status cho phép goods delivery; không có thay đổi làm phát sinh check/block mới. Các prerequisites đã giả định của ca vẫn đạt.

| Item/phần | Quantity có thể vào delivery theo controls của ca | Value tương ứng |
|---|---:|---:|
| Item10 phần không D2 | 60 EA MAT-A | 12.000.000 |
| Item10 phần D2 | 0 trong40 EA đang hold | 0 cho đợt này |
| Item20 | 50 EA MAT-B | 5.000.000 |
| **Đợt goods có thể xử lý** | **60 EA MAT-A và50 EA MAT-B** | **17.000.000** |

Có thể nói 110 EA tổng số đơn vị vật lý của hai material khi mục tiêu chỉ tiêu đã định nghĩa như vậy. Không dùng số110 để suy tồn kho của một SKU; phải giữ60 MAT-A và50 MAT-B.

Đây là **delivery readiness** theo giả định, chưa phải actual delivery hoặc PGI. Nếu test tạo delivery thành công, ghi delivery ID/quantities; sau đó mới kiểm PGI prerequisites.

Payment terms còn thiếu nên dù goods được giao theo ca, billing vẫn bị giữ. Item30 vẫn còn B1.

### 9.5. T3 — Hoàn tất payment terms, release B1 và xử lý nguồn billing

Giả định:
- Payment terms được xác nhận đúng thỏa thuận, không nhập một code ngẫu nhiên.
- Người có quyền release B1 sau khi đủ acceptance/approval.
- Delivery của60 EA MAT-A và50 EA MAT-B đã được tạo và PGI hợp lệ.
- Delivery incompletion và các holds tại delivery đã được xử lý.
- Billing selection/date/copy control và các prerequisites khác đạt.
- Customer reference vẫn thiếu nhưng chỉ còn general issue ZG theo ca.
- D2 của40 EA còn giữ.

Kết quả nguồn có thể bill:
- Goods đã PGI:12 triệu +5 triệu =17 triệu.
- Service order-related:3 triệu.
- Tổng source value của đợt:20 triệu VND.
- Phần goods chưa giao/bill:40 EA MAT-A =8 triệu VND.

```text
Giá trị toàn order = 28.000.000
Đợt có nguồn billing hợp lệ = 17.000.000 goods + 3.000.000 service
                           = 20.000.000
Phần chưa giao/bill trong ca = 8.000.000
28.000.000 = 20.000.000 + 8.000.000
```

20 triệu có thể được tạo thành một hoặc nhiều billing documents theo split criteria/configuration. Không khẳng định goods và service luôn gộp cùng một invoice. Tổng là control total của đợt, chưa phải số lượng billing documents.

Tại bước này, việc general incomplete còn tồn tại không tự chặn đợt billing theo đặc tả. Nó vẫn cần owner xử lý chất lượng dữ liệu, không bị xóa khỏi worklist một cách giả tạo.

### 9.6. T4 — Billing đã tạo nhưng P1 giữ accounting

Giả định billing documents accounting-relevant của đợt đã được tạo, tổng20 triệu; mỗi phần liên quan đang có posting hold P1 và chưa có journal entry. Không có invoice đã post từ đường khác.

Kết luận:
- Có billing IDs và value20 triệu.
- Chưa có AR posted từ các billing documents này.
- Xóa billing block của sales order không giải quyết P1 ở billing.
- Cần xem reason/status của từng billing, không chỉ tổng.
- Không bill lại cùng source để tạo invoice thứ hai.

Nếu một phần đã FI-posted và phần khác chưa, phải tách từng document; không áp kết luận “chưa AR20” cho mọi trường hợp. Trong ca T4, dữ kiện cố ý cho toàn đợt chưa post.

### 9.7. T5 — P1 được xử lý và FI post hợp lệ

Giả định owner hoàn tất điều kiện, thực hiện posting theo quyền và đọc được journal entries liên kết đúng billing, tổng20 triệu, không tax/cost khác trong scope.

Kết luận trong ca:
- AR posted của đợt =20 triệu VND.
- Chưa có bằng chứng thu tiền, nên không nói đã collected.
- 40 EA MAT-A/value8 triệu vẫn chưa giao/bill.
- Customer reference general issue còn cần xử lý.
- D2 chỉ được release khi phần schedule đó đạt điều kiện riêng.

Lưu accounting IDs/company/year/amount và document flow. Status “posted” không thay việc đối chiếu journal entry đúng nguồn.

### 9.8. Bảng tổng hợp timeline

| Mốc | Goods delivery readiness | Billing source của đợt | AR posted trong ca | Issues còn then chốt |
|---|---|---:|---:|---|
| T0 | Chưa | Chưa đủ | 0 | Location, payment terms, D1/D2, credit, B1, reference |
| T1 | Chưa do credit | Chưa đủ | 0 | Credit, D2, payment terms, B1, reference |
| T2 | 60 MAT-A +50 MAT-B có thể xử lý | Chưa đủ | 0 | D2, payment terms, B1, reference |
| T3 | Đợt goods đã PGI theo giả định | 20 triệu | 0 cho đến FI posting | D2, reference; billing/FI cần thực hiện |
| T4 | Không đổi lượng đã PGI | Billing đã tạo20 triệu | 0 theo dữ kiện P1 | P1, D2, reference |
| T5 | Không đổi lượng đã PGI | Đợt20 triệu đã FI-posted | 20 triệu | D2 cho40 EA và reference |

Các mốc là các trạng thái giả định sau từng hành động hợp lệ, không phải một job tự động thực hiện toàn bộ. Người học phải chứng minh bước nào đã xảy ra bằng IDs/statuses thay vì chỉ đọc bảng.

## 10. Những biến thể độc lập để kiểm chứng thiết kế

### 10.1. Chỉ thiếu customer reference ZG

Nếu các controls khác đều đạt, missing reference chỉ tạo general issue theo ca. Có thể lưu và thực hiện bước được cho phép bởi policy. Không cần đặt một billing block phụ chỉ vì thấy log còn dòng, trừ khi requirement đã được đổi và phê duyệt.

Bổ sung reference phải dùng dữ liệu thật. Không nhập dấu chấm để đạt “complete”.

### 10.2. Thiếu payment terms nhưng không có billing block

Billing incompletion và billing block là hai control riêng. Dù B1 trống, missing payment terms group ZB vẫn giữ billing trong ca.

Nếu một tester chỉ xem billing-block field và báo ready, testcase phải fail. Cần xem incompletion status/log theo billing.

### 10.3. Header D1 chưa assign ZLF

Trong biến thể cấu hình lỗi, header có D1 nhưng assignment với ZLF thiếu. Nếu goods delivery vẫn được tạo khi các điều kiện khác đạt, cần ghi **control chưa có hiệu lực như requirement**, cùng delivery type và assignment.

Không xóa D1 hoặc báo đã duyệt giao. Sửa configuration theo change process, retest âm với D1 và dương sau release. Chỉ nhìn code có trong order không đủ.

### 10.4. Schedule D2 giữ một phần

Sau khi header và credit controls được xử lý, D2 trên40 EA phải giữ phần đó;60 EA khác có thể tiếp tục theo partial policy. Test cả hai phạm vi.

Nếu một report chỉ giữ header block trống sẽ bỏ sót D2. Nếu report gọi toàn100 EA blocked thì đánh giá quá rộng. Cần quantities và schedule keys.

### 10.5. Confirmation-blocking reason

Một reason khác D2 được cấu hình chặn confirmation. Test quantity/status trước save, sau save và sau release/recheck theo chức năng.

Không áp kết quả D2 của ca cho reason này. Sau release, confirmed quantity/date có thể đổi, nên phải kiểm lại readiness và cam kết với khách.

### 10.6. Service bị ép có dữ liệu goods

Nếu ZSRV không có stock delivery mà rule yêu cầu Incoterms location giống ZSTD, xem requirement có sai scope không. Có thể một service vẫn cần địa điểm thực hiện, nhưng đó phải là field và quy trình được định nghĩa đúng, không tự sao requirement logistics.

Negative test cần chứng minh service hợp lệ không bị chặn nhầm, trong khi goods thiếu location vẫn bị chặn theo yêu cầu.

### 10.7. Order complete, delivery incomplete

Tạo delivery hợp lệ rồi để thiếu một dữ liệu kho mà ZDH/ZDI cần cho PGI. Order có thể complete, delivery vẫn không được PGI theo ca.

Bổ sung field trên order không tự cập nhật mọi delivery hiện hữu. Xem source/defaulting/copy behavior và điền đúng document theo quy trình.

### 10.8. Billing block tồn tại nhưng sai billing type assignment

Test tạo ZIV phải bị giữ khi B1 hiệu lực. Nếu chọn một loại khác có mục đích khác, ghi N/A hoặc kết quả riêng theo requirement; không dùng để vượt control commercial invoice.

Khi sửa assignment, retest loại được bảo vệ và một loại hợp lệ ngoài phạm vi nếu thiết kế có. Đừng làm mọi billing type bị chặn chỉ để testcase duy nhất pass.

### 10.9. Approval không có người nhận

Một document có approval reason và status chờ nhưng không có workflow instance/processor phù hợp. Không giải quyết bằng cách xóa mọi approvals khỏi configuration.

Kiểm trigger, active workflows, start conditions, team/responsibility, quyền và lỗi kỹ thuật. Quyết định withdrawal/rework thuộc người có quyền.

### 10.10. Đã có follow-on trước khi đặt block

Một block mới không tự đảo delivery, PGI, billing hoặc FI đã tồn tại. Nó có thể hạn chế hành động tiếp theo theo chức năng, nhưng không khôi phục tồn kho hoặc xóa công nợ bằng cách sửa header.

Phải kiểm document flow và xác định phần chưa thực hiện. Nếu cần reversal/cancellation, dùng quy trình correction với owner liên quan, không coi block là bút toán đảo.


## 11. Quy trình thiết lập và kiểm chứng

### Bước 1 — Ghi requirement theo bước và phạm vi

Mỗi requirement phải chỉ ra:
- Dữ liệu hoặc quyết định nào cần có.
- Đối tượng/cấp áp dụng.
- Bước phải dừng.
- Trường hợp hợp lệ được tiếp tục.
- Nguồn dữ liệu, owner và người có quyền release.
- Tác động khi đã có follow-on.

Không viết “mọi đơn phải complete mới chạy” khi doanh nghiệp muốn giao trước và billing sau khi bổ sung điều khoản. Cũng không viết “chỉ warning” nếu thực tế yêu cầu cấm tạo delivery.

### Bước 2 — Kiểm cấu hình hiện hữu

Xem procedure, fields, status groups và assignments của đúng document/item/schedule/delivery categories. Kiểm defaults/master/rules có thể tạo blocks.

Ghi phiên bản và scope sử dụng chung. Nếu một status group được dùng ở nhiều procedures, thay flags có thể ảnh hưởng nhiều quy trình. Cần đánh giá tác động trước khi thay.

### Bước 3 — Xác minh field được hỗ trợ và đường nhập

Kiểm field source, header/item semantics, dữ liệu đề xuất và app/API được sử dụng. Field trên UI có thể chỉ hiển thị read-only hoặc không có trên app khác.

Nếu field cần cho quy trình nhưng không có trên app hiện tại, cung cấp đường hoàn tất được hỗ trợ hoặc thiết kế integration phù hợp. Không hướng người dùng thay một field khác chỉ vì dễ nhập.

### Bước 4 — Cấu hình trong phạm vi được giao

Thiết lập status group, procedure và assignment đúng object; blocks cần reason, defaults, assignments/controls và quyền. Nếu không có quyền sửa, chuẩn bị specification reviewable cho configuration owner, không tự vượt quyền.

Không tự đổi shared standard content cho một ngoại lệ. Chọn cách mở rộng/copy theo tiêu chuẩn dự án và capability của edition, lưu transport/configuration artifact tương ứng.

### Bước 5 — Kiểm thử save behavior

Tạo ca có field thiếu và ca đủ dữ liệu. Kiểm riêng:
- Nhập mới qua UI.
- Save sau change.
- API/import nếu thuộc scope.
- Target ID và response/readback.
- Log/status đúng object.

Một ca không lưu được không có nghĩa incompletion sai; có thể đúng requirement. Cần expected result đã định nghĩa trước.

### Bước 6 — Kiểm thử từng downstream action

Không dừng ở log. Trong môi trường học/test được phép, thực hiện hoặc mô phỏng theo công cụ phù hợp:
- Tạo delivery với selection đúng.
- Xử lý delivery đến PGI nếu scope cho phép.
- Tạo billing đúng source/type.
- Kiểm FI posting khi scope có.

Lưu message code/text và source keys. Một due list không có dòng chưa đủ kết luận bị block: bộ lọc, date, relevance hoặc quantity có thể làm nó không xuất hiện.

### Bước 7 — Kiểm nhiều controls cùng tồn tại

Tạo hoặc dùng ca có ít nhất hai nguyên nhân độc lập. Xử lý một nguyên nhân rồi chứng minh nguyên nhân còn lại vẫn có hiệu lực. Ví dụ T1 của ca chính: D1 và location đã xong nhưng credit hold còn giữ delivery.

Sau khi mọi controls liên quan đạt, chạy test dương để chứng minh quy trình được đi tiếp. Một thiết kế luôn chặn tất cả không phải kiểm soát đạt yêu cầu.

### Bước 8 — Kiểm partial processing

Giữ schedule D2 trên40 EA và test phần60 EA. Kiểm item khác và service theo scope riêng. Xác minh không vô tình:
- Chặn cả order khi chỉ cần hold một phần.
- Cho phần hold đi cùng vì header trống.
- Tạo quantity quá mức hoặc xử lý trùng.
- Cộng order quantity và schedule confirmations.

### Bước 9 — Kiểm release và nguồn reapplication

Thực hiện bởi đúng role, lưu lý do/approval. Sau save/recheck, đọc lại cả block và status. Nếu block quay lại, kiểm trigger trước khi retry.

Recheck có thể cập nhật confirmations, credit hoặc workflow. Không bảo đảm dữ liệu trước release còn nguyên; phải kiểm thực tế và giữ evidence thay đổi quan trọng.

### Bước 10 — Bàn giao với giới hạn rõ ràng

Kết quả bàn giao nêu:
- Cấu hình/requirement đã được kiểm chứng.
- Ca âm và ca dương.
- Phần downstream đã chạy, chỉ kiểm readiness hay chưa có quyền kiểm.
- Exceptions còn mở.
- Owner vận hành và monitoring.
- Cách xử lý thay đổi master/configuration sau này.

Không báo “order-to-cash pass” nếu chỉ thấy incompletion log hết dòng.

## 12. Hồ sơ sai lệch và điều phối xử lý

### 12.1. Các khóa cần giữ

| Nhóm | Nội dung |
|---|---|
| Scope | System/client/release; edition; sales area; selection date; timestamp |
| Document | Sales document/type; item/category; schedule/category; parent nếu có |
| Missing data | Field label/technical source khi xác minh được; level; current/expected value |
| Incompletion | Procedure/group; status group; loại incompletion; message/log |
| Block | Object/level; reason; source đặt; effective assignment; thời điểm và người đặt |
| Other controls | Credit decision; approval instance; compliance/material/customer status nếu liên quan |
| Quantity/value | Requested/confirmed/due/open/delivered/billed quantities; UoM; value scope |
| Follow-on | Delivery/PGI/material document; billing; journal entry và statuses |
| Action | Owner; người hỗ trợ; hành động; hạn; approval/evidence/retest |
| History | Config/master version; change history; release/reapplication; resolution date |

Tránh chỉ dùng header document number làm khóa cho mọi issue. Schedule-level issue cần item/schedule key; billing posting issue cần billing ID và accounting link.

### 12.2. Expected khác observed và action

Một bản ghi có thể như sau:

| Trường | Ví dụ |
|---|---|
| Case ID | SO-TRAIN-06-10-SCH2-D2 |
| Expected control | D2 giữ40 EA của item10; không làm mất confirmed quantity theo đặc tả |
| Observed | Schedule2 vẫn D2, confirmed40, phần đó không vào delivery |
| Result | Control pass; nghiệp vụ còn chờ duyệt |
| Owner | Người duyệt phần giao, sales/logistics theo dõi |
| Next action | Thu thập/kiểm tra điều kiện được giao; release chỉ khi quyết định đạt |
| Closure evidence | Approval, history release, current confirmations và delivery readiness |
| Không phải lỗi | D2 chưa được gỡ chỉ vì người dùng chưa có approval |

Control hoạt động đúng vẫn có thể tạo một việc chờ xử lý. Không gọi mọi block là defect configuration.

### 12.3. Ví dụ configuration defect

| Trường | Ví dụ |
|---|---|
| Requirement | D1 tại header phải ngăn ZLF |
| Observed | D1 tồn tại, ZLF vẫn tạo khi controls khác đã đạt |
| Evidence | Actual delivery type, block reason, assignment không có và test log |
| Root cause | Assignment thiếu đã xác minh |
| Owner | SD configuration |
| Action | Bổ sung cấu hình theo approval và impact review; không sửa hàng loạt orders |
| Retest | Với D1 phải fail; sau release hợp lệ phải pass; kiểm type ngoài scope |
| Business follow-up | Đánh giá delivery đã tạo trong test hoặc thực tế theo quy trình |

Tách defect khỏi quyết định release. Sửa assignment không tự phê duyệt một order cụ thể.

### 12.4. Đếm issues, orders và giá trị không trùng

SO-TRAIN-06 có nhiều issues. Nếu nhân mỗi issue với order value28 triệu rồi cộng, báo cáo sẽ phóng đại giá trị bị ảnh hưởng.

Giữ riêng:
- Số orders có ít nhất một issue.
- Số issue records theo loại/cấp.
- Quantity/value thực sự còn hold ở từng phần.
- Order value toàn bộ chỉ để tham chiếu.
- Số documents chưa post FI và amount của chúng.
- Gross/net/value overlaps khi một phần chịu nhiều controls.

T0 có D1 và credit cùng giữ goods25 triệu; không cộng thành50 triệu unique blocked goods. T2 còn D2 giữ8 triệu. B1 service3 triệu và missing payment terms có thể cùng chặn service billing; không cộng double-count.

Một chỉ tiêu “value affected by issue category” có thể có overlap nếu định nghĩa rõ. Tổng unique exposure phải deduplicate theo phần nghiệp vụ, không chỉ theo tên reason.

### 12.5. Snapshot và cập nhật

Lưu T0–T5 hoặc các snapshot thực với timestamp. Không xóa issue cũ khỏi lịch sử khi đã resolved. Dùng resolution date, action log và liên kết evidence.

Nếu configuration đổi sau khi document tạo, phân biệt:
- Setting hiện tại.
- Setting/logic có hiệu lực lúc determination.
- Actual stored status ở document.
- Recheck/reprocessing có được thực hiện chưa.

Không suy mọi document cũ tự cập nhật khi procedure/status group đổi. Kiểm tài liệu đúng release và quy trình chuyển đổi; test document cũ và mới riêng nếu thay đổi ảnh hưởng.

## 13. Ma trận kiểm thử tối thiểu

| Test | Dữ kiện/biến thể | Expected |
|---|---|---|
| T01 | ZOR thiếu reference group ZG, các điều kiện khác đạt | Log general; không bị chặn riêng delivery/billing bởi field đó |
| T02 | Thiếu payment terms ZB | Billing không được tạo theo ca dù billing-block field trống |
| T03 | Goods item thiếu location ZD | Delivery phần item liên quan bị giữ |
| T04 | Procedure item gán vào header | Không coi là assignment hợp lệ; sửa đúng object |
| T05 | D1 có assignment ZLF | ZLF bị chặn khi D1 còn hiệu lực |
| T06 | D1 thiếu assignment ZLF | Phát hiện control gap; code hiển thị chưa đủ |
| T07 | D2 giữ40 EA | Phần40 bị giữ; phần60 có thể đi nếu mọi control khác đạt |
| T08 | D2 không chặn confirmation | Confirmed40 còn theo giả định, delivery vẫn hold |
| T09 | Reason khác có confirmation block | Kiểm confirmations trước/sau save và release/recheck |
| T10 | Header block trống nhưng credit hold | Delivery vẫn chưa được phép theo ca |
| T11 | Credit release, D1 còn | Delivery vẫn bị giữ |
| T12 | B1 hiệu lực với ZIV | Service billing bị chặn, không đồng nhất với goods delivery |
| T13 | Billing source complete nhưng approval pending | Follow-on bị giữ theo workflow; không xóa field block để thay approval |
| T14 | Order complete, delivery thiếu dữ liệu PGI | Không PGI cho đến khi delivery prerequisites đạt |
| T15 | Billing đã có nhưng P1 còn | Chưa có AR từ phần chưa FI-posted |
| T16 | P1 xử lý, accounting document đúng | Xác nhận posted amount; không kết luận đã thu tiền |
| T17 | Field có “TBD” không hợp lệ | Không coi nonblank là business approval |
| T18 | UI save được nhưng interface lỗi | Ghi channel-specific response/target, không báo pass đồng loạt |
| T19 | Block đặt sau PGI/billing | Không tự đảo các postings đã tồn tại |
| T20 | Mọi control đạt, đúng quantity/date/source | Test dương phải đi được đến bước được phép |

Nếu test không thuộc scope, ghi N/A cùng căn cứ. Nếu chỉ kiểm readiness mà chưa thực hiện follow-on, ghi rõ trạng thái đó; không đổi thành “đã tạo”.

### 13.1. Kiểm hồi quy có mục tiêu

Sau thay đổi, chọn các ca bị ảnh hưởng:
- Một document type khác dùng chung procedure hoặc status group.
- Một item category không cần field goods.
- Một schedule không bị hold.
- Một partial-delivery case.
- Một billing type phù hợp và một loại ngoài scope nếu có.
- Một API/import path khi được triển khai.
- Một document lịch sử có status cũ nếu quy trình yêu cầu.

Không cần chạy mọi quy trình SAP để chứng minh một thay đổi nhỏ, nhưng phải kiểm các phụ thuộc mà thay đổi thực sự chạm tới.

### 13.2. Tiêu chí chấp nhận

Thiết kế đạt yêu cầu trong phạm vi khi:
1. Requirement nói rõ field/control, cấp và bước bị dừng.
2. Procedure/status group/assignment hoặc block configuration được xác minh.
3. Test âm dừng đúng bước và đúng phạm vi.
4. Test dương sau điều kiện hợp lệ cho đi tiếp.
5. Hai controls cùng tồn tại không bị gỡ nhầm.
6. Partial quantity và items khác không bị đánh giá sai.
7. Release do đúng quyền, có reason và evidence.
8. Actual follow-on/posting được phân biệt với readiness.
9. Reporting không nhân issue amounts hoặc bỏ sót cấp item/schedule.
10. Exceptions và giới hạn được bàn giao cho owner.

Thiếu field hợp lệ cần được giải quyết từ nguồn. Block có chủ đích cần quyết định tương ứng. Lỗi configuration cần correction và retest. Ba kết luận này không thay thế cho nhau.


## 14. Bài tập thực hành

Dùng đặc tả của bài, không tự thêm controls hoặc giả định một code standard. Có thể giải bằng bảng trạng thái mà không cần quyền cấu hình. Nếu kiểm thử trong SAP, chỉ dùng môi trường và dữ liệu được cấp.

### Bài 1 — Chọn đúng cơ chế

Phân loại các hiện tượng sau: incompletion, validation, block, workflow, supply/ATP hoặc FI posting issue.

1. Payment terms trống trong log, billing chưa được phép.
2. Mã khách hàng không tồn tại.
3. D2 giữ một schedule40 EA dù dữ liệu đầy đủ.
4. Approval request chờ người duyệt.
5. Không còn supply để xác nhận ngày yêu cầu.
6. Billing có ID nhưng account determination lỗi, chưa có journal entry.

Nêu một evidence cần lấy cho mỗi trường hợp.

### Bài 2 — Save và xử lý tiếp

ZOR trong ca cho lưu incomplete, nhưng billing bị giữ khi thiếu payment terms. Một loại ZQS giả lập khác không cho lưu khi thiếu cùng thông tin.

Có thể dùng kết quả save của ZOR để kết luận ZQS hoặc API import cũng save được không? Cần kiểm gì để xác nhận document thực sự được lưu?

### Bài 3 — Field, group, procedure và assignment

Viết chuỗi từ field thiếu tới bước xử lý bị dừng. Procedure ZI của goods item nên gán vào đối tượng nào? Vì sao không gán ZI thay ZH của header?

### Bài 4 — General incomplete

Chỉ customer reference ZG thiếu; mọi prerequisite khác đạt. Theo đặc tả, delivery và billing có bị chặn riêng bởi field này không? Người dùng nhập dấu chấm để log hết có đạt yêu cầu không?

### Bài 5 — Billing incompletion không có billing block

Payment terms thiếu, B1 trống. Người kiểm chỉ nhìn billing-block field và báo billing-ready. Đánh giá kết luận và nêu trạng thái/log còn cần xem.

### Bài 6 — Header delivery block

D1 đã đặt nhưng không có assignment với ZLF trong biến thể lỗi. Test vẫn tạo ZLF khi các controls khác đạt.

Có được kết luận D1 đã kiểm soát tốt vì code vẫn hiển thị không? Nêu defect, owner và hai retests cần có sau correction.

### Bài 7 — Schedule hold

Sau khi D1 và credit được xử lý, item10 có60 EA không hold và40 EA D2, cùng đến hạn. Item20 có50 EA đủ điều kiện.

Tính quantity có thể giao theo từng material và value đợt goods. Có gọi toàn100 EA MAT-A là blocked không?

### Bài 8 — Nhiều nguyên nhân cùng tồn tại

Tại T1, location và D1 đã xong nhưng credit hold vẫn còn. Kết luận “đã gỡ block nên được giao” có đúng không? Ghi chính xác issues đã resolved và điều kiện còn thiếu.

### Bài 9 — Confirmation control

D2 trong ca không chặn confirmation. Một reason D3 khác được cấu hình chặn confirmation.

Có được áp kết luận confirmed quantity của D2 cho D3 không? Sau release D3 cần kiểm lại những thông tin nào trước khi cam kết giao?

### Bài 10 — Service khác goods

Service item30 không giao stock, dùng order-related billing; acceptance đã đạt nhưng B1 còn.

Có nên tạo delivery/PGI giả cho service để đủ điều kiện billing không? Phải giải quyết control nào và kiểm nguồn billing gì?

### Bài 11 — Tính đợt billing

T3 đã PGI60 MAT-A giá200.000/EA và50 MAT-B giá100.000/EA. Service2 DAY giá1.500.000/DAY đủ billing. Payment terms/B1 đã xử lý; D2 giữ40 MAT-A.

Tính goods source value, service value, tổng đợt và phần order còn lại. Có đủ dữ liệu khẳng định chỉ tạo một invoice không?

### Bài 12 — Billing khác AR

T4 có billing documents tổng20 triệu nhưng P1 giữ toàn bộ, chưa có journal entry. T5 đã post journal entries đúng source tổng20 triệu.

Nêu AR từ các documents tại T4 và T5 theo dữ kiện. T5 có chứng minh đã thu tiền không?

### Bài 13 — Order complete, delivery incomplete

Order không còn incompletion ảnh hưởng delivery, nhưng delivery thiếu một thông tin kho required cho PGI.

Có thể dùng ảnh order “complete” để cho PGI không? Cần xem object/status và owner nào?

### Bài 14 — Billing type assignment

B1 được thiết kế giữ ZIV nhưng test cho phép tạo ZIV. Một người đổi sang pro forma rồi báo “billing pass”.

Kết luận có hợp lệ không? Phải kiểm assignment và accounting relevance thế nào?

### Bài 15 — Approval pending

Document đủ fields, không delivery/billing block thủ công nhưng đang approval. Không tìm thấy người nhận workflow.

Nêu ít nhất năm dữ kiện cần điều tra. Có nên hạ amount dưới ngưỡng để thoát approval không?

### Bài 16 — Nonblank không hợp lệ

Location chứa “TBD”, payment terms là một code tồn tại nhưng khác thỏa thuận. Incompletion đơn giản không còn dòng thiếu.

Có thể báo business-ready chỉ từ log trống không? Cơ chế nào cần bổ sung hoặc kiểm tra?

### Bài 17 — Đếm issues và value

T0 D1 và credit cùng giữ goods25 triệu. Missing payment terms giữ billing cả order28 triệu; B1 riêng service3 triệu.

Nếu cộng25+25+28+3 thành81 triệu “unique blocked value” thì lỗi ở đâu? Nêu cách báo các chỉ tiêu có overlap và tổng không trùng.

### Bài 18 — Block sau follow-on

Goods đã PGI và billing đã FI-posted. Sau đó người dùng đặt D1 tại header.

D1 có tự đảo tồn kho, hủy invoice hoặc xóa AR không? Cần kiểm document flow và correction theo quyền thế nào?

### Bài 19 — API, version và lịch sử

UI của một release cho lưu order incomplete, nhưng interface trả lỗi và không có target ID. Sau đó config được thay; một order cũ vẫn còn incomplete.

Có thể báo toàn bộ API hoạt động hoặc mọi order cũ tự complete sau config change không? Nêu bằng chứng/retests cần có.

### Bài 20 — Hồ sơ bàn giao

Lập hồ sơ SO-TRAIN-06 ở T0, T2 và T5 gồm:
1. Field incompletion và object.
2. Blocks/checks độc lập.
3. Quantity/value theo phần.
4. Readiness khác actual follow-on.
5. Owner, action, hạn minh họa, evidence và tiêu chí đóng.
6. Những gì bộ giả lập chưa chứng minh.

Tự đối chiếu theo mục13.2. Không ghi action chung “clear tất cả blocks”.

## 15. Gợi ý đáp án

### Đáp án 1

1. Incompletion theo billing: lấy field/object/procedure/status group và log.
2. Validation/master: lấy message và customer ID/context.
3. Schedule delivery block: lấy schedule key, reason, quantity và hiệu lực.
4. Workflow: lấy instance/reason/status/processor.
5. Supply/ATP: lấy check context, dates và confirmed quantities.
6. FI posting issue: lấy billing ID/posting status/error và accounting link.

Một case có thể đồng thời nhiều cơ chế. Phân loại không làm mất những controls còn lại.

### Đáp án 2

Không. Save behavior phụ thuộc loại document, kênh, configuration và release. Kiểm messages/response, document number và readback; warning hoặc một thao tác Save trên UI chưa tự chứng minh commit thành công.

ZOR save được nhưng vẫn chưa billing-ready khi thiếu terms. ZQS không save được có thể là expected behavior của ca riêng.

### Đáp án 3

Object xác định procedure; procedure kiểm fields; field thiếu tác động incompletion/status group; bước tiếp theo kiểm trạng thái và prerequisites.

ZI của sales item gán cho item category đúng scope, không thay header procedure ZH. Sai object có thể làm assignment không hợp lệ hoặc rule không áp đúng chỗ.

### Đáp án 4

Theo ca, riêng ZG không chặn delivery/billing. Vẫn phải xem mọi control khác.

Dấu chấm không phải reference thực. Log hết do nonblank chưa chứng minh chất lượng thông tin hoặc approval; sales owner cần dữ liệu đúng hay một phương án ngoại lệ được xác nhận.

### Đáp án 5

Kết luận sai. Billing incompletion ZB độc lập với B1. Phải xem billing incompletion status/log, payment terms thực và source billing. Block field trống chỉ loại một loại nguyên nhân.

### Đáp án 6

Không. Defect là hiệu lực D1–ZLF chưa đáp ứng requirement, không phải quyết định cho giao. Owner SD configuration sửa theo approval và impact review.

Retest âm: D1 còn thì ZLF phải bị giữ khi các điều kiện khác đạt. Retest dương: release hợp lệ D1 và mọi controls khác đạt thì xử lý được. Kiểm phạm vi delivery types liên quan.

### Đáp án 7

Có thể giao60 EA MAT-A và50 EA MAT-B theo giả định. Value =60×200.000 +50×100.000 =17 triệu.40 EA MAT-A/value8 triệu còn hold.

Không gọi toàn100 MAT-A blocked ở T2.110 EA tổng số đơn vị chỉ dùng nếu chỉ tiêu được định nghĩa; vẫn phải giữ phân bổ theo material.

### Đáp án 8

Không. Location item20 đã bổ sung và D1 đã release; credit hold còn giữ goods delivery. D2/payment terms/B1/reference cũng chưa resolved theo timeline.

Báo đã xử lý hai issues, tiếp tục credit decision theo quyền. Không xóa control khác vì một issue đã xong.

### Đáp án 9

Không. Reason/config khác có thể có confirmation behavior khác. Sau release D3 xem actual confirmed quantities/dates, ATP/recheck, supply/demand hiện tại, remaining block và due/partial policies.

Không bảo đảm quantity trước hold vẫn được xác nhận. Cam kết mới với khách phải dựa kết quả hiện tại.

### Đáp án 10

Không tạo delivery/PGI giả. Kiểm acceptance, order-related billing relevance/source/date và B1. Người duyệt service quyết định release B1; payment terms hoặc controls khác vẫn phải đạt.

Một luồng không có stock delivery không được ép qua goods prerequisites.

### Đáp án 11

Goods17 triệu; service3 triệu; tổng đợt20 triệu; còn40 MAT-A/value8 triệu.28=20+8 triệu.

Chưa đủ dữ liệu số invoice. Split criteria/config có thể tách goods/service hoặc các phần khác. Giữ control total và actual billing IDs sau tạo.

### Đáp án 12

T4 chưa có AR từ các billing documents đang P1 theo dữ kiện; T5 AR posted20 triệu. T5 chưa chứng minh cash receipt hoặc clearing.

Cần journal entries đúng nguồn/amount/company/currency. Không chỉ đọc billing number hoặc PDF.

### Đáp án 13

Không. Delivery có incompletion/status riêng cho PGI; kiểm missing warehouse field, picking/packing khi applicable, stock/movement và holds ở delivery.

Warehouse/logistics phối hợp SD xử lý đúng document. Order complete không tự hoàn tất mọi field của delivery.

### Đáp án 14

Không hợp lệ. Test requirement là ZIV; pro forma có purpose/accounting relevance khác, không thay commercial invoice được bảo vệ.

Kiểm B1–ZIV assignment, object level, source và actual log. Không dùng billing type khác để vượt kiểm soát. Accounting readiness cần được kiểm riêng.

### Đáp án 15

Xem approval reason/trigger, workflow instance, active workflow/start conditions, team/responsibility, approver authorization và lỗi kỹ thuật; xem actual approval status và đường rework/withdraw.

Không giảm amount để né approval. Sửa dữ liệu đúng hoặc xử lý workflow theo quyền, rồi kiểm có cần duyệt lại không.

### Đáp án 16

Không. Log trống chỉ có thể chứng minh kiểm completeness cụ thể đã đạt. “TBD” và code sai thỏa thuận vẫn sai nghĩa.

Kiểm validation, master/determination và commercial approval; xác nhận location/terms thật. Nếu cần rule nội dung, thiết kế capability được hỗ trợ thay vì chỉ yêu cầu nonblank.

### Đáp án 17

81 triệu cộng trùng các phần cùng chịu nhiều controls. Goods25 triệu chịu D1 và credit không thành unique50. Service3 triệu nằm trong order28 và đồng thời B1.

Có thể báo value theo issue category kèm nhãn overlap. Unique total phải theo phần nghiệp vụ/source quantity và deduplicate; không cộng các category totals thành exposure duy nhất.

### Đáp án 18

Không. Block mới không tự reversal PGI, cancel billing hoặc xóa AR. Xem actual delivery/material/billing/FI IDs, status và phần còn mở.

Nếu cần correction, owner SD/logistics/FI đánh giá reversal/cancellation/credit theo quy trình và quyền. Không sửa header để thay bút toán.

### Đáp án 19

Không. Interface error/no target cần điều tra theo channel và actual response; UI pass không chứng minh API pass.

Sau config change, kiểm document mới và cũ, procedure/version/status được lưu, hành động recheck/reprocessing được hỗ trợ và evidence sau xử lý. Không giả định mọi order cũ tự cập nhật.

### Đáp án 20

T0 có reference ZG, terms ZB, location item20 ZD, D1/D2, credit và B1; chưa delivery/billing/FI.

T2 goods readiness60 MAT-A+50 MAT-B/value17 triệu;40 MAT-A/value8 triệu còn D2; terms/B1 còn giữ billing theo timeline. Readiness chưa là actual delivery.

T5 đợt20 triệu đã FI-posted theo giả định; không có cash proof;40 MAT-A/value8 triệu và reference còn follow-up.

Hồ sơ giữ IDs/keys/timestamps, authority/evidence cho từng release, action cụ thể và hạn được thống nhất. Giới hạn gồm mã/config giả lập, không có journal IDs thật, chưa kiểm role/release/API, không tax/FX/billing-plan, chưa chứng minh giao nhận vật lý. Phép tính đúng chưa thay kiểm chứng hệ thống.

## 16. Tài liệu SAP tham khảo

Các nguồn hỗ trợ chức năng; khi thực hành cần chọn đúng edition, release, scope và trải nghiệm ứng dụng. Không suy mọi tính năng trong tài liệu đã được kích hoạt tại hệ thống học.

| Nguồn | Nội dung sử dụng |
|---|---|
| [Understanding the Main Concepts of Incompleteness](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition-sales-configuration/understanding-the-main-concepts-of-incompleteness_a533af33-a6e6-444e-8a6c-ca1eca40ad6e) | Incompleteness theo bước xử lý |
| [Assigning an Incompleteness Procedure to the Correct Object](https://userapps.support.sap.com/sap/support/knowledge/en/2685830) | Header/item assignment đúng cấp |
| [Blocking Sales Orders](https://help.sap.com/docs/SAP_ERP/78e0627c34ef43879d72718e21ea517b/0865b65334e6b54ce10000000a174cb4.html) | Delivery/billing blocks và assignment theo cấp |
| [Setting a Delivery Block](https://help.sap.com/docs/help/7c970ac43a804ff8a58625379ad0bd4c/507bbb53707db44ce10000000a174cb4.html) | Confirmation behavior của blocking reasons phù hợp |
| [Sales Order Can Be Billed Despite a Billing Block](https://help.sap.com/docs/SUPPORT_CONTENT/sd/3362915249.html?locale=en-US) | Kiểm assignment block–billing type |
| [Prerequisites for Processing Deliveries](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c7894a248ca14f74aca67f97528e5ad7/571bbf53d25ab64ce10000000a174cb4.html) | Điều kiện ở header/item/schedule |
| [Incomplete Deliveries](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c7894a248ca14f74aca67f97528e5ad7/d61abf53d25ab64ce10000000a174cb4.html) | Completeness của delivery và bước kho/PGI |
| [Manage Sales Documents](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/047fb1b1d67d4a5191700f91b516a08f.html?q=Customer+Hierarchy+in+SALES) | Phân biệt header, all-items và overall statuses |
| [Manage Sales Orders — Version 2: Functional Details](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/e7f14402cf5846b4b3d0d677c15414b1.html?locale=en-US) | Incompletion, schedule blocks và dữ liệu item |
| [Sales Order Fulfillment — Analyze and Resolve Issues](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/036d7e70b0814326b582d50f8f256799.html) | Phân loại issues ở order và delivery |
| [Releasing Credit-Blocked Documents](https://userapps.support.sap.com/sap/support/knowledge/en/3449933) | Credit decision theo chức năng/role |
| [Sales Document Approval Workflows](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/709aae2194ab45cd9867515282da7351.html) | Approval reason, workflow và approver |
| [Billing Plan Functions](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/b46fb6535fe6b74ce10000000a174cb4.html) | Controls riêng khi dùng billing plan/down payment |
| [Manage Billing Documents](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/d2185b549a8c8e4ce10000000a4450e5.html?locale=en-US) | Billing status khác FI posting |
| [Incomplete Sales Documents via BAPI](https://userapps.support.sap.com/sap/support/knowledge/en/3559999) | Kiểm save behavior theo interface và setting |

Trước vận hành, thay mã đào tạo, fields, owners và hạn bằng dữ liệu thực; lưu requirement, configuration scope, quyền và bằng chứng kết quả. Kết luận luôn chỉ rõ **bước nào được phép, bước nào đã thực hiện và bước nào còn chờ**.
