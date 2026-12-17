# Liên kết credit check với điều kiện giữ hoặc giải phóng đơn hàng

## 1. Mục tiêu của kiểm soát tín dụng trong đơn bán

Một đơn bán đủ hàng và có giá đúng vẫn có thể bị giữ vì rủi ro tín dụng. Ngược lại, việc gỡ credit block không chứng minh khách đã thanh toán đơn mới, không làm phát sinh doanh thu và không tự hoàn tất các điều kiện giao hàng khác.

Bài học trả lời ba câu hỏi:

1. Điều gì làm credit check cho đơn hàng có kết quả âm?
2. Bằng chứng và thẩm quyền nào cho phép tiếp tục giữ, kiểm tra lại, giải phóng hoặc từ chối?
3. Sau quyết định, trạng thái SD và credit exposure đã phản ánh đúng, không bỏ sót hoặc tính trùng chưa?

SAP Credit Management dùng check rule để đánh giá dữ liệu tín dụng của business partner; kết quả có thể là cảnh báo hoặc chặn order/delivery theo cấu hình. Credit log cho phép xem kết quả từng check step và các giá trị đã dùng. Nguồn: [SAP Help – Credit Check](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/811174d486d74c709469ef3d36f9b7bb.html?locale=en-US&q=manage+bank+statements).

### 1.1. Kết quả học tập

Người học cần có thể:

- Nối sales order với credit account, credit segment và check rule thực tế.
- Phân biệt hạn mức được cấp, mức sử dụng, phần còn lại và checked value của chứng từ.
- Đọc failed check step, credit status và documented credit decision.
- Kiểm khoản thu có thực sự làm giảm đúng nghĩa vụ và exposure liên quan.
- Lập đề xuất giữ/recheck/release/reject với bằng chứng.
- Tách quyền của người bán, kế toán công nợ, credit analyst và người phê duyệt.
- Xác minh release đã đến đúng SD document và chưa còn credit block liên quan.
- Kiểm chuyển tiếp exposure từ order sang delivery/billing/FI mà không tính một khoản hai lần.

### 1.2. Phạm vi sản phẩm

Bài tập trung vào SAP Credit Management tích hợp SAP S/4HANA Sales/SD. Không dùng tài liệu của SAP Business One, SAP Credit Management truyền thống FI-AR-CR, FI-CA/PSCD hoặc Service làm quy trình chung cho sales orders.

