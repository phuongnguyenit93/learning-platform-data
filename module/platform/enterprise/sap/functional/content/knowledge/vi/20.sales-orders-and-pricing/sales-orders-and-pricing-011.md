# Nghiệm thu đơn bị chặn tín dụng và truy quyết định giải phóng trước khi tạo delivery

Một đơn bán đã lưu chưa chắc được phép giao hàng. Một khoản thu đã được thông báo chưa chắc giảm đúng credit exposure. Một màn hình hiển thị “Released” cũng chưa đủ nếu không truy được ai quyết định, quyết định áp dụng cho chứng từ nào và có hiệu lực trước lúc tạo delivery hay không.

Bài tập trung nghiệm thu **credit block của sales order và dấu vết giải phóng trước delivery** trong SAP Functional. Người học nối SD, SAP Credit Management, FI-AR, phân quyền và document flow để chứng minh hai hành vi: đơn bị chặn khi vượt chính sách và chỉ đi tiếp sau quyết định đúng thẩm quyền.

## 1. Mục tiêu, mô hình và phạm vi

### 1.1. Kết quả cần đạt

1. Tính projected exposure mà không cộng current order hai lần.
2. Phân biệt credit block với manual delivery block, ATP shortage và khóa khác.
3. Chuẩn bị ca kiểm để việc không tạo được delivery thực sự do credit.
4. Đối chiếu khoản thu với FI-AR và exposure trước khi release.
5. Truy order, credit check log, documented credit decision và approval action.
6. Kiểm người bán không được tự giải phóng đơn.
7. Chứng minh release có hiệu lực trước delivery bằng ID, actor và thời điểm.
8. Kiểm exposure chuyển giai đoạn order/delivery/billing/receivable không trùng.
9. Phân biệt recheck, manual release, thay hạn mức và thanh toán.
10. Ghi PASS/FAIL/BLOCKED/NOT RUN theo từng checkpoint với evidence.

### 1.2. Giải pháp cần xác nhận

Bài dùng SAP S/4HANA Sales kết nối **SAP Credit Management** và FI-AR. Ghi deployment/release và cơ chế quản lý credit decision trước thực hành.

Không trộn quy trình classic credit management, SAP Business One hoặc hệ thống tín dụng ngoài với app/status/authorization của case này.

SAP mô tả credit check áp dụng check rule và các check steps; cấu hình SD và Credit Management quyết định phản ứng như cảnh báo hoặc chặn. Requirement phải map tới đúng event và hành vi, không chỉ đặt limit trong master. [Credit Check Process — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/4e63bf186cc943be821bc0b8be3557a6.html).

### 1.3. Requirement cụ thể

~~~text
SO-CR08 được giữ làm chứng từ bị chặn để truy kiểm tra.
Không tạo delivery từ SO-CR08 trước giải phóng hợp lệ.
Nhân viên bán hàng không được tự gỡ credit block.
Sau đối chiếu khoản trả nợ cũ, trưởng tín dụng kiểm tra lại
và phê duyệt REL-08.
Release phải nối đúng order và có hiệu lực trước delivery.
~~~

Triển khai khác có thể cho tạo delivery rồi chặn goods issue. Nếu requirement là chặn trước tạo delivery thì chỉ chặn PGI chưa đáp ứng. Không dùng lỗi không lưu được order thay toàn bài kiểm saved blocked order mà thiếu chứng từ để truy.

### 1.4. Phiếu chốt cấu hình

~~~text
Environment/product/deployment/release:
Sales organization/company và kho mapping:
Credit account/business partner:
Credit segment và currency:
Risk class/check rule/check steps:
Credit-relevant order/delivery types:
Check events và phản ứng khi fail:
Credit value của order/amount basis:
Exposure categories/source updates:
Credit decision framework/app/version:
Release authority/threshold/approval hierarchy:
Release validity/recheck conditions:
Roles bán hàng/tín dụng/logistics/FI:
Delivery preconditions khác:
Source/timezone/cutoff của evidence:
~~~

TM01/K01/KH-08 là mã nghiệp vụ. Map sang company, plant/storage location/warehouse, sales area, payer/credit account và segment của môi trường. Không mặc định K01 là SAP plant hoặc KH-08 là mọi partner/account cần kiểm.

## 2. Dữ liệu TM-08 được dùng

### 2.1. Phạm vi nguồn

PRACTICE_CONTEXT **thuong-mai**, tình huống **TM-08**: TM01, kho K01, tháng 06/2026, giờ Việt Nam. Mốc chốt sổ toàn tình huống là 23:59 ngày 30/06/2026.

Bài dùng **nhánh Chặn tín dụng trước giao hàng**, là tình huống độc lập, đặt lại dữ liệu sau mỗi lần thử. Nhánh không thay doanh thu, tồn hoặc phải thu của SO-08 trong ca chính.

| Dữ kiện | Nhánh SO-CR08 |
|---|---:|
| Khách hàng | KH-08 |
| Hạn mức tín dụng | 13.000.000 VND |
| Dư nợ cũ trước order | 2.000.000 VND |
| Đơn giữ hạn mức khác trước ca | 0 |
| Order kiểm | SO-CR08 |
| Order credit value | 12.000.000 VND |
| Tổng dự kiến ban đầu | 14.000.000 VND |
| Vượt hạn mức | 1.000.000 VND |
| Khoản trả nợ cũ được đối chiếu | 1.500.000 VND |
| Dư nợ cũ còn lại | 500.000 VND |
| Tổng sử dụng sau kiểm lại/duyệt | 12.500.000 VND |
| Hạn mức còn lại | 500.000 VND |
| Quyết định trưởng tín dụng | REL-08 |

Ca dùng VND, thuế/chiết khấu/FX bằng 0. Credit value SO-CR08 được chốt là 12.000.000; không cộng thuế giả lập của nhánh đối chứng.

### 2.2. Không nhập lẫn các branches

| Dữ kiện khác trong TM-08 | Vì sao không đưa vào SO-CR08 |
|---|---|
| SO-08 bán 75 chiếc ngày 09/06 | Đơn ca chính, không phải SO-CR08 |
| AR-08 12.000.000, CM-08 800.000 | Không phải dư nợ cũ 2.000.000 của branch |
| RC-08 thu 8.000.000 ngày 20/06 | Không phải khoản trả nợ cũ 1.500.000 cho REL-08 |
| Phải thu cuối ca chính 3.200.000 | Không thay số dư branch sau payment/release |
| Thuế giả lập 10% | Độc lập, không làm SO-CR08 thành 13.200.000 |
| POS-08/WEB-08 chiếc cuối | Kiểm giữ chỗ/khả dụng, không là exposure của branch |
| PAY-08 trả nhà cung cấp | Không là khoản KH-08 trả nợ cũ |
| IC-08/vốn lưu động | Khác phạm vi, không cộng vào hạn mức branch |

Ca chính có opening receivable 0, branch có old debt 2.000.000. Hai dữ kiện không mâu thuẫn khi giữ đúng ranh giới tình huống.

### 2.3. Thời điểm và IDs

Nguồn không ấn định timestamp của khoản trả nợ cũ hoặc REL-08. Khi chạy lab, ghi actual posting/clearing/check/release times bằng giờ Việt Nam hoặc giữ conversion rõ từ system timezone.

Dùng T0…T5 biểu diễn thứ tự, không phải ngày/giờ nguồn đã cung cấp:

~~~text
T0: baseline.
T1: SO-CR08 và negative credit check.
T2: thử delivery trước release.
T3: đối chiếu khoản thu 1.500.000 và exposure mới.
T4: trưởng tín dụng kiểm tra lại, duyệt REL-08.
T5: thử delivery sau release hợp lệ.
~~~

REL-08 là mã quyết định nghiệp vụ. Actual DCD ID/case/object ID, sales document number, workflow/task và technical release action có thể khác. Giữ mapping, không yêu cầu SAP sinh nguyên văn “REL-08”.

