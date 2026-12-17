# Truy đơn mua, order confirmation, ship notice và nghiệm thu dịch vụ giữa Business Network với SAP lõi

## 1. Truy một chuỗi nghiệp vụ thay vì chỉ tìm một message

Supplier có thể thấy đơn mua trên SAP Business Network, nhưng buyer chưa nhận được order confirmation trong SAP lõi. Một ship notice có routing status thành công chưa chứng minh kho đã nhận hàng. Một service sheet đã tới SAP cũng có thể đang chờ phê duyệt hoặc đã bị từ chối.

SAP Functional cần nối các business documents với integration messages và kết quả ứng dụng. Mục tiêu là xác định chứng từ đang ở đâu, phiên bản nào có hiệu lực, số lượng nào đã được cam kết/gửi/nhận/nghiệm thu và ai cần xử lý phần còn lại.

SAP Learning mô tả luồng PO collaboration gồm PO từ buyer, order confirmation và advance ship notice từ supplier, goods receipt từ buyer và invoice từ supplier. Các documents có vai trò riêng trong chuỗi. Nguồn: [SAP Learning – Purchase Order Collaboration Process Flow](https://learning.sap.com/courses/sap-business-network-supply-chain-collaboration-purchase-order-collaboration-features-and-functions/explaining-the-high-level-business-process-flow-for-purchase-order-collaboration_c8b3d066-23be-40aa-a4cd-68ad75e89d74).

### 1.1. Mục tiêu học tập

Sau bài, người học cần có thể:

- Xác định PO origin và hướng đi của từng loại chứng từ.
- Nối Business Network IDs với PO/items, confirmation, inbound delivery, GR và service entry sheet trong SAP.
- Phân biệt document number, message/payload ID, version và correlation reference.
- Đọc routing status, gateway status, business processing status và approval status.
- Đối chiếu quantities theo line/schedule/service line và đúng đơn vị.
- Phân biệt revision thay thế với một giao dịch mới có quantity cộng dồn.
- Truy service sheet từ supplier submission đến approval và feedback.
- Chọn vị trí điều tra, correction/reprocess và owner phù hợp.
- Ghi evidence đủ để review kết quả end-to-end.

### 1.2. Phạm vi

Bài tập trung buyer-side SAP Business Network tích hợp SAP ERP hoặc SAP S/4HANA. SAP lõi là hệ mua hàng/nhận hàng/nghiệm thu của buyer trong ca minh họa.

Không dùng luồng supplier-side sales order làm mặc định cho buyer purchase order. Không giả định mọi PO phát sinh ở SAP lõi: có landscape PO origin là SAP Ariba Buying hoặc ứng dụng khác.

Integration có thể qua SAP Integration Suite, managed gateway for spend management and SAP Business Network, hoặc cơ chế được landscape hỗ trợ. Tên CIG có thể xuất hiện trong tài liệu cũ hoặc component names. Không suy một middleware, app hoặc transaction có sẵn ở mọi edition.

Nội dung chỉ nói về Business Network và SAP lõi theo đề bài; không mở rộng sang SAP Concur.

### 1.3. Dữ liệu học tập

Mọi company code, supplier, PO, shipment, service sheet, message và số tiền trong ca là giả định. Không có gửi PO, supplier confirmation, ship notice, approval, goods receipt hoặc reprocessing trên hệ thật.

Các bảng Expected là mô hình kiểm chứng. Observed trong bài là NOT RUN. Không có log, ảnh màn hình hoặc số chứng từ SAP thật được tạo để minh chứng.

## 2. Bản đồ chứng từ và trách nhiệm

### 2.1. Material procurement

~~~text
Buyer SAP lõi
  PO / change PO
       ↓ qua integration
SAP Business Network
       ↓ supplier nhận và xử lý
Order confirmation
       ↓ về hệ origin / SAP lõi theo routing
Confirmation records / xử lý deviation

Supplier shipment
  Ship notice / ASN
       ↓
SAP lõi: inbound notification/delivery theo scenario
       ↓ khi hàng thực nhận và buyer ghi nhận
Goods receipt
       ↓ receipt feedback nếu configured
SAP Business Network
~~~

OC là thông tin supplier xác nhận khả năng thực hiện hoặc nêu deviation. ASN là thông báo shipment. Cả hai không tự thay bằng chứng goods receipt của buyer.

### 2.2. Service procurement

~~~text
Service PO
   ↓
Supplier thực hiện và submit service sheet
   ↓ Business Network / integration
Service entry sheet trong SAP lõi
   ↓ workflow / review đúng process
Approve hoặc reject
   ↓
Goods receipt / follow-on theo service variant
   ↓ status response
Business Network phản ánh kết quả
~~~

Service sheet được submit thể hiện claim/chứng từ về công việc. Nghiệm thu cần buyer review/approval theo quy trình.

Không gọi một service-sheet transport acknowledgment là service acceptance.

### 2.3. PO origin quyết định routing

Trong default routing được SAP mô tả, order confirmation và ship notice được route về nơi PO được tạo, có thể SAP Ariba solution hoặc external ERP. Document types và routing phụ thuộc cấu hình. Nguồn: [SAP Help – SAP Business Network Default Document Routing](https://help.sap.com/docs/business-network-for-supply-chain/business-network-buyer-administration/sap-business-network-default-document-routing).

Do đó bước đầu tiên là hỏi “PO origin là gì?”, không phải “tìm trong ERP nào trước?”.

Nếu PO có nhiều IDs:

- Giữ ID của application origin.
- Giữ target ERP PO number nếu có replication.
- Giữ Business Network order reference.
- Giữ system/realm/environment.
- Ghi mapping relationship.

Không coi hai PO numbers khác nhau là duplicate trước khi kiểm architecture.

### 2.4. Owner của từng bước

| Bước | Owner nghiệp vụ/technical cần phối hợp |
|---|---|
| PO content/changes | Buyer/purchasing |
| Supplier relationship/contact | Supplier enablement/master-data team |
| OC quantities/dates | Supplier + buyer xử lý commitment/deviation |
| ASN/shipment content | Supplier/logistics |
| Inbound delivery mapping | Purchasing/logistics integration support |
| Physical GR | Receiving/warehouse |
| Service performance review | Requester/service owner |
| SES workflow | Approver/process owner |
| Message routing/mapping | Integration support |
| GR/SES accounting | MM/FI theo scope |

Một technical owner sửa message không thay được quyết định buyer có chấp nhận delivery date mới hay không.

## 3. Khóa truy vết cần lưu

### 3.1. Định danh ở bốn lớp

| Lớp | Khóa ví dụ cần đọc |
|---|---|
| Business Network | Buyer/supplier account IDs, order number, supplier document number |
| Integration | Message/payload ID, transaction ID, document type, sender/receiver, timestamps |
| SAP business document | PO/item/schedule, confirmation reference, inbound delivery/item, SES/item |
| Follow-on | Material document/year/item, approval task/log, status-response reference, FI document nếu có |

Tên field cụ thể tùy payload/interface. Bài dùng các khái niệm làm checklist, không yêu cầu mọi màn hình có cùng labels.

Không dùng supplier document number như một unique key toàn hệ thống nếu nhiều suppliers có thể dùng cùng số.

### 3.2. Composite business key

Mẫu cho ASN:

~~~text
Environment / buyer system
Supplier identity
PO origin number / PO version
PO item / schedule reference
Supplier shipment or packing slip ID
Document operation / revision
Network document ID
Integration message IDs
Target inbound delivery/item
Related GR documents
~~~

Mẫu cho SES:

~~~text
Environment / buyer system
Supplier identity
PO / item / service line
External service sheet ID
Revision / operation
Performance period
Target SES number/item
Approval result and timestamp
Status-response message
Related GR / accounting documents if applicable
~~~

Nếu thiếu supplier/system/version, một số chứng từ giống nhau có thể bị ghép nhầm.

### 3.3. Document ID khác message ID

Một business document có thể:

- Có nhiều messages cho create/update/status.
- Có retry cùng business content.
- Có source/target payloads ở từng hop.
- Có acknowledgments không phải business documents mới.

Không đếm số messages để suy số ASN hoặc số SES.

Ngược lại, hai business shipments khác nhau có thể cùng PO và quantity; không hợp nhất chỉ vì amounts giống nhau.

### 3.4. Line mapping không suy theo vị trí dòng

PO item10 có thể được biểu diễn bằng line reference khác trong network/interface. Service package có parent/child lines hoặc hierarchy.

Cần mapping rõ:

| Source | Network/interface reference | Target |
|---|---|---|
| PO item | Theo actual payload | PO item |
| Schedule line | Theo actual reference | Confirmation/delivery schedule |
| Service line | Parent/child/service identifier | SES service line |
| Supplier part | Theo supplier/master mapping | Buyer material/service reference |

Không dùng “dòng thứ2” để nối dữ liệu nếu sorting/filtering/hierarchy khác nhau.

Giữ leading zeros khi chúng thuộc key; không cho spreadsheet tự chuyển IDs dài sang scientific notation.

### 3.5. Time và environment

Lưu:

- Test hay production.
- Sender/receiver system IDs và account identities.
- Source creation time.
- Gateway received/processed time.
- SAP application processing time.
- Feedback time.
- Timezone của từng log.

SAP Transaction Tracker hiển thị thời gian theo browser timezone trong tài liệu được dẫn. Nguồn: [SAP Help – Working with the Transaction Tracker](https://help.sap.com/docs/sisgw/sap-ariba-cloud-integration-gateway-configuration-guide/e1b5d50007bb4ac4ac696cd55acd9eb4.html).

Không kết luận message đến trước PO change chỉ từ hai timestamp chưa chuẩn hóa timezone.

## 4. Phân biệt các loại status

### 4.1. Status matrix

| Lớp | Ví dụ câu hỏi |
|---|---|
| Routing | Document đã tới destination được cấu hình chưa? |
| Gateway processing | Message được validate/map/deliver hay lỗi ở hop này? |
| SAP application | Target document đã được tạo/cập nhật và business validation ra sao? |
| Fulfillment | Confirmed, shipped, received hoặc partial đến đâu? |
| Approval | SES đang review, approved hay rejected? |
| Feedback | Result đã được gửi và phản ánh về Business Network chưa? |
| Accounting | Có material/FI posting nào thực sự phát sinh? |

Không dùng một chữ “success” cho mọi lớp.

### 4.2. Routing status không phải acceptance

SAP mô tả routing status là tiến độ document đến đích, còn document status thể hiện tiến trình xử lý/approval. Đối với service sheets, Sent có thể là tới hệ buyer nhưng buyer chưa approve/reject. Nguồn: [SAP Help – Invoice and Service Document Status Levels](https://help.sap.com/docs/business-network-for-trading-partners/business-network-invoicing/invoice-status-levels-dd32e3cdf0181014b311e168b7ea6d6b).

Không ghi “đã nghiệm thu” chỉ vì service sheet Acknowledged hoặc gateway COMPLETED.

### 4.3. Gateway COMPLETED có nghĩa ở phạm vi gateway

Transaction Tracker cung cấp status như COMPLETED, ERROR/FAILED, PROCESSING, RETRY và DUMPED trong scope tài liệu. COMPLETED cho biết transaction đã delivered tới destination của hop được theo dõi; phải đọc target business outcome riêng. Nguồn: [SAP Help – Working with the Transaction Tracker](https://help.sap.com/docs/sisgw/sap-ariba-cloud-integration-gateway-configuration-guide/e1b5d50007bb4ac4ac696cd55acd9eb4.html).

Không nói DUMPED tự là business rejection; có thể là technical acknowledgment bị suppress theo project settings. Không coi RETRY là document mới cần tạo lại.

### 4.4. Header partial status không thay item detail

Một PO có thể:

- Item10 fully confirmed.
- Item20 partly confirmed/backordered.
- Item30 rejected.
- Một số ASN đã gửi, một số chưa.
- Một SES approved, một SES pending.

Header status là summary. Cần drill down đúng line/schedule/document để biết phần nào chưa đạt.

Không coi cả PO received nếu chỉ một line có goods receipt.

### 4.5. Status trả về có thể chậm hoặc lỗi

Có ba khả năng cần tách:

1. Target business action chưa hoàn tất.
2. Target đã xử lý nhưng status message chưa được tạo/gửi.
3. Status message đã gửi nhưng network chưa phản ánh đúng document/version.

Một KBA SAP nêu trường hợp SES đã approved ở ERP/S4 nhưng response không được trigger, khiến supplier chưa thấy approved/rejected status trên Network. Nguồn: [SAP KBA 3655468 – SES response not triggered after approval](https://userapps.support.sap.com/sap/support/knowledge/en/3655468).

Không approve SES lần nữa hoặc tạo SES mới khi vấn đề chỉ ở feedback chưa rõ.

## 5. Chuẩn bị cấu hình và dữ liệu nền để truy

### 5.1. Trading relationship và supplier mapping

Kiểm:

- Buyer/supplier account relationship đúng environment.
- Supplier account/contact có quyền phù hợp.
- Ariba Network ID hoặc identity tương ứng map đúng supplier/BP/vendor.
- Company code/purchasing organization/plant mapping trong scope.
- PO order routing method và destination.
- Supplier-specific/group transaction rules.

SAP Learning mô tả trading relationship là điều kiện để suppliers gửi các required documents như OC, ASN, SES hoặc invoice trong flow được dẫn. Nguồn: [SAP Learning – Managing Transactions](https://learning.sap.com/courses/sap-business-network-for-procurement-buyer-account-overview/managing-transactions_c5b41bcd-d5ee-4de9-9a80-a9573fd1301f).

Không tạo một supplier record mới chỉ để né relationship/mapping issue.

### 5.2. Confirmation control và transaction rules

Network rules có thể xác định:

- Có cho gửi OC/ASN không.
- Có require confirmation trước ship notice không.
- Dates/attachments/packing slip requirements.
- Tolerances/deviation permissions.
- Supplier-group overrides.

Trong SAP lõi, confirmation control key/category và PO item settings ảnh hưởng cách nhận/xử lý confirmations và ASN theo integration scenario.

Không hard-code “AB luôn là OC, LA luôn là ASN” như universal configuration. Các standard/example categories phải được đối chiếu với actual key/category/sequence của landscape.

SAP Learning mô tả transaction rules và deviation types cho quantity, date, price theo default hoặc supplier group. Nguồn: [SAP Learning – Configuring SAP Business Network for PO Collaboration](https://learning.sap.com/courses/sap-ariba-supply-chain-collaboration-core-configuration-and-administration/configuring-sap-business-network_bf6a19fc-7885-45eb-ae39-ccc7638824ad).

### 5.3. PO fields cần đọc trước khi đi tìm lỗi message

- Released/approved và output relevance.
- Supplier/invoicing/ship-to context.
- Item category và material/service variant.
- Quantity/UoM/price unit.
- Schedule quantities/dates.
- Confirmation control requirements.
- GR/SES expectation.
- Account assignment/plant/storage location.
- Deletion/completion/blocked flags theo scope.
- Current version và supplier-relevant changes.

Không sửa payload để bù một PO bị thiếu field nghiệp vụ bắt buộc mà chưa chốt master/source data đúng.

### 5.4. Mapping semantic units

Ví dụ:

~~~text
PO unit: BOX
Network unit: BOX hoặc mã được map
1 BOX =10 EA theo master agreement giả định
SAP receipt unit: EA hoặc order unit theo process
~~~

Trước so quantities, chuẩn hóa cùng basis. Price per100 EA khác price per1 EA.

Không coi50 BOX và500 EA là discrepancy500−50 nếu conversion hợp lệ là10 EA/BOX.

Với service hours/days, không tự giả định1 DAY=8 H nếu hợp đồng/master data chưa có quy đổi.

### 5.5. Phân biệt service variants

Trước truy SES, ghi:

- Classic external services hay lean services.
- Planned service, limit hoặc enhanced limit.
- Supplier-created SES, buyer-created SES hay invoice-generated SES.
- Approval ở SAP core hay ứng dụng khác.
- Item/service-based/GR-based invoice-verification settings liên quan.
- Create/update/cancel/status-response support của release.

SAP42K có tài liệu riêng cho lean service/enhanced limit items và các operations SES. Nguồn: [SAP Help – Details for Service Entry Sheets, 42K](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/754a46a305c642559f21625ca2744170/a8c4caafeacb4e298746e8f1ad939043.html).

Không dùng ML81N làm hướng dẫn bắt buộc cho lean-service workflow; không dùng Fiori lean-service status để suy classic-service semantics.

## 6. Truy PO và change PO từ SAP lõi ra Network

### 6.1. Đi từ source business document

1. Xác định PO origin và exact number.
2. Mở header/items/schedules và current supplier-relevant version.
3. Kiểm release/output state.
4. Tìm output/integration message từ source.
5. Nối với gateway transaction.
6. Đọc source/target payload và destination.
7. Mở PO trên Business Network.
8. So header/item/quantity/date/UoM/version.
9. Kiểm routing status và supplier-visible content.
10. Lưu evidence.

Một PO saved chưa chứng minh đã output. Một output message created chưa chứng minh supplier đã nhận đúng version.

### 6.2. So PO content giữa hai đầu

| Nhóm | Cần khớp/giải thích |
|---|---|
| Identity | Buyer/supplier/order reference |
| Version/operation | New/change/cancel theo interface |
| Items | Stable line IDs, active/deleted status |
| Quantities | Quantity và UoM |
| Schedules | Dates và quantities |
| Commercial terms | Currency/price basis trong scope |
| Logistics | Ship-to, plant/storage context |
| Service | Performance scope, limits/hierarchy nếu dùng |
| Controls | OC/ASN/SES requirements |
| Attachments | Có được gửi/link và đọc được theo policy |

Không dùng print PDF cũ làm evidence latest electronic PO nếu versions khác.

### 6.3. Change order không phải order mới để cộng quantity

SAP cXML Solutions mô tả orderVersion theo change-order flow và validation của Network để giữ phiên bản tăng dần. Nguồn: [SAP Help – Change Orders](https://help.sap.com/docs/business-network-for-supply-chain/cxml-solutions/change-orders?locale=en-US&state=PRODUCTION&version=2605).

Một PO v1 quantity120, v2 quantity150 không có nghĩa tổng ordered270. V2 là current order state theo semantics change của ca.

Không suy ERP internal change count luôn bằng network orderVersion. Có changes chỉ internal hoặc output logic khác; giữ mapping actual versions.

### 6.4. Change đến sai thứ tự hoặc chưa tới supplier

Nếu Network còn v1:

- Kiểm source v2 đã released/output chưa.
- Kiểm output filter có coi change supplier-relevant không.
- Kiểm gateway processing và target response.
- Kiểm supplier đang mở current hay historical view.
- Kiểm environment/account/PO identity.
- Kiểm lỗi duplicate/descending version nếu có.

Không tạo một PO mới chỉ để supplier nhìn thấy quantity mới. Không chỉnh trực tiếp network PO để che source integration chưa đúng.

### 6.5. Cancellation/deletion cần theo lifecycle

PO cancel/change semantics phụ thuộc document/process. Item delete flag trong SAP không tự chứng minh supplier đã nhận cancellation.

Cần đọc:

- Source operation/status.
- Latest output version.
- Network current state.
- OC/ASN/SES đã phát sinh.
- Physical goods/service performance đã có.
- Follow-on reversal/correction cần thiết.

Không cancel PO có shipment đang đi rồi coi mọi received/due quantities bằng0.

## 7. Truy order confirmation từ supplier về SAP lõi

### 7.1. OC xác nhận điều gì?

OC có thể phản ánh accepted, changed, backordered hoặc rejected quantities/dates theo process. Nó không mặc định là buyer đã chấp thuận mọi deviation.

SAP mô tả managed-gateway integration có thể nhận partial, rejected và backordered line items, nhiều schedule dates và comments; service-line PO có restrictions riêng. Nguồn: [SAP Help – Order Confirmation](https://help.sap.com/docs/sisgw/sap-ariba-cloud-integration-gateway-overview-guide/order-confirmation).

Không dùng header Confirmed làm evidence mọi dates/prices giống PO.

### 7.2. Chuỗi truy OC

1. Mở OC trên Network, ghi supplier document ID/revision.
2. Xác định PO version và line/schedule references.
3. So confirmed quantities/dates và deviation.
4. Tìm inbound transaction/message.
5. Đọc application result ở SAP core.
6. Mở PO confirmation-related records.
7. So quantity/date/reference/category.
8. Kiểm buyer review/exception nếu có.
9. Ghi status feedback hoặc unresolved result.

Một inbound message delivered chưa đủ nếu target không có confirmation records hoặc có business exception.

### 7.3. Không cộng các OC revisions máy móc

Một OC có thể là full replacement/current confirmation, hoặc các confirmations cho những phần khác nhau theo semantics cấu hình.

Cần biết operation và references:

- OC revision thay thế cùng commitment.
- OC bổ sung cho quantity khác.
- Một confirmation với nhiều dates.
- Partial rejection/backorder.
- Cancellation/change của confirmation.

Không dùng quy tắc “sum tất cả OC quantities” cho mọi export. Với replacement, chỉ current active effect được dùng trong commitment snapshot; vẫn giữ lịch sử để audit.

### 7.4. Deviation cần owner quyết định

Ví dụ supplier xác nhận delivery muộn3 ngày:

- Ghi requested date và confirmed date.
- Kiểm tolerance/deviation settings.
- Xác định SAP ghi thông tin hay tạo review/exception.
- Buyer quyết định chấp nhận/chỉnh PO hoặc xử lý khác theo process.
- Nếu PO được đổi, theo dõi new PO version.

Không tự sửa PO requested date để làm report không còn late trước khi có business decision.

### 7.5. OC và ASN rules cần kiểm theo supplier scope

Nếu rule require confirmation trước ship notice được bật, test actual enforcement ở PO/item scope và confirmation state phù hợp.

SAP nêu Network rule require OC trước ASN và các supplier-group/default rules liên quan. Nguồn: [SAP Help – Order Confirmation and Ship Notice Rules](https://help.sap.com/docs/business-network-for-supply-chain/business-network-buyer-administration/order-confirmation-and-ship-notice-rules).

Không suy một OC bất kỳ đã gửi là mọi item đủ điều kiện ship. Một KBA nêu tình huống “cannot ship an item that has not been fully confirmed”, cho thấy cần đọc completeness của đúng item. Nguồn: [SAP KBA3186486 – OC submitted but ship notice unavailable](https://userapps.support.sap.com/sap/support/knowledge/en/3186486).


## 8. Truy ship notice và đối chiếu goods receipt

### 8.1. ASN là thông tin shipment

Ship notice/ASN có thể chứa:

- Supplier shipment/packing slip ID.
- PO/item/schedule references.
- Quantity/UoM.
- Ship/delivery dates.
- Ship-from/ship-to.
- Transport/packing/batch details theo scenario.
- Attachments/comments.
- Operation/version.

Nó thông báo supplier đã/sẽ gửi hàng theo fields và business meaning của document. Không tự chứng minh buyer nhận đủ quantity hoặc quality đạt.

### 8.2. Target object phải theo scenario

Một integration có thể tạo inbound delivery hoặc inbound shipping notification theo scope hỗ trợ. Không áp một object name hoặc một transaction duy nhất cho mọi S/4HANA edition.

Cần ghi:

~~~text
Network ASN:
Inbound interface/message:
SAP target object type:
Target number/item:
PO/item reference:
Application processing result:
Related material documents:
~~~

Nếu expected là inbound delivery mà chỉ có technical acknowledgment, chưa đủ PASS.

### 8.3. ASN revision khác shipment mới

Ví dụ một shipment initially60 EA được supplier revise55 EA. Nếu revision thay thế cùng shipment theo semantics đã xác minh, current shipped quantity là55, không phải60+55.

Ngược lại hai packing slips cho hai shipments độc lập55 và40 có thể cộng95 nếu không trùng/overlap/canceled.

Cần đọc business document ID, packing slip reference, operation và revision. Không chỉ so timestamp để chọn dòng mới nhất toàn PO rồi bỏ các shipments khác.

SAP mô tả điều kiện/giới hạn để xử lý updates ship notice, bao gồm network rules, same Packing Slip ID và supported fields trong integration variant được dẫn. Nguồn: [SAP Help – Processing Updates in Ship Notices](https://help.sap.com/docs/sisgw/sap-ariba-cloud-integration-gateway-overview-guide/prerequisites-and-restrictions-for-processing-updates-in-ship-notices-from-ariba-network-72f331a6c980479eba327dda263b48d2).

Không suy mọi field supplier sửa trên Network đều được SAP target cập nhật. Kiểm mapping và release support.

### 8.4. ASN tạo inbound delivery chưa phải GR

Với target inbound delivery:

1. So ASN với delivery items và quantities.
2. Kiểm delivery status.
3. Khi hàng thực đến, buyer ghi actual receipt.
4. Tìm material document/year/item.
5. So quantity nhận, UoM và posting date.
6. Kiểm receipt feedback nếu configured.

Không post GR chỉ để làm integration trace “xanh”. Physical receipt và quantity phải có evidence của receiving.

### 8.5. Những quantity cần tách

| Quantity | Ý nghĩa |
|---|---|
| Ordered | Current PO quantity theo version/scope |
| Confirmed | Current supplier commitment sau normalize OC |
| Shipped | Current active shipment quantities |
| Received | Net posted receipt quantity của buyer |
| Invoiced | Net posted invoice quantity nếu thuộc scope |
| Open to receive | Theo current order/receipt/completion semantics |
| Shipped not received | Phần shipments chưa được receipt match, sau exclusions phù hợp |

Không dùng ordered−received làm pending shipment quantity nếu một phần đã shipped. Không dùng shipped−received khi receipt includes deliveries không có ASN mà chưa match scope.

### 8.6. Returns và reversal receipts

Một receipt reversal hoặc return có thể giảm net received. Network displayed shipment-due quantities có thể phụ thuộc rules/status synchronization.

Cần giữ:

- Original receipt.
- Reversal/return reference.
- Posting dates.
- Net receipt calculation.
- Receipt-status outbound message.
- Current network display và last update.

Không tạo ASN mới tự động chỉ vì receipt được reverse để sửa lỗi bookkeeping; cần phân biệt physical return với reversal nhập sai.

### 8.7. Short delivery và overdelivery

Nếu ASN55 nhưng GR54:

- Kiểm UoM và actual count.
- Kiểm có receipt khác cho cùng shipment không.
- Kiểm delivery item final/completion/tolerance.
- Ghi discrepancy1 EA và owner.
- Không tăng GR lên55 để khớp ASN khi receiving evidence chỉ54.
- Không giảm ASN để khớp GR trừ khi supplier thực sự sửa shipment data theo process.

Nếu GR lớn hơn ASN, kiểm alternate delivery/unplanned receipt, duplicate posting, tolerance và source evidence trước kết luận.

### 8.8. Không cộng quantities giữa khác UoM hoặc item

Material A EA và material B KG không có tổng units có ý nghĩa. Ngay cả cùng UoM, total quantity toàn PO có thể không giúp trace một item lỗi.

Tổng hợp theo material/item/schedule hoặc shipment allocation đúng scope. Các monetary totals cũng cần currency và price basis rõ.

## 9. Truy service sheet đến nghiệm thu và status feedback

### 9.1. Tách supplier claim và buyer acceptance

Service sheet cần nêu:

- Supplier và PO/item.
- Service lines/hierarchy.
- Performance period.
- Quantity/UoM hoặc amount/limit.
- Price/currency theo process.
- Supporting evidence.
- External ID/revision.
- Final indicator nếu có.
- Target approval state.

Supplier submit20 H không tự chứng minh buyer đã nghiệm thu20 H. Pending/rejected quantities phải tách khỏi approved quantities.

### 9.2. Inbound creation và approval là hai mốc

Luồng kiểm:

~~~text
Network submitted
   ↓ routing/integration
SAP SES created
   ↓ validation/workflow
In approval / approved / rejected theo actual state
   ↓
GR/follow-on result theo process
   ↓
Status response
   ↓
Network document status updated
~~~

Một SES created thành công có thể đang In Approval. Một SES approval decision có thể thành công nhưng GR creation hoặc feedback có issue; đọc actual document flow thay vì chỉ một label.

### 9.3. Lean-service acceptance

SAP mô tả Manage Service Entry Sheets – Lean Services dùng PO references, gửi approval và sau approval tạo goods receipt document; có process flow tới preceding/follow-on documents. Nguồn: [SAP Help – Manage Service Entry Sheets – Lean Services](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/4ac8acf820ad41a8a5841420085ba68d.html).

Trong test cần xác nhận:

- SES status/approval result.
- Workflow/task evidence.
- Generated GR document/result.
- PO history/service totals.
- Accounting nếu valuated và thuộc scope.
- Response message về Network.

Không lấy một approval screenshot thay cho toàn bộ follow-on check.

### 9.4. Approval owner và workflow

Chốt:

- Service owner/contact person hoặc workflow-determined approvers.
- Conditions/amount/category/organization theo process.
- Người thực tế được resolve.
- Task đang active ở bước nào.
- Approve/deny comments.
- Delegation và due dates nếu dùng.
- Automatic approval có áp dụng không.

Không giả định mọi SES đều có human approval chỉ vì bài dùng từ nghiệm thu. Nếu hệ auto-approve theo configuration, cần ghi đúng và kiểm expected control của doanh nghiệp.

### 9.5. Reject và revise

Nếu buyer reject:

1. Lưu target rejection result và reason.
2. Kiểm response được gửi về Network.
3. Supplier sửa theo action/revision được hỗ trợ.
4. Nối revised external sheet với original/revision relation.
5. Kiểm target có replace/update hay tạo object mới theo interface.
6. Chỉ cộng accepted current effect.
7. Giữ rejected/superseded history để audit.

SAP42K mô tả service-sheet update/revision sau rejection và latest version thay original trong scope được dẫn. Nguồn: [SAP Help – Details for Service Entry Sheets, 42K](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/754a46a305c642559f21625ca2744170/a8c4caafeacb4e298746e8f1ad939043.html).

Không cộng rejected25 H và approved revision20 H thành45 H nghiệm thu.

### 9.6. Approved ở core nhưng Network còn pending

Truy ngược feedback:

- Target approval timestamp/document.
- Event/output trigger theo scenario.
- Outbound response message/reference.
- Gateway source/target payload.
- Network receipt/status application.
- External service sheet ID/revision được update.
- Error hoặc mapping mismatch.

SAP có hướng dẫn cấu hình service-sheet response riêng cho ERP/S4 integration. Nguồn: [SAP Help – Configuring Service Sheet Response](https://help.sap.com/docs/sisgw/sap-ariba-cloud-integration-gateway-configuration-guide/configuring-service-sheet-response-in-sap-erp-and-sap-s-4hana).

Không yêu cầu supplier submit lại cùng work chỉ vì status feedback chưa tới. Việc đó có thể tạo duplicate claim hoặc giữ quantity không đúng scope.

### 9.7. Buyer-created SES không mặc định tự xuất thành supplier sheet

Nếu SES được tạo trực tiếp trong core, cần xác nhận integration hỗ trợ outbound document/status theo exact scenario.

Một KBA Public Edition mô tả case SES core-created/approved nhưng Create Invoice trên Network vẫn inactive, với limitation về outbound SES trong scope42K/4BL được nêu. Nguồn: [SAP KBA3783327 – Invoice button disabled for core-created SES](https://userapps.support.sap.com/sap/support/knowledge/en/3783327).

Không suy “có GR trong SAP” nghĩa Network đã có service sheet object tương ứng. Xác định source ownership và supported messages.

### 9.8. Final indicator không thay acceptance

Final Service Sheet/Final Entry là thông tin kết thúc scope trong process, không phải approval tự động.

SAP mô tả trong42K, supplier final indicator có thể được map thành Final Entry; sau approval, Delivery Completed được set trong PO theo feature. Nguồn: [SAP Help – Final Service Sheet Indicator in42K](https://help.sap.com/docs/ariba/f5681fbd739744be88f4f5e8f8a49ead/e800d1ab775d4a99b8b5bebf25421a37.html).

Cần kiểm feature/rule, approval và PO flag actual. Không bật final để giải phóng một pending discrepancy chưa được chốt.

### 9.9. Cancel/revoke khi có follow-on

Trước thay accepted SES:

- Kiểm invoices/credits/ERS và GR dependencies.
- Kiểm source-owned create/update/cancel rules.
- Kiểm revoke approval/GR reversal support.
- Giữ original/revision/cancellation references.
- Kiểm feedback và remaining quantities.

Không xóa trực tiếp target document để né source lifecycle. Không sửa tables/flags để làm Network/core cùng hiển thị một status.

## 10. Ca hàng hóa: PO change, OC revisions, ASN revision và nhận thiếu

### 10.1. Baseline độc lập

Company code học tập L780, supplier SUP-M, SAP core PO4500974001/item10.

Giả định:

- PO origin SAP core.
- Item material MAT-A, EA, price50.000 VND/EA.
- Valuated GR, material S và standard price bằng PO price.
- Không tax/cost/FX/discount.
- PO/OC/ASN integrations đã cấu hình theo scenario hỗ trợ.
- Các versions được normalize theo semantics được mô tả trong ca.
- Không returns, reversals hoặc invoice.
- Không completion flag làm đóng remaining quantity.
- Mọi IDs dưới đây là nhãn học tập.
- Observed: NOT RUN.

### 10.2. PO và OC timeline

| Mốc | Document/version | Nội dung có hiệu lực theo ca |
|---|---|---|
| T1 | PO-M v1 | Order120 EA |
| T2 | OC-M1 | Supplier xác nhận120 EA của v1 |
| T3 | PO-M v2 | Change current quantity thành150 EA |
| T4 | OC-M2 | Current confirmation replacement cho v2:100 EA dateD1,50 EA dateD2 |

OC-M2 trong ca thay current commitment của OC-M1; không phải một commitment bổ sung150 EA ngoài120.

Current ordered quantity150 EA. Current confirmed quantity100+50=150 EA.

Không tính:

~~~text
Ordered =120+150=270 EA
Confirmed=120+150=270 EA
~~~

Các số270 là cộng history snapshots sai semantics.

### 10.3. Truy PO v2

Bộ evidence cần có:

| Điểm | Expected |
|---|---|
| Core PO | Item10 current150 EA, version/change evidence |
| Source output | Supplier-relevant change được gửi |
| Gateway | Transaction của PO-M v2 và sender/receiver đúng |
| Target payload | Order/item/quantity/version theo mapping |
| Network PO | Current150 EA, historical120 được nhận diện riêng |
| Supplier view | Đúng latest version và account |
| OC-M2 | Reference đúng current PO context |

Nếu Network vẫn120, không sửa OC spreadsheet thành150 rồi gọi flow khớp.

### 10.4. ASN timeline

| Document | Version/operation | Quantity |
|---|---|---:|
| ASN-A v1 | Create shipmentA | 60 EA |
| ASN-A v2 | Replace/update same shipmentA | 55 EA |
| ASN-B v1 | Create independent shipmentB | 40 EA |

Current active shipments:

~~~text
ShipmentA=55 EA
ShipmentB=40 EA
Total shipped=95 EA
~~~

Không tính60+55+40=155 EA.

ASN-A v1 vẫn được giữ trong audit history, nhưng không được cộng như shipment thứ3.

### 10.5. Target mapping

Mẫu expected link:

| Network document | Target object giả định | Current target quantity |
|---|---|---:|
| ASN-A current v2 | Inbound delivery INB-A/item10 | 55 EA |
| ASN-B v1 | Inbound delivery INB-B/item10 | 40 EA |

Đây là baseline với một target delivery cho mỗi active shipment theo configured scenario. Không suy mọi integration nhất thiết dùng cùng object/cardinality.

Nếu ASN-A update có gateway COMPLETED nhưng INB-A vẫn60, cần đọc source/target payload, supported-update fields và application result. Không tạo INB-A2 manually để bù5 EA thiếu trong update.

### 10.6. Actual receiving data của ca

| Shipment | Current ASN quantity | Net GR quantity | Difference shipped−received |
|---|---:|---:|---:|
| A | 55 | 54 | 1 |
| B | 40 | 40 | 0 |
| Tổng | 95 | 94 | 1 |

Receiving xác nhận54 EA cho shipmentA. Không có receipt khác, return hoặc reversal.

Key quantities:

~~~text
Ordered                           150
Current confirmed                 150
Current active shipped             95
Net received                       94
Ordered not yet received           56
Confirmed not yet shipped          55
Active shipped not yet received     1
~~~

Đẳng thức kiểm trong assumptions:

~~~text
56 chưa nhận =55 chưa shipped +1 shipped chưa nhận
~~~

Đây là decomposition của ca, không áp nếu có receipts không có ASN hoặc shipment/receipt allocation chưa khớp.

### 10.7. Accounting minh họa

Không có FI liability chỉ vì PO150 hoặc OC150 hoặc ASN95 trong mô hình. Goods receipt thực tế94 EA tạo value:

~~~text
94×50.000=4.700.000 VND
~~~

Với assumptions valuated GR/material S:

| Dòng minh họa | Nợ | Có |
|---|---:|---:|
| Stock | 4.700.000 | — |
| GR/IR | — | 4.700.000 |

Không dùng ASN95×50.000=4.750.000 làm GR posting khi actual receiving chỉ94.

Không có invoice trong ca nên không ghi supplier payable đã posted. PO value7.500.000 là order value theo current quantity, khác GR value4.700.000.

### 10.8. Issue1 EA và owner

Bản ghi:

~~~text
PO4500974001/item10, shipmentA current ASN55 EA.
Core inbound delivery expected55 EA.
Net GR54 EA theo receiving evidence.
Unresolved shipment receipt gap1 EA.
Owner: receiving/logistics phối hợp supplier.
Next evidence: short-delivery investigation, bổ sung receipt hợp lệ hoặc correction shipment theo process.
Không post thêm1 EA khi chưa có actual receipt.
~~~

Phần55 EA chưa shipped thuộc commitment/future delivery follow-up với supplier/buyer. Không gộp thành một lý do “thiếu56 EA” rồi bỏ việc phân công.

### 10.9. Receipt feedback

Nếu scope gửi receipt về Network:

- GR-A54 EA phải map đúng shipment/order/item.
- GR-B40 EA tương tự.
- Kiểm outbound receipt messages và routing.
- Kiểm Network current received quantities.
- Nếu Network vẫn95 received, giữ discrepancy layer/status và điều tra.
- Không sửa SAP GR lên95 chỉ để khớp display phía supplier.

Một network header partial/received summary cần được giải thích bằng item/receipt detail.

### 10.10. Completion criteria của ca material

| Layer | Điều cần xác minh |
|---|---|
| PO | v2/current150 được supplier nhận |
| OC | Current commitment150, schedules100/50 đúng |
| ASN | A55+B40, không cộng obsoleteA60 |
| SAP delivery | Target quantities/references đúng |
| GR | Actual94 và material documents đúng |
| Feedback | Network received state khớp scope nếu configured |
| Residual | 55 chưa shipped và1 shipment discrepancy có owner |
| Accounting | Chỉ actualGR4.700.000 trong scope |

Không cần mọi quantities bằng150 mới gọi integration trace đã giải thích được. Có thể trace đúng trong khi business fulfillment còn pending.

## 11. Ca dịch vụ: rejected revision và acceptance pending

### 11.1. Baseline riêng

Company code học tập L780, supplier SUP-S, PO4500974002/item10.

Giả định:

- Planned lean service,80 H×300.000 VND/H=24.000.000.
- Supplier-originated SES qua Network tới SAP core theo supported42K variant.
- Account assignment hợp lệ.
- Approval ở SAP core.
- Không tax/cost/FX, không invoice/ERS.
- No final flag, no cancellations hoặc revocation.
- Từng sheet không overlap performance/quantity.
- Rejected revision chỉ được thay bằng current revision của cùng logical sheet.
- Approved sheets có generated GR thành công theo dữ kiện học tập.
- Không dùng các labels SES này làm actual keys trên hệ thật.

### 11.2. Timeline SES

| Logical sheet | Version | Quantity | Core result trong ca |
|---|---|---:|---|
| SES-A | v1 | 30 H | Approved, GR tương ứng thành công |
| SES-B | v1 | 25 H | Rejected, supplier được yêu cầu revise |
| SES-B | v2 | 20 H | Replaces v1, Approved, GR tương ứng thành công |
| SES-C | v1 | 10 H | Created, In Approval, chưa có acceptance/GR |

Không cộng30+25+20+10=85 H như total accepted.

### 11.3. Accepted, pending và remaining

~~~text
Accepted =SES-A30 +SES-B current approved20
         =50 H

Pending current =SES-C10 H

Not yet accepted =80−50
                 =30 H
~~~

Trong assumptions không overlap/no other sheets:

~~~text
30 H chưa accepted =10 H pending +20 H chưa có current claim
~~~

“Chưa có current claim” không tự chứng minh supplier chưa làm việc. Có thể công việc đã làm nhưng chưa submit; cần service owner/supplier evidence nếu muốn kết luận performance.

Values:

~~~text
Approved50×300.000=15.000.000
Pending10×300.000 =3.000.000
Chưa accepted30×300.000=9.000.000
Phần chưa có current claim20×300.000=6.000.000
~~~

Không dùng rejected25 H để giảm remaining nếu nó đã được replaced và không accepted.

### 11.4. Reference matrix

| Network current sheet | Core SES | Approval evidence | Generated GR | Feedback |
|---|---|---|---|---|
| SES-A v1 | SAP-SES-A | Approved30 H | GR-S-A | Expected Approved feedback |
| SES-B v2 | SAP-SES-B theo actual update mapping | Approved20 H | GR-S-B | Expected current revision result |
| SES-C v1 | SAP-SES-C | In Approval10 H | Chưa có theo ca | Pending/current state |

SES-B v1 rejection giữ trong history. Không dùng ID/approval của v1 làm evidence v2 approved.

Một interface có thể dùng target ID/revision mapping khác; actual relationship phải được đọc, không suy từ cách đặt nhãn.

### 11.5. Approval core và Network mismatch

Giả sử core có SES-B v2 approved20 H nhưng Network còn hiển thị pending.

Kết luận giới hạn:

- Core business acceptance theo dữ kiện đã đạt20 H.
- Feedback/current Network status chưa được xác minh đúng.
- Không kết luận SES-B chưa accepted chỉ từ Network.
- Không kết luận end-to-end complete chỉ từ core.

Next checks:

1. Outbound status-response trigger.
2. External sheet ID và revision references.
3. Sender/receiver/system mapping.
4. Gateway processing/result.
5. Network status update application.
6. Thời gian last refresh.

Nếu response update nhầm SES-B v1, có thể technical delivery thành công nhưng business correlation sai.

### 11.6. Accounting theo acceptance trong ca

Giả định valuated service receipt được tạo đúng với approved50 H, expense account assignment hợp lệ:

| Dòng minh họa | Nợ | Có |
|---|---:|---:|
| Service expense/consumption | 15.000.000 | — |
| GR/IR | — | 15.000.000 |

Pending SES-C10 H chưa được đưa vào receipt15.000.000.

Không gọi15.000.000 là supplier liability đã invoiced/paid; ca không có invoice. Không dùng total PO24.000.000 làm accepted cost.

Actual GR/FI documents phải được xem trong hệ để xác nhận. Approval label chưa thay chứng từ accounting.

### 11.7. Completion criteria của ca service

- Current sheet versions được nối đúng.
- Approved50 H và pending10 H tách rõ.
- Rejected v1 không bị cộng vào acceptance.
- Generated GR/accounting cho approved scope được kiểm.
- Feedback cho từng current sheet đúng.
- Remaining30 H có business follow-up phù hợp.
- Không tạo duplicate sheet/replay khi chỉ feedback thiếu.
- Không bật Final Entry để đóng30 H chưa được chốt.

Observed: NOT RUN; mọi results trên là input/expected học tập.


## 12. Dùng monitoring để tìm đúng điểm đứt

### 12.1. Bắt đầu bằng business question

Một câu hỏi tốt:

~~~text
ASN-A current revision55 EA của supplierSUP-M cho PO…/item10
đã tạo/cập nhật target delivery nào, và net GR gắn với shipment là bao nhiêu?
~~~

Câu hỏi quá rộng “PO bị lỗi ở Ariba” không xác định được document direction, version hoặc layer.

Từ business question, chọn exact IDs/time window/document type thay vì search toàn hệ rồi đoán theo amount.

### 12.2. Transaction Tracker

Trong managed gateway, có thể tìm theo transaction number, document type, sender/receiver, status và time range; mở Details/Activity/Attachment Info, xem source/target payload và errors theo chức năng. Nguồn: [SAP Help – Working with the Transaction Tracker](https://help.sap.com/docs/sisgw/sap-ariba-cloud-integration-gateway-configuration-guide/e1b5d50007bb4ac4ac696cd55acd9eb4.html).

Thực hành:

1. Chọn đúng test/production project.
2. Chuẩn hóa timezone/search window.
3. Tìm business reference và document type.
4. Kiểm sender/receiver.
5. Mở activity của đúng attempt.
6. Đọc source và target references.
7. Ghi target acknowledgment/business error nếu có.
8. Nối với SAP application result.

Không tìm thấy không đồng nghĩa document chưa từng tồn tại. Kiểm search scope, case sensitivity, retention và filters theo release; lưu evidence cần thiết trong thời gian được phép.

### 12.3. Payload source và target

So các trường có tác động:

- Business document IDs.
- Operation/version.
- Supplier/buyer/system identities.
- PO/item/schedule/service references.
- Quantity/UoM.
- Dates/timezones.
- Currency/price basis nếu liên quan.
- External document reference.
- Attachments/control flags.

Một mapping error có thể XML-valid nhưng business-sai, ví dụ line10 map sang item20 hoặc hour map thành day.

Không coi XML validation PASS là mapping correctness PASS.

### 12.4. SAP application monitoring

Chọn công cụ theo interface/edition:

- SOAP/proxy monitoring trong landscape hỗ trợ.
- IDoc monitoring nếu flow dùng IDoc.
- AIF/FEH nếu configured.
- Application logs và target document display.
- Public Edition message monitoring apps theo communication scenario.
- Output logs cho outbound messages.
- Workflow logs cho SES approval.

SAP mô tả monitoring kết hợp SAP-side tools và Transaction Tracker; inbound failures có thể cần correction/reprocess ở message monitoring tool, với feedback behavior phụ thuộc lỗi. Nguồn: [SAP Help – Monitoring Error Messages](https://help.sap.com/docs/ARIBA_CIG/1b1724b5f3e248568430b640c0412c24/90efdcb8cdf54479ba38e62cdb284cc9.html?locale=en-US&q=extension+framework&state=PRODUCTION&version=2611).

Không yêu cầu WE02 cho SOAP-only flow hoặc SRT_MONI cho mọi Public Edition user. Mở đúng tool theo implementation guide và quyền thực tế.

### 12.5. Evidence nhỏ nhưng nối được toàn chuỗi

Mẫu:

~~~text
Business issue:
Environment/system:
Supplier/buyer identity:
Source business document/version:
Source output/inbound message:
Gateway transaction/attempt:
Target payload reference:
SAP target document/item:
Business status:
Follow-on GR/approval:
Feedback transaction:
Network status/version:
Current discrepancy:
Owner/next action:
~~~

Không cần tải toàn bộ payload không liên quan vào ticket. Trích fields/reference đủ kiểm; giữ dữ liệu nhạy cảm theo quy trình của tổ chức.

### 12.6. Classification lỗi

| Loại | Ví dụ | Owner cần phối hợp |
|---|---|---|
| Routing/connection | Destination/account/communication error | Integration/network administration |
| Syntax/schema | Missing/invalid structure | Integration mapping |
| Master/reference | Supplier/UoM/PO item không map | Functional + master data |
| Business validation | Quantity/date/control rule không đạt | Functional + process owner |
| Workflow | No approver, task pending/error | Workflow/process owner |
| Posting | GR/account assignment/period lỗi | MM/FI theo scope |
| Feedback | Target đã xử lý nhưng Network chưa update | Integration + application |
| Version/duplicate | Old update, repeated business document | Functional + integration |

Một issue có thể đi qua nhiều nhóm. Ghi confirmed root cause riêng với suspected cause.

## 13. Correction và retry có kiểm soát

### 13.1. Tìm target trước retry

Trước resend/reprocess:

1. Tìm target business document theo external reference.
2. Kiểm original attempt có committed result không.
3. Kiểm network/gateway feedback có bị mất riêng không.
4. Kiểm duplicate-detection/idempotency behavior.
5. Chọn sửa source data, mapping, target master data hay response.
6. Xác định node reprocess có thẩm quyền và phù hợp.
7. Ghi attempt và expected effect.
8. Sau retry, đọc target count/quantities/status.

Không tạo inbound delivery hoặc SES thủ công trong lúc original message vẫn có thể tự retry mà chưa có kế hoạch đối chiếu.

### 13.2. Resend khác revision

- Resend/reprocess xử lý lại một transaction/content theo cơ chế hệ.
- Revision là business change với version/operation được hỗ trợ.
- New document là nghiệp vụ mới có unique business key.

Không tăng ASN number tùy ý để né duplicate error khi shipment vẫn là cùng một shipment. Không gọi một correction quantity là technical resend nếu content nghiệp vụ đã thay đổi.

### 13.3. Idempotency cần được kiểm, không giả định

Test duplicate/retry:

- Một ASN attempt lặp không tạo hai deliveries ngoài expected.
- Một SES replay không làm accepted quantity tăng gấp đôi.
- Một status response lặp không đổi sai current version.
- Old revision không ghi đè state mới hơn ngoài supported semantics.
- Error xử lý được log và không bị bỏ qua.

Không kết luận “API tự idempotent” chỉ vì một lần replay không tạo duplicate. Xác định key/rule thực sự được dùng trong scope test.

### 13.4. Sửa dữ liệu ở đúng nguồn

| Sai lệch | Điểm sửa cần xem xét |
|---|---|
| PO quantity/date sai | Source PO/process change |
| Supplier shipment quantity sai | Supplier ASN revision/correction được hỗ trợ |
| UoM mapping sai | Master/mapping configuration theo quy trình |
| Receiving count sai | Receipt correction theo chứng từ và evidence |
| Service claim sai | Source SES update/revision |
| Approval route sai | Workflow/assignment configuration |
| Response reference sai | Feedback mapping/processing |
| Target already created, feedback lost | Truy/sửa feedback, không tạo business doc mới mặc định |

Không chỉnh payload trực tiếp để biến sự kiện chưa xảy ra thành receipt/acceptance. Khi cần technical remediation đặc biệt, phải giữ original/corrected content và affected business outcome rõ ràng.

### 13.5. Đối chiếu sau correction

Với mỗi attempt:

- Corrected field là gì, vì sao.
- Source/current version nào.
- Gateway/target result.
- Có thêm hoặc update target object nào.
- Quantity/value trước và sau.
- Feedback state.
- Remaining discrepancy.
- Evidence.

Nếu một old retry đến sau revision mới, kiểm ordering/version outcome. Không chỉ xem attempt cuối theo processing time rồi gọi nó là latest business version.

### 13.6. Khi không thể xác định result

Ghi INCONCLUSIVE/UNKNOWN, giữ IDs và hạn chế dependent mutations cho đến khi biết target state.

Có thể tiếp tục thu independent evidence:

- Business document search.
- Output/application logs.
- Supplier/network version history.
- Workflow status.
- Target external references.
- Integration support analysis.

Không ghi FAILED chỉ vì UI timeout; không ghi SUCCESS chỉ vì có HTTP acknowledgment.

## 14. Thiết kế acceptance tests end-to-end

### 14.1. Cấu trúc test

~~~text
Test ID:
Architecture/scenario:
Environment/release:
Source system/origin:
Document type/direction:
Business key/version:
Supplier/account mapping:
PO/item/schedule/service line:
Input and assumptions:
Expected routing:
Expected target object/update:
Expected business status:
Expected quantities/value:
Expected feedback:
Observed: NOT RUN
Evidence:
Decision:
~~~

Ghi rõ “not applicable” cho accounting nếu action chỉ là OC/ASN không có posting trong model. Không tự điền FI number giả.

### 14.2. Ma trận tối thiểu

| ID | Test | Expected cần chứng minh | Observed |
|---|---|---|---|
| T01 | New PO outbound | Đúng supplier/current content và target routing | NOT RUN |
| T02 | Change PO | Latest state thay đúng scope, không cộng versions | NOT RUN |
| T03 | Supplier/account mismatch | Error được định vị, không route nhầm | NOT RUN |
| T04 | OC full/partial/multiple dates | Confirmation references/quantity/date đúng | NOT RUN |
| T05 | OC deviation | Buyer review/exception đúng policy | NOT RUN |
| T06 | OC revision | Current commitment normalize đúng semantics | NOT RUN |
| T07 | ASN prerequisite | Actual item confirmation/rules được kiểm | NOT RUN |
| T08 | ASN create | Target delivery/notification đúng reference | NOT RUN |
| T09 | ASN revision | Không tạo shipment trùng, supported fields update đúng | NOT RUN |
| T10 | Two independent ASNs | Cộng đúng active shipments, giữ IDs riêng | NOT RUN |
| T11 | Partial/short GR | Received theo actual evidence, residual được phân loại | NOT RUN |
| T12 | Receipt reversal/return | Net receipt và feedback đúng scope | NOT RUN |
| T13 | UoM conversion | Source/network/target quantities so cùng basis | NOT RUN |
| T14 | Service sheet inbound | Target SES đúng lines/period/quantity | NOT RUN |
| T15 | SES approve | Approval, generated GR và response được kiểm | NOT RUN |
| T16 | SES reject/revise | Rejected version không cộng vào accepted | NOT RUN |
| T17 | SES pending | Không gọi submitted là accepted | NOT RUN |
| T18 | Feedback failure | Core state và Network state tách rõ, không duplicate claim | NOT RUN |
| T19 | Retry after target created | Không tạo target trùng ngoài expected | NOT RUN |
| T20 | Old version after new | Không làm sai current business state | NOT RUN |
| T21 | Core-created SES | Kiểm supported outbound/Network visibility theo scenario | NOT RUN |
| T22 | Final indicator | Approval/PO completion impact đúng feature/policy | NOT RUN |
| T23 | Permission/monitoring scope | User thấy đúng data và không làm action ngoài quyền | NOT RUN |
| T24 | Invoice boundary | Không suy invoice/paid từ OC/ASN/SES status | NOT RUN |

Feature không có trong implementation được ghi N/A kèm lý do. Không claim “verified all flows” từ một PO demo.

### 14.3. Positive và negative data

Tối thiểu dùng:

- Supplier mapping hợp lệ và sai.
- Current/old PO version.
- Correct/wrong line reference.
- Quantity trong/vượt allowed scope.
- UoM có/không có mapping.
- ASN update supported/unsupported field.
- SES valid/missing account assignment.
- Approve/reject/pending.
- Feedback thành công/lỗi.
- Replay cùng document và new independent document.

Để kiểm version/duplicate, cần dữ liệu có kết quả expected phân biệt được. Hai messages giống hệt mà không lưu target IDs không đủ chứng minh test.

### 14.4. PASS, FAIL, INCONCLUSIVE

| Result | Điều kiện |
|---|---|
| PASS | Đúng document/version, target outcome, quantities và feedback theo expected hợp lệ |
| FAIL | Có discrepancy được chứng minh đủ scope |
| INCONCLUSIVE | Thiếu identity/version/application result hoặc chưa rõ update state |
| BLOCKED TEST | Không chạy được vì environment/data/authorization |
| NOT RUN | Chưa thực hiện |

Một test có routing thành công nhưng target SES sai PO item là FAIL cho business mapping, dù transport layer đạt.

Một test GR partial expected mà actual quantity chưa có receiving evidence là INCONCLUSIVE cho receipt correctness, không dùng ASN để điền observed.

### 14.5. Evidence sau test

Giữ các references:

1. Source business document/version.
2. Network document/version và current status.
3. Integration transaction/attempt.
4. Source/target fields cần so.
5. SAP target document/item.
6. Approval/GR/follow-on result.
7. Feedback message/result.
8. Normalized quantity/value calculation.
9. Residual và owner.
10. Test decision và limitations.

Không chỉ chụp một “COMPLETED” list row rồi đánh dấu toàn flow PASS.

## 15. Theo dõi vận hành và bàn giao

### 15.1. Worklist theo business exception

Mẫu:

| Trường | Nội dung |
|---|---|
| Issue ID | Khóa theo dõi |
| Business key | Supplier/PO/item/document/version |
| Layer đang vướng | Output/routing/mapping/application/approval/feedback |
| Quantity/value affected | Đơn vị/currency rõ |
| Last successful hop | Evidence cụ thể |
| Current error/state | Exact message và timestamp |
| Suspected/confirmed cause | Tách rõ |
| Owner | Người/bộ phận chịu trách nhiệm |
| Next action | Hành động cụ thể |
| Next review | Ngày/giờ theo process |
| Retry/correction history | Attempts và target effects |
| Closure evidence | Documents/status/quantities sau xử lý |

Không dùng “IT đang xử lý” như next action duy nhất nếu issue thực sự cần buyer chấp nhận date deviation.

### 15.2. KPI cần diễn giải đúng

Có thể theo dõi:

- PO chưa được supplier nhận latest version.
- OC chưa về core hoặc cần buyer review.
- ASN có nhưng target delivery lỗi.
- Shipped quantity chưa match receipt.
- SES pending approval.
- SES core-approved nhưng feedback chưa tới Network.
- Failed/retry messages chưa có owner.
- Duplicate/version issues.
- Tuổi issue theo mốc đã chọn.

Không cộng message counts với business document counts. Một PO có nhiều messages; một SES có nhiều revisions.

Aging từ message failure khác aging từ service performance period. Chọn mốc theo câu hỏi cần quản lý.

### 15.3. Handover phải nêu cả phần business còn chờ

Với ca hàng hóa, trace kỹ thuật có thể hoàn tất nhưng còn55 EA chưa shipped và1 EA short delivery. Với ca dịch vụ, accepted50 H nhưng còn30 H chưa accepted.

Ghi:

~~~text
Technical trace:
Business fulfillment:
Approval:
Feedback:
Accounting:
Residual:
Owner/next action:
~~~

Không gọi toàn bộ PO “closed” chỉ vì gateway không còn error.

### 15.4. Change cấu hình và regression

Khi sửa mapping/rules:

- Lưu before/after và scope supplier/document.
- Kiểm default/supplier-group/control-key precedence.
- Test new và change documents.
- Test old/new versions.
- Test material và service variants trong scope.
- Test feedback direction.
- Kiểm duplicate/retry behavior.
- Readback active configuration tại đích.

Không broaden rules để một document lỗi đi qua khi chưa chứng minh policy/source data cần thay.

### 15.5. Mẫu kết luận trace

~~~text
PO origin và current version:
Supplier/buyer identities:
Business Network document/revision:
Integration messages/attempts:
SAP target objects:
Current ordered/confirmed/shipped/received hoặc accepted quantities:
Approval result:
Status feedback:
Accounting documents trong scope:
Remaining discrepancies:
Evidence:
Completed scope:
NOT RUN/N/A/limitations:
Owner và next action:
~~~

Một trace hoàn chỉnh giải thích được vì sao status/quantity giữa các hệ giống hoặc khác nhau, thay vì buộc mọi màn hình dùng cùng một từ.


## 16. Bài tập thực hành độc lập

Các ca dưới đây là dữ liệu giả định mới, không cộng với hai PO của L780. Tất cả đều chưa chạy SAP.

### 16.1. Bộ A – PO và confirmation revisions

Dữ kiện:

- PO-A v1:80 EA.
- OC-A v1: xác nhận80 EA.
- PO-A v2: current quantity100 EA.
- OC-A v2: replacement current confirmation,60 EA dateX và40 EA dateY.
- Không shipments/receipts trong bộ này.
- Tất cả operations/references đã được xác định đúng theo semantics của ca.

Yêu cầu:

1. Current ordered và confirmed quantities?
2. Có cộng80+100 cho ordered không?
3. Có cộng OC v1 và v2 thành180 EA không?
4. Evidence nào chứng minh supplier nhận current PO?
5. Nếu core có100 nhưng Network còn80, bước truy tiếp theo là gì?

### 16.2. Bộ B – ASN current state và goods receipt

PO-B current quantity200 EA, current confirmed200.

Shipments:

| Document | Semantics | Quantity |
|---|---|---:|
| ASN-X v1 | ShipmentX initial | 80 EA |
| ASN-X v2 | Replace same shipmentX | 75 EA |
| ASN-Y v1 | Independent shipmentY | 50 EA |

Net GR:

- ShipmentX:73 EA.
- ShipmentY:50 EA.
- Không return/reversal/receipt khác.
- Không completion flag.

Yêu cầu:

- Current active shipped quantity?
- Net received?
- Ordered not received?
- Confirmed not shipped?
- Shipped not received?
- Giải thích decomposition của remaining quantity.
- Có được post thêm2 EA chỉ để receipt bằng ASN không?

### 16.3. Bộ C – Net receipt sau reversal

Ca riêng:

- Current ASN60 EA.
- GR1 ghi58 EA.
- GR1 được reversal toàn58 EA để sửa sai bookkeeping.
- GR2 hợp lệ sau đó56 EA.
- Không physical return ngoài chain trên.
- Mọi postings đến trước key date.

Yêu cầu:

1. Net received?
2. Gross sum58+58+56 có ý nghĩa receipt không?
3. Gap so ASN?
4. Có đủ dữ kiện kết luận supplier phải gửi shipment mới58 EA không?
5. Network vẫn received58 cần truy layer nào?

### 16.4. Bộ D – Service-sheet revisions và approval

PO dịch vụ60 H,250.000 VND/H.

| Sheet | Version | Quantity | Result |
|---|---|---:|---|
| SD-A | v1 | 20 H | Approved, GR thành công |
| SD-B | v1 | 18 H | Rejected |
| SD-B | v2 | 15 H | Replaces v1, Approved, GR thành công |
| SD-C | v1 | 8 H | In Approval |

Không overlap, no other sheets/final flag/invoice/FX/tax.

Yêu cầu:

- Accepted H và value?
- Pending current H và value?
- Chưa accepted H và value?
- Phần chưa có current claim bao nhiêu theo assumptions?
- Vì sao không tính20+18+15+8=61 H accepted?
- Evidence nào cần ngoài Network routing success?

### 16.5. Bộ E – UoM và price basis

Ca vật tư độc lập:

- PO10 BOX.
- Conversion được xác nhận1 BOX=12 EA.
- ASN8 BOX.
- Core GR90 EA.
- PO price600.000 VND/BOX.
- Không tax/cost/FX/price difference.
- GR valuated theo cùng price basis của ca.

Yêu cầu:

1. Ordered và shipped theo EA?
2. Received theo BOX-equivalent?
3. Ordered not received theo EA?
4. Shipped not received theo EA?
5. GR value theo mô hình?
6. Vì sao không so trực tiếp8−90 để kết luận quantity âm82?

### 16.6. Bộ F – Transport success và business outcome

Dữ kiện của một service sheet:

- Network routing Acknowledged.
- Gateway transaction COMPLETED.
- Core SES object đã tạo10 H.
- Core workflow In Approval.
- Chưa có generated GR.
- Chưa có approval response.

Yêu cầu:

- Có đủ evidence nói sheet đã đến core không?
- Có được nói dịch vụ đã nghiệm thu10 H không?
- Có được nói receipt accounting đã post không?
- Action/owner tiếp theo thuộc approval hay resend source?
- Nếu sau đó core approved nhưng Network vẫn pending, cần truy gì?

### 16.7. Bộ G – Retry và correlation

ASN-Z supplier document ID dùng cho shipment40 EA. Gateway attempt1 timeout. Người dùng thấy chưa có success message.

Sau read-only investigation:

- Core đã có inbound delivery INB-Z40 EA với external reference ASN-Z.
- Network chưa nhận status feedback.
- Một automatic retry còn scheduled.

Yêu cầu:

1. Có nên tạo ASN-Z-NEW40 EA để thử lại không?
2. Cần kiểm trước khi reprocess?
3. Layer nào đang có evidence business create đã xảy ra?
4. Closure evidence nào cần để chắc không duplicate?
5. Nếu two target deliveries đã tồn tại, có được chỉ xóa một row trong tracker không?

### 16.8. Bộ H – Tìm đúng điểm đứt

Nêu một bước xác minh tiếp theo cho từng tình huống:

- H1: Supplier thấy v1, buyer nói đã sửa PO v2.
- H2: OC đã gửi nhưng không thấy trong PO confirmation view.
- H3: OC quantity đủ nhưng ASN creation vẫn bị chặn.
- H4: ASN delivered qua gateway, target quantity chưa đổi sau revision.
- H5: Core SES approved, response transaction không xuất hiện.
- H6: Feedback COMPLETED nhưng update nhầm old SES revision.
- H7: Buyer-created core SES không xuất hiện trên Network.
- H8: PO header Received nhưng item20 chưa có GR.
- H9: Search tracker không thấy document tháng trước.
- H10: Source và target timestamps khác thứ tự do timezone chưa chuẩn hóa.
- H11: Supplier service claim dùng DAY, core dùng H nhưng chưa có conversion.
- H12: Invoice creation button inactive dù buyer nói đã approved service.

Không dùng một câu “resend lại” làm đáp án cho mọi tình huống.

## 17. Tự đối chiếu

### 17.1. Đáp án bộ A

Current ordered100 EA. Current confirmed60+40=100 EA.

PO v2 là current state, không phải order bổ sung100 ngoài80. OC v2 đã được đề cho là replacement, nên không cộng v1.

Cần current Network PO/version/content, source output/gateway transaction và supplier account/view đúng. Nếu Network còn80, truy source output của v2, routing/destination, version validation và current/historical view.

Không tạo PO mới hoặc sửa worksheet để làm hai đầu khớp.

### 17.2. Đáp án bộ B

~~~text
Current shipped=75+50=125 EA
Net received=73+50=123 EA
Ordered not received=200−123=77 EA
Confirmed not shipped=200−125=75 EA
Shipped not received=125−123=2 EA
~~~

Trong assumptions:

~~~text
77 EA chưa nhận=75 EA chưa shipped+2 EA shipment discrepancy
~~~

ASN-X v1 obsolete quantity80 không được cộng.

Không post thêm2 EA nếu chưa thực nhận. Receiving/logistics cần điều tra short delivery/reference/receipt evidence, buyer/supplier theo dõi75 EA chưa shipped riêng.

### 17.3. Đáp án bộ C

~~~text
Net received=58−58+56=56 EA
ASN gap=60−56=4 EA
~~~

Gross sum172 là cộng absolute values sai semantic, không phải current receipt.

Reversal để sửa bookkeeping không tự chứng minh physical return hoặc requirement supplier gửi lại58. Cần actual shipment/receipt/return evidence.

Nếu Network còn58, truy outbound receipt/correction messages, source references và status application. Không sửa GR2 thành58 chỉ để khớp display.

### 17.4. Đáp án bộ D

~~~text
Accepted=20+15=35 H
Accepted value=35×250.000=8.750.000

Pending=8 H
Pending value=2.000.000

Chưa accepted=60−35=25 H
Value tương ứng=6.250.000
~~~

Theo assumptions không overlap/no other claims:

~~~text
Chưa có current claim=60−35−8=17 H
Value tương ứng=4.250.000
~~~

Rejected18 H đã được replaced bởi current15 H, không được cộng như accepted work. Pending8 H chưa approved.

Cần core SES/approval log, generated GR result, PO history/accounting trong scope và feedback đúng revision. Routing success chỉ là một lớp.

### 17.5. Đáp án bộ E

~~~text
Ordered=10×12=120 EA
Shipped=8×12=96 EA
Received90 EA=7,5 BOX-equivalent

Ordered not received=120−90=30 EA
Shipped not received=96−90=6 EA
~~~

Price perEA theo conversion của ca:

~~~text
600.000/12=50.000 VND/EA
GR value=90×50.000=4.500.000 VND
~~~

8 là BOX còn90 là EA, nên không trừ trực tiếp. BOX-equivalent7,5 là calculation basis, không tự thay actual receipt UoM/key trong SAP.

### 17.6. Đáp án bộ F

Có evidence sheet đã tới core vì target SES object đã tồn tại với correlation đúng theo đề. Gateway status riêng lẻ chưa đủ, nhưng target object bổ sung business-create evidence.

Chưa có acceptance10 H: workflow vẫn In Approval. Chưa có generated GR/accounting nên không ghi receipt posting.

Next action là kiểm approval workflow/approver/service evidence, không tự resend cùng claim.

Nếu core approved mà Network pending, truy status-response generation, messages, external ID/revision và Network application result.

### 17.7. Đáp án bộ G

Không tạo ASN-Z-NEW mặc định vì target INB-Z đã tồn tại cho same business shipment.

Trước reprocess cần kiểm:

- Original attempt result và target external reference.
- Scheduled retry state.
- Idempotency/duplicate keys.
- Feedback missing ở đâu.
- Correct node/process để xử lý.

Core INB-Z40 chứng minh target create đã xảy ra trong dữ kiện. Closure cần target-document count/quantities đúng, reference links và feedback/current status, cùng retry outcome được kiểm.

Nếu có hai deliveries, phải điều tra actual business duplicates và correction lifecycle theo quyền. Xóa một row tracker không xóa target document hoặc sửa nghiệp vụ.

### 17.8. Đáp án bộ H

| Câu | Bước xác minh tiếp |
|---|---|
| H1 | Truy supplier-relevant output/gateway của v2 và current Network PO |
| H2 | Nối OC ID/version với inbound/application log và target confirmation reference |
| H3 | Đọc exact item completeness/rules/control-key requirement, không chỉ header total |
| H4 | So supported-update fields/source-target payload và application result |
| H5 | Kiểm outbound response trigger/event/output và configuration theo scenario |
| H6 | Kiểm external document/revision correlation, giữ target business state riêng |
| H7 | Xác nhận supported outbound flow và source ownership của core-created SES |
| H8 | Drill down item/receipt detail và semantics của header summary |
| H9 | Kiểm retention/search window/environment/filters trước kết luận chưa từng gửi |
| H10 | Chuẩn hóa timezone rồi so timestamps |
| H11 | Lấy contractual/master conversion; không tự giả định1DAY=8H |
| H12 | Kiểm service variant, current SES status/feedback và invoice rules/relationships |

Mỗi bước nhằm phân biệt technical delivery, application create/update và business approval/receipt. Không ép một status chung cho các layers khác nhau.

## 18. Các lỗi tổng hợp thường gặp

| Sai lầm | Cách kiểm |
|---|---|
| PO saved nghĩa supplier đã nhận | Đọc output/routing/current Network version |
| ERP change counter chính là network version | Kiểm actual version mapping và supplier-relevant output |
| Cộng mọi OC/ASN revisions | Phân loại replacement, independent document và active effect |
| Confirmed nghĩa received | Đọc material receipt evidence |
| ASN tạo nghĩa GR đã post | Kiểm target delivery và actual material document |
| SES Acknowledged nghĩa accepted | Đọc core approval và generated GR |
| Core approved nghĩa Network đã update | Truy feedback correlation/result |
| Tên document giống nhau là cùng object | Giữ supplier/system/ID/year/version keys |
| Message count bằng document count | Nối attempts với logical business documents |
| XML-valid nghĩa mapping đúng | So field semantics và target business outcome |
| Network status chậm thì submit claim mới | Tìm existing core object và feedback trước |
| Retry luôn an toàn mặc định | Kiểm actual result/idempotency và target duplicates |
| Goods/services dùng cùng process | Xác nhận material/service variant và supported interfaces |
| Unit giống label là cùng basis | Kiểm UoM/price-unit conversion và code mapping |
| Gateway xanh nghĩa PO closed | Theo dõi fulfillment/approval residual riêng |
| Hủy/đổi target để sửa source mismatch | Dùng đúng ownership/lifecycle, giữ trace |

## 19. Kết luận theo evidence

Một báo cáo trace nên trả lời được:

~~~text
Đơn mua hiện hành là gì, phát sinh từ đâu và supplier nhận version nào?
OC nào đang có hiệu lực, cam kết quantity/date nào?
ASN nào là shipment độc lập, revision nào đã thay phiên bản cũ?
Target delivery/SES nào được tạo/cập nhật?
Buyer đã nhận/nghiệm thu bao nhiêu, bằng chứng nào?
Status feedback đã phản ánh về Network chưa?
Khoản còn chờ hoặc discrepancy thuộc owner nào?
Những bước nào chưa chạy/chưa đủ evidence?
~~~

Trong ca material,150 EA ordered/confirmed,95 EA active shipped và94 EA net received là ba facts khác nhau. Trong ca service,50 H approved và10 H pending cũng cần giữ riêng.

SAP Functional hoàn tất việc truy khi có thể nối đúng identity, version, quantity và trạng thái qua từng hệ, đồng thời giải thích phần business còn chờ. Một thông báo delivered là evidence của một bước trong chuỗi đó.