SAP phân biệt giải pháp credit management truyền thống với SAP Credit Management/FSCM và mô tả credit segment là đơn vị tổ chức dùng để cấp và kiểm soát tín dụng. Nguồn: [SAP Learning – Working with SAP Credit Management](https://learning.sap.com/courses/functions-innovations-in-sap-s-4hana-sales/working-with-sap-credit-management_d6b177ee-a8bb-4b77-80dc-87c04a9dd3f1).

Tên app, business object của DCD, khả năng workflow và cách cấu hình phụ thuộc edition, release, activated scope và quyền. Khi thực hành phải ghi môi trường đang dùng; không mặc định mọi hệ thống có cùng màn hình hoặc cùng transaction.

### 1.3. Cách hiểu từ “giữ”

Trong bài, “giữ đơn do tín dụng” nghĩa là không cho phép bước kinh doanh đã được cấu hình đi tiếp vì kết quả credit check hoặc credit decision. Nó không tự đồng nghĩa:

- Hủy sales order.
- Xóa yêu cầu của khách.
- Khóa toàn bộ business partner.
- Bỏ reservation/ATP confirmation.
- Xóa open receivables.
- Chặn thanh toán nhà cung cấp.
- Khóa tất cả deliveries thuộc khách hàng.

Phải chỉ ra document, lý do và bước bị chặn. Credit block có thể cùng tồn tại với delivery block thủ công, incompletion, ATP issue hoặc approval khác.

### 1.4. Trạng thái thực hành

Bài sử dụng PRACTICE_CONTEXT “thuong-mai”, mã TM-08. Các expected results được tính từ dữ kiện của nhánh SO-CR08. Chưa có truy cập tenant, actual SAP document numbers, log hoặc screenshots; execution của bài là NOT RUN.

Phần giải thích cơ chế SAP có nguồn gần nội dung liên quan. Phần số học TM-08 xuất phát từ dữ liệu thực hành, không phải số được SAP giao sẵn.

Không tự tạo ngày thu nợ, số chứng từ FI hoặc credit segment cho SO-CR08 nếu dữ kiện chưa cung cấp. Khi chạy thật, lấy actual values và bổ sung vào evidence sheet.

## 2. Dữ kiện TM-08 dùng trong bài

### 2.1. Phạm vi liên quan

TM-08 có công ty TM01, kho K01, tháng 06/2026, giờ Việt Nam. Nhánh dùng VND; tiền thuế, chiết khấu và chênh lệch tỷ giá bằng 0 theo quy ước của ca.

Bài chỉ sử dụng tình huống độc lập trước giao hàng: “Chặn tín dụng”.

| Dữ kiện | Giá trị |
|---|---:|
| Khách hàng | KH-08 |
| Hạn mức tín dụng của nhánh độc lập | 13.000.000 VND |
| Dư nợ cũ ban đầu | 2.000.000 VND |
| Đơn giữ hạn mức trước đó | Không có |
| Sales order cần kiểm | SO-CR08 |
| Giá trị SO-CR08 | 12.000.000 VND |
| Tổng dự kiến trước xử lý | 14.000.000 VND |
| Vượt hạn mức | 1.000.000 VND |
| Khoản trả nợ cũ cần đối chiếu | 1.500.000 VND |
| Người phê duyệt sau kiểm tra lại | Trưởng tín dụng |
| Reference quyết định | REL-08 |
| Tổng sử dụng sau duyệt | 12.500.000 VND |
| Phần hạn mức còn lại | 500.000 VND |

Yêu cầu của tình huống:

- Chặn giao và ghi lý do khi tổng dự kiến vượt hạn mức.
- Nhân viên bán hàng không được tự gỡ.
- Chỉ sau khi đối chiếu khoản trả nợ cũ 1.500.000, trưởng tín dụng mới kiểm tra lại và phê duyệt REL-08.
- Khi lập hóa đơn, thay phần giữ trên đơn bằng công nợ tương ứng, không tính cả hai lần.

### 2.2. Tách khỏi SO-08 của ca chính

Ca chính có SO-08 bán 75 chiếc HH-08 với giá 160.000/chiếc, tổng tiền hàng 12.000.000. Ca chính nêu phần hạn mức còn trước bán là 13.000.000.

Nhánh SO-CR08 lại có hạn mức tổng 13.000.000 và dư nợ cũ 2.000.000. Vì vậy phần còn trước đơn mới chỉ là:

~~~text
13.000.000 - 2.000.000 = 11.000.000 VND
~~~

Không đổi SO-CR08 thành SO-08 chỉ vì cả hai có giá trị 12.000.000. Hai trường hợp có baseline tín dụng khác nhau.

Bài không cộng SO-CR08 vào doanh thu, tồn kho, khoản phải thu hoặc số dư cuối kỳ của SO-08. Đặt lại dữ liệu sau phép thử theo yêu cầu TM-08.

### 2.3. Tách khoản thu 1.500.000 khỏi RC-08

RC-08 trong ca chính là khách trả 8.000.000, tham chiếu AR-08. Khoản 1.500.000 của nhánh SO-CR08 là trả nợ cũ trong tình huống thử độc lập.

Không dùng RC-08 để giải thích vì sao SO-CR08 được release. Không tự trừ 8.000.000 hoặc 1.500.000 vào doanh thu của SO-08. Mỗi nhánh phải có reference và evidence của chính nó.

### 2.4. Những dữ liệu chưa được cung cấp

Nhánh chưa cho:

- Actual SAP company code mapping của TM01.
- Credit control area/credit segment.
- Credit account/BP number thực tế của KH-08.
- Check rule, risk class và từng check step trên tenant.
- Ngày/giờ, FI document và allocation của khoản 1.500.000.
- DCD ID thực tế.
- Sales document type, order number SAP và delivery reference.
- Release timestamp hoặc release validity setting.
- Hóa đơn thực tế của SO-CR08.

Không cần bịa các dữ liệu này để giải bài số học. Nhưng khi thực thi, phải có chúng để chứng minh credit check/release thực tế.

### 2.5. Giả định triển khai cho phép tính

Để khớp đúng dữ kiện của nhánh:

- Checked credit value của SO-CR08 dùng 12.000.000 VND.
- Exposure cũ liên quan trước đơn mới là 2.000.000.
- Không có order khác, collateral, insurance, special commitment, currency conversion hoặc charge làm thay tổng.
- Khoản 1.500.000 được đối chiếu đúng nợ cũ và được phản ánh đúng trong dữ liệu dùng khi recheck.
- Các điều kiện credit khác, nếu hệ thống có, phải được kiểm; dữ liệu bài không tự chứng minh chúng đều pass.

Trong tenant, cần đọc checked value từ log. Không mặc định net value của mọi sales order luôn bằng credit value ở mọi cấu hình.

## 3. Hạn mức, exposure và checked value

### 3.1. Những con số khác nhau

| Khái niệm | Câu hỏi nó trả lời |
|---|---|
| Credit limit | Được cấp tối đa bao nhiêu trong phạm vi tín dụng nào? |
| Current credit exposure | Những nghĩa vụ đang được tính vào rủi ro là bao nhiêu? |
| Available credit | Theo phép tính và phạm vi đã chọn còn bao nhiêu? |
| Document credit value | Giá trị nào của document được dùng khi check/update? |
| Checked/projected exposure | Tổng được kiểm sau khi xét document/action hiện tại là bao nhiêu? |
| Approved/released value | Quyết định đã chấp nhận giá trị/phạm vi nào? |

Available credit là kết quả phụ thuộc limit, exposure và selected check logic. Không dùng số này tách rời timestamp, segment hoặc currency.

### 3.2. Phép tính trước đơn mới

Với nhánh TM-08:

~~~text
Credit limit = 13.000.000
Old exposure = 2.000.000
Available before SO-CR08 = 11.000.000

SO-CR08 checked value = 12.000.000
Projected exposure = 2.000.000 + 12.000.000 = 14.000.000
Excess = 14.000.000 - 13.000.000 = 1.000.000
~~~

Đơn có giá trị thấp hơn hạn mức tổng vẫn có thể bị chặn vì khách đã dùng một phần hạn mức.

Không tính:

~~~text
12.000.000 < 13.000.000 ⇒ pass
~~~

Lập luận đó bỏ qua dư nợ cũ 2.000.000.

### 3.3. Số học đúng chưa đủ để giải thích cả check rule

Check rule có thể chứa nhiều steps. Limit utilization là một step; overdue items, oldest open item, dunning level hoặc document-value controls có thể là các yếu tố khác tùy cấu hình.

SAP mô tả risk class, check rule, credit segment và credit limit là các dữ liệu cần cho credit check; check steps có thể có tham số riêng theo segment hoặc custom implementation. Nguồn: [SAP Help – Settings for Credit Check](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/7178d086ef4c40a6937126d05c83aec4.html).

Vì vậy sau khoản trả nợ, kết luận chính xác ban đầu là “đã dưới hạn mức theo phép tính của nhánh”. Muốn kết luận credit check pass, phải đọc actual results của các steps được áp dụng.

### 3.4. Cùng khách hàng, khác segment có thể khác kết quả

Hạn mức phải gắn với actual credit segment và credit account. Không lấy limit của segment A so với exposure của segment B.

Hồ sơ trace cần lưu:

~~~text
Customer used in the sales document:
Payer:
Determined credit account:
Credit segment:
Credit control area if relevant:
Credit limit currency:
Document/check currency:
Check rule:
Risk class:
Check timestamp:
~~~

Trong SD, credit account determination có thể gắn với payer; không mặc định sold-to luôn là đúng account để đọc limit/exposure. Phải đối chiếu determined values của document. Nguồn: [SAP Help – Settings for Credit Check, SD Determination](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/7178d086ef4c40a6937126d05c83aec4.html).

### 3.5. Credit value không phải mọi số tiền trên order

Order có thể có net value, tax, total payable, item credit values và amounts đã được xét theo configuration. Không tự chọn một cột thuận tiện làm checked value.

Trong TM-08, tax/discount/FX bằng 0 và nhánh đã cho order value 12.000.000 trong phép kiểm. Điều đó làm phép tính đơn giản. Khi thực thi, đối chiếu actual credit value 12.000.000 với log; nếu khác, phân tích quantity, pricing, credit relevance và calculation setup.

Nếu log dùng 12.600.000 mà người kiểm dùng 12.000.000, phải giải thích variance trước khi đánh giá result. Không sửa limit để “chữa” chênh lệch input chưa hiểu.

### 3.6. Exposure gồm nhiều loại nghĩa vụ

SAP phân loại exposure theo nguồn như open orders, delivery values, billing values và open invoices; FI-AR và SD cập nhật các categories vào Credit Management. Display Credit Exposure cho phép drill down tới category và items. Nguồn: [SAP Help – Credit Exposure Category](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/4afbe04131d54863868d5afd7c6d6ba3.html).

Một bảng phân tích hữu ích:

| Nguồn kinh doanh | Cần kiểm |
|---|---|
| Open receivables | Actual FI items, current outstanding và các khoản đã xử lý |
| Open sales orders | Phần credit-relevant còn mở |
| Deliveries | Giá trị ở giai đoạn giao hàng theo update logic |
| Billing | Giá trị ở bước billing/transfer tương ứng |
| Special exposure | Chỉ đưa vào nếu actual setup và case có |
| Other systems | Source, currency, timestamp và synchronization |

Không cộng gross amounts của mọi documents trong document flow vì cùng một nghĩa vụ có thể đã chuyển giai đoạn.

### 3.7. Lưu ý khi current exposure đã chứa SO-CR08

Phép tính “old exposure + new order” áp dụng khi old exposure chưa chứa candidate order. Sau khi order đã được ghi nhận trong exposure, không cộng lại toàn bộ 12.000.000.

Hai cách đọc có thể cùng mô tả một trạng thái:

~~~text
Cách A:
Exposure excluding candidate = 2.000.000
Candidate = 12.000.000
Projected = 14.000.000

Cách B:
Current exposure already including SO-CR08 = 14.000.000
Không cộng thêm candidate lần nữa
~~~

Khi recheck, đọc semantics của current/open/checked amounts trong log hoặc app. Không biến 14.000.000 thành 26.000.000 do cộng candidate hai lần.

### 3.8. Thời điểm quan sát là một phần dữ liệu

Exposure tại 09:00 có thể khác exposure tại 09:05 sau một payment, new order hoặc cancellation. Mọi bảng so sánh cần timestamp và cùng population.

Ghi ít nhất:

- Thời điểm lấy AR open items.
- Thời điểm đọc credit exposure.
- Thời điểm credit check.
- Thời điểm release.
- Thời điểm thử follow-on processing.

Nếu dữ liệu cập nhật khác thời gian, ghi pending synchronization hoặc cần kiểm owner. Không tự gán chênh lệch là lỗi số học.

## 4. Credit check gắn với giữ đơn thế nào

### 4.1. Một kết quả âm cần nối tới hành vi kinh doanh

Kết quả negative phải được giải thích ở hai lớp:

1. Check result: step nào fail, inputs/thresholds gì?
2. Process reaction: chứng từ có được lưu không, credit status gì, bước nào bị chặn?

Không chỉ dựa vào message pop-up. Một warning có thể đi kèm saved blocked document; một error có thể ngăn tạo document theo setup. Phải đọc actual saved state.

Trong nhánh SO-CR08, expected business control là chặn giao và lưu lý do. Khi test trên tenant, phải chứng minh đúng control đó, không chỉ quan sát một biểu tượng màu đỏ.

### 4.2. Checkpoints trong quá trình bán

Credit check có thể được cấu hình ở order, delivery hoặc post-goods-issue level. Không mặc định check chỉ chạy một lần lúc tạo order.

Bảng kiểm:

| Checkpoint | Câu hỏi |
|---|---|
| Order creation/change | Có check? Value và account nào? |
| Delivery creation/change | Có check riêng hay dùng trạng thái release còn hiệu lực? |
| PGI | Có credit gate tại bước này theo configuration không? |
| Recheck/background job | Có xét lại document nào, tại thời điểm nào? |
| Sau thay đổi quan trọng | Có làm invalid decision hoặc trigger check không? |

Các trigger cụ thể phải đọc theo edition/configuration. Không hứa “order đã release thì mọi lần giao sau đều không bị check”.

### 4.3. Credit status khác delivery block field

Credit block là kết quả của credit-control process. Delivery block field có thể phục vụ một lý do nghiệp vụ khác. Không dùng thao tác xóa delivery block thủ công như một cách thay thế quyết định credit.

Ví dụ một order có:

- Credit block vì vượt limit.
- Delivery block vì khách chưa xác nhận lịch.
- ATP chưa confirm đủ quantity.

Sau REL-08, credit gate có thể được giải phóng nhưng order vẫn chưa đủ điều kiện giao vì hai lý do còn lại. Đó không chứng minh credit release thất bại.

### 4.4. Negative check không bắt buộc hủy order

Giữ order tạo thời gian để:

- Xác minh khoản thu.
- Đối chiếu exposure.
- Bổ sung thông tin.
- Xin quyết định có thẩm quyền.
- Điều chỉnh commercial request nếu khách thực sự thay đổi yêu cầu.
- Từ chối nếu không đáp ứng policy.

Không xóa order rồi tạo lại để tránh credit history. Một order mới vẫn cần đúng account/exposure và có thể tạo duplicate commercial commitment.

### 4.5. Không đổi dữ liệu để né check

Không đề xuất:

- Đổi payer sang một BP khác không đúng giao dịch.
- Xóa credit segment để loại check.
- Tạm tăng limit rồi hạ lại không có approval.
- Chuyển sang document type không kiểm tín dụng để giao cùng nghĩa vụ.
- Chia đơn chỉ nhằm làm mỗi document dưới threshold trong khi total risk không đổi.
- Đánh dấu payment đã nhận trước khi có chứng từ.

Nếu nghiệp vụ thật thay đổi, cập nhật đúng và giữ history; nếu cần exception, dùng quy trình quyết định tín dụng được triển khai.

### 4.6. Simulation, actual check và authorization là ba việc

SAP có chức năng Simulate Credit Check trong Manage Credit Accounts để thử amount/currency/date/check rule và xem failed steps. Nguồn: [SAP Help – Simulating a Credit Check](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/82af159fa1034d14851cea6a7b0e0c38.html).

Simulation hữu ích cho chuẩn bị, nhưng không thay actual saved-document status hoặc phê duyệt release. Một kết quả simulation pass không phải REL-08.

Khi mô phỏng, kiểm amount đã bao gồm trong exposure chưa để không đưa candidate trùng. Ghi rõ đây là simulation và giữ riêng với actual credit log.

## 5. Đọc log và documented credit decision

### 5.1. Đi từ đơn bán tới lần check

Bắt đầu từ actual sales order, không bắt đầu từ một DCD bất kỳ của cùng customer.

Ghi:

~~~text
Sales order number:
Document type:
Credit account:
Credit segment:
Current credit status:
Relevant check timestamp:
Credit log reference:
DCD reference if created:
Current business-processing status:
~~~

Một customer có thể có nhiều blocked orders và nhiều decisions. Quyết định của order A không tự giải phóng order B.

### 5.2. Nội dung cần đọc trong credit log

| Nhóm dữ liệu | Evidence |
|---|---|
| Identity | Account, segment, source document |
| Rule | Actual check rule, steps đã chạy |
| Inputs | Limit, exposure, checked value, dates/currency |
| Result | Pass/fail theo từng step |
| Reaction | Warning/error/block/relevant status |
| Timing | Check time, data timestamp nếu có |
| Technical | Messages và correlation nếu có lỗi tích hợp |

Display Credit Management Log có App ID F2162 trong SAP Best Practices. Cần chọn date range và đọc log details để thấy actual check results. Nguồn: [SAP Help – Display Credit Log](https://help.sap.com/docs/s4hana-cloud-best-practices/basic-credit-management-bd6-pe/display-credit-log?locale=en-US&state=PRODUCTION&version=2608).

Không lọc chỉ lỗi mới nhất rồi bỏ mất lần check sau đã pass hoặc lần release liên quan. Dùng scope đủ để tái lập timeline của order.

### 5.3. Những câu hỏi trước khi kết luận vượt limit

1. Limit 13.000.000 thuộc đúng segment/account không?
2. Exposure cũ 2.000.000 đã bao gồm candidate chưa?
3. Checked value của SO-CR08 có đúng 12.000.000?
4. Currency có cùng VND không?
5. Có liability khác trong phạm vi check không?
6. Static/dynamic horizon có làm population khác không?
7. Có collateral/insurance được đưa vào check không?
8. Step fail là limit step hay một step khác?
9. Data có mới sau payment chưa?
10. Log có thuộc đúng lần check đang phân tích không?

Trong bài số học, các giả định đã làm rõ nhiều điểm. Trong tenant thật, phải chứng minh chúng thay vì bỏ qua.

### 5.4. DCD ghi điều gì

Documented Credit Decision liên kết dữ liệu đã dẫn đến quyết định tín dụng với SD document, hỗ trợ review, notes/attachments và decision history theo app/framework.

SAP mô tả quy trình kiểm tra và xử lý DCD khi credit check âm; người có trách nhiệm có thể recheck, release hoặc reject tùy kết quả và thẩm quyền. Nguồn: [SAP Help – Checking and Releasing SD Documents](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/84452f7da9c4467b9228d049126a2907.html).

DCD không phải FI invoice và không phải payment document. Closing DCD không xóa receivable của khách.

### 5.5. App mới và cũ cần phân biệt

SAP S/4HANA Cloud Public Edition 2602 giới thiệu successor Manage Documented Credit Decisions F5587A, thay cho F5587 trong phạm vi chuyển đổi được mô tả; business object mới khác framework Case Management trước đó. Nguồn: [SAP Help – Successor for the Manage Documented Credit Decisions App](https://help.sap.com/docs/SAP_S4HANA_CLOUD/ee9ee0ca4c3942068ea584d2f929b5b1/4d96d58aa6634da68aefe7563190ab3b.html?locale=en-US&state=PRODUCTION&version=2602.00).

Hồ sơ môi trường nên ghi:

- Product/edition/release.
- App ID thực tế.
- Framework/new-version activation nếu có liên quan.
- Workflow/approval setup.
- Roles/capabilities đã được cấp.

Không yêu cầu người học mở F5587A nếu tenant đang dùng app khác theo release/scope. Không chạy migration hoặc thay framework trong một bài xử lý SO-CR08.

### 5.6. Worklist không thấy document chưa đủ kết luận không có block

Manage Documented Credit Decisions có filters như My Documents with Credit Block, Released Documents hoặc Rejected Documents. Filter mặc định có thể chỉ hiện decisions có sự tham gia của user. Nguồn: [SAP Help – Recommended Filter Settings for the Manage Documented Credit Decisions App](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/c34d8444cdfa4edebdea8fa641fe5843.html).

Khi không thấy SO-CR08:

1. Kiểm exact order/account/segment.
2. Kiểm view/filter và date range.
3. Kiểm user assignment/authorization.
4. Kiểm current SD credit status.
5. Kiểm log và workflow/error status qua owner.
6. Xác định có thuộc framework/app đang xem không.

Không tạo order mới để làm DCD xuất hiện trong worklist.

### 5.7. Snapshot âm và current data khác nhau

Một snapshot của lần check đầu có thể vẫn cho projected exposure 14.000.000 trong khi current exposure sau payment là 12.500.000.

Đây có thể là history đúng:

| Evidence | Nó mô tả |
|---|---|
| Negative-check snapshot | Dữ liệu tại lần bị chặn |
| Payment evidence | Thay đổi phát sinh sau đó |
| Current exposure | Dữ liệu hiện tại |
| Recheck log | Rule được chạy lại với inputs mới |
| REL-08 | Quyết định được phê duyệt sau review |

Không sửa snapshot cũ thành 12.500.000 để mọi màn hình trông giống nhau. Giữ quan hệ thời gian và giải thích sự thay đổi.

### 5.8. Phân loại issue trước action

| Quan sát | Loại vấn đề cần kiểm |
|---|---|
| Log fail limit, inputs khớp | Rủi ro/decision thật |
| Log dùng sai account/segment | Document/master-data/integration determination |
| Payment đã có nhưng exposure chưa đổi | Posting/allocation/update/timestamp issue |
| DCD status khác SD document | State synchronization/workflow consistency |
| Không có log cho test | Trigger/configuration/filter/authorization |
| Recheck fail step khác | Nhiều điều kiện tín dụng; không chỉ limit |
| Release action có message error | Decision transfer/technical/authorization cần xử lý |

Không chọn manual release trước khi biết đang giải quyết rủi ro thật hay dữ liệu sai.

## 6. Điều kiện giữ, recheck, release và reject

### 6.1. Bốn quyết định không thay thế nhau

| Quyết định | Ý nghĩa trong hồ sơ |
|---|---|
| Giữ | Chưa đủ điều kiện tiếp tục; ghi blocker và owner |
| Recheck | Chạy lại kiểm tra trên dữ liệu hiện tại |
| Release | Cho phép document tiếp tục theo thẩm quyền/phạm vi đã quyết |
| Reject | Từ chối document trong credit process theo quy trình được triển khai |

“Đã gửi yêu cầu release” chưa phải “đã release”. “Approver đồng ý trong note” chưa chứng minh actual action đã cập nhật SD status.

### 6.2. Khi nào tiếp tục giữ

Giữ là lựa chọn phù hợp khi:

- Tổng được kiểm còn vượt hạn mức và chưa có exception được duyệt.
- Payment chỉ là lời hứa hoặc chưa match đúng nợ.
- Có unresolved overdue/dunning/risk issue theo check rule.
- Account/segment hoặc exposure còn chưa xác minh.
- Approval chưa đến đúng cấp.
- Có technical failure làm chưa biết actual decision.
- Order value đã thay đổi ngoài phạm vi decision cũ.

Trong SO-CR08 trước khoản trả nợ, dữ kiện yêu cầu chặn giao vì vượt 1.000.000. Nhân viên bán hàng ghi lý do và chuyển review, không tự release.

### 6.3. Recheck cần thay đổi có căn cứ hoặc dữ liệu đủ mới

Trước recheck, ghi điều gì đã thay đổi:

~~~text
Old basis:
New evidence:
Source update:
Exposure readback:
Expected check impact:
Requesting user:
Responsible credit analyst:
~~~

Ví dụ TM-08:

~~~text
Old debt 2.000.000
Validated repayment 1.500.000
Remaining old debt 500.000
SO-CR08 unchanged 12.000.000
Expected total 12.500.000
~~~

Nếu không có dữ liệu mới, recheck có thể lặp lại cùng kết quả. Không coi nhiều lần bấm Recheck là biện pháp xử lý root cause.

### 6.4. Pass sau recheck và release theo thẩm quyền

Một số process có thể giải phóng document sau recheck thành công; framework, DCD state và approval configuration quyết định actual path. Không hứa mọi thay đổi exposure hoặc master data tự động bỏ block.

SAP KBA mô tả trong new DCD framework của S/4HANA Cloud, thay đổi credit master data không nhất thiết tự cập nhật existing DCD; cần xử lý DCD liên quan. Nguồn: [SAP KBA 3743394 – Sales Order Remains Credit Blocked After Credit Limit or Credit Segment Change](https://userapps.support.sap.com/sap/support/knowledge/en/3743394).

Với TM-08, giữ đúng yêu cầu: trưởng tín dụng kiểm tra lại và phê duyệt REL-08. Khi thực thi, ghi actual recheck result, approval record, release action/status và document readback. Không thay REL-08 bằng suy luận “đã dưới limit nên coi như duyệt”.

### 6.5. Exception release khi vẫn fail

Đây là tình huống khác với TM-08 sau khoản thu.

Nếu credit check vẫn negative nhưng doanh nghiệp cho phép exception, người có thẩm quyền cần ghi:

- Vì sao chấp nhận rủi ro.
- Order/account/segment cụ thể.
- Checked/open amount và excess.
- Phạm vi/value được release.
- Conditions hoặc thời hạn nếu process hỗ trợ.
- Approval hierarchy đã hoàn thành.
- Monitoring/next action.

Không tự tăng credit limit để mô phỏng một exception release cho một order. Credit limit change và document release là hai quyết định khác phạm vi.

### 6.6. Release một order khác nâng limit khách hàng

| Document release | Credit limit change |
|---|---|
| Nhắm vào relevant SD document/decision | Thay master credit capacity trong segment |
| Có thể là exception có giới hạn | Có thể ảnh hưởng nhiều giao dịch sau |
| Cần document evidence và decision trail | Cần limit request/approval theo policy |
| Không tự xóa existing debt | Không tự xóa existing debt |
| Không chứng minh mọi order mới được phép | Order mới vẫn cần applicable checks |

Trong SO-CR08, không có dữ kiện phê duyệt nâng limit. Hạn mức vẫn là 13.000.000 sau REL-08.

### 6.7. Reject khác xóa lịch sử

Nếu decision là reject, giữ reference của order, reason và approval/history. Các bước xử lý commercial order, rejection reason hoặc cancellation cần đi theo quy trình đã triển khai; không tự khẳng định một DCD action đã xóa mọi nghĩa vụ/logistics.

Nếu order đã có downstream documents, phải kiểm tác động và trạng thái thực tế. Không dùng reject để làm biến mất exposure mà chưa xác định document flow.

### 6.8. Tách vai trò theo TM-08

| Vai trò | Công việc trong nhánh |
|---|---|
| Nhân viên bán hàng | Tạo/đọc SO-CR08, ghi lý do bị chặn, cung cấp hồ sơ và theo dõi |
| Kế toán công nợ/thu tiền | Xác minh payment, posting/allocation và remaining debt |
| Credit analyst/controller | Đọc log/exposure, recheck và chuẩn bị quyết định |
| Trưởng tín dụng | Review và phê duyệt REL-08 theo yêu cầu bài |
| Kho/giao vận | Chỉ tiếp tục bước được phép sau khi credit gate và các điều kiện khác đã đạt |
| Configuration/integration owner | Xử lý determination/update lỗi khi có evidence |

Một người có thể được gán nhiều vai trò trong tenant thử, nhưng bài phải thể hiện sự phân tách trách nhiệm theo yêu cầu. Không mô tả nhân viên bán hàng tự phê duyệt và tự gỡ.

### 6.9. Quyền app không giống nhau

SAP mô tả app variants cho credit controllers có thể release/recheck/reject, trong khi variant dành cho business users như sales có thể thêm notes/attachments nhưng không release/reject; display variant chỉ đọc. Nguồn: [SAP Help – Manage Documented Credit Decisions](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/65cfbd70e1f344afa2ba9183c315c44a.html?locale=es-ES%2F1000).

Khi test quyền, dùng các test roles đã được cấp. Không sửa role hoặc dùng user của approver để chứng minh sales không được release.

Một nút không xuất hiện có thể là đúng phân quyền; cần ghi evidence role/capability và expected policy.

### 6.10. Nhiều cấp phê duyệt

SAP Credit Management hỗ trợ approval hierarchies theo các điều kiện và segments; nhiều approvers có thể phải xử lý theo thứ tự được cấu hình. Nguồn: [SAP Help – Defining the Approval Processes in Credit Management](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/2381c6da97e54310b28810da8afe9b7f.html).

Không tự dựng thêm cấp trong TM-08 nếu dữ kiện chỉ yêu cầu trưởng tín dụng. Khi tenant dùng nhiều cấp, ghi actual hierarchy và phân biệt “approval step đã xong” với “document đã release”.

## 7. Khoản thu phải giảm đúng exposure

### 7.1. Ba lớp evidence của khoản 1.500.000

| Lớp | Cần chứng minh |
|---|---|
| Tiền/nguồn thu | Có khoản thu thực hoặc chứng từ được quy trình chấp nhận |
| FI-AR | Post đúng khách, currency, amount và allocation theo nợ cũ |
| Credit Management | Dữ liệu used in recheck phản ánh đúng giảm rủi ro |

Lời hứa chuyển khoản hoặc ảnh không được xác minh chưa đủ. Một payment post vào customer khác không làm giảm debt KH-08. Một khoản nhận nhưng chưa xử lý đúng có thể cần phân tích cách integration phản ánh credit exposure.

Bài không quy định mọi payment-on-account phải có cùng tác động credit như clearing. Phải đọc actual posting/allocation và exposure logic, không tự suy chỉ từ tên loại chứng từ.

### 7.2. Expected remaining debt của nhánh

~~~text
Old debt before receipt = 2.000.000
Validated repayment = 1.500.000
Old debt after receipt = 500.000 VND

SO-CR08 value unchanged = 12.000.000
Expected exposure after receipt = 12.500.000
Available = 13.000.000 - 12.500.000 = 500.000
~~~

Khoản thu giảm debt cũ; không làm order value thành 10.500.000. Không giảm sales price để phản ánh thu nợ.

### 7.3. Không trừ payment hai lần

Nếu AR outstanding đã là 500.000 sau allocation, không lấy 500.000 trừ tiếp 1.500.000.

Sai:

~~~text
500.000 + 12.000.000 - 1.500.000 = 11.000.000
~~~

Đúng trong snapshot sau thu:

~~~text
500.000 + 12.000.000 = 12.500.000
~~~

Trong bảng trace, cho biết số dư đã bao gồm payment hay chưa. Đây cũng là lý do cần timestamp.

### 7.4. Payment không làm giảm risk theo kỳ vọng: kiểm gì

Nếu người dùng báo đã trả 1.500.000 nhưng log vẫn dùng 14.000.000:

1. Xác minh khoản tiền thuộc KH-08 hay customer khác.
2. Kiểm posting date và thời điểm system ghi nhận.
3. Kiểm FI document có posted, reversed hoặc chỉ draft không.
4. Kiểm currency/amount.
5. Kiểm allocation/reference và remaining debt.
6. Kiểm credit segment/account liên quan.
7. Kiểm update/integration status và lần recheck.
8. Kiểm current exposure có candidates khác phát sinh không.

Không lấy ảnh bank transfer để sửa trực tiếp exposure total thành 12.500.000. Exposure cần nối về nguồn và update logic.

### 7.5. Sai dữ liệu khác exception rủi ro

Nếu actual debt chỉ 500.000 nhưng exposure vẫn giữ 2.000.000 do update failure, đó là data/update issue. Cần xử lý discrepancy với owner; manual release nếu được phê duyệt vẫn không sửa nguyên nhân dữ liệu.

Nếu actual debt vẫn 2.000.000 vì chưa thu tiền nhưng credit manager đồng ý cho giao, đó là exception risk decision. Không ghi “đã giảm nợ” để làm giống tình huống pass limit.

Hai cases phải có reason và evidence khác nhau.

### 7.6. Payment reversal hoặc rejection sau release

Một khoản thu có thể bị reverse hoặc phát sinh vấn đề sau đó. Nếu evidence mới thay đổi rủi ro, cần theo dõi credit account, relevant documents và policy recheck.

Không sửa REL-08 lịch sử để giả vờ khoản thu chưa từng được chấp nhận. Ghi event mới và current action. Nếu hàng chưa giao, kiểm lại gate; nếu đã giao/billed, xử lý theo trạng thái thực tế.

Trong TM-08 không có dữ kiện reversal; đây là boundary cần biết khi lập quy trình thật, không cộng thêm vào kết quả 12.500.000 của nhánh.

## 8. Thực hành trọn nhánh SO-CR08

### 8.1. Chuẩn bị case và reset

Chọn môi trường thử được giao. Xác nhận dữ liệu đang ở đúng baseline của nhánh, không mang các postings của SO-08 hoặc lần thử trước vào.

Baseline cần chứng minh:

~~~text
Customer reference: KH-08
Credit limit: 13.000.000 VND
Old relevant debt: 2.000.000 VND
Other held orders before SO-CR08: 0
SO-CR08 credit value: 12.000.000 VND
No tax/discount/FX in this branch
No additional exposure assumed
~~~

Nếu actual environment có exposure khác, không xóa dữ liệu kinh doanh để ép baseline. Dùng test data/isolation được owner chuẩn bị hoặc báo không đủ điều kiện tái lập.

### 8.2. T0 — Đọc customer credit data

Lưu evidence về actual account/segment/limit/rule. Có thể dùng các display apps được cấp như Display Credit Account Data, Display Credit Exposure và Credit Limit Utilization.

SAP mô tả các app này phục vụ xem credit profile/segment data, liabilities và utilization; không phải mọi app là nơi release document. Nguồn: [SAP Help – Credit Information: Display, Evaluation, and Analysis](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/74191c54f807f47de10000000a174cb4.html).

Expected arithmetic trước candidate:

| Chỉ tiêu | Amount |
|---|---:|
| Credit limit | 13.000.000 |
| Old exposure | 2.000.000 |
| Available | 11.000.000 |

Chưa gọi 11.000.000 là “đã giữ trên SO-CR08”. Đây là phần hạn mức còn trước đơn mới.

### 8.3. T1 — Nhập hoặc đọc SO-CR08 và check

Không đổi giá trị order 12.000.000. Kiểm actual check value và affected gate.

Expected:

~~~text
2.000.000 + 12.000.000 = 14.000.000
14.000.000 - 13.000.000 = 1.000.000 excess
~~~

Expected business result của bài: chặn giao, có lý do vượt hạn mức và không cho sales tự gỡ.

Evidence nên gồm:

- SO-CR08 actual key.
- Credit status sau save nếu document đã được lưu.
- Credit log của đúng lần check.
- Failed limit step và relevant amounts.
- DCD reference khi process tạo.
- Evidence gate ngăn bước giao hàng theo setup.
- Current exposure snapshot, nêu candidate có trong total chưa.

Nếu configuration không tạo được saved order vì error reaction, ghi rõ khác biệt triển khai và điều kiện cần để test đúng yêu cầu blocked-order workflow. Không giả vờ đã có DCD hoặc delivery attempt.

### 8.4. Ghi lý do giữ

Mẫu reason nghiệp vụ:

> SO-CR08 trị giá kiểm tín dụng 12.000.000 VND; cùng dư nợ cũ 2.000.000 làm tổng dự kiến 14.000.000, vượt hạn mức 13.000.000 đúng 1.000.000. Giữ bước giao hàng và chuyển trưởng tín dụng xem xét. Chưa có khoản thu cũ 1.500.000 được đối chiếu tại mốc này.

Khi ghi trên tenant, bổ sung actual log/decision reference và timestamp. Không ghi “khách xấu” hoặc kết luận tín nhiệm vượt quá dữ liệu đang có.

### 8.5. T2 — Sales gửi hồ sơ, không tự release

Người bán cung cấp:

- Order/customer identity.
- Yêu cầu giao và business context.
- Credit block evidence.
- Thông tin khoản thu cần xác minh.
- Đề nghị review.

Expected control: user bán hàng không thực hiện release khi không có quyền được quy trình cho phép. Việc họ có thể thêm note/attachment không phải quyền phê duyệt.

Nếu cùng một test user đang có cả sales và credit-controller roles, kết quả kiểm separation of duties chưa đại diện cho chính sách TM-08. Cần đúng test roles; không kết luận “sales được phép” từ user tổng hợp.

### 8.6. T3 — Đối chiếu khoản trả nợ cũ 1.500.000

Không tự gán mã RC-08. Dùng actual reference của khoản trả nợ cũ trong test environment.

Checklist:

~~~text
[ ] Payment/receipt reference thật của nhánh đã xác minh
[ ] Customer/account đúng KH-08
[ ] Amount 1.500.000 VND
[ ] Không reversal/duplicate trong population đã kiểm
[ ] FI posting/allocation theo đúng nợ cũ
[ ] Remaining old debt 500.000
[ ] Credit exposure/readback phản ánh đúng khi recheck
[ ] Timestamp và owner được ghi
~~~

Nếu chỉ một phần 1.000.000 đã được xác minh, không dùng expected result của khoản thu 1.500.000. Cần giữ trạng thái pending và phân tích actual amounts riêng.

### 8.7. T4 — Recompute trước recheck

| Chỉ tiêu | Trước thu | Sau thu đã đối chiếu |
|---|---:|---:|
| Credit limit | 13.000.000 | 13.000.000 |
| Old debt | 2.000.000 | 500.000 |
| SO-CR08 | 12.000.000 | 12.000.000 |
| Total | 14.000.000 | 12.500.000 |
| Available | -1.000.000 | 500.000 |

Phần âm thể hiện vượt limit trong phép tính. Không đổi credit limit trong nhánh.

Utilization tham khảo:

~~~text
Before = 14.000.000 / 13.000.000 × 100
       ≈ 107,69%

After  = 12.500.000 / 13.000.000 × 100
       ≈ 96,15%
~~~

Làm tròn tỷ lệ ở kết quả cuối. Actual credit log có thể trình bày precision khác; amounts là số kiểm soát chính trong nhánh.

### 8.8. T5 — Trưởng tín dụng kiểm tra lại

Trưởng tín dụng/credit role được giao đọc:

1. Old negative decision.
2. Actual receipt/FI evidence.
3. Current exposure và candidate semantics.
4. Recheck log.
5. Các check steps khác.
6. Order value/current state.
7. Approval conditions.

Expected limit step theo nhánh không còn vượt 13.000.000. Nếu step khác fail, không bỏ qua để làm bài khớp. Ghi remaining issue và xử lý theo đúng thẩm quyền.

Không nhấn Release nhiều lần khi chưa biết action trước có thành công. Đọc actual state trước, đặc biệt nếu UI timeout hoặc feedback chậm.

### 8.9. T6 — Phê duyệt REL-08

REL-08 là reference quyết định của dữ liệu học tập. Nó không tự xác định app object type hay actual SAP number.

Hồ sơ cần thể hiện:

~~~text
Business reference: REL-08
Order: SO-CR08
Customer: KH-08
Credit segment/account: actual values
Credit limit: 13.000.000
Validated remaining old debt: 500.000
Order checked value: 12.000.000
Total used for review: 12.500.000
Available: 500.000
Recheck result: actual per-step result
Approver: trưởng tín dụng theo phân quyền
Reason/evidence: references
Decision/action time: actual time
Release readback: actual SD/DCD result
~~~

Không ghi “tăng limit lên 14.000.000” vì nhánh không cho phép thay limit như vậy. Không ghi “khách đã trả SO-CR08” vì khoản 1.500.000 là nợ cũ.

### 8.10. T7 — Xác minh quyết định đã đến SD

Đọc lại đúng order sau action:

- Current credit status.
- Relevant block/control status.
- Last check/release information nếu có.
- Order value và data chưa bị thay ngoài mục tiêu.
- DCD current state và decision history.
- Error messages/transfer status.
- Relevant follow-on gate.

Có thể dùng một follow-on validation trong test scope để chứng minh credit gate đã không còn chặn. Không cần post goods issue thật nếu bài chỉ được giao kiểm release; ghi rõ mức kiểm đã thực hiện.

### 8.11. T8 — Kiểm các điều kiện ngoài tín dụng

Sau REL-08, kiểm riêng nếu mục tiêu là giao:

| Điều kiện | Vì sao vẫn cần |
|---|---|
| ATP/confirmed quantity | Credit release không tạo hàng |
| Delivery dates | Không tự đổi lịch đã cam kết |
| Incompletion | Thiếu dữ liệu vẫn có thể chặn |
| Delivery block khác | Có thể còn lý do nghiệp vụ độc lập |
| Picking/warehouse readiness | Chưa được chứng minh từ credit decision |
| Other approvals | Không tự được gỡ bởi REL-08 |

Trong TM-08, SO-CR08 là nhánh trước giao. Chưa có dữ kiện actual delivery hoặc invoice của nhánh; không ghi đã giao/billed.

### 8.12. Timeline không bịa giờ

Vì dữ kiện không cho ngày/giờ cụ thể của các bước SO-CR08, dùng sequence thay vì gán thời gian giả:

| Thứ tự | Event | Expected result |
|---|---|---|
| T0 | Baseline | Limit 13m, old debt 2m |
| T1 | Check SO-CR08 12m | Projected 14m, vượt 1m, chặn giao |
| T2 | Sales chuyển review | Không tự release |
| T3 | Đối chiếu thu nợ cũ 1,5m | Old debt còn 0,5m |
| T4 | Current exposure/recheck | Total 12,5m theo nhánh |
| T5 | Trưởng tín dụng phê duyệt REL-08 | Decision có evidence |
| T6 | SD/DCD readback | Release phản ánh đúng |
| T7 | Follow-on validation nếu được giao | Chỉ credit gate được chứng minh trong phạm vi |

Khi chạy thật, bổ sung actual timestamps theo giờ Việt Nam của ca và ghi timezone hệ thống nếu khác. Không lấy mốc 08:00/10:00 ngày 12/06 của AR-08/RT-08 sang nhánh này.

### 8.13. Kết luận expected của nhánh

> SO-CR08 ban đầu bị giữ vì tổng dự kiến 14.000.000 VND vượt limit 13.000.000 đúng 1.000.000. Sau khi khoản trả nợ cũ 1.500.000 được đối chiếu, debt cũ còn 500.000; cộng order 12.000.000 thành 12.500.000, còn 500.000 hạn mức. Trưởng tín dụng cần kiểm tra lại và phê duyệt REL-08; actual release chỉ được xác nhận khi SD/DCD readback có evidence. Nhánh chưa được thực thi trên SAP trong tài liệu.

## 9. Từ order commitment đến công nợ: không tính trùng

### 9.1. Mục tiêu kiểm soát

TM-08 yêu cầu khi lập hóa đơn, thay phần giữ trên đơn bằng công nợ tương ứng. Ý nghĩa là cùng một nghĩa vụ 12.000.000 không được tính đủ ở order và đủ ở AR sau khi quá trình đã cập nhật hoàn tất.

Document flow có thể đi qua order, delivery, billing và FI. Actual category movement phụ thuộc update logic, tình trạng chứng từ và thời điểm truyền dữ liệu. Không ép mọi hệ thống chuyển trực tiếp từ category 100 sang 200 trong một thao tác.

### 9.2. Mô hình kinh tế sau REL-08

Trước hóa đơn trong mô hình giản lược của nhánh:

~~~text
Old AR remaining = 500.000
SO-CR08 commitment = 12.000.000
Total exposure = 12.500.000
~~~

Sau hóa đơn và cập nhật hoàn tất, nếu toàn bộ order value đã chuyển thành receivable:

~~~text
Old AR remaining = 500.000
SO-CR08 open order portion for invoiced obligation = 0
New AR for this obligation = 12.000.000
Total exposure = 12.500.000
~~~

Tổng không tự tăng lên 24.500.000 chỉ vì đã có thêm một billing/FI document.

Đây là expected control model; dữ liệu bài chưa cung cấp actual invoice của SO-CR08. Không dùng AR-08 của SO-08 làm invoice của SO-CR08.

### 9.3. Mô hình sai cần phát hiện

~~~text
Old AR remaining           500.000
SO-CR08 commitment      12.000.000
New AR                  12.000.000
Wrong total             24.500.000
~~~

Nếu actual exposure có vẻ như vậy, không tự xóa một dòng. Cần kiểm:

- Có đúng cùng nghĩa vụ không?
- Order portion đã giảm đến đâu?
- Delivery/billing update còn pending không?
- AR đã được truyền đúng account/segment chưa?
- Có partial delivery/billing hoặc remainder chưa invoice không?
- Có chứng từ khác cùng amount nhưng khác nghĩa vụ không?
- Snapshot được lấy cùng thời điểm chưa?
- Có retry/duplicate update không?

Tổng 24.500.000 là dấu hiệu điều tra trong mô hình này, chưa tự xác định nguyên nhân kỹ thuật.

### 9.4. Không cộng cả header total và items

Một exposure report có thể hiển thị totals theo account, category và line items. Không cộng category total với tất cả line items của category lần nữa.

Tương tự, một order header 12.000.000 và hai item values cộng lại 12.000.000 không phải ba nghĩa vụ tổng 24.000.000.

Trước khi SUM, phân loại row là total, subtotal hay economic line.

### 9.5. Partial flow cần giữ phần còn mở

Ví dụ minh họa độc lập với nhánh SO-CR08, không thay đổi số liệu TM-08:

- Order commitment ban đầu 10.000.000.
- Một phần 6.000.000 đã thành AR sau cập nhật.
- Phần chưa xử lý còn 4.000.000.
- Không tax, FX hoặc other exposures.

Expected economic total:

~~~text
Open order remainder 4.000.000
+ AR transferred portion 6.000.000
= 10.000.000
~~~

Không xóa toàn bộ order exposure khi chỉ một phần được invoice. Không giữ full 10.000.000 rồi cộng AR 6.000.000 thành 16.000.000.

Trong actual flow có thể còn delivery/billing categories trung gian. Cần reconcile cùng economic portions qua các stages.

### 9.6. Current và key-date view

Display Credit Exposure hỗ trợ xem theo credit segment, drill down tới line items và chọn key date để lấy snapshot. Nguồn: [SAP Help – Display Credit Exposure](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/3ec97dc7917a4211a650f54c148dcf87.html?locale=en-US&q=define+checking+rules&state=PRODUCTION&version=2602.500).

Nếu so open AR tại cuối kỳ với current exposure hôm sau, chênh lệch có thể do events sau cutoff. Ghi đúng key date/time và population trước khi kết luận inconsistency.

Ngày khóa sổ 30/06/2026 của TM-08 không tự cung cấp snapshot actual của SO-CR08. Khi thực hành chỉ đọc dữ liệu bài, ghi đây là expected model.

### 9.7. Reconciliation sheet

| Economic portion | Source reference | Stage hiện tại | Amount | Exposure line/category | Đã bao gồm trong total? | Evidence |
|---|---|---|---:|---|---|---|
| Old debt còn lại | Actual FI references của nhánh | AR | 500.000 | Actual | Có/không | Reference |
| SO-CR08 chưa chuyển | Actual order/items | Order/delivery/billing theo thực tế | Actual | Actual | Có/không | Reference |
| SO-CR08 đã thành AR | Actual billing/FI references nếu có | AR | Actual | Actual | Có/không | Reference |

Tổng phần SO-CR08 phải được phân tích không trùng theo phạm vi actual stage. Không điền cả 12.000.000 ở hai dòng nếu cùng toàn bộ nghĩa vụ đã hoàn tất chuyển.

### 9.8. Exposure correction không phải công cụ gỡ đơn hằng ngày

SAP có các công cụ simulation/reconciliation/correction cho trường hợp exposure inconsistency; việc rebuild có thể liên quan nhiều documents và yêu cầu điều kiện nhất quán dữ liệu. Nguồn: [SAP Help – Correct Credit Exposure](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/cada8493bc4b46cb9d54c71dd93c6af1.html).

Trong bài này, người học:

1. Thu thập evidence mismatch.
2. Xác định exact account/segment/source documents.
3. Loại trừ timing/population/key errors.
4. Bàn giao configuration/integration owner.
5. Kiểm lại sau correction được thực hiện theo quy trình của môi trường.

Không chạy xóa/rebuild exposure chỉ để SO-CR08 có thể được release. Không điều chỉnh exposure total bằng tay để làm phép tính pass.

## 10. Release có phạm vi và có thể cần xét lại

### 10.1. Release là quyết định tại một thời điểm

Một decision dựa trên:

- Order value tại lúc xét.
- Account/segment.
- Current exposure.
- Payment evidence.
- Risk/check data.
- User authority.
- Release validity và follow-on rules của hệ thống.

Khi các điều kiện quan trọng đổi, cần kiểm lại scope của decision. Không coi REL-08 là quyền giao vô hạn cho KH-08.

### 10.2. Tăng order sau release

Boundary minh họa độc lập, không thay SO-CR08:

- Limit 13.000.000.
- Old debt còn 500.000.
- Order được xét 12.000.000.
- Sau đó yêu cầu tăng order thêm 800.000.
- Không có changes khác.

~~~text
New order value = 12.800.000
New total = 500.000 + 12.800.000 = 13.300.000
Excess = 300.000
~~~

Không dùng release của giá trị 12.000.000 làm bằng chứng đủ cho 12.800.000. Cần actual trigger/recheck/decision theo process. Nếu current exposure đã chứa old order12m, update theo phần thay đổi 800.000, không cộng lại cả new order vào total đã chứa old one.

### 10.3. Price change cũng có thể đổi credit value

Không chỉ quantity mới làm rủi ro thay đổi. Pricing update, surcharge, tax basis hoặc item relevance có thể làm checked amount đổi.

Khi order được repricing sau release, so:

~~~text
Released/checked value trước:
Current document credit value:
Difference:
Relevant trigger/status:
Recheck or approval required:
~~~

Không kết luận credit vẫn đủ vì sales quantity không đổi. Ngược lại, nếu credit value không đổi, không tự khẳng định mọi repricing bắt buộc tạo block mới; xem actual rules.

### 10.4. Recheck behavior phụ thuộc release validity

SAP có KBA mô tả trong S/4HANA Cloud Public Edition, một order đã release và không đổi value có thể không được check mới ở delivery/PGI trong cùng ngày. Nguồn: [SAP KBA 3664383 – No New Credit Check of Released Documents on the Same Day](https://userapps.support.sap.com/sap/support/knowledge/en/3664383).

Do đó:

- Không mặc định mỗi lần tạo delivery luôn có log check mới.
- Không dùng thiếu log mới làm bằng chứng ngay rằng integration hỏng.
- Kiểm release date, value changes và relevant validity/configuration.
- Khi test recheck, dùng test plan phù hợp với actual behavior; không thay ngày nghiệp vụ để lách kiểm soát.

Đây là behavior có phạm vi sản phẩm được nêu. Không áp cùng kết luận cho mọi release hoặc mọi edition.

### 10.5. Có thay đổi nhưng vẫn đang trong ngày release

Các thay đổi có thể làm credit check bị gọi lại dù người dùng kỳ vọng release còn hiệu lực. SAP có KBA về security change factors trong SD/LE/FSCM cho SAP S/4HANA/Private Edition. Nguồn: [SAP KBA 3600723 – Security Change Factors Triggering Credit Check](https://userapps.support.sap.com/sap/support/knowledge/en/3600723).

Người phân tích cần thu history fields và log, không tắt trigger hoặc mở rộng validity để che một check không hiểu.

Nếu cần chính sách recheck nghiêm ngặt hơn, đó là yêu cầu configuration được review/test riêng, không phải bước xử lý một blocked order.

### 10.6. Hai orders cạnh tranh phần hạn mức còn lại

Ví dụ độc lập:

- Available hiện tại 500.000.
- Hai order requests A và B, mỗi order 400.000.
- Không cho exception.
- Nếu cả hai được nhận, additional exposure là 800.000 và vượt phần còn 300.000.

~~~text
Only A accepted → remaining 100.000
Only B accepted → remaining 100.000
A + B together → excess 300.000
~~~

Một simulation dựa trên snapshot cũ có thể thấy từng request riêng đều đủ. Nó không chứng minh cả hai cùng được phép.

Test cần quan sát actual save/check/update sequencing của hệ thống tích hợp. Không tự khẳng định SAP dùng cơ chế lock cụ thể nếu chưa có evidence. Mục tiêu là không để decisions dựa vào stale available amount dẫn đến nhận cả hai ngoài policy.

Ví dụ này không dùng nhánh POS-08/WEB-08 của TM-08. Nhánh đó kiểm chiếc hàng cuối và stock reservation, không phải credit reservation.

### 10.7. Gửi lại cùng request không tạo thêm nghĩa vụ

Khi integration gửi lại cùng order/recheck/release request, cần giữ business identity và kiểm actual state trước xử lý lại.

Nếu UI timeout sau Release:

1. Đọc order credit status và DCD history.
2. Kiểm action đã được xử lý chưa.
3. Kiểm message/correlation reference.
4. Chỉ retry bằng supported action khi biết trạng thái.
5. Không tạo order mới để thay request bị timeout.

Bài không giả định mọi interface có cùng idempotency mechanism. Test phải chứng minh intended one-document/one-economic-effect behavior của integration được triển khai.

### 10.8. Hủy hoặc giảm đơn

Nếu khách hủy trước thực hiện và process đã xử lý cancellation/rejection đúng, kiểm phần commitment được giải phóng tương ứng. Không tự xóa exposure khi order vẫn còn valid/open.

Với partial flow, chỉ phần còn mở được giảm theo thực tế; AR của phần đã billed không tự biến mất.

Mẫu evidence:

~~~text
Customer request:
Order/item portion:
Before amount/status:
Approved commercial action:
Actual source document update:
Credit exposure update:
Remaining obligations:
Readback:
~~~

Không dùng giảm order giả tạm thời để qua check rồi tăng lại sau release.

## 11. Chẩn đoán các tình huống không khớp

### 11.1. Đã thu tiền nhưng order còn blocked

Tách bốn khả năng:

| Khả năng | Cần kiểm |
|---|---|
| Payment chưa đúng/đủ | Customer, amount, currency, posting/allocation |
| Exposure chưa cập nhật | Actual source and update timing |
| Recheck chưa thực hiện hoặc DCD chưa được xử lý | Current framework/action history |
| Step khác vẫn fail | Per-step log |

Không kết luận cứ có tiền vào ngân hàng là block phải tự biến mất. Với TM-08, cần đủ đối chiếu và trưởng tín dụng phê duyệt.

Kết luận mẫu:

> Khoản thu 1.500.000 đã được xác minh ở FI-AR, debt cũ còn 500.000. Current exposure/log tại mốc kiểm vẫn chưa phản ánh thay đổi hoặc chưa có recheck mới; cần owner xác minh update và xử lý DCD. Chưa có evidence release SO-CR08.

Chỉ dùng phần “FI-AR đã xác minh” khi actual evidence đã có.

### 11.2. Total dưới limit nhưng check vẫn fail

Ví dụ độc lập:

- Limit 10.000.000.
- Projected exposure 9.000.000.
- Limit check pass.
- Oldest-open-item step fail vì dữ liệu quá hạn theo rule được cấu hình.

Không sửa limit lên cao hơn để chữa overdue step. Cần credit owner xử lý đúng risk reason hoặc quyết định exception có thẩm quyền.

Trong SO-CR08, dữ liệu cho phép tính expected limit outcome sau thu. Bài không cho aging data, do đó không tự khai mọi aging checks đều pass.

### 11.3. Không có credit check dù expected phải có

Kiểm:

- Sales document/item có credit relevance không.
- Actual account/segment determination.
- Credit setup và check rule.
- Trigger tại order/delivery/PGI.
- Release validity hoặc previous decision.
- Save state và logs/filter/authorization.
- Technical/integration issues.
- Custom exceptions đã được cấu hình.

Không dùng order giao được làm bằng chứng “khách không có rủi ro”. Có thể check chưa được gọi hoặc scope không đúng.

Không tắt rồi bật lại Credit Management trong tenant như một bước troubleshooting chung. Thu evidence và chuyển configuration owner.

### 11.4. DCD ghi Released nhưng SD còn blocked

Đọc actual related document, action time và messages. Có thể:

- Chọn nhầm DCD của order khác.
- UI/cache hiển thị dữ liệu khác thời điểm.
- Release chưa truyền thành công.
- SD đã bị check lại sau release.
- Có credit gate ở delivery khác order.
- Người dùng đang nhìn delivery block không phải credit status.

SAP có KBA về DCD không thể release/recheck hoặc còn blocked dù SD đã được xử lý; nó cho thấy cần đối chiếu cả DCD và actual SD state, không chỉ một nhãn. Nguồn: [SAP KBA 3101401 – Releasing the Documented Credit Decision Are Not Transferred](https://userapps.support.sap.com/sap/support/knowledge/en/3101401).

Không tiếp tục gửi release trên nhiều decisions để thử. Bàn giao exact IDs, timestamps, status pairs và message cho owner.

### 11.5. DCD vẫn New sau khi quy trình đã hoàn tất

SAP mô tả một symptom trong Public Edition: DCD có thể còn New sau credit release và follow-on processing, kèm thông báo không thể check lại cho sales document. Nguồn: [SAP KBA 3780753 – DCD Stays in New Status After Credit Release](https://userapps.support.sap.com/sap/support/knowledge/en/3780753).

Hành động phân tích:

1. Chứng minh actual SD release và follow-on status.
2. Nối đúng DCD.
3. Giữ messages và timeline.
4. Chuyển support/configuration owner kiểm framework/event consistency.
5. Không thực hiện delivery lần nữa để làm DCD đóng.

Đây là technical-state issue cần evidence, không phải lý do giả định khách còn vượt limit.

### 11.6. Payment/exposure khác nhau theo thời gian

Một bảng có:

- AR open500.000 tại T4.
- Credit exposure14.000.000 tại T1.
- Recheck log12.500.000 tại T5.

không tự mâu thuẫn nếu T1 trước payment và T4/T5 sau payment.

Chuẩn hóa theo time sequence trước khi so. Nếu so cùng thời điểm mà vẫn lệch, mới phân tích update/source mismatch.

### 11.7. Check warning khác actual business block

Nếu hệ thống chỉ cảnh báo nhưng test requirement là chặn giao, phải thử relevant gate trong test scope hoặc đọc status/configuration evidence.

Không ghi PASS vì warning text có chữ “credit limit exceeded”. Requirement là control hành vi, không chỉ thông báo.

Ngược lại, một document không được tạo do error reaction có thể chứng minh một gate mạnh hơn ở creation nhưng chưa tái hiện quy trình lưu blocked order/DCD được giao. Ghi khác biệt và xác nhận expected test setup với owner.

### 11.8. Recheck job không xử lý document

SAP cung cấp Schedule Credit Management Jobs với các job templates như repeat credit check of SD documents, consistency checks và reprocess workflow events theo scope. Nguồn: [SAP Help – Schedule Credit Management Jobs](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/83d992d1e8c847678fb89bd9b5dd88f2-552.html).

Trước khi chạy hoặc yêu cầu chạy job, kiểm:

- Đúng job template.
- Selection đúng account/segment/document.
- Scope status/release validity.
- Job scheduled/running/completed/failed.
- Log xác nhận document được chọn hay bị bỏ qua.
- Có actual new check result không.

Job “completed” không chứng minh mọi blocked order đã được giải phóng. Không schedule mass recheck toàn công ty để xử lý một SO-CR08 nếu chưa có scope và authorization phù hợp.

### 11.9. Sai account hoặc segment

Nếu order check KH-08 đang dùng credit account của payer khác theo đúng partner setup, phải đọc dữ liệu của actual credit account. Nếu determination sai với giao dịch, sửa master/document data theo owner rồi kiểm lại.

Không đổi credit-account master của khách khác chỉ vì đang nhìn nhầm account. Một screenshot limit đúng số nhưng sai segment không đáp ứng evidence.

### 11.10. Chênh lệch do collateral, insurance hoặc horizon

Một check có thể dùng logic giảm liability bằng collateral/insurance hợp lệ hoặc dynamic horizon. SAP mô tả các additional settings và relevance/validity conditions cho một số limit checks. Nguồn: [SAP Help – Additional Settings for Check Steps](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/ecf1c1e7469041b0886323305f121ef3.html).

Nếu actual result khác phép cộng giản lược:

- Xác định actual check step.
- Đọc horizon/date.
- Đọc relevant secured amounts.
- Ghi currency và validity.
- Reconcile gross liability với amount used for comparison.

TM-08 không có collateral/insurance/horizon data để tự điều chỉnh 14.000.000. Không thêm một “bảo lãnh 1 triệu” để làm case pass.

## 12. Trình tự thực hiện và hồ sơ bằng chứng

### 12.1. Bước 1 — Chọn đúng nhánh và môi trường

Ghi đầy đủ:

~~~text
Practice context: TM-08 / thuong-mai
Branch: Chặn tín dụng
Business references: KH-08, SO-CR08, REL-08
Environment:
Product/edition/release:
System/client:
App/framework:
Timezone:
Tester and assigned roles:
Execution scope:
~~~

Xác nhận data reset và independence với SO-08. Chỉ mở/đọc dữ liệu cần cho nhánh; không sao chép toàn bộ hồ sơ mua, kho, vận tải hoặc PAY-08 vào bài nộp.

### 12.2. Bước 2 — Ghi baseline account và exposure

Expected control numbers:

~~~text
Limit = 13.000.000
Old relevant debt = 2.000.000
Other prior held orders = 0
Candidate = 12.000.000
~~~

Actual fields cần bổ sung:

- Determined account/segment.
- Currency.
- Risk class/check rule.
- Current exposure và drill-down.
- Timestamp.
- Source FI refs của old debt.

Nếu baseline không khớp, dừng dependent execution và ghi blocker có scope. Không sửa số tồn tại trên production để tái tạo bài.

### 12.3. Bước 3 — Chứng minh negative check

Evidence package tối thiểu:

| ID gợi ý | Evidence |
|---|---|
| E01 | SO-CR08 context và checked value |
| E02 | Account/segment/limit snapshot |
| E03 | Exposure components trước/bao gồm candidate |
| E04 | Negative credit log và failed step |
| E05 | Saved credit status/DCD |
| E06 | Business gate chặn giao |
| E07 | Sales role không được release theo policy |

Không cần actual screenshot cho tài liệu đọc lý thuyết. Khi chưa thực thi, ghi NOT RUN cho từng evidence, không tự tạo ảnh/log giả.

### 12.4. Bước 4 — Đối chiếu khoản thu

Evidence package:

| ID gợi ý | Evidence |
|---|---|
| E08 | Khoản trả nợ cũ 1.500.000, actual reference |
| E09 | FI posting/allocation và remaining debt500.000 |
| E10 | Current exposure sau update |
| E11 | Difference analysis nếu FI và exposure chưa khớp |

Chỉ sau khi E08–E10 đủ căn cứ mới dùng total12.500.000 làm current basis cho decision. Nếu chưa đủ, ghi “expected after validation”, không ghi “actual exposure”.

### 12.5. Bước 5 — Recheck và REL-08

Ghi:

- Recheck action/request.
- Actual log, all relevant step results.
- Current order value.
- Decision reason.
- Approver identity/role.
- REL-08 business reference.
- Actual DCD/action reference.
- Approval/release time.
- Error/warning nếu có.

Nếu workflow có nhiều bước, ghi current approval level. Không coi note của người chưa đủ thẩm quyền là release.

### 12.6. Bước 6 — Readback từ DCD và SD

Sau action, mở lại relevant document. Đối chiếu:

~~~text
DCD:
  Correct source document:
  Current decision state:
  Last action:
  Approver/history:
  Message outcome:

SD:
  Correct order:
  Credit status:
  Relevant credit gate:
  Value/account/segment unchanged as intended:
  Other independent blocks:
~~~

Nếu có state mismatch, không đóng case “released successfully”. Ghi scope đã đạt và phần cần owner xử lý.

### 12.7. Bước 7 — Follow-on và exposure movement nếu được giao

Bài không cung cấp actual invoice của SO-CR08. Nếu môi trường thử cho phép làm tiếp, dùng actual references, không mượn AR-08.

Kiểm:

- Relevant delivery/billing/FI document chain.
- Portions chưa xử lý và đã xử lý.
- Credit categories/lines at same timestamp.
- Không full order commitment + full AR cho cùng phần.
- Total economic exposure12.500.000 nếu không có changes khác.
- Available500.000 trong giản lược của nhánh.

Không post hóa đơn chỉ để hoàn thành một bài được giao read-only diagnosis.

### 12.8. Bước 8 — Kết luận có giới hạn

Mẫu:

> Tại [time], SO-CR08 có [actual checked value] và dùng [account/segment]. Lần check [reference] fail do [step/reason]. Khoản trả nợ cũ1.500.000 đã/chưa được xác minh bằng [evidence]. Current basis là [amount]. REL-08 ở trạng thái [approval/action]. SD readback cho thấy [credit status/gate]. Phần còn lại là [issue], owner [role], next action [concrete step].

Kết luận không cần ép mọi case thành release. Nếu payment chưa xác minh, kết quả đúng là tiếp tục giữ với lý do và owner.

### 12.9. Ma trận nghiệm thu

| Check | Expected result của nhánh | Trạng thái tài liệu |
|---|---|---|
| Baseline đúng nhánh | Không mang SO-08/RC-08 vào | NOT RUN |
| Credit identity | Đúng account/segment của KH-08 | NOT RUN |
| Candidate value | SO-CR08 dùng12.000.000 theo giả định bài | NOT RUN |
| Initial arithmetic | Total14.000.000, vượt1.000.000 | Expected calculated |
| Initial control | Chặn giao, reason có evidence | NOT RUN |
| Sales authority | Không tự gỡ | NOT RUN |
| Receipt validation | Thu nợ cũ1.500.000 đúng reference | NOT RUN |
| Remaining debt | 500.000 | Expected calculated |
| Recheck | Actual applicable steps được đọc | NOT RUN |
| Decision | Trưởng tín dụng phê duyệt REL-08 | NOT RUN |
| Release propagation | DCD/SD đúng trạng thái và đúng order | NOT RUN |
| After-review totals | Total12.500.000, available500.000 | Expected calculated |
| Follow-on migration | Không count full order và full AR hai lần | NOT RUN |
| Case independence | Không đổi doanh thu/tồn/AR của SO-08 | NOT RUN |

“Expected calculated” không phải “executed PASS”. Khi chạy thật, cập nhật từng check theo actual evidence; ghi FAIL/BLOCKED nếu không đạt.

### 12.10. Điều kiện đóng case theo scope

| Scope | Đóng khi |
|---|---|
| Diagnosis | Có failed step, inputs, scope và owner/action rõ |
| Payment validation | Khoản thu và remaining debt được chứng minh |
| Credit release | Approval đúng thẩm quyền, actual action và SD readback khớp |
| Delivery readiness | Credit và mọi gate liên quan được kiểm trong scope |
| Exposure reconciliation | Source portions/categories không bỏ sót hoặc tính trùng |
| Technical issue | Owner đã xử lý và retest actual state có evidence |

Một case diagnosis có thể hoàn tất trước khi giao hàng, nhưng không được báo “đã giao”. Một release case chưa hoàn tất nếu action chỉ mới được yêu cầu.

## 13. Bài tập tự thực hành

Làm phần đề trước khi đọc phần tự đối chiếu. Bài 1–4 dùng đúng dữ kiện nhánh SO-CR08. Bài 5–7 là những tình huống minh họa độc lập, không thay đổi TM-08; không cộng số liệu giữa các bài.

### 13.1. Bài 1 — Vì sao đơn12 triệu bị chặn?

Dữ kiện:

- Limit13.000.000 VND.
- Old debt2.000.000.
- Không có order giữ hạn mức trước đó.
- SO-CR08 value12.000.000.
- Không tax/discount/FX hoặc other exposure.

Yêu cầu:

1. Tính available trước SO-CR08.
2. Tính projected exposure và excess.
3. Giải thích vì sao so12 triệu với13 triệu chưa đủ.
4. Viết reason giữ đơn ngắn gọn.
5. Nêu evidence cần thêm để chứng minh business gate, ngoài phép tính.

### 13.2. Bài 2 — Sau khoản thu1,5 triệu

Dùng tiếp nhánh SO-CR08, với khoản trả nợ cũ1.500.000 đã được đối chiếu đúng.

Yêu cầu:

1. Tính remaining old debt.
2. Tính total exposure theo model của bài.
3. Tính available và utilization percentage, làm tròn hai chữ số ở kết quả cuối.
4. Có được giảm order value thành10.500.000 không?
5. Sales có được tự release không?
6. Những bằng chứng nào cần cho REL-08?

### 13.3. Bài 3 — Payment đã có nhưng log cũ

Dữ kiện của cùng nhánh:

- Negative snapshot T1 dùng total14.000.000.
- Payment validation sau đó cho remaining old debt500.000.
- Chưa có new recheck log.
- Current SD vẫn credit blocked.
- Trưởng tín dụng chưa phê duyệt REL-08.

Yêu cầu:

1. Snapshot T1 có cần sửa về12.500.000 không?
2. Có thể báo SO-CR08 đã released chưa?
3. Đề xuất next steps theo owner.
4. Phân biệt expected current basis với actual check result.

### 13.4. Bài 4 — Không tính trùng khi invoice

Dữ kiện:

- Sau REL-08, old debt remaining500.000.
- SO-CR08 obligation12.000.000.
- Giả định toàn bộ nghĩa vụ đã được invoice và update hoàn tất.
- Không events khác.
- Một bảng cộng old AR500.000 + full order12.000.000 + new AR12.000.000.

Yêu cầu:

1. Tính wrong total.
2. Tính correct economic total và available.
3. Phần nào cần được thay thế trong simplified model?
4. Có được tự xóa exposure line để làm tổng đúng không?
5. Vì sao không dùng AR-08 làm invoice reference cho SO-CR08?

### 13.5. Bài 5 — Limit pass nhưng step khác fail

Tình huống độc lập:

- Limit20.000.000.
- Current exposure excluding candidate9.000.000.
- Candidate8.000.000.
- Limit step pass.
- A separate overdue check step fail theo actual log.
- User đề nghị tăng limit25.000.000 để order qua.

Yêu cầu:

1. Tính projected và available.
2. Tăng limit có tự giải quyết overdue failure không?
3. Nêu đúng owner/action.
4. Có thể gọi overall check pass chỉ vì17 triệu dưới20 triệu không?

### 13.6. Bài 6 — Hai requests cùng dựa vào một snapshot

Tình huống độc lập:

- Limit10.000.000.
- Current exposure8.500.000.
- Request A1.000.000.
- Request B1.000.000.
- Cả hai simulations dùng cùng snapshot trước khi bất kỳ request nào được ghi nhận.
- Policy không cho exception.
- Không events khác.

Yêu cầu:

1. Mỗi request riêng có đủ available không?
2. Nếu A được ghi nhận trước thì available còn bao nhiêu?
3. Nếu nhận cả A và B thì total/excess bao nhiêu?
4. Simulation pass riêng có đủ để approve cả hai không?
5. Evidence nào cần cho controlled actual test?

### 13.7. Bài 7 — Partial movement và retained remainder

Tình huống độc lập:

- Old AR2.000.000.
- Order obligation10.000.000.
- Phần6.000.000 đã thành AR sau update.
- Phần4.000.000 còn mở trên order.
- Không tax, FX, payment hoặc other exposure.
- Limit15.000.000.

Yêu cầu:

1. Tính expected total và available.
2. Tính wrong total nếu giữ full order10.000.000 rồi cộng new AR6.000.000.
3. Có được xóa toàn bộ order exposure vì đã có invoice không?
4. Nêu cách đối chiếu theo economic portions.

## 14. Tự đối chiếu

### 14.1. Đáp án bài 1

~~~text
Available before SO-CR08
= 13.000.000 - 2.000.000
= 11.000.000

Projected exposure
= 2.000.000 + 12.000.000
= 14.000.000

Excess
= 14.000.000 - 13.000.000
= 1.000.000
~~~

So riêng order12 triệu với limit13 triệu bỏ qua2 triệu đã sử dụng.

Reason mẫu:

> SO-CR08 làm tổng dự kiến14.000.000 vượt hạn mức13.000.000 đúng1.000.000. Giữ bước giao, ghi credit reason và chuyển review; sales không tự release.

Cần actual log, saved credit status, decision reference khi áp dụng và evidence relevant delivery gate bị chặn. Phép tính không tự chứng minh configuration đã chặn.

### 14.2. Đáp án bài 2

~~~text
Old debt remaining = 2.000.000 - 1.500.000 = 500.000
Total = 500.000 + 12.000.000 = 12.500.000
Available = 13.000.000 - 12.500.000 = 500.000
Utilization = 12.500.000 / 13.000.000 × 100 ≈ 96,15%
~~~

Order value vẫn12.000.000. Khoản thu là trả nợ cũ, không phải discount hay giảm giá SO-CR08.

Sales không tự release. REL-08 cần evidence payment/FI allocation, current exposure, recheck steps, đúng order/account/segment, approval của trưởng tín dụng và actual action/readback.

### 14.3. Đáp án bài 3

Không sửa snapshot T1: đó là history trước payment. Expected basis sau payment là12.500.000, nhưng chưa có actual recheck result hoặc release.

Next steps:

1. AR owner xác minh remaining debt và actual source references.
2. Credit/integration owner kiểm exposure update.
3. Credit role recheck đúng SO-CR08.
4. Trưởng tín dụng review/phê duyệt REL-08 theo yêu cầu.
5. Đọc lại actual DCD/SD state và gate.

Current blocked state vẫn là evidence hiện có. Không báo released từ phép tính expected.

### 14.4. Đáp án bài 4

~~~text
Wrong total = 500.000 + 12.000.000 + 12.000.000
            = 24.500.000

Correct economic total = 500.000 + 12.000.000
                       = 12.500.000

Available = 500.000
~~~

Trong simplified model, full order commitment của phần đã thành AR phải được thay bằng receivable tương ứng. Actual flow có thể qua delivery/billing categories và cần reconcile theo timestamp.

Không tự xóa exposure line. Xác minh source/update/status rồi chuyển owner correction theo supported process.

AR-08 thuộc SO-08 của ca chính. Dùng nó cho SO-CR08 sẽ trộn hai nhánh và làm sai identity, dù amount cùng12.000.000.

### 14.5. Đáp án bài 5

~~~text
Projected = 9.000.000 + 8.000.000 = 17.000.000
Available = 20.000.000 - 17.000.000 = 3.000.000
~~~

Limit step đã pass. Nâng limit không tự giải quyết overdue failure và không phải action phù hợp chỉ từ dữ kiện này.

Credit owner đọc failed overdue step và underlying items, AR owner đối chiếu dữ liệu nợ; nếu risk thật thì quyết định giữ/release exception/reject theo thẩm quyền. Overall check không được gọi pass khi một applicable step vẫn fail.

### 14.6. Đáp án bài 6

~~~text
Initial available = 10.000.000 - 8.500.000 = 1.500.000
A riêng = 1.000.000 ≤ 1.500.000
B riêng = 1.000.000 ≤ 1.500.000

After A:
Exposure = 9.500.000
Available = 500.000

A + B:
Exposure = 10.500.000
Excess = 500.000
~~~

Hai simulations pass trên cùng snapshot không đủ cho phép nhận cả hai. Actual test phải lưu sequence/timestamps, document identities, check results, committed exposure after each request và business gate cho request thứ hai. Không tự khẳng định implementation locking khi chưa quan sát.

### 14.7. Đáp án bài 7

~~~text
Expected total
= Old AR2.000.000
+ New AR6.000.000
+ Open-order remainder4.000.000
= 12.000.000

Available = 15.000.000 - 12.000.000 = 3.000.000

Wrong total
= 2.000.000 + Full order10.000.000 + New AR6.000.000
= 18.000.000
~~~

Không xóa toàn bộ order exposure vì4.000.000 còn mở. Cần nối6.000.000 đã chuyển và4.000.000 chưa chuyển qua actual source references, categories và cùng timestamp.

## 15. Mẫu báo cáo quyết định và bàn giao

### 15.1. Hồ sơ một blocked order

~~~text
Context:
- Practice branch:
- Environment/product/release:
- System/client/timezone:
- Order/customer:
- Credit account/segment:
- Current processing status:

Initial check:
- Check time/log:
- Check rule/steps:
- Limit/currency:
- Exposure excluding/including candidate:
- Document checked value:
- Failed step and reason:
- Relevant business gate:
- DCD reference/framework:

New evidence:
- Payment or other change:
- Source document/reference:
- Validation owner:
- Remaining debt:
- Exposure readback:
- Unresolved discrepancies:

Decision:
- Recheck result:
- Hold/release/reject:
- Business reference:
- Approver/authority:
- Approval sequence if relevant:
- Conditions/scope:
- Action timestamp:
- Actual action result:

Verification:
- DCD state:
- SD credit status:
- Relevant gate:
- Other blocks:
- Exposure transition:
- Duplicate/omitted amounts:
- Saved readback:

Conclusion:
- Proven facts:
- Remaining uncertainty:
- Owner:
- Next action:
- Closure criterion:
- Execution: NOT RUN / SIMULATION / RUN WITH EVIDENCE
~~~

### 15.2. Mẫu đề xuất giữ

> SO-CR08 đang bị credit block vì total dự kiến14.000.000 vượt limit13.000.000. Khoản trả nợ cũ1.500.000 chưa đủ evidence để dùng khi recheck. Tiếp tục giữ bước giao; AR owner xác minh khoản thu và credit owner kiểm exposure/recheck. Sales không tự gỡ.

Mẫu này áp dụng khi khoản thu chưa được chứng minh. Không giữ nguyên câu “chưa đủ evidence” nếu actual validation đã hoàn thành.

### 15.3. Mẫu đề xuất release sau kiểm tra

> Khoản trả nợ cũ1.500.000 đã được đối chiếu bằng [references], debt cũ còn500.000. SO-CR08 giữ nguyên12.000.000; current total dùng cho review là12.500.000 và available500.000. Recheck [reference] cho kết quả [actual results]. Đề nghị trưởng tín dụng phê duyệt REL-08 trong phạm vi SO-CR08; sau action cần xác minh DCD/SD readback.

Đây là đề xuất chờ action nếu approval/release chưa có. Không đổi từ “đề nghị” thành “đã release” trước khi verification hoàn tất.

### 15.4. Mẫu kết luận đã release có evidence

> REL-08 đã được [authorized approver] phê duyệt và action [reference] hoàn thành lúc [time]. DCD [ID] và SO-CR08 [actual key] đã được đọc lại, credit status/gate phù hợp với release. Current exposure [snapshot] là12.500.000 theo population đã kiểm, remaining limit500.000. Các điều kiện ngoài tín dụng [đã kiểm/chưa thuộc scope]. Chưa/đã thực hiện follow-on processing theo evidence riêng.

Chỉ điền actual data. Tài liệu bài học không có các references/time này nên không dùng mẫu để tuyên bố SAP execution.

### 15.5. Kết luận trọng tâm

Credit check chỉ có giá trị khi nối được rule và inputs với business gate. Release chỉ được xác nhận khi có quyết định đúng thẩm quyền và actual SD state phù hợp. Exposure chỉ reconcile khi theo đúng account, segment, timestamp và economic portions.

Với SO-CR08, số kiểm soát là14.000.000 trước xử lý và12.500.000 sau khoản thu cũ1.500.000; hạn mức vẫn13.000.000. REL-08 không tạo doanh thu, không xóa nợ, không thay ATP và không cho phép tính đồng thời full order commitment với full receivable của cùng nghĩa vụ.