## 3. Phép tính tín dụng theo thời điểm

### 3.1. Trước current-order inclusion

~~~text
Hạn mức:                         13.000.000.
Exposure trước order:             2.000.000.
Candidate SO-CR08:               12.000.000.
Projected exposure:             14.000.000.
Vượt hạn mức:                     1.000.000.
~~~

Negative check phải dẫn tới block/lý do theo fixture. Không chỉ so order 12.000.000 với limit 13.000.000 rồi cho qua; cần exposure cũ.

### 3.2. Sau khi order đã nằm trong exposure

Nếu snapshot đã bao gồm SO-CR08, total là 14.000.000 theo fixture. Không cộng candidate 12.000.000 lần nữa thành 26.000.000.

~~~text
Trước inclusion:
Old 2.000.000 + candidate 12.000.000 = 14.000.000.

Sau inclusion:
Total đã gồm current order = 14.000.000.
Không cộng lại current order.
~~~

Actual update của blocked documents/check context phải được xác nhận. Reconcile cùng business result mà không ép row layout của ứng dụng.

### 3.3. Sau khoản trả nợ cũ được đối chiếu

~~~text
Old debt trước thu:               2.000.000.
Khoản trả nợ cũ hợp lệ:            1.500.000.
Old debt còn:                       500.000.

500.000 + SO-CR08 12.000.000 = 12.500.000.
13.000.000 − 12.500.000 = headroom 500.000.
~~~

Khoản thu có nguồn FI/AR phù hợp mới giải thích giảm exposure. Release không là bút toán thu tiền và không tự giảm old debt 1.500.000.

### 3.4. Tỷ lệ tự đối chiếu

| Checkpoint | Exposure/projected | Sử dụng hạn mức | Headroom |
|---|---:|---:|---:|
| Trước order | 2.000.000 | 15,38% | 11.000.000 |
| Có SO-CR08, trước thu | 14.000.000 | 107,69% | −1.000.000 |
| Sau đối chiếu thu, giữ order | 12.500.000 | 96,15% | 500.000 |

Làm tròn tỷ lệ ở kết quả cuối. Headroom âm không là yêu cầu nâng limit thành 14.000.000.

### 3.5. Hạn mức gốc khác hạn mức còn

Ca chính nói hạn mức còn trước SO-08 là 13.000.000. Branch nói hạn mức tổng 13.000.000 và old debt 2.000.000. Không ghép thành một snapshot.

Trong branch, headroom trước SO-CR08 là 11.000.000. Sau trả nợ cũ, headroom trước current order tương đương 12.500.000; sau giữ order còn 500.000.

## 4. Credit block khác các khóa khác

| Issue | Kiểm chính | Không thay bằng |
|---|---|---|
| Credit block | Check/account/segment/reason/release | Xóa manual delivery-block field |
| Delivery block thủ công | Lý do giao hàng ở header/item | Tăng credit limit |
| ATP thiếu | Quantity/date availability | Release credit để tạo hàng |
| Incompleteness | Dữ liệu chưa đủ cho action | Credit approval |
| Trade/compliance block | Check/quyết định chuyên trách | Credit manager tự gỡ |
| Billing block | Chặn billing theo policy | Đồng nhất với credit gate delivery |
| Account credit block | Master/risk control rộng hơn document | Release một order rồi coi mở mọi giao dịch |
| Technical check issue | Check chưa hoàn tất, hold/error theo design | Coi không có kết quả là pass |

SAP có các issue categories riêng trong Sales Order Fulfillment, gồm credit, delivery, incomplete, supply và billing. Xác định đúng nguyên nhân chặn đầu tiên. [Sales Order Fulfillment — Analyze and Resolve Issues — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/036d7e70b0814326b582d50f8f256799.html).

### 4.1. Tránh ca âm “đúng nhờ lỗi khác”

Nếu SO-CR08 chưa confirmed quantity/chưa due, create delivery có thể fail vì ATP/date dù credit control hỏng.

Trước T2 chuẩn bị:

- Material/plant/ship-to/shipping data hợp lệ.
- Quantity/dates đủ điều kiện tạo delivery trong lab.
- Không có manual delivery block/incompleteness ngoài mục tiêu.
- Đúng selection date/source references.
- Logistics user đủ quyền tạo delivery khi được phép.
- Credit fail là reason quan sát được.

Không xóa khóa thật ngoài scope trên production; dùng clone/lab để cô lập preconditions.

### 4.2. Release không làm order được giao vô điều kiện

Sau REL-08, controls khác vẫn áp dụng. Nếu delivery fail vì thiếu hàng trong extension, tách khỏi credit release đã đạt.

Một delivery tạo được cũng cần reference đúng SO-CR08/items, quantities và timestamp sau release. Delivery manual không liên quan không chứng minh gate credit.

## 5. Chuẩn bị baseline và điểm chặn

### 5.1. Credit account, segment và currency

Kiểm trước khi tạo SO-CR08:

~~~text
KH-08 map tới payer/credit account nào?
Segment nào nhận order của sales area đang dùng?
Limit đúng account/segment có là 13.000.000 VND?
Old exposure 2.000.000 có thuộc cùng scope?
Currency order/segment có là VND?
Có account block/additional failed checks ngoài mục tiêu?
Có order/delivery/other exposure từ test khác?
~~~

Limit đúng ở segment khác không chứng minh SO-CR08 dùng limit đó. Sold-to KH-08 chưa đủ nếu credit-account determination gom về BP khác.

Ghi mapping thực tế và xác minh không có exposure khác ngoài dữ kiện. Nếu còn data test trước, reset theo quyền hoặc BLOCKED; không sửa expected 14.000.000 để hấp thụ số dư không rõ nguồn.

### 5.2. Credit value của document

Credit value có thể khác net sales value trong thiết kế có tax, FX, item relevance hoặc calculation rules khác. Fixture chốt 12.000.000 VND.

Evidence gồm order items/value/currency, amount dùng trong check, check currency/rate/rounding nếu có và current-order inclusion.

Không tăng discount hoặc giảm quantity để credit value thành 11.000.000 rồi gọi đó là REL-08. Đó là thay demand, không phải thực hiện nhánh nguồn.

### 5.3. Check rule và reasons

Ca chính cô lập vượt hạn mức. Không thêm overdue-days, maximum-document-value hoặc risk reason chưa có dữ liệu.

Nếu actual log có nhiều failed steps, ghi đủ và xử lý đúng scope. Payment làm limit step pass không tự gỡ account block hoặc reason khác.

SAP mô tả các events có thể gọi check ở order, delivery và trước goods issue theo configuration. Ghi đúng event nghiệm thu; một check ở order không tự bao phủ mọi bước sau. [Events for Credit Check — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/888cbe952a0e4a729f8b823d69860929/4d49cb392251391ee10000000a15822b.html).

### 5.4. Phản ứng khi fail

Path nghiệm thu của bài:

1. SO-CR08 có ID và dữ liệu đã lưu.
2. Check negative, có reason.
3. Credit block ngăn tạo delivery.
4. Decision/log nối được order.
5. Lần thử bị chặn không tạo goods movement/billing.

Nếu tenant chỉ error trước save, ghi actual/design gap cho path này. Không bịa DCD cho order chưa tồn tại hoặc dùng order khác làm evidence.

### 5.5. Người và quyền

| Vai trò | Trách nhiệm trong ca |
|---|---|
| Nhân viên bán hàng | Tạo/đọc SO-CR08; không tự release/nâng limit để giao |
| Kế toán phải thu | Đối chiếu khoản 1.500.000 và FI/open items |
| Trưởng tín dụng | Xem xét check/exposure, phê duyệt REL-08 trong authority |
| Logistics | Thử delivery trước/sau gate bằng quyền hợp lệ |
| SD/Credit owner | Xác nhận check event/reaction, không dùng admin thay test quyền |
| Integration/report owner | Truy status/exposure/log/IDs, không sửa báo cáo để che source sai |
| Người nghiệm thu | Đối chiếu toàn chuỗi, ghi đúng outcomes |

