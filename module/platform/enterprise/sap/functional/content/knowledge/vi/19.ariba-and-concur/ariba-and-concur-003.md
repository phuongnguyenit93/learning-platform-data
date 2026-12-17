# Đối chiếu hợp đồng, đơn vị tính, giá và điều khoản từ sourcing sang chứng từ mua tại S/4HANA

## 1. Mục tiêu: giữ nguyên ý nghĩa thương mại qua các hệ thống

Một award trong sourcing được truyền thành công chưa đủ chứng minh chứng từ mua ở S/4HANA đúng. Supplier có thể đúng nhưng item sai; lượng có thể đúng về con số nhưng sai đơn vị; giá có thể giống hệt nguồn nhưng mất price unit 100; điều khoản có thể còn trong bản PDF nhưng không được chuyển thành trường dùng cho đặt hàng và kiểm tra hóa đơn.

Người làm SAP Functional phải kiểm tra ba lớp:

1. **Quyết định và cam kết đã được phê duyệt:** đúng nhà cung cấp, mặt hàng, phiên bản, lượng, giá, hiệu lực và điều khoản.
2. **Dữ liệu được chuyển:** đúng nguồn, mapping, đơn vị, tiền tệ, loại chứng từ và tham chiếu.
3. **Chứng từ thực thi ở S/4HANA:** đúng purchase contract hoặc loại đích đã chọn, đúng PO tham chiếu, điều kiện giá thực sự có hiệu lực và trạng thái cho phép sử dụng.

Đầu ra của bài là một hồ sơ đối chiếu đủ để trả lời: giá và điều khoản đã thương lượng có được áp dụng đúng cho lần mua cụ thể không; nếu sai, sai ở nguồn, ở chuyển đổi hay ở xác định giá tại đích?

Sau bài học, người học có thể:

- Phân biệt sourcing event, bid, award, contract workspace, purchase contract và purchase order.
- Theo dấu source line tới target item, kể cả khi một award tách thành nhiều chứng từ.
- Chuẩn hóa lượng và giá theo đúng order unit, order price unit và price unit.
- Đối chiếu discount, surcharge, freight, scale, validity và pricing date mà không cộng giá trùng.
- Phân biệt điều khoản thanh toán, giao hàng và nội dung pháp lý với các trường thực thi đã tích hợp.
- Lập bằng chứng, phân loại sai lệch, giao owner và kiểm thử lại sau correction.

Trong chương “Mua sắm và công tác”, bài này tập trung vào SAP Ariba Sourcing/Contracts và mua hàng tại S/4HANA. SAP Concur không nằm trong tuyến chứng từ của tình huống này. Các ví dụ không giả định chi phí công tác từ Concur được tạo thành purchase contract.

## 2. Xác định đúng tuyến tích hợp trước khi so sánh

### 2.1. Các đối tượng có tên gần nhau nhưng vai trò khác nhau

| Đối tượng | Vai trò trong bài | Không tự chứng minh điều gì? |
|---|---|---|
| Sourcing project/event | Tổ chức quá trình yêu cầu và đánh giá chào giá | Chưa chứng minh đã có award cuối cùng hoặc đơn mua |
| Supplier bid/quotation | Đề nghị thương mại của supplier | Chưa phải lựa chọn đã phê duyệt của buyer |
| Award | Kết quả lựa chọn supplier, item, lượng và giá được chấp thuận | Chưa chứng minh mọi trường đã vào đúng S/4HANA |
| Contract workspace trong SAP Ariba Contracts | Không gian quản lý hồ sơ, quy trình và tài liệu hợp đồng | Chưa đồng nghĩa đã có purchase contract hoạt động ở ERP |
| Contract line item document, nếu được sử dụng | Dữ liệu dòng hợp đồng có cấu trúc trong quy trình tương ứng | Không bảo đảm mọi term đều có mapping đích |
| Purchase contract tại S/4HANA | Thỏa thuận mua dài hạn có điều kiện và hiệu lực theo thiết kế | Chưa phải một lần giao hàng/nhận hàng cụ thể |
| PO hoặc release order tham chiếu contract | Đặt mua lượng cụ thể, có điều kiện thực thi của lần mua | Không tự chứng minh hàng đã nhận hoặc invoice đã được post |
| Integration confirmation | Phản hồi tạo/cập nhật chứng từ theo giao diện | Không thay kiểm tra giá trị thương mại và approval |