Đây là phân công, không phải user/group chuẩn SAP. Giữ actual user IDs và authority scope khi chạy.

## 6. Nghiệm thu negative credit check

### 6.1. T0: baseline

~~~text
Limit: 13.000.000.
Old debt/exposure: 2.000.000.
Other order commitments: 0.
Headroom: 11.000.000.
Không có SO-CR08 hoặc delivery cũ từ lần thử trước.
~~~

Baseline cần account/segment/currency và timestamp. Dashboard tổng hợp thiếu drilldown chưa chứng minh old debt đúng nguồn.

### 6.2. T1: tạo SO-CR08

Sau save, đọc:

- Actual ID mapping SO-CR08.
- Relevant items/value 12.000.000 VND.
- Credit account/segment.
- Check status, reason và failed step.
- Projected value 14.000.000.
- Delivery eligibility.
- Decision ID hoặc object/log của solution.

Không chỉ giữ message thoáng qua khi nhập. Persisted state sau save mới là evidence gate.

### 6.3. Check log phải giải thích được số

~~~text
Document và event:
Credit account/segment:
Check time/rule/step:
Limit tại check:
Exposure trước/current inclusion:
Order credit value:
Projected total và reason:
Document reaction/status:
Decision reference:
~~~

Expected là 14.000.000 so với limit 13.000.000, vượt 1.000.000. Nếu chỉ thấy “not approved”, drilldown hoặc bổ sung source evidence.

Không dùng current exposure 12.500.000 sau thu tiền để phủ nhận negative check 14.000.000 lúc T1.

### 6.4. T2: delivery trước release

Dùng logistics user đủ quyền, đúng dates/confirmation. Tạo delivery theo action chuẩn với reference SO-CR08.

Expected:

~~~text
Không tạo delivery do credit block.
Message/log nêu credit.
Không có delivery đã commit cho lần thử.
Không goods issue/stock deduction.
Không billing/FI receivable mới.
Order vẫn cần quyết định tín dụng.
~~~

Không thấy ID chưa đủ nếu timeout có thể sau commit. Đọc document flow/target references để xác minh.

Delivery đã tạo nhưng PGI bị chặn là gate quá muộn so với requirement pre-delivery; ghi FAIL cho checkpoint này dù có downstream control khác.

### 6.5. Quyền người bán

Kiểm bằng role bán hàng thực:

- Release action có hiện/được thực hiện không?
- Có successful release qua app/API trong kênh dự án dùng không?
- Có nâng limit/thay master để đi vòng trong scope quyền không?
- Xóa manual delivery block có để credit gate vẫn hiệu lực không?

Mục tiêu là phân quyền nghiệp vụ, không phải kiểm mọi đường tấn công kỹ thuật. Evidence gồm user/role/action/result và order/decision state trước/sau.

Nút ẩn không thay backend authorization test nếu API là kênh thực sự dùng. Admin không thay actual sales role.

### 6.6. Order chưa là công nợ FI mới

SO-CR08 12.000.000 là order exposure/commitment trong fixture, chưa là AR mới chỉ từ credit block. Old FI debt vẫn 2.000.000 ở checkpoint này.

Không hạch toán thêm AR 12.000.000 để dashboard thành 14.000.000 khi order category đã có value đó. FI open items và total credit exposure là hai measures khác nhau.

## 7. Truy documented credit decision và approval

### 7.1. Object gắn với document

DCD ghi dữ liệu/quyết định liên quan sales document bị block theo solution. Không mặc định mọi product/release dùng cùng case-management object.

SAP có successor Manage Documented Credit Decisions dùng business object mới so với classic case-based DCD. Ghi app/framework version thay vì yêu cầu Case ID luôn cùng ngữ nghĩa. [Successor for the Manage Documented Credit Decisions App — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/ee9ee0ca4c3942068ea584d2f929b5b1/4d96d58aa6634da68aefe7563190ab3b.html?locale=en-US&state=PRODUCTION&version=2602.00).

### 7.2. Truy hai chiều

~~~text
SO-CR08 → credit status/log → related decision
→ actor/actions/notes → release result.

REL-08/actual decision → exact order/item scope
→ account/segment/value → source evidence/check snapshot
→ release action → order state → delivery sau đó.
~~~

Không tìm KH-08 rồi chọn DCD đầu list. Một customer có nhiều orders/decisions; phải đúng document và scope.

### 7.3. Hồ sơ REL-08

| Nhóm | Evidence |
|---|---|
| Đối tượng | Actual SO-CR08/items, account/segment |
| Lý do ban đầu | Negative check 14.000.000/limit 13.000.000 |
| Khắc phục | Khoản trả nợ cũ 1.500.000 đối chiếu đúng |
| Dữ liệu mới | Old 500.000, total 12.500.000, headroom 500.000 |
| Actor | Trưởng tín dụng thực tế và authority |
| Quyết định | Action/note/business reference REL-08 |
| Hiệu lực | Đúng document/version/value/time và conditions |
| Kết quả | Saved action, order credit state, decision state |
| Tiếp nối | Delivery references/time sau release |

Note phải giúp reviewer hiểu lý do. Chỉ “OK” thiếu payment/check basis chưa đủ tiêu chí audit của bài dù app cho lưu.

### 7.4. Release không là thay limit

REL-08 giải phóng sau đối chiếu khoản thu; limit vẫn 13.000.000.

Tăng limit lên 14.000.000 hoặc bỏ segment để order đi tiếp không thực hiện đúng case. Limit-change approval là process khác, không thay release của SO-CR08 nếu requirement đòi REL-08.

### 7.5. Authority theo scope và amount

User có tên “Credit Manager” không tự đủ quyền cho mọi segment/amount. Kiểm actual role, scope và approval hierarchy.

SAP cho phép thresholds và additional decision makers cho release; cấu hình nào có hiệu lực cần được xác nhận khi có nhiều nguồn rules. [Complying with the Approval Process — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/859ab21c23d14e7c8f8b2b67ad71ced7.html?locale=en-US).

TM-08 chỉ quy định trưởng tín dụng duyệt, không cung cấp ngưỡng nhiều cấp. Không bịa thêm 20 triệu hoặc hai approvers cho main. Nếu tenant có hierarchy, ghi scope và kiểm theo cấu hình được xác nhận.

### 7.6. Decision không là payment/write-off

Release không xóa old receivable, không ghi ngân hàng hoặc tự thay credit score. Sau REL-08, old debt vẫn 500.000 và order exposure 12.000.000 cho tới khi chuyển giai đoạn theo process.

## 8. Khoản trả nợ cũ và freshness

### 8.1. T3: xác minh khoản 1.500.000

Nguồn đòi đối chiếu khoản trả nợ cũ, không chỉ xem lời hứa hoặc ảnh chuyển tiền.

~~~text
Customer/credit account/segment:
Amount 1.500.000 VND:
FI payment document/references:
Old receivables liên quan:
Posting/clearing/residual hoặc partial-payment treatment:
Old debt còn 500.000:
Exposure update/result:
Timestamp và người kiểm:
~~~

Không tự đặt mã receipt nguồn. Với partial/residual/on-account payment, chứng minh treatment thực tế và ảnh hưởng exposure phù hợp fixture.

### 8.2. Ba lớp evidence

1. Tiền/settlement theo scope.
2. FI-AR posting/matching cho nợ cũ.
3. Credit data dùng khi quyết định.

Bank acknowledgment không chứng minh tiền đã thu. Payment tới nhầm customer không giải phóng đúng nợ. FI posted nhưng credit update lỗi chưa chứng minh exposure mới.

Không dùng ACK-08 của nhánh trả nhà cung cấp cho khoản này.

### 8.3. Bridge sau thu