Tài liệu SAP mô tả award có thể được chuyển dưới dạng `QuoteMessage` để tạo follow-on document như PO, contract hoặc scheduling agreement; lựa chọn loại đích và cross-reference là một phần của thiết kế tích hợp. Vì vậy không được ép mọi tuyến sourcing phải đi qua cùng một loại contract. [SAP Learning — Exploring Quote Message/Award](https://learning.sap.com/courses/configuring-sap-ariba-strategic-sourcing-transaction-data-integration/exploring-quote-message-award)

### 2.2. Ba tuyến cần nhận diện

| Tuyến minh họa | Nguồn/đích chính | Nội dung cần đối chiếu |
|---|---|---|
| Award trực tiếp sang follow-on document | SAP Ariba Sourcing → tích hợp → PO/contract/scheduling agreement theo cấu hình | Award đã chọn, document type/category, source line, target item và điều kiện được hỗ trợ |
| Hợp đồng qua SAP Ariba Contracts | Workspace/line items được publish → tích hợp phù hợp → purchase contract ở S/4HANA | Phiên bản hợp đồng, line items, dữ liệu master, confirmation và trạng thái contract đích |
| PO gọi hàng từ contract | Purchase contract ở S/4HANA → PO tham chiếu contract/item | Reference, lượng gọi hàng, giá cho pricing date/plant/quantity của PO và mọi thay đổi sau đó |

Trong scope item 4AZ, SAP hỗ trợ luồng hợp đồng từ SAP Ariba Contracts sang S/4HANA bằng thiết kế và giao diện tương ứng. Các document type như `PurchaseContractRequest` trong tài liệu này không nên được thay bằng `QuoteMessage` chỉ vì cả hai đều liên quan sourcing và contract. [SAP — Contract Management with SAP Ariba Contracts (4AZ)](https://help.sap.com/docs/sisgw/sap-ariba-cloud-integration-gateway-overview-guide/contract-management-with-sap-ariba-contracts-4az-b53b9f5be12e487eb3b2552d72a7756a)

Tình huống chính của bài giả định tổ chức đã có một tuyến được triển khai để tạo **purchase contract tại S/4HANA**, sau đó tạo PO tham chiếu contract này. Bài tập đối chiếu các kết quả quan sát được; không yêu cầu bật scope item, đổi middleware hoặc triển khai API trong khi học.

Không gộp hướng tích hợp ngược vào hướng đang kiểm tra. Ví dụ, nhập purchase contract từ S/4HANA vào SAP Ariba để tạo compliance contract là một khả năng khác, cần được cấu hình riêng. Sự tồn tại của chức năng đó không chứng minh hợp đồng của tình huống đã được gửi từ Ariba sang S/4HANA. [SAP — Enable Import of Purchase Contracts](https://help.sap.com/docs/buying-invoicing/managing-contract-compliance/8ab802bc9b1c4ccd98cc7e2a12d3d84e.html?locale=en-US&state=PRODUCTION&version=2608)

### 2.3. Sơ đồ truy vết

```mermaid
flowchart LR
    A["Award/điều khoản được duyệt<br/>event + award + source line + version"] --> B["Tuyến tích hợp đã xác định<br/>payload + mapping + correlation"]
    B --> C["Purchase contract S/4HANA<br/>contract + item + condition validity"]
    C --> D["PO tham chiếu contract/item<br/>quantity + pricing context"]
    D --> E["Receipt và invoice về sau<br/>kiểm tra ảnh hưởng nghiệp vụ"]
    B --> F["Confirmation và log"]
    F --> G["Hồ sơ đối chiếu"]
    A --> G
    C --> G
    D --> G
```

Nếu thực tế dùng award tạo PO trực tiếp, bỏ nút purchase contract khỏi đường thực thi và vẫn giữ các kiểm tra nguồn–mapping–PO. Không tạo số contract giả trong bảng chỉ để sơ đồ trông đầy đủ.

## 3. Khóa phạm vi, phiên bản và nguồn có thẩm quyền

### 3.1. Manifest cho lần đối chiếu

Trước khi đọc giá, ghi lại các thông tin:

| Nhóm | Nội dung cần khóa |
|---|---|
| Hệ thống | Ariba realm/site; S/4HANA business system/client; release; môi trường test hay production |
| Tuyến | Award-to-PO/contract hay Contracts-to-purchase-contract; middleware và giao diện đang dùng |
| Tổ chức | Company code; purchasing organization; purchasing group; plant; supplier/partner |
| Chứng từ | Event/project; award ID/version; workspace/line item version nếu có; target contract/item; PO/item |
| Thời điểm | Phiên bản được phê duyệt; thời điểm gửi/nhận; ngày tạo; validity; pricing date dùng để so sánh |
| Đơn vị | Order quantity UoM; base UoM; price UoM; price unit; conversion đã xác minh |
| Giá | Currency; gross/net; condition types; calculation base; scales; rounding; tax và cost được tính riêng |
| Điều khoản | Payment terms; Incoterms code/version/location nếu dùng; delivery dates; nội dung chỉ giữ bằng tài liệu |
| Trạng thái | Award approval; publish/send; integration response; contract approval/release; PO workflow/output |
| Quyền | Người xem nguồn; owner thương mại, master data, MM và integration; người có quyền sửa |

Release và nội dung được hỗ trợ là thành phần của phạm vi. Không lấy hướng dẫn của một adapter đời cũ để khẳng định mọi cloud API hiện tại truyền cùng trường. Cũng không dùng tính năng mới nhất của tài liệu làm bằng chứng tính năng đã bật ở tenant đang kiểm tra.

### 3.2. Không chọn nguồn theo chỗ nào có giá thấp hơn

Nguồn có thẩm quyền là phiên bản được phê duyệt cho giao dịch, không phải bid đầu tiên, bản Excel mới tải hoặc màn hình có số mong muốn.

Ví dụ, supplier gửi bid v1 giá 1.250.000 VND/100 EA, sau đàm phán có v2 giá 1.200.000 VND/100 EA được award. So sánh PO với v1 rồi kết luận PO “tiết kiệm 50.000” làm mất ý nghĩa kiểm tra. Phải lưu quan hệ v2 → award → hợp đồng → PO.

Nếu tài liệu đã ký và line items có cấu trúc mâu thuẫn, không tự chọn một bên. Ghi rõ phiên bản, nội dung mâu thuẫn và giao sourcing/contract owner xác nhận cách giải quyết theo thẩm quyền. Đội tích hợp không có quyền tự quyết giá thương lượng.

### 3.3. Chuỗi khóa nên lưu

```text
source business system / realm
  + event/project ID
  + award ID và version
  + source line ID
  + supplier awarded identity
  -> message/correlation ID và thời điểm
  -> target business system
  -> purchase contract number + item
  -> PO number + item + contract reference
```

Đây là mô hình khóa nghiệp vụ minh họa, không phải một payload/API chuẩn để sao chép. Tên trường và kiểu dữ liệu thực phải lấy từ giao diện đã triển khai.

Một award có thể tách supplier, tổ chức hoặc item thành nhiều chứng từ. Một item cũng có thể có nhiều điều kiện theo thời gian. Vì vậy, không mặc định quan hệ một event bằng một contract bằng một PO. Lưu cả quan hệ cha–con và control totals theo phạm vi hợp lệ.

## 4. Bốn lớp đơn vị phải đọc riêng

### 4.1. Order unit, base unit, order price unit và price unit

| Thành phần | Câu hỏi nó trả lời | Ví dụ trong bài |
|---|---|---|
| Base UoM | Hệ thống quản lý quantity nền tảng bằng gì? | EA |
| Order UoM | Quantity đặt mua đang được biểu diễn bằng gì? | CTN, thùng của đúng material này |
| Order price UoM | Giá áp dụng trên đơn vị vật lý nào? | EA |
| Price unit | Amount đó áp dụng cho bao nhiêu đơn vị giá? | 100 EA cho 1.200.000 VND |

**Price UoM** là loại đơn vị; **price unit** là mẫu số định lượng. “100” không phải mã đơn vị. EA không có nghĩa mặc nhiên giá trên 1 EA.

SAP phân biệt order unit với order price unit; nếu chúng khác nhau cần conversion phù hợp để xác định giá và kiểm tra invoice. [SAP — Units of Measure in Purchase Orders](https://help.sap.com/docs/SAP_S4HANA_CLOUD_PE/af9ef57f504840d2b81be8667206d485/af7eb65334e6b54ce10000000a174cb4.html)

### 4.2. Công thức chuẩn hóa

Giả sử:

- Q_order là lượng theo order UoM.
- c là số EA tương đương 1 order UoM, đã được xác minh cho material và quy cách.
- Q_price là lượng quy đổi sang price UoM; trong ví dụ price UoM là EA.
- P là amount cho N price units.
- Các điều kiện khác được tính riêng theo base và thứ tự đã định nghĩa.

```text
Q_price = Q_order × c
Giá gốc trên 1 price UoM = P / N
Giá trị gốc = Q_price × P / N
```

Nếu giá UoM không phải base UoM, cần conversion giữa quantity và price UoM phù hợp; không ép mọi bài toán qua một conversion cố định. Cần giữ numerator, denominator và chiều quy đổi theo nhãn hiển thị/API thực tế.

Kiểm tra bằng một đẳng thức vật lý dễ hiểu: **1 CTN = 12 EA**. Nếu trường kỹ thuật dùng tỷ lệ ngược, mapping phải phản ánh đúng chiều của trường đó. Không sao chép “12/1” từ một nơi sang nơi khác khi hai nơi định nghĩa numerator/denominator khác nhau.

### 4.3. Mã giống chưa chắc nghĩa giống, mã khác chưa chắc sai

CTN trong bài là ký hiệu đào tạo cho “thùng chứa 12 EA của MAT-P01”. Không khẳng định mọi SAP system có mã commercial UoM CTN hoặc mọi thùng đều bằng 12 chiếc.

Cần kiểm tra:

- Mã external UoM được nguồn gửi.
- Mã internal/commercial UoM ở S/4HANA.
- Cross-reference/standard code dùng trong tuyến tích hợp.
- Alternative UoM và conversion cho material.
- Quy cách đóng gói supplier thực tế.
- Ngày/phiên bản master data nếu quy cách đã thay đổi.

Một mã “BOX” từ supplier có thể là hộp 10 EA, trong khi mã đóng gói ở ERP đang là 12 EA. Chỉ dịch chữ BOX thành “thùng” không giải quyết khác biệt này. Ngược lại, nguồn dùng một mã chuẩn và đích dùng mã nội bộ khác vẫn có thể đúng nếu mapping và lượng quy đổi được chứng minh.

### 4.4. Các phép kiểm tra nhanh

| Phép thử | Kết quả kỳ vọng | Lỗi thường bắt được |
|---|---|---|
| Một order unit quy ra bao nhiêu base units? | Đúng quy cách material/supplier được duyệt | Sai carton size |
| Giá chia price unit ra giá trên 1 EA là bao nhiêu? | Đúng giá thương mại chuẩn hóa | Mất mẫu số 100 |
| Q × đơn giá chuẩn có bằng gross value không? | Bằng trong giới hạn rounding đã định nghĩa | Ghép sai UoM hoặc price unit |
| Đổi biểu diễn EA ↔ CTN có giữ lượng vật lý không? | 500 CTN = 6.000 EA trong ca chính | Chỉ đổi mã mà không đổi quantity |
| Giá trên CTN và giá trên EA có tương đương không? | 144.000 VND/CTN = 12.000 VND/EA trước discount | So hai số khác cơ sở |
| Tỷ lệ quantity và amount có bất thường không? | Sai lệch được giải thích | Sai hệ số 10, 12, 100 hoặc 1.000 |

Không sửa quantity để bù một giá trị sai, hoặc sửa net price để bù conversion sai. Hai lỗi ngược chiều có thể làm tổng tiền đúng nhưng receipt, tồn kho và invoice về sau vẫn sai.


## 5. Đọc giá như một cấu trúc điều kiện

### 5.1. Giá trên award không luôn là giá dùng trực tiếp để đặt mua

Một event có thể hiển thị nhiều giá trị: unit price, extended price, total cost, giá đánh giá đã cộng yếu tố nội bộ, discount, surcharge, tooling hoặc score. Chỉ các trường được xác định trong thiết kế mới được dùng làm điều kiện mua.

Ví dụ, “evaluated total cost” có thể cộng chi phí rủi ro hoặc quy đổi phục vụ chọn supplier. Không lấy tổng đánh giá đó chia quantity để tạo PO price nếu phương án mua được phê duyệt vẫn dùng base price và các condition riêng.

Tài liệu SAP về product sourcing phân biệt term có tham gia pricing conditions và các kiểu term cần mapping tương ứng; một term hiển thị trên event không vì thế tự được truyền thành condition tại ERP. Một số percentage/quantity/decimal terms cần mapping phù hợp, kể cả custom mapping cho các trường hợp được nêu trong tài liệu. [SAP — About Creating Sourcing Projects and Events in Product Sourcing](https://help.sap.com/docs/strategic-sourcing/sap-ariba-product-sourcing/about-creating-sourcing-projects-and-events-in-product-sourcing)

### 5.2. Những thuộc tính phải kiểm tra cho từng condition

| Thuộc tính | Ví dụ câu hỏi |
|---|---|
| Ý nghĩa | Giá hàng, giảm giá thương mại, phụ phí, cước, thuế hay chỉ số phục vụ đánh giá? |
| Cấp | Header, item, plant hoặc một condition record cụ thể? |
| Cách tính | Amount, phần trăm, amount trên một lượng, fixed amount hay công thức? |
| Currency | Cùng currency với document hay cần phép chuyển đổi được kiểm soát? |
| Quantity/UoM/price unit | 1.200.000 VND trên 100 EA hay trên 1 CTN? |
| Base | 5% tính trên gross goods hay trên goods cộng freight? |
| Dấu | Discount làm giảm hay tăng giá trị trong logic đã định nghĩa? |
| Thứ tự | Condition nào tính trước và condition nào làm base của condition sau? |
| Validity | Khoảng ngày nào được áp dụng, có overlap/gap không? |
| Scale | From-scale, to-scale hay một cách tính khác được hỗ trợ? |
| Trạng thái | Active, inactive, statistical, excluded, manual hay được xác định từ nguồn khác? |
| Đích thực tế | Condition type và schema nào; có vào net value hoặc cost riêng không? |

Mã condition phải dùng cấu hình thật. Ký hiệu GROSS, DISC và FREIGHT trong ví dụ là nhãn phân tích, không phải lời khẳng định mỗi hệ thống có sẵn đúng mã đó. Một tên condition quen thuộc cũng chưa đủ chứng minh base, account key hoặc cách cộng vào giá giống môi trường khác.

### 5.3. Giữ discount đúng một lần

Hai cách biểu diễn có thể tương đương về goods amount:

- Gross 1.200.000 VND/100 EA và discount 5% trên goods.
- Giá sau discount 1.140.000 VND/100 EA, không giảm thêm 5%.

Cả hai cho 11.400 VND/EA sau discount trong tình huống đơn giản. Tuy nhiên, chỉ được coi là tương đương nếu thiết kế cho phép cách biểu diễn đó và vẫn giữ đủ thông tin, traceability và approval.

Nếu lấy 1.140.000 làm base rồi giảm tiếp 5%, đơn giá xuống 10.830 VND/EA. Với 6.000 EA, goods amount thành 64.980.000 VND, thấp hơn kỳ vọng 3.420.000 VND. Tổng tiền thấp hơn không chứng minh người mua đã đạt thêm savings: có thể là discount bị áp dụng hai lần.

### 5.4. Freight, tax và cash discount cần cơ sở riêng

- **Freight:** kiểm tra đã nằm trong giá hàng hay tách riêng, tính trên quantity/value hay fixed amount, ai là cost vendor và có phải planned delivery cost trong SAP không.
- **Tax:** kiểm tra theo tuyến thuế và cấu hình thực; không dùng gross including tax để so trực tiếp với goods net excluding tax.
- **Cash discount:** gắn điều kiện thanh toán và cơ sở tính/điều kiện hưởng theo quy trình FI; không coi luôn là trade discount giảm PO goods price.
- **Rebate/điều chỉnh hồi tố:** không tự trừ khỏi từng PO khi còn phụ thuộc settlement, volume hoặc điều khoản khác.

Bài không đưa một thuế suất pháp định. Các phép tính chính đều trước thuế và không giả định đã thanh toán. Nếu cần kiểm chứng tax hoặc payment thực tế, phải bổ sung dữ liệu và quy trình chuyên môn tương ứng.

### 5.5. Giá trị đúng chưa đủ khi cấu trúc sai

Giả sử mapping làm quantity giảm một nửa nhưng unit price tăng gấp đôi. Extended value vẫn đúng. Receipt sẽ dự kiến sai lượng; invoice quantity và giá trị unit có thể sai; reporting savings hoặc consumption cũng sai.

Vì vậy kiểm tra tối thiểu cả bộ:

```text
Material/line identity
+ quantity và UoM
+ conversion
+ amount, currency, price UoM, price unit
+ điều kiện và base
+ validity và pricing context
+ extended values
```

Không chỉ so “total nguồn = total đích”.

## 6. Tình huống chính: hợp đồng và lần gọi hàng

### 6.1. Phạm vi và giả định đào tạo

Toàn bộ mã trong phần này là dữ liệu giả lập, không phải chứng từ có thật. Không cộng tình huống biến thể ở các mục sau vào ca chính.

- Sourcing event: EV-26-P01; award đã phê duyệt: AWD-26-P01, version 2.
- Source line: SRC-10; material MAT-P01; supplier đã chọn: SUP-A.
- Business system đích: S4-TRAIN; company CL10; purchasing organization P100; plant PL10.
- Supplier ERP được mapping hợp lệ: V1000; mọi quan hệ ID phải có chứng cứ trong môi trường thật.
- Contract đích minh họa: CT-26-P01/item 10, dạng quantity contract trong thiết kế của ca.
- PO gọi hàng minh họa: PO-26-P01/item 10, tham chiếu đúng CT-26-P01/item 10.
- Currency: VND; amount trước thuế; không có FX.
- Quantity và amount không có rounding lẻ trong ca chính.
- Hàng tiêu chuẩn, không phải consignment, service hierarchy, central contract hay subcontracting.
- Contract và condition được duyệt, có hiệu lực cho lần mua theo giả định; đây là dữ kiện để tính, không thay việc kiểm tra trạng thái trong hệ thống thật.

### 6.2. Dữ liệu thương mại được phê duyệt

| Thành phần | Giá trị nguồn chuẩn |
|---|---|
| Material và quy cách | MAT-P01; đúng quy cách đã phê duyệt |
| Contract target quantity | 1.000 CTN |
| Quy đổi của MAT-P01 | 1 CTN = 12 EA |
| Lượng tương đương target | 12.000 EA |
| Contract validity | 01/01/2026–31/12/2026 |
| Condition validity cho ca chính | 01/01/2026–30/06/2026 |
| Base/gross goods price | 1.200.000 VND trên 100 EA |
| Trade discount | 5% của gross goods value |
| Freight riêng | 1.000 VND/EA, trên lượng gọi hàng; không được bao gồm trong base goods price rồi cộng lần nữa |
| Bên thu freight | V1000 trong giả định ca; cần kiểm tra partner/cost vendor thực tế nếu khác |
| Payment terms thương mại | 30 ngày thuần, baseline là ngày hóa đơn theo quy ước ca; không có cash discount |
| Delivery term cần đối chiếu | DAP, version 2020, location “Kho PL10, địa chỉ đã xác nhận” theo hồ sơ ca |
| Phần pháp lý khác | Giữ tại tài liệu hợp đồng đúng phiên bản; chỉ trường có mapping được kỳ vọng thành dữ liệu thực thi |

Các nhãn delivery term được dùng để kiểm tra việc lưu và chuyển code/version/location. Bài không suy diễn trách nhiệm pháp lý hoặc chi phí chỉ từ ba chữ DAP; điều khoản và cách giá freight được duyệt vẫn phải được đọc đầy đủ.

### 6.3. Dữ liệu của lần gọi hàng

| Trường | Giá trị kỳ vọng |
|---|---|
| PO order quantity | 500 CTN |
| Quantity tương đương | 6.000 EA |
| Order UoM | CTN theo mapping của ca |
| Order price UoM | EA |
| Price unit | 100 |
| Pricing date dùng trong phép kiểm tra | 15/06/2026 |
| Delivery schedule | 300 CTN ngày 20/06; 200 CTN ngày 25/06 |
| Contract reference | CT-26-P01/item 10 |
| Plant | PL10 |
| Payment term code giả lập | PT30, với cấu hình đã xác minh đúng quy tắc thương mại của ca |
| Delivery term | Code, version và location như nguồn đã phê duyệt |

PT30 là mã đào tạo. Không khẳng định mã đó có sẵn trong SAP hoặc cứ chọn mã chứa “30” là đạt điều khoản. Cần kiểm tra cấu hình, baseline và kết quả ở giai đoạn invoice/payment tương ứng.

### 6.4. Tính kỳ vọng độc lập trước khi nhìn tổng đích

```text
Quantity price UoM = 500 CTN × 12 EA/CTN = 6.000 EA

Gross goods price = 1.200.000 / 100 = 12.000 VND/EA
Gross goods value = 6.000 × 12.000 = 72.000.000 VND

Trade discount = 72.000.000 × 5% = 3.600.000 VND
Goods net = 72.000.000 − 3.600.000 = 68.400.000 VND

Freight riêng = 6.000 × 1.000 = 6.000.000 VND

Tổng thương mại trước thuế trong phạm vi goods + freight
= 68.400.000 + 6.000.000 = 74.400.000 VND
```

Giá hàng sau discount trên 100 EA là 1.140.000 VND. Giá hàng sau discount trên 1 CTN là 136.800 VND.

**74.400.000 VND là tổng kiểm soát thương mại theo giả định ca**, không phải lời khẳng định một trường “Net Value” cụ thể trong mọi app SAP luôn hiển thị con số này. Nếu freight là planned delivery cost được trình bày riêng, phải đối chiếu goods 68,4 triệu và freight 6 triệu ở đúng thành phần. Không lấy một tổng goods-only 68,4 triệu rồi báo thiếu 6 triệu khi cước đã có ở phần cost.

Target contract 1.000 CTN không phải quantity của lần PO này. Không tính invoice hoặc giá trị gọi hàng bằng toàn bộ 12.000 EA khi PO chỉ đặt 6.000 EA. Phần target còn lại cũng không tự là hàng đã nhận hoặc công nợ supplier.

### 6.5. So sánh bốn lớp cho ca chính

| Nội dung | Nguồn được duyệt | Payload/mapping kỳ vọng | Contract đích kỳ vọng | PO gọi hàng kỳ vọng |
|---|---|---|---|---|
| Identity | SRC-10, MAT-P01, SUP-A | Giữ tham chiếu và map supplier/material đúng | Item 10, MAT-P01, V1000 | Đúng material/supplier và contract item |
| Quantity | Target 1.000 CTN | Không biến target thành lượng PO | Target 1.000 CTN hoặc biểu diễn tương đương được phép | 500 CTN = 6.000 EA |
| Giá | 1.200.000/100 EA | Giữ amount + currency + UoM + denominator | Condition có ý nghĩa tương đương | Kết quả cho quantity/date/plant của PO |
| Discount | 5% trên gross goods | Map đúng loại/base/dấu | Condition đúng hiệu lực | Giảm đúng 3,6 triệu, một lần |
| Freight | 1.000/EA riêng | Không mất hoặc nhân đôi | Điều kiện/đối tượng đích theo thiết kế | 6 triệu ở thành phần được quy định |
| Thời gian | Contract cả năm, giá ca chính đến 30/06 | Không chỉ gửi contract end rồi bỏ condition end | Hai lớp hiệu lực được lưu đúng | Pricing date 15/06 chọn giá ca chính |
| Điều khoản | PT30 semantic, delivery term đầy đủ | Field mapping được xác nhận | Đúng dữ liệu đã hỗ trợ và phần giữ bằng tài liệu | Được kiểm tra ở header/item phù hợp |
| Trạng thái | Đã duyệt version 2 | Đúng message/version được xử lý | Đúng version, approval và trạng thái sử dụng | Workflow/output theo chính sách thật |

Đích có thể dùng biểu diễn lượng/giá khác nguồn nếu giao diện cho phép và vẫn giữ nghĩa. Ví dụ, 500 CTN và 6.000 EA không bằng nhau về số nhưng tương đương vật lý trong ca này. Quyền dùng alternative UoM và tác động tới receipt/invoice vẫn phải được xác minh.

## 7. Những sai lệch bắt được bằng ca chính

Các biến thể dưới đây độc lập. Mỗi dòng mô tả một lỗi so với ca chính, không cộng dồn tất cả lỗi.

| Mã | Quan sát tại đích | Kết quả hoặc rủi ro | Kết luận đối chiếu |
|---|---|---|---|
| E01 | Giữ amount 1.200.000 nhưng price unit = 1 EA | Gross goods 7,2 tỷ thay vì 72 triệu trước discount | Mất mẫu số 100; lỗi nghiêm trọng |
| E02 | 500 CTN nhưng conversion 1 CTN = 10 EA | Lượng giá 5.000 EA; goods net 57 triệu; freight 5 triệu; tổng 62 triệu | Sai quy cách; thiếu 12,4 triệu so tổng ca nhưng không sửa bằng price |
| E03 | PO không tham chiếu contract, lấy giá từ nguồn khác | Có thể cùng giá hôm nay nhưng sai traceability/consumption | Chưa đạt dù amount trùng |
| E04 | Dùng net price 1.140.000/100 EA rồi giảm thêm 5% | Goods net 64,98 triệu; freight 6 triệu; tổng 70,98 triệu | Double discount 3,42 triệu |
| E05 | Discount bị bỏ | Goods 72 triệu; freight 6 triệu; tổng 78 triệu | Cao hơn kỳ vọng 3,6 triệu |
| E06 | Freight tính 1.000/CTN thay vì /EA | Freight 0,5 triệu; tổng 68,9 triệu | Thiếu 5,5 triệu do sai UoM của cost |
| E07 | Freight đã nằm trong một giá landed rồi cộng thêm 6 triệu | Total tăng trùng theo cách giá đã gộp | Cần tách base và cost, không chỉ nhìn một amount |
| E08 | Contract có hiệu lực đến 31/12, condition cũ đến 30/06 nhưng PO tháng 07 dùng giá cũ | Sai kỳ giá có thể xảy ra | Kiểm tra pricing context và condition validity |
| E09 | Payment code có chữ “30” nhưng baseline khác thỏa thuận | Ngày đến hạn có thể sai dù giá khớp | So ý nghĩa code, baseline và kết quả invoice |
| E10 | Delivery code đúng, location bị cắt hoặc để trống | Điều khoản chưa đầy đủ | Kiểm tra cả code/version/location và tài liệu |
| E11 | Header supplier đúng nhưng một source line bị map sang material khác | Total có thể trùng nhưng mua sai hàng | Line-level identity phải fail |
| E12 | Integration báo thành công; contract đang chờ approval | Có target ID nhưng chưa đủ điều kiện sử dụng | Tách technical status và business readiness |

E01 sau discount giả định 5% và freight đúng sẽ có goods net 6.840.000.000 VND, tổng thương mại 6.846.000.000 VND. Con số cực lớn giúp phát hiện lỗi, nhưng kiểm tra price unit vẫn cần thực hiện cho mặt hàng giá nhỏ vì lỗi hệ số có thể ít lộ hơn.

E02 cho thấy tổng thấp hơn không tự là savings: quantity đã giảm từ 6.000 xuống 5.000 EA. Nếu thay đơn giá để đưa total về 74,4 triệu, hệ thống vẫn kỳ vọng sai lượng vật lý.

Khi ghi lỗi, lưu observed value, expected value, cơ sở tính, phiên bản và layer đầu tiên xuất hiện khác biệt. Không chỉ ghi “giá sai” rồi giao toàn bộ cho integration team.


## 8. Hiệu lực, bậc giá và ngữ cảnh xác định giá

### 8.1. Contract validity khác condition validity

Trong ca chính:

- Contract có hiệu lực từ 01/01 đến 31/12/2026.
- Bộ giá dùng để tính chỉ có hiệu lực từ 01/01 đến 30/06/2026.
- PO có pricing date 15/06/2026.

Contract còn hiệu lực vào tháng 07 không chứng minh condition cũ vẫn đúng. Ngược lại, một condition có ngày phù hợp cũng chưa đủ nếu contract/item không ở trạng thái được sử dụng.

Khi đối chiếu, giữ ít nhất document date, pricing date hoặc date control liên quan, delivery date, contract validity và condition validity. Không mặc định tất cả đều lấy ngày tạo PO hoặc ngày giao hàng. Cách xác định ngày phải kiểm tra trong quy trình/cấu hình thực tế.

### 8.2. Biến thể ngày giá độc lập

Giữ lượng 500 CTN = 6.000 EA, discount 5%, freight 1.000/EA. Bổ sung hai kỳ giá được phê duyệt:

| Kỳ | Gross goods price |
|---|---:|
| 01/01–30/06/2026 | 1.200.000 VND/100 EA |
| 01/07–31/12/2026 | 1.300.000 VND/100 EA |

Nếu ngữ cảnh được xác nhận dùng pricing date 10/07:

```text
Gross goods = 6.000 × 1.300.000 / 100 = 78.000.000
Discount = 78.000.000 × 5% = 3.900.000
Goods net = 74.100.000
Freight = 6.000.000
Tổng thương mại trước thuế = 80.100.000 VND
```

Chênh so với ca tháng 06 là 5.700.000 VND sau discount. Không kết luận đây là lỗi tích hợp chỉ vì số lớn hơn. Nếu condition kỳ 2 là nguồn được duyệt và pricing context đúng, chênh có thể là kết quả hợp lệ.

Ngược lại, nếu PO tháng 07 vẫn dùng kỳ 1, phải kiểm tra:

1. Payload đã có kỳ 2 chưa?
2. Contract đích có đúng khoảng thời gian và đúng item/plant không?
3. Có overlap hoặc gap ngày giữa hai condition không?
4. PO đang giữ giá đã copy, đang pricing lại hay có manual override?
5. Date control và reference thực tế của PO là gì?
6. Có thay đổi được phê duyệt giữ giá cũ cho riêng PO này không?

Việc xác định giá ở contract và kết quả lưu trên PO cần được xem riêng. SAP phân biệt time-dependent conditions ở contract với conditions của PO; không suy ra chỉ sửa contract là toàn bộ PO cũ tự mang giá mới. [SAP — Maintaining Conditions](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/e47fb65334e6b54ce10000000a174cb4.html)

### 8.3. Biến thể scale độc lập

Không áp dụng thêm scale này vào ca tháng 07. Trong bài tập scale, giả định cùng ngày hợp lệ và dùng **from-scale trên lượng của từng PO sau quy đổi sang EA**, áp một mức cho toàn bộ quantity PO:

| Quantity PO theo EA | Gross goods price |
|---|---:|
| Từ 0 đến dưới 6.000 EA | 1.250.000 VND/100 EA |
| Từ 6.000 EA trở lên | 1.200.000 VND/100 EA |

Discount vẫn 5% trên gross goods; freight vẫn 1.000/EA.

| PO trong biến thể | Lượng EA | Mức giá được chọn | Goods net | Freight | Tổng trước thuế |
|---|---:|---:|---:|---:|---:|
| 400 CTN | 4.800 | 1.250.000/100 EA | 57.000.000 | 4.800.000 | 61.800.000 |
| 500 CTN | 6.000 | 1.200.000/100 EA | 68.400.000 | 6.000.000 | 74.400.000 |

Ngưỡng 6.000 là **EA**, không phải CTN. Nếu bị đọc thành 6.000 CTN, PO 500 CTN sẽ không đạt bậc thấp hơn dù lượng tương đương đã là 6.000 EA.

Đây là quy tắc được định nghĩa riêng cho bài. Không thay bằng cumulative annual volume, giá theo lượng target contract hoặc graduated/tiered pricing. Một scale áp mức cho toàn quantity và một mô hình chia lượng qua nhiều bậc có thể cho số tiền khác nhau.

Các điểm phải kiểm tra với scale thật:

- Scale base là quantity hay value.
- Scale UoM/currency và price unit.
- From-scale hay to-scale; quy tắc tại đúng điểm biên.
- Áp theo một PO/item, nhóm item, tổng volume hay settlement theo hợp đồng.
- Tác động khi thay quantity sau khi đã tạo PO.
- Phạm vi chức năng được app, API và tuyến tích hợp hỗ trợ.

Điều kiện theo thời gian có thể có supplementary conditions và scales. Kiểm thử cả dưới ngưỡng, đúng ngưỡng và trên ngưỡng; không chỉ kiểm thử một lượng lớn luôn đạt giá tốt nhất. [SAP — Maintaining Time-Dependent Conditions](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/ea7fb65334e6b54ce10000000a174cb4.html)

### 8.4. Price simulation là một bằng chứng theo ngữ cảnh

Khi môi trường hỗ trợ, dùng chức năng mô phỏng giá của purchase contract với đúng pricing date, currency, quantity và plant. Lưu cả đầu vào lẫn kết quả. Một hình chụp chỉ có net price mà thiếu ngày/lượng/plant không đủ để giải thích PO khác giá. [SAP — Manage Purchase Contracts](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/91eb9b57aba49f2de10000000a44147b.html)

Nếu simulation đúng mà PO sai, tiếp tục kiểm tra reference, quantity, date control, pricing procedure, nguồn condition, inactive/exclusion và manual changes ở PO. Nếu simulation đã sai, truy ngược condition/mapping/master data trước khi coi PO là nguyên nhân đầu tiên.

Không dùng simulation để ghi đè approval thương mại. Nó chỉ chứng minh cách hệ thống tính với dữ liệu và cấu hình đã đưa vào.

## 9. Đối chiếu điều khoản: cùng mã chưa đủ, cùng chữ cũng chưa đủ

### 9.1. Payment terms

Một điều khoản thanh toán cần đọc cả:

- Nội dung thương mại đã phê duyệt.
- Mã điều khoản và cấu hình tại S/4HANA.
- Baseline date được xác định thế nào.
- Net days, fixed day hoặc quy tắc ngày liên quan nếu có.
- Cash discount và điều kiện hưởng, nếu có.
- Cấp dữ liệu và kết quả được dùng về sau ở invoice/FI.

Trong ca chính, PT30 phải mang đúng ý nghĩa “30 ngày thuần, baseline ngày hóa đơn” theo giả định. Nếu nguồn ghi “30 ngày sau khi nghiệm thu” hoặc “sau khi nhận hóa đơn hợp lệ”, không coi đó là tương đương chỉ vì đều có số 30.

Một mã payment terms được copy vào PO không chứng minh mọi invoice về sau có baseline đúng. Bằng chứng end-to-end cần kiểm tra kết quả ở giai đoạn invoice thích hợp, trong phạm vi được phép. Bài đối chiếu sourcing–chứng từ mua phải ghi rõ phần nào đã kiểm tra và phần nào cần follow-up với FI/AP.

Không trừ cash discount dự kiến khỏi giá mua để ép PO total khớp một số “savings”. Trade discount và điều kiện thanh toán là hai thành phần cần kiểm soát riêng.

### 9.2. Delivery terms và địa điểm

Giữ riêng code, version khi được sử dụng, location và địa chỉ giao hàng. Một location bị mất có thể làm trường đích thiếu nghĩa dù code vẫn đúng. Delivery address, plant, Incoterms location và supplier address cũng không tự là cùng một trường.

Trong ca chính:

| Thành phần | Cần thấy trong hồ sơ đối chiếu |
|---|---|
| Code | DAP theo nguồn đã duyệt |
| Version | 2020 trong dữ kiện ca |
| Location | Kho PL10, đúng địa chỉ đã xác nhận |
| Địa chỉ giao | Đúng nơi nhận của PO/schedule theo dữ liệu vận hành |
| Giá/cước | Rõ freight đã nằm trong giá hay là thành phần riêng |
| Nội dung tài liệu | Link đúng bản hợp đồng, không chỉ text bị rút gọn |

Nếu giao diện chỉ hỗ trợ một phần trường, phải nêu rõ dữ liệu nào được chuyển, dữ liệu nào được giữ và kiểm soát bằng tài liệu. Không tự nối tất cả thành một chuỗi dài rồi mặc định đích xử lý đúng như trường có cấu trúc.

### 9.3. Điều khoản header và item

Một contract có thể có nhiều material/plant với delivery terms khác nhau. Dữ liệu chỉ ở header không đủ nếu quy trình cần khác biệt từng item. Ngược lại, đưa header freight xuống mọi item như một fixed amount đầy đủ sẽ nhân chi phí.

Ví dụ độc lập: freight cố định 2.000.000 VND cho một chuyến hàng gồm hai item. Nếu mapping copy 2 triệu vào mỗi item, total thành 4 triệu. Cần quy tắc phân bổ hoặc biểu diễn header phù hợp đã được thiết kế; không tự chia đều nếu nguồn yêu cầu phân theo trọng lượng hoặc giá trị.

Tương tự, payment terms thường được kiểm tra ở cấp được quy trình hỗ trợ; không suy từ việc một term có trong source item rằng giao diện chắc chắn cho phép thực thi riêng ở từng PO item.

### 9.4. Nội dung pháp lý, attachment và trường thực thi

Hợp đồng có thể chứa bảo hành, phạt chậm giao, giới hạn trách nhiệm, bảo mật hoặc điều khoản chất lượng. Những nội dung này không tự trở thành condition, delivery tolerance hoặc payment block trong SAP.

Lập một ma trận:

| Điều khoản nguồn | Cách kiểm soát dự kiến | Bằng chứng cần có |
|---|---|---|
| Unit price, discount | Condition có cấu trúc nếu được hỗ trợ | Mapping, condition đích và phép tính |
| Payment terms | Field/code và quy tắc FI tương ứng | Code/config, dữ liệu PO và kiểm tra invoice khi có |
| Delivery term/location | Trường được hỗ trợ và hồ sơ vận hành | Giá trị header/item, location/address |
| Chất lượng/nghiệm thu | Trường kiểm soát hoặc quy trình được phê duyệt nếu có | Thiết kế cụ thể, owner và bằng chứng nghiệm thu |
| Điều khoản pháp lý chỉ bằng văn bản | Tài liệu và quy trình contract owner | Phiên bản, quyền truy cập và người xác nhận |
| Custom term chưa có mapping | Chưa được tự động thực thi | Gap đã ghi, phương án và approval |

Không giả định attachment luôn được chuyển. Trong phạm vi 4AZ Public Edition mà tài liệu SAP nêu, có những hạn chế riêng về attachments, thay supplier/document type và approval đích. Đây là giới hạn của tuyến/release tương ứng, không phải tuyên bố mọi SAP Ariba Contracts đều không có tài liệu đính kèm. [SAP — Contract Management with SAP Ariba Contracts: Feature Overview](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/f0f68b93bf4445679a23ab7748eab18c.html?q=purchase+requisition+workflow)

Cụ thể, tài liệu phạm vi này nêu thay supplier hoặc document type trong contract Ariba hiện có không được phản ánh sang đích theo cùng cách cập nhật thông thường, và contract chuyển sang chỉ hỗ trợ automatic approval ở S/4HANA Cloud Public Edition. Vì vậy không đề xuất “sửa supplier ở Ariba rồi approve tay ở S/4HANA” như cách xử lý mặc định. Kiểm tra release và thiết kế đúng trước khi chốt correction.

## 10. Quy trình đối chiếu thực hành

### Bước 1 — Chọn một giao dịch và khóa nguồn chuẩn

Chọn một award/contract version đã được phê duyệt. Lưu manifest, tuyến tích hợp và danh sách source lines. Nếu approval/version chưa rõ, ghi trạng thái chưa đủ cơ sở đối chiếu, không lấy một bid tạm làm expected result.

### Bước 2 — Tính expected result ngoài logic mapping

Từ điều khoản đã duyệt, tự chuẩn hóa quantity/price và tính goods, discount, cost theo quy tắc đã nêu. Không lấy payload sai làm nguồn để tự tạo lại cùng số sai.

Trong ca chính, các số kiểm soát là 6.000 EA; gross 72 triệu; discount 3,6 triệu; goods net 68,4 triệu; freight 6 triệu; tổng thương mại 74,4 triệu trước thuế.

### Bước 3 — Lập bản đồ dòng và master data

Kiểm tra supplier identity và business system, material/description/specification, item category, organization, plant và UoM mappings. Giữ mã nguồn và mã đích; không chỉ giữ tên hiển thị.

Kiểm tra UoM cross-reference theo đúng document type và môi trường. Template mapping mã đơn vị cần được kiểm tra riêng với material-specific conversion; mapping tên đơn vị không chứng minh quy cách đóng gói 12 EA. [SAP Learning — Quote Message/Award Cross-Reference UOM Template](https://learning.sap.com/courses/configuring-sap-ariba-strategic-sourcing-transaction-data-integration/maintaining-quote-message-award-integration-specific-cross-reference-unit-of-measure-uom-template)

### Bước 4 — Theo dấu message và transformation

Từ source ID tìm đúng message/correlation, thời điểm, destination và mapping version. Khi được cấp quyền, xem dữ liệu nguồn, dữ liệu sau chuyển đổi, phản hồi và target ID.

Xác định đầy đủ amount/currency/UoM/price unit, quantity, dates và condition components. Đừng chỉ tìm một chuỗi “1200000” trong payload rồi kết luận giá đã được truyền đúng.

`PricingConditions` và `AdvancedPriceConditions` là các cách biểu diễn xuất hiện trong các tài liệu/giao diện tương ứng. Cần xác định cái nào được tuyến hiện tại dùng và kiểu term nào hỗ trợ; không trộn hai cấu trúc hoặc tự nhân bản cùng condition để “chắc chắn truyền”. [SAP — QuoteMessage with Pricing Conditions](https://help.sap.com/docs/business-network-for-procurement/cxml-solutions/quotemessage-with-pricing-conditions)

### Bước 5 — Xem purchase contract đích

Dùng app/màn hình hiển thị phù hợp quyền và release; ví dụ Manage Purchase Contracts khi được triển khai, hoặc giao diện hiển thị contract tương ứng tại hệ thống có SAP GUI. Không yêu cầu một app luôn phải có ở mọi tenant.

Kiểm tra header và từng item, validity, conditions, scale, conversions, partner, trạng thái và source reference. Nếu contract có nhiều kỳ giá, không chỉ xem dòng đang hiện tại rồi kết luận toàn bộ năm đúng.

### Bước 6 — Kiểm tra PO tham chiếu

Xem PO header/item/schedule, contract number/item, quantity/UoM, order price unit, price unit, payment/delivery data và condition details. Dùng chức năng pricing analysis hoặc chi tiết nguồn condition mà môi trường hỗ trợ.

Một PO có cùng supplier/material nhưng thiếu contract reference chưa đạt traceability yêu cầu của ca. Nếu việc không tham chiếu là ngoại lệ được duyệt, phải có lý do, approval và cách kiểm soát consumption phù hợp.

Giá và điều kiện từ contract có thể được copy sang PO khi tham chiếu contract. Sau đó phải xem kết quả thực tế của PO, không chỉ xem contract hiện tại. [SAP — S/4HANA 2025 Feature Scope Description, Purchase Contract Management](https://help.sap.com/doc/e2048712f0ab45e791e6d15ba5e20c68/2025/en-US/FSD_OP2025_latest.pdf#page=153)

### Bước 7 — Đối chiếu quantity và components

So lượng vật lý trước, rồi gross, discount, goods net, freight/cost và tax scope. So cùng currency và cùng cách rounding. Nếu tổng đúng nhưng components sai, vẫn ghi exception.

Kiểm tra condition inactive/statistical hoặc excluded. Một condition hiện trong danh sách không chứng minh nó làm thay đổi net value. Cũng kiểm tra một amount không bị chứa sẵn trong giá gộp và được cộng lại lần nữa.

### Bước 8 — Kiểm tra terms và business readiness

So payment semantics, delivery term/location, schedule và phần điều khoản quản lý bằng tài liệu. Xem approval/release/output theo tuyến thực tế.

Phản hồi kỹ thuật và target ID chỉ chứng minh một giai đoạn đã xử lý theo giao diện. “Ready for use” cần đủ trạng thái nghiệp vụ và kiểm soát của tổ chức. Không phát hành PO sai cho supplier chỉ để kiểm thử luồng.

### Bước 9 — Ghi exception với layer đầu tiên sai

Ghi expected/observed, chênh, evidence và owner. Nếu nguồn đúng, payload đúng nhưng condition đích bị xác định khác, không giao sourcing sửa award để bù. Nếu nguồn đã sai, sửa mapping để làm giá trông đúng sẽ che sai quyết định thương mại.

### Bước 10 — Correction và retest trong quyền được giao

Correction có thể là dữ liệu nguồn, master, mapping, condition, reference hoặc thao tác quy trình. Người có thẩm quyền chọn và phê duyệt phương án. Retest từ cùng loại nguồn với version rõ ràng, kiểm tra không tạo trùng và không làm mất các dữ liệu trước đó.

Nếu đã có receipt/invoice, đánh giá tác động trước khi thay PO/contract. Không hủy hoặc đảo chứng từ chỉ vì bảng so sánh có một ô fail. Chuyển tình huống cho MM/FI và owner nghiệp vụ với đầy đủ lịch sử.

### Bước 11 — Chốt hồ sơ và phạm vi đã chứng minh

Kết quả nên tách:

- **Technical transfer:** message, confirmation, target ID và dữ liệu được xử lý.
- **Commercial reconciliation:** identity, units, price, conditions và terms đạt hay còn exception.
- **Business use:** trạng thái approval/release/output và phạm vi đã kiểm tra.
- **Downstream follow-up:** receipt, invoice, payment hoặc consumption chưa phát sinh/chưa kiểm tra.

Các nhãn này là cách báo cáo trong bài, không phải bộ status chuẩn bắt buộc của SAP.


## 11. Xác định nguyên nhân theo lớp, không theo phỏng đoán

### 11.1. Ma trận chẩn đoán

| Nguồn duyệt | Payload sau chuyển đổi | Contract đích | PO | Vùng cần điều tra trước |
|---|---|---|---|---|
| Sai | Phản ánh đúng nguồn sai | Theo nguồn sai | Theo contract sai | Sourcing/contract owner xác minh và sửa nguồn theo approval |
| Đúng | Sai amount/UoM/denominator hoặc thiếu term | Theo payload sai | Theo contract sai | Mapping/interface và dữ liệu tham chiếu |
| Đúng | Đúng | Sai vì master/default/condition xử lý ở đích | Sai tương ứng | MM/master data/configuration và log inbound |
| Đúng | Đúng | Đúng | Sai reference/quantity/date/manual pricing | Tạo PO, xác định giá và thay đổi tại PO |
| Đúng | Đúng | Đúng | Giá đúng, terms sai | Cấp mapping/default/override của từng term |
| Chưa rõ version | Có target ID | Có nhiều phiên bản | Chưa biết dùng bản nào | Xác lập lineage và nguồn có thẩm quyền trước khi sửa giá |

Đây là thứ tự điều tra, chưa phải kết luận lỗi cá nhân. Một field bị ghi đè bởi logic mở rộng tại đích có thể khiến payload đúng nhưng chứng từ sai; một default hợp lệ có thể cho kết quả khác vì source không cung cấp trường cần thiết. Phải lưu bằng chứng để phân biệt.

### 11.2. Trường hợp giá bị ghi đè

Nếu PO price không bằng awarded price:

1. Kiểm tra source award version và field thực sự dùng để tạo giá.
2. Kiểm tra payload, price unit và reference tới quotation/contract.
3. Kiểm tra nguồn condition ở đích và pricing context.
4. Xem có manual condition, info record, logic mở rộng, default hoặc thao tác người dùng nào tác động.
5. So thời điểm tạo với thời điểm thay đổi.
6. Chỉ sau đó chọn correction tại layer phù hợp.

Không mặc định “SAP luôn ưu tiên contract” hoặc “integration luôn ghi đè giá PR”. Thứ tự và tác động có thể phụ thuộc quy trình, pricing và extension. Tài liệu về extensibility của PO cho thấy có logic mở rộng liên quan xác định giá; cần xem implementation thực tế thay vì suy từ tên màn hình. [SAP — Extensibility for Purchase Order Apps](https://help.sap.com/docs/SAP_S4HANA_CLOUD/af9ef57f504840d2b81be8667206d485/4a3cd87985414d2c97ffa6b2ff4f0ab9.html)

Nếu cần phân tích lỗi cụ thể của release, dùng tài liệu/KBA đúng triệu chứng và môi trường. Không từ phần preview của KBA suy ra toàn bộ nguyên nhân hoặc áp bản sửa khi chưa đọc đủ hướng dẫn có quyền truy cập.

### 11.3. Thay đổi sau khi PO đã tạo

Một thay đổi contract không tự chứng minh PO đã được cập nhật. Cần trả lời:

- Giá mới áp cho PO mới, PO chưa giao, toàn bộ PO mở hay một tập được duyệt?
- Có chứng từ tiếp theo như GR hoặc invoice chưa?
- Những fields nào đã thay đổi và workflow có bị kích hoạt lại theo cấu hình không?
- Output cho supplier đã gửi chưa; có cần quy trình thay đổi đơn hàng?
- Công cụ điều chỉnh có được triển khai và đáp ứng điều kiện không?
- Có phải chỉ sửa dữ liệu hiển thị hiện tại mà vẫn cần giữ lịch sử giá đã áp cho kỳ trước?

SAP có chức năng điều chỉnh chứng từ khi conditions đổi trong những phạm vi và điều kiện cụ thể. Sự tồn tại của chức năng này không cho phép giả định mọi PO đều tự động đổi giá sau khi contract được sửa. [SAP — Automatic Document Adjustment when Conditions Change](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9905622a5c1f49ba84e9076fc83a9c2c/db22b853dcfcb44ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=2023.latest)

### 11.4. Reprocess không thay cho xác minh trạng thái đích

Nếu có timeout hoặc confirmation lỗi, trước khi gửi lại cần kiểm tra target có được tạo chưa, message có đang retry không và correlation nào đang được dùng. Một response không nhận được ở nguồn chưa chứng minh đích chưa tạo chứng từ.

Chỉ người có quyền và theo hướng dẫn vận hành của tuyến mới reprocess. Hồ sơ cần giữ original attempt và retry/correction, thay vì xóa log cũ để bảng đẹp hơn. Cơ chế nhận diện trùng phụ thuộc giao diện; không tự tuyên bố mọi replay đều idempotent.

Nếu một purchase contract đã tồn tại nhưng một field chưa đúng, không mặc định gửi lại toàn bộ create message là cách sửa. Xác định giao diện có hỗ trợ update, những trường được đổi và ngữ nghĩa của omitted fields. Một số API/update operations có quy tắc thay thế dữ liệu riêng; chỉ gửi phần thiếu mà không hiểu semantics có thể làm mất dữ liệu.

### 11.5. Owner cần gắn với quyền giải quyết

| Loại vấn đề | Owner chính thường phù hợp | Bên hỗ trợ |
|---|---|---|
| Award sai, thiếu phê duyệt hoặc mâu thuẫn điều khoản | Sourcing/contract owner | Mua hàng, người duyệt, pháp chế theo phạm vi |
| Supplier/material/UoM master sai | Master data owner | MM, sourcing, supplier owner |
| Mapping mất price unit/condition/reference | Integration owner | MM và business owner xác nhận ý nghĩa |
| Condition validity, schema, scale hoặc source determination tại đích | MM Functional | Integration, master, business owner |
| PO sai quantity/reference/manual override | Operational purchaser | MM, contract owner, người duyệt |
| Payment semantics hoặc invoice baseline | FI/AP cùng owner thương mại | MM và integration |
| Nội dung pháp lý chưa có trường thực thi | Contract owner | Pháp chế/quy trình liên quan theo phân công |

Bảng là gợi ý phân công. Chọn một owner chịu trách nhiệm điều phối đến khi có kết quả; không giao chung “Ariba/SAP team” mà không có người nhận. Không gửi email hoặc thông điệp thật từ bài học; chỉ chuẩn bị nội dung cần bàn giao trong phạm vi được giao.

## 12. Hồ sơ đối chiếu và ghi nhận sai lệch

### 12.1. Mẫu một dòng đối chiếu

| Trường | Nội dung cần giữ |
|---|---|
| Reconciliation ID | Mã ổn định cho một lần kiểm tra hoặc source line |
| Source identity | Realm/system; event/award; version; source line; supplier |
| Target identity | Business system; contract/item; PO/item; target supplier/material |
| Route | Loại tích hợp và phiên bản mapping đã dùng |
| Time | Approval; publish/send; receive; create/update; ngày và giờ trích |
| Pricing context | Pricing date; quantity; UoM; plant; currency |
| Quantity | Order/base/price quantity; conversion; original và normalized values |
| Price | Amount; currency; price UoM; price unit; gross/net basis |
| Conditions | Loại, base, rate, dấu, validity, scale và active/statistical status |
| Terms | Payment semantics/code; delivery code/version/location; schedule; terms chỉ có trong tài liệu |
| Expected | Số hoặc nội dung được tính/xác nhận độc lập từ nguồn duyệt |
| Observed | Giá trị thực ở payload, contract và PO |
| Delta | Chênh số, hướng chênh và mức ảnh hưởng |
| Result | Pass, exception hoặc chưa đủ dữ liệu; lý do |
| Root cause | Đề xuất hay đã xác nhận; layer đầu tiên sai |
| Action | Việc cụ thể, owner, người hỗ trợ, hạn và approval cần có |
| Evidence | ID/link của nguồn, payload, log, condition, PO và phép tính |
| Retest | Version sửa, chứng từ liên quan, thời điểm và kết quả kiểm tra lại |
| Scope limit | Downstream chưa phát sinh, field không được hỗ trợ hoặc quyền xem còn thiếu |

Không nhất thiết hiển thị mọi cột trên một màn hình. Có thể dùng bảng tóm tắt và bảng chứng từ chi tiết, miễn không mất liên kết. Evidence ID trong bài là nhãn minh họa; hồ sơ vận hành phải dùng đường dẫn/ID thực và quyền truy cập phù hợp.

### 12.2. Mẫu exception E04

| Nội dung | Ví dụ |
|---|---|
| ID | REC-EV26P01-SRC10-E04 |
| Expected | Gross 1.200.000/100 EA, discount 5%; goods net 68.400.000 VND |
| Observed | Base đã là 1.140.000/100 EA nhưng condition discount 5% vẫn active |
| Amount ảnh hưởng | Goods net 64.980.000; thấp hơn 3.420.000 VND; freight giữ 6.000.000 |
| Bằng chứng | Award v2; mapping spec; payload; condition details của contract/PO; bảng tính expected |
| Nguyên nhân | Double discount; layer đầu tiên có base net + discount cần xác minh từ payload |
| Owner | Integration nếu payload đã double discount; MM nếu payload đúng nhưng đích thêm discount |
| Hành động | Xác nhận cách biểu diễn được thiết kế; sửa đúng layer và version; không xóa discount tùy ý trong PO |
| Retest | Goods net 68.400.000; cost 6.000.000; total scope 74.400.000; identity/UoM/terms vẫn đúng |
| Điều kiện đóng | Có approval/correction trace và evidence kết quả mới; không còn lỗi liên quan ở source line |

Chênh âm ở đây không phải lợi ích đã thương lượng. Không ghi nhận thành savings khi không có quyết định thương mại tương ứng.

### 12.3. Mẫu exception E10

| Nội dung | Ví dụ |
|---|---|
| Expected | Delivery term DAP, version 2020, đúng location của ca |
| Observed | Code đúng nhưng location trống ở target item, tài liệu còn đủ |
| Amount delta | Không dùng số 0 để kết luận pass; đây là sai lệch nội dung |
| Nguyên nhân cần xác minh | Source term không có trong payload, mapping bỏ, giới hạn giao diện, field bị ghi đè hoặc xem sai cấp |
| Owner | Integration/MM phối hợp contract owner |
| Hành động | Xác định hỗ trợ và mapping; sửa hoặc thống nhất control thay thế được duyệt nếu chưa hỗ trợ |
| Tiêu chí đóng | Location có ở đúng nơi thực thi hoặc gap được xử lý theo phương án rõ ràng; giữ link tài liệu đúng version |

Một exception không có amount vẫn có thể quan trọng. Nên có mức ảnh hưởng định tính, người đánh giá và trạng thái thay vì ép mọi sai lệch thành tiền.

## 13. Bộ kiểm thử tối thiểu cho quy trình

Các ca kiểm thử được chọn để kiểm tra quy tắc, không chỉ lặp lại cùng một PO. Trong hệ thống thật, xác nhận quyền tạo dữ liệu thử và đường gửi trước khi chạy; không gửi PO thử tới supplier thật.

| Test | Dữ kiện hoặc thao tác trong môi trường học | Kỳ vọng cần quan sát |
|---|---|---|
| T01 | Ca chính, amount trên 100 EA | 6.000 EA; goods net 68,4 triệu; cost 6 triệu |
| T02 | Giá tương đương 144.000/1 CTN trước discount, nếu route hỗ trợ | Chuẩn hóa ra 12.000/EA; không kết luận sai chỉ vì amount khác |
| T03 | Mất price unit 100 | Phải phát hiện sai hệ số trước khi sử dụng chứng từ |
| T04 | CTN quy đổi thành 10 EA thay vì 12 | Phát hiện quantity/amount sai; không sửa price để cân |
| T05 | Discount đã trong net rồi map thêm 5% | Phát hiện double discount 3,42 triệu của ca |
| T06 | Freight /EA bị map thành /CTN | Cost sai 5,5 triệu |
| T07 | Header fixed freight bị nhân xuống hai item | Tổng cost bị nhân, cần fail |
| T08 | Pricing date 30/06 và 01/07 trong biến thể hai kỳ | Chọn đúng bộ giá tại biên, không gap/overlap ngoài thiết kế |
| T09 | Quantity dưới, đúng và trên scale threshold | Chọn đúng bậc theo UoM và scale semantics |
| T10 | Target contract đúng nhưng PO thiếu reference | Traceability fail dù price trùng |
| T11 | Supplier name giống nhưng ERP identity/business system khác | Phải xác minh key, không match bằng tên |
| T12 | Hai source lines bị đổi material cho nhau nhưng tổng bằng nhau | Line-level identity fail |
| T13 | Payment code gần giống nhưng baseline khác | Terms exception, không chỉ price pass |
| T14 | Incoterms code đúng nhưng location thiếu | Terms exception |
| T15 | Custom term hiện trên event nhưng không có mapping | Ghi gap; không báo đã tự động thực thi |
| T16 | Technical confirmation có target ID nhưng trạng thái chưa sẵn sàng | Tách technical pass và business readiness |
| T17 | Contract đổi sau khi PO đã tạo | Kiểm tra PO thực tế và phạm vi áp giá mới |
| T18 | Message timeout nhưng target đã tồn tại | Xác minh trước retry, kiểm soát không tạo trùng |
| T19 | Một award tách nhiều supplier/target documents | Lineage đầy đủ; không đếm thiếu hoặc cộng quantity khác item |
| T20 | Điều kiện chỉ statistical/inactive | Không coi amount hiển thị là amount đã tính vào giá |

Khi một tuyến không hỗ trợ một ca, ghi rõ **không áp dụng** cùng căn cứ về scope/release. Không dùng “pass” cho chức năng chưa kiểm thử hoặc chưa được triển khai.

### 13.1. So sánh đúng với tolerance

Tolerance phải được quy định theo từng loại kiểm tra:

- Quantity conversion cần đúng quan hệ vật lý và độ chính xác cho phép.
- Unit price có thể khác số hiển thị vì price unit hoặc rounding nhưng phải tương đương theo cơ sở được chấp thuận.
- Total amount có tolerance rounding được nêu rõ, theo currency và cách tính.
- Supplier/material/reference/term code không dùng một tolerance tiền để bỏ qua sai identity.
- Validity và location cần kiểm tra nội dung; không có khái niệm “lệch dưới 1% nên bỏ qua” mặc định.

Không lấy tolerance invoice để hợp thức hóa một mapping sai đã biết. Tolerance dùng để quyết định xử lý theo quy trình, không biến dữ liệu sai nghĩa thành dữ liệu đúng.

### 13.2. Những cách “sửa nhanh” cần bác bỏ

| Đề xuất | Vì sao chưa đủ | Cách tiếp cận phù hợp |
|---|---|---|
| Đổi net price để total khớp | Có thể che sai quantity, UoM hoặc cost | Sửa nguyên nhân tại đúng layer và kiểm tra từng component |
| Xóa discount vì giá đã thấp | Có thể phá nguồn thương mại đúng | Xác minh base gross/net và mapping, giữ approval |
| Tạo PO mới mỗi lần lỗi response | Có nguy cơ trùng chứng từ | Kiểm tra target/correlation và hướng correction |
| Dùng tên supplier để match | Tên không phải khóa duy nhất | Dùng identity/key theo business system |
| Copy location vào short text bất kỳ | Chưa chắc nơi thực thi dùng text đó | Dùng field hỗ trợ hoặc control thay thế được duyệt |
| Đổi supplier ở target để khớp source | Có thể không được phép update và ảnh hưởng chứng từ | Theo quy trình đổi/correction đúng route/release |
| Sửa trực tiếp bảng dữ liệu | Bỏ qua validation, workflow và lịch sử | Dùng chức năng/API được hỗ trợ trong quyền được cấp |
| Bỏ case vì total không lệch | Có thể còn sai identity hoặc terms | Đánh giá mọi trục đối chiếu, không chỉ amount |

## 14. Tiêu chí hoàn thành một lần đối chiếu

Một giao dịch đạt yêu cầu kiểm tra trong phạm vi sourcing–chứng từ mua khi có đủ bằng chứng:

1. Nguồn được duyệt và phiên bản đã xác định; tài liệu và line items mâu thuẫn đã được giải quyết theo thẩm quyền.
2. Tuyến tích hợp, target system và loại chứng từ đúng.
3. Supplier/material/organization/plant/source line và target item được nối đúng.
4. Quantity, UoM, conversion, price UoM và price unit giữ cùng ý nghĩa.
5. Gross, discount, goods net, cost và total cùng scope khớp phép tính độc lập trong tolerance đã định nghĩa.
6. Condition validity, pricing context và scale được kiểm thử ở các điểm có rủi ro.
7. Payment/delivery terms và phần chỉ giữ bằng tài liệu có cách kiểm soát rõ ràng.
8. Target reference, approval/status và workflow/output được xác nhận theo tuyến thực tế.
9. Exception còn mở có owner, evidence, hành động, hạn và ảnh hưởng.
10. Correction/retest giữ lịch sử, không tạo trùng và không làm sai chứng từ liên quan.

Nếu chưa có receipt/invoice/payment, ghi “chưa kiểm tra downstream” với kế hoạch phù hợp. Không báo end-to-end toàn bộ source-to-pay đã pass khi mới đối chiếu đến PO.

Đối chiếu không yêu cầu tự động sửa mọi khác biệt. Một biểu diễn khác nhưng tương đương có thể pass; một khác biệt được phê duyệt có thể có kết luận ngoại lệ được chấp thuận. Cả hai đều cần chứng cứ, không dựa vào nhận xét “thường làm vậy”.


## 15. Bài tập thực hành

Dùng dữ liệu giả lập của bài để lập bảng đối chiếu. Không cần tạo, đổi, approve hoặc gửi chứng từ thật. Nếu thực hành trên hệ thống học, dùng dữ liệu và đường tích hợp được cho phép, đồng thời giữ evidence theo quyền truy cập.

### Bài 1 — Chọn đúng đối tượng

Một người nói: “Workspace đã publish, vậy PO ở S/4HANA chắc chắn dùng đúng giá.” Hãy phân biệt workspace, purchase contract, PO và integration confirmation. Nêu ít nhất bốn bằng chứng còn cần kiểm tra.

### Bài 2 — Quantity và target quantity

Với contract target 1.000 CTN, PO 500 CTN và 1 CTN = 12 EA:

1. Tính target theo EA.
2. Tính lượng PO theo EA.
3. Tính lượng target chưa được gọi trong giả định chỉ có PO này và không có thay đổi khác.
4. Vì sao không dùng target quantity làm lượng tính giá của PO?

Không kết luận phần chưa gọi đã thành tồn kho, liability hoặc cam kết kế toán cụ thể chỉ từ phép tính này.

### Bài 3 — Giá tương đương

Nguồn là 1.200.000 VND/100 EA trước discount. Đích hiển thị 144.000 VND/1 CTN; 1 CTN = 12 EA. Hai giá có tương đương không? Cần kiểm tra thêm gì trước khi kết luận toàn giao dịch pass?

### Bài 4 — Tính toàn bộ ca chính

Tự tính gross goods, discount, goods net, freight và tổng thương mại trước thuế. Nêu vì sao không nhất thiết tìm tổng cuối trong một field “net value” duy nhất của mọi app.

### Bài 5 — Mất price unit

Giữ 6.000 EA nhưng mapping đưa 1.200.000 VND trên 1 EA, discount 5% và freight đúng. Tính gross goods, goods net và tổng thương mại. Chỉ ra layer cần xem đầu tiên để phân biệt nguồn sai với mapping sai.

### Bài 6 — Quy cách thùng sai

Đích dùng 1 CTN = 10 EA thay vì 12. Với 500 CTN, giá/discount/freight giữ như nguồn, tính quantity, goods net và tổng trước thuế. Nếu đổi price để total quay về 74,4 triệu, vấn đề nào vẫn còn?

### Bài 7 — Double discount

Đích có base 1.140.000/100 EA rồi giảm 5% thêm. Tính goods net, total với freight 6 triệu và chênh so expected. Có được gọi chênh giảm là savings không?

### Bài 8 — Freight sai đơn vị

Đích tính freight 1.000/CTN thay vì 1.000/EA, goods net đúng. Tính freight, total và chênh. Nếu freight đã có như planned delivery cost nhưng goods net không chứa nó, có thể kết luận mất cước chỉ vì nhìn goods net không?

### Bài 9 — Hai kỳ giá

Trong biến thể ngày giá, PO có pricing date 10/07 với 6.000 EA. Giá kỳ 2 là 1.300.000/100 EA, discount 5%, freight 1.000/EA. Tính goods net và total. Nêu ba dữ liệu cần xem nếu PO vẫn mang total 74,4 triệu.

### Bài 10 — Scale theo quantity

Dùng biến thể from-scale ở mục 8.3. Tính goods net và total cho 400 CTN và 500 CTN. Vì sao không dùng target contract 12.000 EA để cho mọi PO hưởng bậc từ 6.000 EA?

### Bài 11 — Tổng đúng nhưng hai lỗi bù nhau

Một ca độc lập không có discount/freight: expected 100 EA × 10.000 VND/EA = 1.000.000 VND. Đích là 50 EA × 20.000 VND/EA, total vẫn 1.000.000.

Có pass không? Nêu ảnh hưởng có thể xảy ra với đặt hàng, receipt và invoice dù total đúng.

### Bài 12 — Payment và delivery terms

Nguồn ghi “30 ngày sau khi nghiệm thu”, target code mang nghĩa “30 ngày từ invoice date”. Code delivery term đúng nhưng location trống.

Hãy ghi hai exceptions, dữ liệu cần bổ sung và owner phù hợp. Không coi đây là một lỗi amount bằng 0 rồi bỏ qua.

### Bài 13 — Không cùng currency

Award hiển thị USD, target PO hiển thị VND. Người kiểm tra thấy số khác nên kết luận integration sai. Cần làm rõ những gì trước khi tính chênh? Nếu chưa biết tỷ giá và thời điểm áp dụng, có được tự chọn tỷ giá hiện tại trên Internet để ép khớp không?

### Bài 14 — Layer đầu tiên sai

Nguồn đã duyệt và payload đều ghi price unit 100. Contract đích ghi price unit 1, PO cũng dùng 1. Viết hướng điều tra và phân công. Có nên sửa award thành amount nhỏ hơn để PO ra total mong muốn không?

### Bài 15 — Source line và material

Hai source lines cùng total nhưng material khác nhau bị map đổi chỗ. Header supplier và grand total đúng. Nêu kết luận, evidence cần kiểm tra và vì sao match bằng dòng số thứ tự hiển thị không đủ an toàn.

### Bài 16 — Header cost bị nhân

Ca độc lập: fixed freight 2 triệu cho hai item. Mapping tạo mỗi item một freight 2 triệu. Tính cost tại đích, chênh và việc cần xác nhận trước khi sửa. Có được tự chia 1 triệu cho mỗi item không?

### Bài 17 — Timeout và retry

Ariba không thấy confirmation; integration báo timeout. Một đồng nghiệp muốn bấm gửi lại create ngay. Hãy lập thứ tự kiểm tra trước khi reprocess và dữ liệu cần lưu. Có thể bảo đảm mọi replay không tạo trùng không?

### Bài 18 — Giới hạn 4AZ

Một kế hoạch correction đề xuất đổi supplier trong contract Ariba hiện có, chờ tự cập nhật supplier ở S/4HANA Cloud Public Edition, rồi approve thủ công contract đích. Bài học đã dẫn một phạm vi 4AZ có giới hạn khác.

Hãy nêu vì sao không dùng kế hoạch này mặc định, cần xác minh tài liệu nào và ai quyết định quy trình sửa. Có được áp giới hạn của phạm vi này cho mọi tuyến Ariba–S/4HANA không?

### Bài 19 — PO đã tồn tại trước thay đổi contract

Contract được đổi giá có hiệu lực sau khi PO đã được tạo và đã có GR một phần. Hãy nêu ít nhất sáu câu hỏi trước khi đổi giá PO hoặc reprice. Tại sao “contract hiện tại đúng” chưa đủ đóng case?

### Bài 20 — Hồ sơ bàn giao hoàn chỉnh

Lập một bộ đối chiếu cho ca chính gồm:

1. Manifest và source version.
2. Lineage nguồn–message–contract–PO.
3. Bảng quantity/UoM/conversion/price unit.
4. Bảng giá theo component và terms.
5. Ba exceptions giả định được chọn từ E01–E12, mỗi exception có expected, observed, owner, hành động và retest.
6. Kết luận technical transfer, commercial reconciliation, business readiness và downstream limit.

Tự đối chiếu với mục 14. Nêu ít nhất ba điều dữ liệu giả lập chưa thể chứng minh về hệ thống thực.

## 16. Gợi ý đáp án và lập luận

### Đáp án 1

Workspace là nơi quản lý hồ sơ/quy trình hợp đồng; purchase contract là đối tượng mua tại S/4HANA; PO là lần đặt mua cụ thể; confirmation là phản hồi giao diện. Publish một workspace không chứng minh target creation, field mapping, pricing context hoặc PO reference đúng.

Cần kiểm tra đúng phiên bản duyệt; message/confirmation và target ID; contract item/conditions; PO contract reference, quantity/date/plant; identity/UoM; terms và trạng thái sử dụng. Không chỉ kiểm tra một hình giá tổng.

### Đáp án 2

Target 1.000 × 12 = 12.000 EA. PO 500 × 12 = 6.000 EA. Theo giả định đơn giản chỉ có PO này, phần chưa gọi là 500 CTN = 6.000 EA.

Giá trị của lần mua tính trên lượng PO và pricing context của nó, không trên toàn target contract. Target không phải bằng chứng hàng đã giao/nhận, invoice hay phải trả. Consumption thực tế cần xem logic và chứng từ trong hệ thống, không chỉ phép trừ này.

### Đáp án 3

Nguồn 1.200.000/100 = 12.000 VND/EA. Đích 144.000/12 = 12.000 VND/EA, tương đương trước discount.

Vẫn phải kiểm tra material/quy cách, conversion được phép, quantity, discount/cost, validity/scale, currency, contract reference, terms và trạng thái. Nếu đích chưa hỗ trợ biểu diễn đó trong tuyến tích hợp, cần xử lý theo thiết kế; phép tính tương đương không tự bỏ qua giới hạn giao diện.

### Đáp án 4

Gross 72.000.000; discount 3.600.000; goods net 68.400.000; freight 6.000.000; tổng thương mại trước thuế 74.400.000 VND.

Các trường net value, cost và condition phụ thuộc cách triển khai/pricing. Giữ cùng scope, kiểm tra goods và delivery cost đúng thành phần; đừng cộng cước hai lần hoặc báo thiếu khi cước được trình bày riêng.

### Đáp án 5

Gross = 6.000 × 1.200.000 = 7.200.000.000 VND. Discount 360.000.000; goods net 6.840.000.000. Cộng freight 6.000.000 cho total 6.846.000.000 VND.

Xem nguồn duyệt có denominator 100 chưa, payload trước/sau mapping và field price unit tại đích. Layer đầu tiên mất denominator là nơi điều tra trước; không chỉ báo PO total quá lớn.

### Đáp án 6

Đích diễn giải 500 × 10 = 5.000 EA. Goods gross 60 triệu, discount 3 triệu, goods net 57 triệu. Freight 5 triệu; total 62 triệu, thấp hơn expected 12,4 triệu.

Sửa price để total đúng vẫn để quantity vật lý, receipt expectation và invoice matching sai. Phải xác minh quy cách/material conversion và sửa đúng nguồn master/mapping hoặc chứng từ theo quyền.

### Đáp án 7

Goods net = 6.000 × 1.140.000/100 × 95% = 64.980.000. Total = 70.980.000; thấp hơn expected 3.420.000 VND. Đây là double discount theo dữ kiện, không phải savings có thỏa thuận. Kiểm tra nơi nào biến gross thành net mà vẫn giữ discount active.

### Đáp án 8

Freight sai = 500 × 1.000 = 500.000. Total 68.400.000 + 500.000 = 68.900.000; thiếu 5.500.000 VND so scope kỳ vọng.

Nếu freight đã nằm ở planned delivery cost đúng thì goods net 68,4 triệu không chứng minh mất cước. Đọc component cost và cách tính tổng, không chỉ một field.

### Đáp án 9

Gross 78 triệu, discount 3,9 triệu, goods net 74,1 triệu, freight 6 triệu; total 80,1 triệu VND.

Nếu PO vẫn 74,4 triệu, xem kỳ giá đã được chuyển/lưu chưa, pricing date/date control thực, contract reference, active condition, manual override hoặc ngoại lệ giữ giá cũ được duyệt. Ít nhất ba mục phải có bằng chứng; không mặc định lỗi integration.

### Đáp án 10

400 CTN = 4.800 EA: gross 60 triệu, discount 3 triệu, goods net 57 triệu, freight 4,8 triệu, total 61,8 triệu.

500 CTN = 6.000 EA: gross 72 triệu, discount 3,6 triệu, goods net 68,4 triệu, freight 6 triệu, total 74,4 triệu.

Quy tắc bài dùng quantity từng PO, không dùng target/cumulative volume. Chọn 12.000 EA target để áp bậc cho PO 4.800 EA là thay đổi semantics của scale.

### Đáp án 11

Không pass. Quantity sai 50 EA và unit price gấp đôi. Đặt hàng có thể thiếu lượng, receipt expected sai và invoice quantity/price khác thỏa thuận. Phải kiểm tra đồng thời identity, quantity, conversion, đơn giá/price unit và total.

### Đáp án 12

Exception thanh toán: baseline “sau nghiệm thu” khác “invoice date”; cần nội dung duyệt, code/config, quy trình ghi nhận nghiệm thu và baseline/invoice result nếu có. Owner thương mại phối hợp FI/AP/MM.

Exception delivery: thiếu location; cần source/payload/field đích đúng cấp, giới hạn giao diện và địa chỉ liên quan. Owner integration/MM phối hợp contract owner. Không dùng amount delta 0 để bỏ qua.

### Đáp án 13

Làm rõ document/condition currency, giao diện có cho chuyển currency không, tỷ giá loại nào, ngày nào, nguồn nào, quy tắc rounding và ai phê duyệt cách quy đổi. So cùng scope gross/net/cost/tax.

Không tự chọn tỷ giá Internet hiện tại thay cho tỷ giá hệ thống hoặc tỷ giá thương mại đã định nghĩa. Khi thiếu cơ sở, ghi chưa đủ dữ liệu, owner và ảnh hưởng; chưa kết luận số tiền sai.

### Đáp án 14

Nguồn và payload đúng, khác biệt đầu tiên xuất hiện tại target contract. Điều tra inbound processing, field semantics/default/master/configuration/extension hoặc việc xem nhầm version; MM/integration cùng xác minh theo log.

Không đổi award để bù. Sửa nguồn đúng thành giá khác sẽ tạo thông tin thương mại sai và che nguyên nhân, dù total PO có thể trở lại mức mong muốn.

### Đáp án 15

Fail ở identity/line mapping. Giữ source line IDs, material/specification, award line, payload references và target contract/PO item. Dòng số thứ tự hiển thị có thể thay đổi khi sort, tách supplier, thêm line hoặc tạo target numbering; cần khóa ổn định và mapping cha–con.

Grand total và supplier header đúng không khôi phục nghĩa của từng vật tư được mua.

### Đáp án 16

Cost đích 2 + 2 = 4 triệu; cao hơn 2 triệu. Xác minh fixed amount là cho một shipment/header, cách phân bổ theo thiết kế, tình huống nhiều PO/delivery và condition type/cách cộng.

Không tự chia đều nếu nguồn yêu cầu một base khác hoặc điều kiện không được biểu diễn theo kiểu chia item đó. Chọn phương án được nghiệp vụ/MM xác nhận và retest control total 2 triệu.

### Đáp án 17

Kiểm tra original message/correlation và tình trạng retry; tìm target bằng nguồn/tham chiếu; xem inbound response và confirmation; xác định lỗi ở chặng nào; kiểm tra semantics create/update/duplicate của giao diện; chỉ reprocess theo quyền/quy trình sau khi có kết luận.

Lưu attempts, timestamps, payload/mapping version và target IDs. Không bảo đảm mọi replay idempotent; phụ thuộc giao diện và trạng thái thực. Nếu target tồn tại, phương án có thể là sửa confirmation hoặc update được hỗ trợ, không tự tạo mới.

### Đáp án 18

Phạm vi 4AZ Public Edition đã dẫn có giới hạn riêng về thay supplier/document type và automatic approval. Kế hoạch mặc định nêu trên có thể không được hỗ trợ. Đọc tài liệu đúng release/scope và hướng dẫn correction, kiểm tra trạng thái/chứng từ liên quan; contract owner, MM và integration cùng quyết định theo thẩm quyền.

Không áp giới hạn của một scope/release cho mọi tuyến, adapter hoặc sản phẩm. Cũng không suy từ khả năng chung của Manage Purchase Contracts rằng một contract tích hợp cụ thể hỗ trợ mọi thao tác thủ công.

### Đáp án 19

Các câu hỏi phù hợp:

- Điều khoản mới áp cho những PO nào và từ ngày nào?
- PO có reference và pricing context nào?
- Đã có GR, invoice hoặc output chưa?
- Quantity/phần nào còn mở và tác động kế toán ra sao?
- Có manual condition hoặc ngoại lệ giữ giá cũ không?
- Công cụ repricing/adjustment nào được hỗ trợ và điều kiện của nó là gì?
- Có cần approval/workflow/output lại không?
- Chứng từ và lịch sử version nào phải được giữ?

Contract hiện tại đúng chưa chứng minh PO được tạo trước đó đã đổi hoặc cần đổi. Đóng case cần kết quả actual PO và quyết định phạm vi áp dụng có bằng chứng.

### Đáp án 20

Hồ sơ đúng cho ca chính có target 12.000 EA, PO 6.000 EA, price 1.200.000/100 EA, discount 5%, goods net 68,4 triệu, freight 6 triệu và total scope 74,4 triệu trước thuế. Delivery schedules cộng 500 CTN; contract/item/source references đúng.

Ba exceptions được chọn phải là biến thể độc lập hoặc ghi rõ tổ hợp được giả định; không cộng tất cả amount impacts tùy tiện. Owner cần gắn layer sai và quyền sửa; retest kiểm tra lại identity/UoM/terms, không chỉ total.

Dữ liệu giả lập chưa chứng minh mapping thực, app/role đã có, target IDs thật, approval đã hoàn tất, condition/schema đã cấu hình, receipt/invoice/payment hay supplier đã nhận PO. Báo cáo rõ giới hạn này.

## 17. Tài liệu SAP tham khảo

Các nguồn dưới đây hỗ trợ phần chức năng và phạm vi tích hợp. Khi thực hành, chọn đúng release, scope item, document type và business system của tổ chức.

| Nguồn | Mục đích sử dụng |
|---|---|
| [Exploring Quote Message/Award](https://learning.sap.com/courses/configuring-sap-ariba-strategic-sourcing-transaction-data-integration/exploring-quote-message-award) | Award, follow-on documents và confirmation |
| [RFQ and Award Integration with SAP Ariba Sourcing](https://help.sap.com/docs/ARIBA_SOURCING/f2ab1e5180264bf686bcef6de607e263/rfq-and-award-integration-with-sap-ariba-sourcing?locale=en-us) | Phạm vi nguồn–award–chứng từ đích |
| [Contract Management with SAP Ariba Contracts (4AZ)](https://help.sap.com/docs/sisgw/sap-ariba-cloud-integration-gateway-overview-guide/contract-management-with-sap-ariba-contracts-4az-b53b9f5be12e487eb3b2552d72a7756a) | Tuyến contract và giao diện tương ứng |
| [4AZ Feature Overview](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/f0f68b93bf4445679a23ab7748eab18c.html?q=purchase+requisition+workflow) | Giới hạn của phạm vi Public Edition được dẫn |
| [Units of Measure in Purchase Orders](https://help.sap.com/docs/SAP_S4HANA_CLOUD_PE/af9ef57f504840d2b81be8667206d485/af7eb65334e6b54ce10000000a174cb4.html) | Order unit, order price unit và conversion |
| [Quote Message/Award Cross-Reference UOM Template](https://learning.sap.com/courses/configuring-sap-ariba-strategic-sourcing-transaction-data-integration/maintaining-quote-message-award-integration-specific-cross-reference-unit-of-measure-uom-template) | Mapping mã UoM theo tuyến tích hợp |
| [Creating Sourcing Projects and Events in Product Sourcing](https://help.sap.com/docs/strategic-sourcing/sap-ariba-product-sourcing/about-creating-sourcing-projects-and-events-in-product-sourcing) | Term và pricing conditions trong sourcing |
| [QuoteMessage with Pricing Conditions](https://help.sap.com/docs/business-network-for-procurement/cxml-solutions/quotemessage-with-pricing-conditions) | Biểu diễn pricing conditions trong message tương ứng |
| [Maintaining Conditions](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/e47fb65334e6b54ce10000000a174cb4.html) | Điều kiện theo thời gian và theo chứng từ |
| [Maintaining Time-Dependent Conditions](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/ea7fb65334e6b54ce10000000a174cb4.html) | Validity, supplementary conditions và scales |
| [Manage Purchase Contracts](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/91eb9b57aba49f2de10000000a44147b.html) | Kiểm tra contract và price simulation theo ngữ cảnh |
| [Automatic Document Adjustment when Conditions Change](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9905622a5c1f49ba84e9076fc83a9c2c/db22b853dcfcb44ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=2023.latest) | Khả năng điều chỉnh có điều kiện, không giả định mọi PO tự cập nhật |

Các mã, amounts, owner, workflow quản lý exception và tolerance trong bài là giả định đào tạo. Trước khi đưa vào vận hành, thay bằng master data, scope, quyền, cấu hình và chính sách được tổ chức xác nhận.