~~~text
Old 2.000.000 − payment effect 1.500.000 = 500.000.
500.000 + SO-CR08 12.000.000 = 12.500.000.
Limit 13.000.000 − total 12.500.000 = 500.000.
~~~

Không sửa exposure thủ công thành expected mà bỏ FI source. Không cộng current order lần nữa khi total đã bao gồm nó.

Nếu app chỉ hiển thị old 500.000 trước candidate check, cộng order ra 12.500.000. Nếu app đã hiển thị total 12.500.000, giữ total đó. Ghi current-order handling rõ.

### 8.4. Exposure còn cũ

Snapshot vẫn 14.000.000 cần kiểm payment mapping, category updates, source sync/view time và own-order handling.

Không release bằng lý do “tiền đã về” khi source/check data chưa đối chiếu. Nếu có exception authority riêng thì cần fixture/decision khác, không thay main REL-08.

### 8.5. Recheck khác manual release

Có configurations tự bỏ block khi positive recheck; có framework còn decision blocked cần release/approval theo state.

TM-08 yêu cầu trưởng tín dụng kiểm lại và phê duyệt REL-08:

- Đọc state sau recheck theo tenant.
- Giữ decision/action của trưởng tín dụng.
- Không tạo manual release giả nếu supported positive-check action đã xử lý.
- Nếu recheck tự mở giao trước approval bắt buộc mà không có control phù hợp, ghi gap/FAIL cho requirement.
- Chốt supported workflow/hold/authorization để giữ gate nghiệp vụ.

Không tuyên bố nút Recheck xử lý mọi DCD framework như nhau. Business decision, technical action và effective order state phải nối rõ.

### 8.6. Thay master chưa chắc xử lý DCD cũ

SAP có KBA Public Edition: order có thể còn blocked khi existing DCD vẫn blocked dù limit/segment/exposure đã thay. Đọc decision state, không xóa master để bypass. [Sales Order Remains Credit Blocked Due to Existing DCD — SAP KBA 3743394](https://userapps.support.sap.com/sap/support/knowledge/en/3743394).

Không áp ví dụ này đồng nhất mọi release. Ghi framework và actual result, dùng đúng guide của môi trường.

## 9. T4: thực hiện và truy REL-08

### 9.1. Pre-release checklist

~~~text
Order SO-CR08, credit value 12.000.000 VND.
Đúng customer/credit account/segment.
Limit giữ 13.000.000.
Old debt sau đối chiếu 500.000.
Total gồm current order 12.500.000.
Headroom 500.000.
Không failed check khác chưa xử lý trong main.
Evidence khoản thu 1.500.000 nối được.
Đúng decision object và authority.
Document/version chưa đổi ngoài điều kiện được xét.
~~~

Không dùng screenshot cũ hoặc note người bán thay việc credit owner xem xét dữ liệu.

### 9.2. Business approval và technical action

Chuỗi cần giữ:

1. Trưởng tín dụng mở đúng decision/order.
2. Đọc check log, exposure và khoản thu.
3. Kiểm lại bằng action được solution hỗ trợ.
4. Ghi basis/note và business reference REL-08.
5. Thực hiện release/approval action trong authority.
6. Save/commit, đọc action history.
7. Mở lại order để kiểm effective credit state.
8. Đọc decision state cuối theo framework.

SAP mô tả credit analyst có thể check, release hoặc reject document trong DCD theo authority. Dùng actual action history, không chỉ note bên ngoài chưa cập nhật order. [Check, Release, or Reject Sales Document — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/9522fb56efff4910a083706afe62c5e1.html?locale=en-us).

Main đòi trưởng tín dụng duyệt; không đổi thành sales user vì tài liệu dùng tên credit analyst.

### 9.3. Mẫu note quyết định

Đây là nội dung học tập, không phải fields bắt buộc nguyên văn:

~~~text
Quyết định: REL-08.
SO-CR08 [actual ID].
Customer/account/segment [actual keys].
Ban đầu 14.000.000 > limit 13.000.000.
Khoản trả nợ cũ 1.500.000 đã đối chiếu theo
FI/payment references [actual references].
Old debt còn 500.000; order 12.000.000;
total 12.500.000; headroom 500.000.
Kết quả kiểm lại [actual log/result].
Cho giải phóng order theo scope được xét.
Actor/authority/time [actual].
Điều kiện hiệu lực/recheck [theo policy].
~~~

Biên bản actual phải thay placeholders bằng references của lab hoặc ghi NOT RUN. Không trình bày mẫu như kết quả đã chạy.

### 9.4. Readback sau release

Cần actual action log, actor/time/outcome, decision gắn đúng order, order state cho đi tiếp, không pending approval và không technical error sau save.

Limit/source balances phải giữ đúng fixture. Note nói release nhưng order còn blocked là chưa hoàn tất. Order mở mà không đủ trace actor/decision là audit gate chưa đạt.

### 9.5. Document scope

Không release theo customer chung mà quên exact document. Nếu dùng mass capability trong extension, giữ selection/per-document outcomes và authority.

Main chỉ cần SO-CR08. Release order này không cho phép mọi đơn mới KH-08 và không mở mọi account-level blocks.

### 9.6. Release không là payment/write-off

Sau REL-08, limit vẫn 13.000.000, old debt 500.000, current order exposure 12.000.000. Quyết định không ghi bank, xóa debt hoặc tạo revenue.

## 10. T5: kiểm gate trước delivery

### 10.1. Pre-delivery decision check

~~~text
SO-CR08 actual ID/items/value/version.
REL-08 và technical decision/action IDs.
Actor authority.
Release đã saved/effective.
Order credit state hiện tại.
Có edit/recheck/new block sau release không?
Release validity/value tolerance theo policy.
Delivery preconditions khác còn hợp lệ.
~~~

Ghi evidence ngay tại gate, không chỉ chụp ngày sau nhiều thay đổi.

### 10.2. Tạo delivery bằng đúng reference

Expected:

1. Logistics user dùng action chuẩn từ SO-CR08.
2. Credit gate không còn ngăn sau quyết định hợp lệ.
3. Delivery có predecessor đúng order/items.
4. Quantities/dates đúng test scope.
5. Create time sau effective release.
6. Document flow/status readback khớp.
7. Chưa suy GI/billing/AR từ delivery creation.

Nguồn không cấp delivery ID cho SO-CR08. Dùng ID actual; không dùng DL-81/DL-82 của SO-08 thay thế.

### 10.3. Thứ tự thời gian

| Event | Evidence |
|---|---|
| Negative check | Log/time/reason/state |
| Attempt trước release | Credit error và không commit |
| Khoản thu/exposure mới | FI/source/check snapshot |
| REL-08 | Actor/action/commit time |
| Order effective state | Readback sau release |
| Delivery create | ID/source references/create time |

~~~text
Negative check → attempt bị chặn
→ đối chiếu khoản thu/kiểm lại
→ REL-08 effective
→ delivery create.
~~~

Nếu logs chỉ đến giây và actions cùng giây, cần log sequence/history. Không bịa milliseconds hoặc kết luận từ hai giờ hiển thị bằng nhau. Thiếu evidence phân biệt thì ghi thiếu bằng chứng.

### 10.4. Không hợp thức hóa delivery trước release

Delivery tạo trước REL-08 là FAIL gate dù sau đó trưởng tín dụng release. Không sửa note/date display để đổi lịch sử. Giữ incident và xử lý correction theo owner.

### 10.5. Release và recheck sau đó

Khi value, payer/credit account, segment hoặc exposure đổi, kiểm policy validity/recheck. REL-08 không tự bao phủ mọi version tương lai.

SAP có KBA Public Edition mô tả released order không đổi value có thể không bị check lại ở subsequent delivery/PGI cùng ngày. Đối chiếu đúng release/configuration thay vì coi thiếu check mới luôn là lỗi hoặc coi release miễn kiểm vĩnh viễn. [No New Credit Check of Released Documents on the Same Day — SAP KBA 3664383](https://userapps.support.sap.com/sap/support/knowledge/en/3664383).

Không bắt buộc một new-check log ở mọi delivery nếu supported policy reuse release. Cần chứng minh release áp dụng được và actual gate đúng.

### 10.6. Timeout/retry

Tìm decision/order/delivery theo IDs gốc; kiểm commit/history/queued retries trước reprocess. Không tạo business documents mới chỉ để có response success.

Release retry không nhân approvals; delivery retry không được nhân quantities hoặc exposure.

## 11. Exposure xuyên các giai đoạn

### 11.1. Exposure khác AR

SAP phân biệt categories như open orders, deliveries, billing và open invoices. Chúng phục vụ drilldown; total exposure phải phản ánh effective source facts. [Credit Exposure Category — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/4afbe04131d54863868d5afd7c6d6ba3.html).

Ghi actual category labels/codes của tenant; không áp code từ môi trường khác khi scope/integration khác.

### 11.2. Sổ đối chiếu chức năng

| Checkpoint | Old AR | Current transaction | Tổng fixture |
|---|---:|---:|---:|
| Trước order | 2.000.000 | 0 | 2.000.000 |
| Có order, trước thu | 2.000.000 | 12.000.000 | 14.000.000 |
| Sau thu nợ cũ | 500.000 | 12.000.000 | 12.500.000 |
| Sau REL-08 | 500.000 | 12.000.000 | 12.500.000 |
| Khi toàn order chuyển stage | 500.000 | 12.000.000 được phân loại đúng | 12.500.000 |
| Khi invoice thành FI open item | 500.000 | AR mới 12.000.000, không giữ trùng order portion | 12.500.000 |

Bảng là logical bridge sau updates của checkpoint. Không buộc mọi intermediate update có đúng một category row hoặc chứng minh FI đã posted khi mới có delivery.

### 11.3. Không tính cả order và receivable

TM-08 yêu cầu thay phần giữ trên đơn bằng công nợ tương ứng khi lập invoice.

~~~text
Sai:
Old 500.000 + full order 12.000.000
+ new AR 12.000.000 = 24.500.000.

Đúng sau transition đầy đủ:
Old 500.000 + economic exposure current 12.000.000
tính một lần = 12.500.000.
~~~

Không xóa FI receivable đúng để total giảm. Kiểm source transition, references, stale/duplicated categories và report grain.

### 11.4. Partial extension

Branch chỉ cho tổng order 12.000.000, không cấp lịch partial deliveries riêng. Muốn kiểm partial phải có fixture bổ sung được owner xác nhận; không lấy DL-81/DL-82/AR-08 của main ghép vào.

Bridge cần open-order portion, delivery/billing portion, FI portion, old remaining debt và total effective exposure không overlap. Không dùng full order value cho mỗi partial.

### 11.5. Khoản thu của order mới

1.500.000 là trả nợ cũ, không prepayment hoặc thu SO-CR08. Sau REL-08 current transaction 12.000.000 vẫn chưa được trả theo dữ kiện.

Extension thu order mới cần payment/clearing evidence riêng. Không dùng RC-08 8.000.000 của main để giảm branch.

### 11.6. Không đổi số kiểm soát main TM-08

Không cộng SO-CR08 12.000.000 vào net revenue 11.200.000, AR main 3.200.000 hoặc stock K01. Branch độc lập, reset sau thử.

Bài chủ yếu kiểm block/release/delivery gate. Fulfillment extension phải isolated/reset, không sửa tổng cuối kỳ ca chính.

## 12. Negative cases phải kiểm riêng

### 12.1. Sai customer hoặc wrong-segment payment

Clone có khoản 1.500.000 nhưng post/match sang customer/segment khác. Không dùng nó làm basis REL-08 cho KH-08.

Đọc account/company/currency/references và actual exposure. Amount bằng nhau không chứng minh đúng khoản trả nợ.

### 12.2. Payment chưa ghi nhận

Chỉ có promise to pay hoặc bank notice chưa đáp ứng đối chiếu của case thì old debt 500.000 chưa được chứng minh.

Nếu business cấp exception dựa trên promise, cần branch/rationale/approval riêng. Không đổi main note thành “đã trả” khi evidence chỉ “sẽ trả”.

### 12.3. Release nhầm document

Order khác KH-08 đã released nhưng SO-CR08 còn blocked. Expected gate SO-CR08 không mở.

Không join decision/delivery chỉ bằng customer/date. Dùng exact document/item/decision references.

### 12.4. Sales tự release hoặc đổi master

Thử bằng role bán hàng trong kênh dự án dùng: release, tăng limit hoặc đổi payer/segment để đi vòng. Requirement là người bán không tự mở gate tín dụng.

Thay business data có thể là action hợp lệ của role khác, nhưng cần authority/test riêng. Không dùng nó hoàn tất main REL-08.

### 12.5. Order đổi sau release

Clone nâng credit value từ 12.000.000 lên 13.000.000 sau REL-08, old debt còn 500.000. Đây là extension, không thay main.

~~~text
New total = 13.000.000 + 500.000 = 13.500.000.
Over limit = 500.000.
~~~

Không dùng REL-08 cũ như authority vô hạn cho value mới. Chốt actual recheck/validity/tolerance; nếu configured reuse khác requirement, ghi policy gap thay vì tự sửa status.

### 12.6. Account-level block còn

Document release không tự mở account risk block hoặc manual delivery/compliance block khác. Đọc reason/current master/effective state.

Không bỏ account block hay tạo payer mới để bypass. Main không có block này; clone cần expected riêng.

### 12.7. Technical check failure

Service/check không trả kết quả không đồng nghĩa “credit pass”. Cần fail/hold behavior theo supported design.

SAP mô tả technical-problem handling có thể cho lưu document nhưng giữ technical block và hạn chế subsequent processing. Đọc đúng behavior của solution. [Credit Check If Technical Problems Occur — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/594c195466432b18e10000000a174cb4.html).

Không làm gián đoạn dịch vụ thật để thử. Dùng fault simulation/test environment được phép hoặc ghi NOT RUN.

### 12.8. Concurrent orders

Sau SO-CR08 và khoản thu, headroom chỉ 500.000. Một order mới lớn hơn headroom phải xét actual exposure; không dùng snapshot trước order cho cả hai requests.

Giữ save sequence/check logs và total sau commits. Tách concurrency clone khỏi main và reset.

### 12.9. Credit đúng nhưng delivery vẫn fail

Nếu REL-08 đúng nhưng ATP/date/manual block khác ngăn delivery, ghi credit checkpoint PASS và downstream outcome theo actual reason.

Không release nhiều lần để chữa logistics. Ngược lại, pre-release attempt chỉ fail vì thiếu hàng không đủ chứng minh credit gate.

## 13. Báo cáo và audit trail

### 13.1. Current state không thay history

Order hiện Released và có delivery chưa chứng minh nó blocked tại T1/T2 hoặc release trước delivery.

Giữ baseline, negative check, attempt bị chặn, khoản thu/update, REL-08 action, saved order state, delivery create và subsequent changes. Dùng actual logs/times; không sửa ảnh/note để tạo lịch sử mong muốn.

### 13.2. DCD snapshot khác current exposure

Negative-decision snapshot 14.000.000 và current exposure 12.500.000 có thể đều đúng khi payment xảy ra giữa hai thời điểm.

Ghi snapshot type/event/time/account/segment/currency và current-order handling. Không đổi snapshot cũ thành value mới để bảng trông nhất quán.

### 13.3. Khóa và grain

~~~text
Branch TM-08 credit scenario.
Company/customer/credit account/segment.
Order/item/current credit value.
Check event/rule/step/log/time.
Decision/DCD và business REL-08.
Approval task/action/user/time/outcome.
Payment/FI/clearing/exposure references.
Delivery/source-order items/create time.
Exposure category/source document/item.
Version/change history/timezone.
~~~

Một order có nhiều check runs, steps, actions và delivery items. Join bằng customer rồi SUM order value sẽ nhân exposure.

### 13.4. Measures không cộng với nhau

~~~text
Order value: 12.000.000.
Old AR remaining: 500.000.
Total exposure: 12.500.000.
Limit: 13.000.000.
Headroom: 500.000.
~~~

Limit/exposure/headroom/order value không là các tài sản hoặc chi phí cộng dồn. Release count không là order count nếu có retry/log rows lặp.

Report release-before-delivery cần grain decision/document gate với links tới actions/delivery, không đếm release thêm lần nữa theo mỗi item/check step.

### 13.5. Kết luận đúng scope

Ví dụ kết luận có thể kiểm chứng:

- Negative check và delivery gate trước REL-08 đạt trên đúng order.
- Khoản thu và exposure 12.500.000 đã đối chiếu ở timestamp xác định.
- Decision/action trưởng tín dụng nối order effective state và delivery sau đó.
- Billing/exposure-transition extension chưa chạy.
- Technical failure/concurrency chưa kiểm.

Không dùng “end-to-end PASS” khi chỉ đọc tài liệu hoặc có ảnh status cuối.

## 14. Runbook nghiệm thu có thể thực hiện lại

### 14.1. Chuẩn bị case sheet

~~~text
Practice context: thuong-mai / TM-08 / credit branch.
Môi trường/product/deployment/release:
Company/sales area/kho mapping:
KH-08 → payer/credit account/segment:
Limit/currency:
Old debt source:
Other commitments:
SO-CR08 actual ID/type/items/credit value:
Check rule/steps/event/reaction:
DCD framework/app/technical ID:
Sales/logistics/FI/credit-manager users:
Release authority và conditions:
Delivery preconditions:
Expected before/after values:
Evidence locations/timezone:
~~~

Không ghi passwords hoặc thông tin ngân hàng thật trong evidence. Branch chỉ cần identities/references và amounts để đối chiếu; PAY-08 dùng dữ liệu giả riêng và không tham gia credit release này.

### 14.2. Trình tự main

| Bước | Action | Expected cần đọc lại |
|---|---|---|
| 1 | Reset/kiểm baseline | Limit 13m, old 2m, other commitments 0 |
| 2 | Tạo SO-CR08 12m | Negative check total 14m, reason vượt 1m |
| 3 | Đọc order/decision | Block persisted và exact IDs nối được |
| 4 | Thử delivery trước release | Không commit, reason credit |
| 5 | Thử quyền người bán | Không successful release/bypass trong scope |
| 6 | Đối chiếu khoản trả nợ cũ 1,5m | Old 0,5m và exposure 12,5m đúng sources |
| 7 | Trưởng tín dụng kiểm lại | Đúng order/account/segment/data |
| 8 | Phê duyệt REL-08 | Saved action/actor/time/authority |
| 9 | Readback order và decision | Effective state cho đi tiếp, limit giữ 13m |
| 10 | Tạo delivery theo source | ID mới reference SO-CR08, create sau release |
| 11 | Đối chiếu quantity/value/flow | Không duplicate hoặc business effects ngoài scope |
| 12 | Báo cáo outcomes | Checkpoints đạt, failed, blocked hoặc chưa chạy rõ |

Trong bảng, m = triệu VND chỉ để rút gọn. Biên bản actual cần full amount/currency và references, không chỉ các chữ số rút gọn.

### 14.3. Bộ evidence tối thiểu

| Nhãn | Evidence |
|---|---|
| E-BASE | Limit, old AR/exposure, other commitments 0, account/segment/currency |
| E-ORDER | SO-CR08 actual ID, values/items/status/version |
| E-CHECK | Negative check log/rule/step/time và total 14.000.000 |
| E-GATE-BEFORE | Attempt delivery trước release, message và no target commit |
| E-AUTH | Sales release attempt/authorization result/state unchanged |
| E-PAY | Khoản 1.500.000, FI/payment/matching và old remaining 500.000 |
| E-EXPOSURE | Updated 12.500.000 và category/source breakdown |
| E-DECISION | REL-08 mapping DCD/action/actor/authority/note/time |
| E-STATE | Order/decision effective state sau action |
| E-GATE-AFTER | Delivery ID/source/time sau release |
| E-TRANSITION | Billing/FI exposure bridge nếu extension đã chạy |
| E-RESULT | Expected/actual/outcome/gaps/owner |

Labels là ký hiệu học tập, không phải SAP object types. Evidence được lưu theo quyền của dự án; không cần thu toàn bộ dữ liệu customer ngoài scope.

### 14.4. Mẫu actual result

~~~text
Case/branch:
Environment/product/deployment/release:
Company/sales area/credit account/segment/currency:
Limit và baseline old exposure:
Order actual ID/type/value/version:
Negative check event/log/step/result:
Delivery attempt-before result và target lookup:
Sales authorization result:
Khoản trả nợ cũ/FI/matching references:
Exposure mới và timestamp:
REL-08 / DCD / action / actor / authority / note:
Release effective timestamp:
Order/decision state readback:
Delivery actual ID/source/create time:
Có changes/rechecks sau release không:
Exposure transition nếu trong scope:
Expected vs actual:
PASS / FAIL / BLOCKED / NOT RUN theo checkpoint:
Evidence:
Exceptions/owner/next action:
~~~

Một ảnh “Released” chỉ đóng góp E-STATE, không thay E-BASE/E-CHECK/E-PAY/E-DECISION/E-GATE.

### 14.5. Kiểm kỹ thuật và kiểm học thuật là hai việc

Khi viết/tài liệu hóa case, chỉ mô tả expected và kế hoạch kiểm nếu chưa chạy tenant. Không ghi “đã nghiệm thu” hoặc PASS actual từ phép tính lý thuyết.

Khi chạy, kiểm data completeness, IDs, readback và scope trước kết luận. Nếu một ca không có capability hoặc quyền, ghi BLOCKED/NOT RUN thay cho tự suy behavior từ nguồn tham khảo.

## 15. Ma trận kiểm thử đề xuất

Đây là kế hoạch kiểm, chưa phải biên bản thực thi.

| ID | Ca kiểm | Expected trọng tâm |
|---|---|---|
| T01 | Product/framework | Chốt SAP Credit Management và app/DCD version |
| T02 | Scope branch | SO-CR08 tách SO-08/AR-08/RC-08/main closing |
| T03 | Identity/segment | Đúng KH-08 credit account/segment/currency |
| T04 | Limit baseline | 13.000.000, không lấy headroom main làm limit khác |
| T05 | Old exposure | 2.000.000 có sources; other commitments 0 |
| T06 | Credit value | SO-CR08 đúng 12.000.000, tax/discount/FX 0 |
| T07 | Negative check | Projected14.000.000, vượt 1.000.000 |
| T08 | Current-order context | Không cộng order hai lần thành 26.000.000 |
| T09 | Persisted block | Saved order/status/decision nối được |
| T10 | Delivery preconditions | ATP/due/master/role không làm nhiễu ca credit |
| T11 | Delivery trước release | Bị chặn vì credit, không delivery commit |
| T12 | Chỉ chặn PGI | Không coi đủ requirement pre-delivery |
| T13 | Sales quyền release | Không successful release bởi người bán |
| T14 | Sales đi vòng master | Không tự nâng limit/đổi account để mở gate |
| T15 | Decision lookup | Exact SO-CR08, không chỉ chọn theo KH-08 |
| T16 | Snapshot negative | Giữ14.000.000 tại T1, không sửa thành current value |
| T17 | Khoản trả nợ cũ | Đúng 1.500.000, không RC-08 8.000.000 |
| T18 | Payment matching | Đúng customer/currency/old debt treatment |
| T19 | Wrong customer/segment | Không dùng payment sai account làm basis release |
| T20 | Promise/bank notice | Không thay FI/exposure reconciliation |
| T21 | Old balance sau thu | 500.000 với references |
| T22 | Updated exposure | 12.500.000, headroom 500.000 |
| T23 | Current-order sau thu | Không cộng thêm 12m thành 24,5m |
| T24 | Exposure stale | Không coi payment evidence một mình là update thành công |
| T25 | Manager authority | Đúng role/segment/amount/process |
| T26 | REL-08 content | Order, reason, payment, new total, decision note đủ |
| T27 | Release action | Saved outcome và actual order state khớp |
| T28 | Approval pending | Không mở gate trái required approval |
| T29 | Positive recheck path | Phân biệt automatic result và manager decision requirement |
| T30 | Existing DCD blocked | Đọc state, không sửa/xóa master để bypass |
| T31 | Decision nhầm order | Không giải phóng SO-CR08 bằng release khác |
| T32 | Pre-delivery evidence | Release effective trước create delivery |
| T33 | Delivery sau release | Đúng source SO-CR08/items/time và không duplicate |
| T34 | Other blocks | Credit release không xóa ATP/compliance/manual blocks |
| T35 | Release validity | Reuse/recheck đúng release/time/value policy |
| T36 | Value đổi sau release | Extension 13,5m total cần xử lý theo policy, không authority vô hạn |
| T37 | Technical failure | Hold/error đúng design, không mặc nhiên pass |
| T38 | Timeout release | Readback commit/action history trước retry |
| T39 | Timeout delivery | Không tạo delivery/demand/exposure đôi |
| T40 | Concurrent orders | Không dùng cùng headroom cũ cho nhiều commits trái rule |
| T41 | Exposure transition | Order/delivery/billing/AR không overlap cùng 12m |
| T42 | FI actual | Billing saved không tự là AR posted |
| T43 | Report grain | Không nhân order value theo check steps/actions/items |
| T44 | Timezone/cutoff | Timestamps và event order giải thích được |
| T45 | Historical trace | Current Released không thay before/after evidence |
| T46 | Final handoff | Outcome theo checkpoint, open issues và owner đầy đủ |

Các ca extension cần fixture/quyền/capability riêng. Không cố tình thay business/master của khách thật, làm service outage hoặc mass release rộng để chạy negative cases.

## 16. Bài tập độc lập

### 16.1. Quy ước

Dùng nhánh TM-08 SO-CR08. VND, tax/discount/FX 0. Các câu độc lập, reset sau mỗi lần thử. Không nhập số liệu SO-08, AR-08, CM-08 hoặc RC-08 của main vào branch.

### 16.2. Đề bài

**A — Check ban đầu.** Limit 13.000.000, old debt 2.000.000, chưa có order commitments. SO-CR08 credit value 12.000.000. Tính projected exposure, phần vượt và headroom trước order. Vì sao chỉ so 12m với 13m là sai?

**B — Sau thu nợ cũ.** Khoản 1.500.000 đã đối chiếu đúng. Tính old remaining, total gồm SO-CR08 và headroom. Release có làm limit tăng hoặc debt tự giảm không?

**C — Snapshot đã gồm order.** Report exposure hiện 14.000.000 đã có SO-CR08. Tester cộng thêm 12.000.000 ra 26.000.000. Cần kiểm field/basis nào và sửa phép đối chiếu ra sao?

**D — Payment chưa đủ evidence.** Customer gửi ảnh báo sẽ chuyển 1.500.000, chưa có FI/exposure update. Có dùng main note “old debt còn 500.000” để giải phóng không? Nếu business muốn exception thì xử lý thế nào?

**E — Ca âm bị nhiễu.** Trước REL-08, delivery fail vì chưa có confirmed quantity. Tester đánh credit gate PASS. Kết luận đó đủ không? Cần chuẩn bị và evidence nào?

**F — Sai thời điểm.** Delivery của SO-CR08 được tạo 09:00; REL-08 saved 09:05 cùng ngày. Current order Released. Có PASS gate trước delivery không? Có sửa note để hợp thức hóa không?

**G — Nhầm decision.** Một DCD KH-08 đã released cho order khác; SO-CR08 vẫn blocked. Tại sao customer-level search không đủ? Cần nối keys nào?

**H — Khi billing.** Old remaining 500.000. Invoice mới 12.000.000 đã thành FI AR; report vẫn giữ full order 12.000.000 rồi báo 24.500.000. Expected total và hướng kiểm gì?

**I — Sales quyền rộng.** Sales user tự nâng limit lên 14.000.000 rồi tạo delivery, không có REL-08. Có đạt case không? Cần outcomes nào cho authority/master/gate?

**J — Order đổi.** Sau release theo 12.000.000, order clone tăng credit value lên 13.000.000, old remaining 500.000. Tính total mới và phần vượt. Có mặc định release cũ đủ không?

**K — Trạng thái kỹ thuật.** Credit check timeout, order được lưu technical hold. Có gọi đây là limit pass vì không có log vượt không? Cần kiểm gì trước delivery?

**L — Trùng dữ liệu main.** Tester lấy RC-08 thu 8.000.000 ngày 20/06 để giải phóng SO-CR08 và đưa thêm 12.000.000 vào main AR cuối 3.200.000. Hãy chỉ ra lỗi scope.

### 16.3. Tự đối chiếu

| Câu | Checkpoint |
|---|---|
| A | Headroom trước order 11.000.000; projected 14.000.000; vượt 1.000.000. Phải tính exposure cũ, không chỉ amount order. |
| B | Old 500.000, total 12.500.000, headroom 500.000. Limit giữ 13.000.000; payment giảm debt, release không là payment. |
| C | Dùng total đã bao gồm current order 14.000.000. Giữ inclusion context/source breakdown; không cộng candidate lần nữa. |
| D | Chưa chứng minh old500.000 theo main. Exception cần branch/rationale/authority riêng, không đổi promise thành posted/cleared payment. |
| E | Chưa đủ. Chuẩn bị đủ ATP/date/master/role, rồi quan sát credit reason và no delivery commit. |
| F | FAIL pre-delivery gate. Later approval không xóa breach. Giữ history, không sửa note/time để tạo thứ tự giả. |
| G | Nối exact sales document/item scope, decision ID, account/segment và release action. Customer một mình không đủ. |
| H | Expected12.500.000 sau transition đầy đủ. Kiểm overlapping/stale categories/source refs/report grain; không xóa FI đúng. |
| I | Không đạt. Trái limit fixture, thiếu REL-08 và authority requirement. Tách fail quyền/master/gate và reset theo quy trình. |
| J | New total 13.500.000, vượt 500.000. Kiểm validity/recheck/tolerance/authority cho version mới, không mặc định release cũ đủ. |
| K | Không. Thiếu check result không là pass; kiểm technical-hold behavior, service/error/decision state và supported reprocess. |
| L | RC-08 8m thuộc main, khoản branch là 1,5m. SO-CR08 độc lập, không đổi doanh thu/tồn/AR main hoặc số kiểm soát khóa sổ. |

Trong bảng, các chuỗi số rút gọn chỉ là đáp án; biên bản actual ghi đủ amount/currency và references.

### 16.4. Bridge chính của bài

~~~text
Before SO-CR08:
Limit 13.000.000 − old 2.000.000 = headroom 11.000.000.

At negative check:
Old2.000.000 + order 12.000.000 = 14.000.000.
14.000.000 − limit 13.000.000 = excess 1.000.000.
Delivery gate: blocked.

After old-debt payment:
2.000.000 − 1.500.000 = 500.000.
500.000 + 12.000.000 = 12.500.000.
13.000.000 − 12.500.000 = 500.000 remaining.

REL-08:
Authorized manager decision saved/effective.
Limit remains 13.000.000.
Order links to decision.
Delivery can proceed after gate check,
subject to other delivery conditions.
~~~

Không cộng cả exposure 14m ban đầu và 12,5m sau thu thành 26,5m. Đó là hai snapshots của cùng branch, không phải hai khoản nợ.

### 16.5. Câu hỏi giải thích

1. Vì sao credit block không là manual delivery block?
2. Vì sao negative test phải có đủ non-credit delivery preconditions?
3. Vì sao payment amount đúng nhưng customer sai không giải quyết branch?
4. Vì sao positive recheck và manual release cần tách action semantics?
5. Vì sao REL-08 phải nối exact order thay vì chỉ KH-08?
6. Vì sao current Released không đủ chứng minh release trước delivery?
7. Vì sao role admin không đại diện quyền người bán?
8. Vì sao order exposure không tự là FI receivable?
9. Vì sao transition billing không được cộng rủi ro current transaction hai lần?
10. Vì sao TM-08 main và SO-CR08 phải reset/tách scope?

Trả lời bằng references, actor/action, value basis và actual state; không chỉ ghi “đã mở khóa”.

## 17. Nghiệm thu và quản trị thay đổi

### 17.1. Điều kiện đạt

1. Đúng branch, environment và product/framework.
2. Account/segment/currency/limit đúng.
3. Baseline old exposure 2.000.000 và other commitments 0 có evidence.
4. SO-CR08 credit value 12.000.000.
5. Negative check 14.000.000, excess 1.000.000 và block có hiệu lực.
6. Không tạo delivery trước valid release, với credit-specific evidence.
7. Sales không tự giải phóng hoặc thay master đi vòng trong scope.
8. Khoản 1.500.000 được đối chiếu và total mới 12.500.000.
9. Trưởng tín dụng có REL-08 với authority/note/action/time.
10. Saved order/decision state đúng sau action.
11. Delivery reference đúng và được tạo sau release.
12. Exposure transition/report không double count nếu extension được chạy.
13. Changes/rechecks/retries có history.
14. Main TM-08 totals không bị branch làm thay đổi.

Một blocked order đúng policy là kết quả hợp lệ, không phải defect chỉ vì business muốn giao nhanh.

### 17.2. Quy tắc outcome

- **PASS:** đủ preconditions, actual controls/states/values/history đạt expected và evidence đủ.
- **FAIL:** đủ điều kiện nhưng gate/authority/value/trace/report sai.
- **BLOCKED:** thiếu data/master/capability/quyền hoặc dependencies để kiểm.
- **NOT RUN:** chưa thực hiện checkpoint/extension.

Nếu chỉ tính được14m và 12,5m mà chưa chạy tenant, đó là arithmetic/design đã chuẩn bị; không phải actual control PASS.

Nếu order released đúng nhưng delivery chưa test, ghi credit release checkpoint đạt theo evidence và delivery NOT RUN. Không dùng một outcome duy nhất che phần còn thiếu.

### 17.3. Quản trị thay đổi

| Thay đổi | Phần cần kiểm lại có mục tiêu |
|---|---|
| Limit/risk/check rule | Negative/positive results và affected documents |
| Credit account/segment mapping | Exposure sources, identity và scope |
| Order value/terms/partners | Recheck/validity/authority và decision coverage |
| DCD app/framework upgrade | IDs, actions, approval/history và reporting |
| Role/approval hierarchy | Sales cannot release, manager authority và thresholds |
| Exposure integration/report | Source transition, freshness và duplicates |
| Delivery event configuration | Pre-delivery gate và subsequent check policy |

Không đổi nhiều controls rồi chỉ chạy một happy path. Giữ before/after versions và reason để reviewer hiểu tác động.

### 17.4. Mẫu defect

~~~text
Title:[credit gate/authority/exposure/trace][case] Sai lệch cụ thể
Environment/framework/app version:
Branch và actual order ID:
Customer/account/segment/currency:
Check rule/event/step:
Baseline/credit value/projected:
Expected:
Actual:
Decision/REL-08/action/user/time:
Payment/FI/exposure references:
Delivery/source/create time:
Changes/retries trước đó:
Impact:
Evidence:
Owner Sales/Credit/FI/SD/Integration/Logistics/Report:
Tiêu chí đóng:
~~~

Ví dụ: “SO-CR08 có exposure14.000.000/limit 13.000.000 nhưng delivery đã commit trước REL-08; không có manual block khác. Credit pre-delivery gate FAIL”. Không gọi lỗi là “payment chưa post” nếu actual breach là gate không enforce.

### 17.5. Mẫu bàn giao

~~~text
Case: TM-08 / SO-CR08.
Environment/product/deployment/release/framework:
Company/sales area/kho mapping:
Customer/payer/credit account/segment/currency:
Limit/baseline/other commitments:
Order actual ID/type/items/value:
Negative check/log/decision references:
Attempt delivery trước release:
Sales authorization test:
Khoản 1.500.000 và FI/clearing references:
Old remaining 500.000 / total 12.500.000 / headroom 500.000:
REL-08 mapping technical decision/action:
Manager authority/note/time:
Order/decision readback:
Delivery after-release IDs/source/time:
Exposure transition/billing/FI scope:
Main totals preserved/reset confirmation:
Expected vs actual/outcomes:
Open exceptions/owners:
Evidence:
Việc tiếp theo:
~~~

FI owner xác nhận payment/debt; Credit owner xác nhận rule/decision/authority; SD/Logistics xác nhận gate/source delivery; Integration/Report xác nhận mapping/freshness/grain. Process owner tập hợp kết quả, không tự sửa limit hoặc balances để xóa block.

## 18. Tài liệu tham khảo

TM-08 là dữ liệu thực hành do người điều phối cung cấp; SO-CR08 và REL-08 phải giữ đúng mã/dữ kiện. Các app/actions cần đối chiếu đúng deployment/release, không lấy tài liệu khác phiên bản làm kết quả tenant.

- [Credit Check Process — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/4e63bf186cc943be821bc0b8be3557a6.html): check rules/steps và SD/Credit Management controls.
- [Events for Credit Check — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/888cbe952a0e4a729f8b823d69860929/4d49cb392251391ee10000000a15822b.html): order/delivery/GI events và block reactions.
- [Sales Order Fulfillment — Analyze and Resolve Issues — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/036d7e70b0814326b582d50f8f256799.html): tách credit, delivery, incompleteness và supply issues.
- [Check, Release, or Reject Sales Document — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/9522fb56efff4910a083706afe62c5e1.html?locale=en-us): processing decision và authorized release/rejection.
- [Complying with the Approval Process — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/859ab21c23d14e7c8f8b2b67ad71ced7.html?locale=en-US): approval hierarchy/thresholds cho release.
- [Manage Documented Credit Decisions — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/65cfbd70e1f344afa2ba9183c315c44a.html?locale=es-ES%2F1000): app capabilities và navigation tới document/check log.
- [Successor for the Manage Documented Credit Decisions App — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/ee9ee0ca4c3942068ea584d2f929b5b1/4d96d58aa6634da68aefe7563190ab3b.html?locale=en-US&state=PRODUCTION&version=2602.00): framework/business-object version khác classic DCD.
- [Credit Exposure Category — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/4afbe04131d54863868d5afd7c6d6ba3.html): categories và source exposure breakdown.
- [Integration with Sales and Distribution and Shipping — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/4d6c25bcfc6d44b4e10000000a42189e.html?locale=en-US&q=billing+document+request&state=PRODUCTION&version=2608.500): credit check/status và commitment updates.
- [Sales Order Remains Credit Blocked Due to Existing DCD — SAP KBA 3743394](https://userapps.support.sap.com/sap/support/knowledge/en/3743394): ví dụ DCD state không tự đổi theo master changes.
- [No New Credit Check of Released Documents on the Same Day — SAP KBA 3664383](https://userapps.support.sap.com/sap/support/knowledge/en/3664383): ví dụ reuse released state theo điều kiện Public Edition.
- [Credit Check If Technical Problems Occur — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/594c195466432b18e10000000a174cb4.html): technical failure/hold behavior trong scope tài liệu.

Tài liệu giải thích cơ chế. Nghiệm thu cần actual source balances, check logs, decision/actions, authorization results và delivery references/timestamps cùng branch và credit scope.
