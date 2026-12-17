# Đối chiếu doanh thu chưa lập hóa đơn khi chứng từ billing được tạo ở kỳ tiếp theo

Tháng này đã nghiệm thu nhưng tháng sau mới lập hóa đơn có thể là lệch thời điểm hợp lệ. Tuy nhiên, cùng một báo cáo “hóa đơn tháng này bằng 0” cũng có thể che việc dòng doanh thu chưa được nạp hoặc chưa được hạch toán. Chỉ so tổng hóa đơn với doanh thu không đủ phân biệt hai trường hợp đó.

Bài sử dụng tình huống **DV-07 · Dự án dịch vụ qua hai kỳ** để đối chiếu nghiệm thu, doanh thu, khoản đã nghiệm thu chưa lập hóa đơn, billing, phải thu và thu tiền. Trong SAP Functional, kết luận phải nối chứng từ và bút toán giữa dự án, Sales Billing và Finance; không ghi doanh thu lần nữa chỉ vì invoice xuất hiện ở kỳ sau.

## 1. Mục tiêu và phạm vi

### 1.1. Kết quả học tập

Người học có thể:

1. Tách giờ thực làm, giờ duyệt, giờ nghiệm thu và giờ đủ tính phí.
2. Phân biệt doanh thu kỳ, hóa đơn kỳ, cash và số dư khoản chưa billing/phải thu.
3. Giải thích một invoice kỳ sau giải phóng khoản đã ghi nhận từ kỳ trước.
4. Chọn và ghi rõ giải pháp/phương pháp mô phỏng SAP phù hợp.
5. Đối chiếu revenue-recognition postings với billing postings và adjustments.
6. Lập roll-forward khoản chưa billing và AR theo từng WBS.
7. Xử lý tranh chấp, giảm giá và duyệt bổ sung mà không ghi trùng.
8. Phân biệt timing difference với thiếu dữ liệu bằng exact keys và cutoff.
9. Kiểm replay/backfill idempotent, không nạp trùng doanh thu.
10. Ghi expected/actual, evidence và blockers cho từng checkpoint.

### 1.2. Quy tắc riêng của DV-07

Hợp đồng HD-07 của KH-07 bằng VND, bỏ qua thuế. Dự án PS-07 có WBS-10 tư vấn và WBS-20 triển khai. Chốt tháng theo giờ Việt Nam.

Các quy ước của bài:

- Chỉ giờ được duyệt và khách nghiệm thu mới được tính phí.
- Giá bán 1.000.000 đồng/giờ.
- Cost nội bộ 400.000 đồng mỗi giờ thực làm, kể cả giờ phải sửa hồ sơ.
- Chi hộ được khách duyệt thu lại đúng giá.
- Doanh thu phát sinh khi khách nghiệm thu; invoice lập sau.
- Cost ghi tháng phát sinh, không vốn hóa.
- Tranh chấp giá không tự đảo nghiệm thu/doanh thu.
- Chỉ điều chỉnh doanh thu khi hai bên ký giảm giá.

Đây là conventions của tình huống, không phải chính sách kế toán bắt buộc cho mọi doanh nghiệp hoặc mọi SAP solution.

### 1.3. Phần dữ kiện được dùng

Main dùng transaction history PS-07 từ 25/06 đến 12/07/2026 và nhánh hai bản sao của sổ dịch vụ để kiểm timing versus missing data.

Các bản sao planning, WBS budget/settlement và repair warranty trong context là tình huống độc lập. Không cộng chúng vào revenue/cost/cash/AR của PS-07 trong bài này.

Đề nghị thêm 2 giờ chưa duyệt không nằm trong timesheets. Không cộng 2 giờ vào 20 giờ thực làm của main, billable quantities hoặc cost 9 triệu.

### 1.4. Scope SAP trước thực hành

~~~text
Product/deployment/release:
Project/service scenario và object mapping:
Contract/customer/project/WBS:
Sales/billing relevance và source references:
Recognition method/key và actual triggering events:
Acceptance evidence và approval gates:
Unbilled/accrued/contract-asset account semantics:
Billing/billed-revenue/adjustment/reclassification accounts:
Customer AR/payer/company/currency:
Cost postings và treatment:
Posting/document/acceptance/billing dates:
Accounting principle/ledger/currency/view:
Period-close/correction process:
Report/data-load keys và source/target architecture:
Timezone/cutoff:
Roles và supported apps/AP Is:
Simulation limitations và evidence:
~~~

Không giả định một recognition key chuẩn bất kỳ tự đáp ứng rule “chỉ khi khách nghiệm thu” của DV-07. Nếu tenant không hỗ trợ tương ứng, ghi rõ phương pháp mô phỏng và limitations.

## 2. Những measures không được dùng thay nhau

### 2.1. Bốn lớp giờ

| Measure | Tháng 6 DV-07 | Ý nghĩa |
|---|---:|---|
| Giờ thực làm |20 |TS-10 12+TS-20 8, tạo labor cost theo fixture |
| Giờ được duyệt |17 |12 WBS-10+5 WBS-20 |
| Giờ khách nghiệm thu |12 |AC-06 chỉ WBS-10 |
| Giờ đủ tính phí/ghi nhận theo rule |12 |Đạt cả approval và acceptance |

5 giờ WBS-20 đã duyệt nhưng chưa nghiệm thu không tạo 5 triệu revenue tháng 6.3 giờ bị trả vì thiếu hồ sơ vẫn thuộc 8 giờ thực làm và đã có cost tháng 6.

### 2.2. Revenue, billing và cash

| Measure | Câu hỏi |
|---|---|
| Recognized revenue kỳ |Acceptance/adjustment nào có hiệu lực trong kỳ? |
| Billing thuần kỳ |Invoice/debit−credit/cancellation nào thuộc kỳ? |
| Cash kỳ |Payment nào thực nhận/posted theo scope? |
| Khoản đã nghiệm thu chưa billing |Phần recognized value chưa chuyển sang invoiced AR tại cutoff? |
| AR |Nghĩa vụ customer đã invoice còn lại sau credits/payments trong scope? |
| Cost kỳ |Chi phí phát sinh thực tế, không dịch theo invoice date trong fixture |
| Gross profit |Recognized revenue−cost của cùng scope/kỳ |

Billing 0 tháng 6 không có nghĩa revenue 0. Cash 18,6 tháng 7 không phải revenue 18,6. AR 0 cuối tháng 6 không nghĩa chưa có value được ghi nhận; 12,6 đang ở khoản chưa billing.

### 2.3. Tên tài khoản và phân loại

Trong bài, “khoản đã nghiệm thu chưa lập hóa đơn” là nhãn business cho balance được quy ước. Có thể map vào accrued/unbilled receivable hoặc account khác phù hợp solution/design.

Không tự coi mọi unbilled item trong project-billing worklist là recognized accounting asset. Cũng không dùng thuật ngữ contract asset/unbilled receivable thay nhau mà không chốt accounting semantics.

Cần exact object/account, recognition basis và accounting policy trong tenant. Bài không phán định phân loại tài chính của một hợp đồng thật.

## 3. Dữ kiện và chứng từ main DV-07

### 3.1. Transaction history

| Ngày 2026 | Chứng từ | Dữ kiện |
|---|---|---|
| 25/06 |TS-10 |12 giờ WBS-10, tất cả được duyệt |
| 26/06 |TS-20 |8 giờ WBS-20; 5 duyệt,3 trả vì thiếu biên bản |
| 28/06 |EX-07 |WBS-10 chi hộ 600.000 thu lại; WBS-20 internal expense 400.000 tự chịu |
| 30/06 |AC-06 |Khách nghiệm thu 12 giờ WBS-10 và 600.000 chi hộ; hoãn toàn WBS-20 |
| 02/07 |INV-10 |Invoice cho AC-06,12.600.000 |
| 04/07 |TS-20R |Duyệt bổ sung đúng 3 giờ của TS-20, không new hours/cost |
| 05/07 |AC-07/INV-20 |Nghiệm thu và invoice 8 giờ WBS-20,8.000.000 |
| 08/07 |PAY-07 |Thu 18.600.000: hết INV-10 và 6.000.000 của INV-20; phần còn lại tranh chấp |
| 12/07 |CM-07 |Hai bên duyệt giảm 500.000 cho INV-20; remaining unpaid vẫn AR |

WBS-20 chỉ được nghiệm thu sau WBS-10; sequence 30/06 rồi 05/07 đáp ứng dependency. Approval TS-20R không được backdate thành acceptance tháng 6.

### 3.2. Cost tháng 6

~~~text
WBS-10 labor 12×400.000=4.800.000.
WBS-10 reimbursable expense 600.000.
WBS-10 total cost 5.400.000.

WBS-20 labor 8×400.000=3.200.000.
WBS-20 internal expense 400.000.
WBS-20 total cost 3.600.000.

Project cost 9.000.000, toàn tháng 6.
~~~

3 giờ sửa hồ sơ đã thuộc 8 giờ labor ban đầu. TS-20R không ghi thêm 3×400.000 hoặc thêm 3 giờ thực làm tháng 7.

Chi hộ 600.000 là cả cost và recoverable amount được khách nghiệm thu theo fixture; không net nó khỏi cả hai sides rồi đổi totals nguồn.

### 3.3. Revenue tại acceptance

AC-06:

~~~text
12 giờ×1.000.000=12.000.000.
Chi hộ được nghiệm thu 600.000.
Revenue tháng 6=12.600.000.
~~~

WBS-20 tháng 6 revenue 0 dù 5 giờ đã approved. AC-07 tháng 7 nghiệm thu 8 giờ tạo 8.000.000 trước price reduction.

CM-07 tháng 7 giảm 500.000, nên July revenue net 7.500.000. Dispute 08/07 không tự giảm revenue thêm 2 triệu hoặc đảo acceptance.

### 3.4. Billing/cash/AR

~~~text
INV-10 July 12.600.000.
INV-20 July 8.000.000.
CM-07 July−500.000.
Net billing July 20.100.000.

PAY-07 July 18.600.000.
Closing AR 20.100.000−18.600.000=1.500.000.
~~~

PAY-07 allocation:12,6 cho INV-10 và 6 cho INV-20. INV-20 còn 2 trước credit; CM-07 giảm 0,5, remaining 1,5 vẫn phải thu.

Không gọi remaining 1,5 là chi phí, revenue reversal thêm hoặc write-off khi đề chỉ chốt vẫn AR.

### 3.5. Expected theo kỳ

Đơn vị triệu đồng:

| Kỳ | Revenue | Net billing | Cash | Cost | Gross profit | Closing AR | Accepted chưa billing |
|---|---:|---:|---:|---:|---:|---:|---:|
| Tháng 6 |12,6 |0 |0 |9 |3,6 |0 |12,6 |
| Tháng 7 |7,5 |20,1 |18,6 |0 |7,5 |1,5 |0 |
| Cả dự án |20,1 |20,1 |18,6 |9 |11,1 |1,5 |0 |

Revenue/billing/cash/cost/profit là flows có thể cộng qua hai tháng theo scope. AR và accepted-unbilled là closing balances; không cộng June/July balances để báo project closing.

### 3.6. Expected theo WBS

| WBS | Recognized revenue cuối scope | Cost | Gross profit | Closing AR cuối scope |
|---|---:|---:|---:|---:|
| WBS-10 |12,6 |5,4 |7,2 |0 |
| WBS-20 |7,5 |3,6 |3,9 |1,5 |
| PS-07 |20,1 |9 |11,1 |1,5 |

No revenue duplication ở INV-10 là điều kiện để WBS-10 margin không bị tăng sai. Project GP 11,1=7,2+3,9.

## 4. Chọn phương pháp mô phỏng SAP

### 4.1. Không trộn các solution

SAP có Event-Based Revenue Recognition cho projects/service scenarios, với methods/keys và adjustment postings tùy loại process. Standard project method có thể cost/time-based, không mặc định customer-acceptance rule của DV-07. [Event-Based Revenue Recognition — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/89d896ca9cd64318b1667df5ec00e4b2/7fd9ad1108b94403a2871cf348d4b891.html?locale=en-US).

Trước khi chạy, ghi chosen product/scenario/method và chứng minh event mapping. Không dùng một service-order method để mô tả PS project nếu tenant không có setup đó.

### 4.2. Phương án tích hợp phù hợp capability

Nếu tenant có supported project/revenue process đáp ứng acceptance gate:

1. Map HD-07/KH-07/PS-07/WBS-10/20 tới real objects.
2. Map approved hours/expenses và customer acceptance evidence.
3. Chốt recognition key/method/accounting principle.
4. Chứng minh approval chưa acceptance không trigger revenue trái rule.
5. Chốt invoice posting/adjustment giải phóng previously recognized amount.
6. Đọc actual recognition/billing journals và net effects theo kỳ.

Không tự claim chọn một key cụ thể là đủ. Tài liệu SAP có several methods với completion/deferment behavior khác; phải dùng method documentation đúng setup. [Revenue Recognition Methods for Service Order Items — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f63dd39a28bb4b90adbf9e608aff58ea/fc384c0a893e4f06a6c1b69cde2b1c2c.html?locale=en-US&q=revenue+recognition&state=PRODUCTION&version=2025.002).

### 4.3. Phương án mô phỏng rõ ràng

Nếu lab không có acceptance-based recognition tương ứng, có thể dùng **sổ dịch vụ kiểm soát và bút toán mô phỏng** được owner cho phép:

- Acceptance event tạo revenue/unbilled entry trong simulation.
- Billing event reclass cùng accepted amount sang AR.
- Payment/price credit đi theo customer/revenue chain.
- Cost giữ tháng phát sinh.
- Mỗi event có keys, dates, evidence và signs.

Ghi rõ đây là simulated accounting model, không claim SAP standard tự post trực tiếp theo bảng. Không tạo manual journals song song với active standard recognition làm double posting.

### 4.4. Hai representations của cùng net effect

Mô hình direct reclass của sổ minh họa dùng invoice chuyển unbilled→AR, không revenue mới.

Trong actual SAP, billing có thể credit billed-revenue account rồi recognition engine tạo adjustments/reclassifications. Khi đó đối chiếu **net effect của full chain**, không chỉ invoice journal riêng.

Tài liệu SAP minh họa billing và recognition adjustments là events riêng theo method. Do đó invoice credit revenue một line chưa tự là double recognition nếu offset/clearing chain hợp lệ đã có. Ngược lại, không giả định engine sẽ offset khi chưa đọc evidence.

### 4.5. Hồ sơ quyết định solution

Ghi product/release, object mapping, acceptance trigger, method/key, accounts, posting sequence, period-end steps, roles, data-load source/target, limitations và tests.

Nếu không thể chốt mechanism giải phóng 12,6 ở INV-10, không đánh end-to-end PASS. Vẫn hoàn thành expected ledger và ghi BLOCKED phần implementation.

## 5. Bút toán minh họa và net effects

Các entries dưới đây là **mô hình mô phỏng trực tiếp của DV-07**, không là một SAP posting recipe universal. Tenant có engine cần map actual journals/adjustments về cùng expected net effects.

### 5.1. Chi phí tháng 6

Ngày 25/06 và 26/06, total labor cost 8.000.000 được phân WBS-10 4.800.000/WBS-20 3.200.000. EX-07 thêm 600.000 WBS-10 và 400.000 WBS-20.

Không dịch cost sang July vì revenue WBS-20 chưa accepted. Không capitalize 9 triệu trong mô hình này. Account credit của labor/expenses phụ thuộc nguồn posting thực tế; expected debit cost by WBS và period là trọng tâm.

### 5.2. AC-06 ghi nhận 12,6

Mô phỏng ngày 30/06:

| Direction | Account meaning | Amount |
|---|---|---:|
| Debit |Accepted-unbilled balance WBS-10 |12.600.000 |
| Credit |Recognized revenue WBS-10 |12.600.000 |

Revenue tháng 6 có source AC-06; chưa có customer invoice AR. Điều này không đòi customer open-item invoice tồn tại trước INV-10.

Label account phải theo design/phân loại được owner chốt. Bài dùng business label để tránh gán một tài khoản pháp lý cho mọi contract.

### 5.3. INV-10 chuyển sang AR ngày 02/07

Direct simulation:

| Direction | Account meaning | Amount |
|---|---|---:|
| Debit |Customer AR KH-07 theo payer mapping |12.600.000 |
| Credit |Accepted-unbilled balance WBS-10 |12.600.000 |

Net effect riêng invoice line INV-10/10 lên recognized revenue=0.

Revenue 12,6 đã có June; không credit recognized revenue thêm 12,6 ở July mà bỏ giải phóng/correction unbilled. Không xóa REV-06/10 vì invoice đã xuất hiện.

### 5.4. AC-07 và INV-20 cùng ngày 05/07

Mô phỏng tách events để rõ trace:

1. AC-07: debit accepted-unbilled 8.000.000/credit revenue 8.000.000 WBS-20.
2. INV-20: debit AR 8.000.000/credit accepted-unbilled 8.000.000 WBS-20.

Cuối ngày accepted-unbilled WBS-20=0, July revenue 8.000.000 trước CM. Actual implementation có thể kết hợp posting presentation, nhưng phải bảo toàn event evidence và no double recognition.

TS-20R 04/07 chỉ hoàn tất approval của 3 giờ cũ, không là new revenue event trước AC-07 và không new cost event.

### 5.5. PAY-07 ngày 08/07

Payment 18.600.000 có customer credit cùng amount; debit bank/bank-clearing theo process actual.

Allocation:

| Invoice | Gross theo fixture bỏ tax | Payment applied | Remaining trước CM |
|---|---:|---:|---:|
| INV-10 |12.600.000 |12.600.000 |0 |
| INV-20 |8.000.000 |6.000.000 |2.000.000 |

Payment không credit revenue lần nữa, không giảm unbilled đã clear và không tự reverse acceptance. Customer dispute 2 triệu chỉ là state/reason của outstanding.

### 5.6. CM-07 ngày 12/07

Approved reduction 500.000:

| Direction | Account meaning | Amount |
|---|---|---:|
| Debit |Revenue reduction/sales deduction WBS-20 |500.000 |
| Credit |Customer AR |500.000 |

July net revenue 8.000.000−500.000=7.500.000. AR remaining 2.000.000−500.000=1.500.000.

Không giảm thêm 2 triệu do dispute, không write-off 1,5 và không chuyển credit về June của WBS-10. Exact account presentation và clearing phụ thuộc tenant; business effect/scope đúng là acceptance.

### 5.7. Standard billing-revenue representation

Một engine có thể tạo:

- Invoice AR 12,6 đối billed revenue 12,6.
- Recognition adjustment/correction làm July revenue net của chain INV-10 bằng 0.
- Clearing/reclassification giải phóng previously recognized/unbilled 12,6.

Không yêu cầu journals giống direct two-line simulation. Cần sum signed effects của invoice và relevant recognition adjustments đúng object/method/period.

Nếu chỉ thấy invoice credit revenue 12,6 nhưng chưa có adjustment/clearing evidence, ghi pending/unknown; không tự báo July revenue 0. Nếu full chain net đúng, không reverse invoice chỉ vì một line có revenue account.

### 5.8. Scheduled reversal khác direct reclass

Một lab có thể mô phỏng bằng reversing June accrual rồi posting July invoice, với net July revenue 0 của portion 12,6. Nếu dùng, ghi reversal I Ds/dates/reason và full chain.

Không dùng cả auto reversal và direct unbilled credit cho cùng portion. Đừng chạy manual accrual thêm khi engine recognition cũng đang active.

Chosen method phải có một reconciliation model nhất quán. Trong phần two-copy test của bài, giữ exact source semantic REV-06/10 revenue 12,6 và INV-10/10 revenue 0 như context; không đổi events thành khác để né missing-row test.

## 6. Roll-forward khoản đã nghiệm thu chưa billing

### 6.1. Công thức cho main sạch

~~~text
Closing accepted-unbilled
= opening accepted-unbilled
+ recognized/accepted amounts chưa billed
− amounts reclassified khi billing
± approved corrections liên quan unbilled.
~~~

Đây là functional bridge cho model DV-07. Contract asset/liability netting hoặc engine methods khác cần accounts/formulas riêng, không áp blanket formula.

### 6.2. June

~~~text
Opening 0.
AC-0612.600.000 recognized chưa invoice.
Billing reclass 0.
Closing 12.600.000.
~~~

Không dùng approved hours 17×1.000.000+expense 600.000=17,6 làm closing. Approval 5 giờ WBS-20 chưa acceptance nên không nằm recognized/unbilled balance.

### 6.3. July

~~~text
Opening 12.600.000.
AC-07 recognized 8.000.000.
INV-10 reclass−12.600.000.
INV-20 reclass−8.000.000.
Closing 0.
~~~

CM-07500.000 của already invoiced WBS-20 giảm revenue/AR trong main, không tạo accepted-unbilled mới. Dispute 08/07 cũng không mở lại unbilled.

Nếu tenant actual tạo recognition adjustment khác, map net effect và explain, không assume credit always zero unbilled ngoài chosen model.

### 6.4. Theo WBS

| WBS | June closing | July opening | July new recognized before reduction | July billed reclass | July closing |
|---|---:|---:|---:|---:|---:|
| WBS-10 |12,6 |12,6 |0 |12,6 |0 |
| WBS-20 |0 |0 |8 |8 |0 |
| PS-07 |12,6 |12,6 |8 |20,6 |0 |

Đơn vị triệu. Price reduction 0,5 được trình bày riêng revenue/AR, không subtract khỏi reclass 20,6 của accepted invoiced events rồi để giả residual 0,5 unbilled.

### 6.5. Movement và balance

June closing 12,6=July opening 12,6 là cùng balance được carry forward, không hai amounts để cộng.

Full project closing accepted-unbilled 0, không 12,6+0=12,6. Cumulative recognized revenue 20,1 khác closing asset balance 0.

### 6.6. Aging và reason

Một unbilled aging row cần project/WBS/acceptance/document-line/recognized date/amount/unbilled remainder/expected invoice date/reason/owner.

Invoice đã tạo chưa FI, invoice FI đã post nhưng engine clearing pending và invoice chưa tạo là ba reasons khác. Không gộp thành “chưa billing” nếu business label chỉ xét document existence.

Context two-copy test coi INV-10/10 reclass đã source-posted. Khi triển khai, chốt billing saved versus posted trigger và target accounting status để không dùng sai gate.

## 7. Roll-forward revenue, billing và AR

### 7.1. Revenue theo kỳ

| Event | June revenue | July revenue |
|---|---:|---:|
| AC-06/REV-06 |12,6 |0 |
| INV-10 reclass |0 |0 |
| TS-20R approval |0 |0 |
| AC-07 |0 |8 |
| INV-20 reclass |0 |0 |
| PAY-07 |0 |0 |
| CM-07 |0 |−0,5 |
| Net |12,6 |7,5 |

Nếu actual billing/engine journals dùng gross revenue/correction, table là net event mapping, không raw one-account SUM.

### 7.2. Billing theo kỳ

June 0; July INV-1012,6+INV-208−CM-070,5=20,1.

Doanh thu July 7,5 khác billing July 20,1 do invoice 12,6 của prior recognition. Difference 12,6 là known timing bridge khi source/target đầy đủ.

Không ghi July revenue 20,1 rồi để toàn project 32,7.32,7 là double recognition 12,6 so expected 20,1.

### 7.3. AR theo kỳ

June opening 0+invoices 0−cash 0−credits 0=closing 0.

July opening 0+invoices 20,6−cash 18,6−credit 0,5=closing 1,5.

Không đưa unbilled 12,6 vào customer invoice AR tháng 6 trong fixture. Khi INV-10 post, unbilled giảm 12,6/AR tăng 12,6, total value không tạo revenue thêm.

### 7.4. Total value trước và sau invoice

Ngay trước INV-10, WBS-10 accepted value 12,6 nằm unbilled. Ngay sau invoice, value 12,6 nằm AR.

~~~text
Trước invoice: unbilled 12,6+AR 0=12,6.
Sau invoice: unbilled 0+AR 12,6=12,6.
Revenue cumulative vẫn 12,6.
~~~

Payment sau đó làm AR giảm và cash tăng theo settlement, không tạo sales revenue mới.

### 7.5. Tranh chấp và signed reduction

08/07 after payment:INV-20 outstanding 2, revenue 8 và acceptance 8 giờ vẫn giữ.12/07 signed reduction 0,5 mới giảm revenue/AR.

Remaining 1,5 là disputed/open receivable theo dữ kiện, không unbilled. Technical project status không tự xóa customer obligation.

### 7.6. Cost/profit không theo invoice date

June cost 9/revenue 12,6→profit 3,6. July cost 0/revenue 7,5→profit 7,5.

Không chuyển cost WBS-203,6 sang July để margins “đẹp” vì fixture yêu cầu cost expense ở occurrence month. Không ghi cost thêm 1,2 cho TS-20R, vì đó là approval cũ.

WBS-10 profit 7,2; WBS-20 profit 3,9; project 11,1. Không lấy invoice 20,1−June cost 9 rồi phân toàn profit vào July.

## 8. Hai bản sao: timing difference và missing data

### 8.1. Scope bắt buộc

Phép thử này chỉ dùng PS-07/WBS-10/year 2026 và hai source keys:

- REV-06/10: recognized revenue 12.600.000 lúc 17:00 ngày 30/06, posting date 30/06, source AC-06.
- INV-10/10: reclass 12.600.000 lúc 09:00 ngày 02/07, posting date 02/07; recognized revenue contribution 0.

Mỗi lượt chốt 18:00 theo giờ Việt Nam. Không đưa WBS-20/AC-07/INV-20 vào test. Không cộng bản sao Đủ và Lỗi.

### 8.2. Bảng events nguồn/đích

| Copy | Run/date 2026 | Event | Source rows | Newly written rows | June revenue tại target |
|---|---|---|---:|---:|---:|
| Đủ |OK-1 30/06 |Load REV-06/10 |1 |1 |12.600.000 |
| Đủ |OK-2 02/07 |Load INV-10/10 |1 |1 |12.600.000 |
| Lỗi |ERR-1 30/06 |Stop trước write REV-06/10 |1 |0 |0 |
| Lỗi |ERR-2 02/07 |Chỉ load INV-10/10 |1 |1 |0 |
| Lỗi |FIX-1 03/07 |Backfill REV-06/10 |1 |1 |12.600.000 |
| Lỗi |FIX-2 03/07 |Read lại same key sau FIX-1 |1 |0 |12.600.000 |

Source count 1/new count 0 tại FIX-2 là desired idempotent replay, khác ERR-1 dừng trước write. Cùng numeric 0 mới ghi phải đọc attempt/result context và target key existence.

### 8.3. Bản Đủ

30/06 source REV đã posting 17:00, cutoff 18:00 có row nguồn 1/target 1/revenue 12,6. June billing 0 là timing difference hợp lệ.

02/07 source invoice 09:00 loaded, target có cả hai keys. June revenue vẫn 12,6; July billing 12,6, invoice-line revenue 0.

Không move REV sang July vì invoice mới về. Không giảm June revenue khi clear unbilled sang AR.

### 8.4. Bản Lỗi trước fix

ERR-1 source REV 1 nhưng target new 0, key REV absent. June target revenue 0 dù source 12,6.

ERR-2 cóinvoice 1/new 1 nhưng REV vẫn thiếu. June billing 0 giống bản Đủ không đủ chứng minh timing; missing revenue row vẫn là data completeness issue.

Nếu model target hiển thị reclass credit unbilled mà không opening recognition, có thể xuất hiện orphan/negative balance. Flag discrepancy theo actual; không invent target balance vì context chỉ chốt June revenue 0.

### 8.5. FIX-1 và FIX-2

FIX-1 backfill đúng REV key/amount/business posting date 30/06; new 1, June target revenue 12,6.

FIX-2 same key source 1/new 0, target revenue giữ 12,6. Không insert thêm REV 12,6 để new-row count “luôn bằngsource count”; làm vậy tạo June 25,2 sai.

Backfill processing date 03/07 không tự đổi revenue posting month sang July. Nếu accounting source chưa post hoặc kỳ đóng cần authorized accounting correction, đó là branch khác; đây là target data-load repair của source REV đã posted June.

### 8.6. Key semantics

Reconciliation key gồm project PS-07, WBS-10, year 2026, document vàline. Run ID, load timestamp hoặc display text không thay business key.

Nếu two copies cùng chứa exact key, chúng thuộc independent test namespaces. Không merge copies rồi dedup để che một copy thiếu hoặc sum để double values.

Giữ copy ID như test scope dimension và business key bên trong. Không include run ID trong unique business-event key nếu mục tiêu replay same event không duplicate.

### 8.7. Release gate trước báo cáo

Cần xác minh:

1. REV-06/10 tồn tại đúng key, amount 12.600.000, posting date 30/06.
2. INV-10/10 tồn tại đúng key, amount reclass 12.600.000, posting date 02/07.
3. Recognized-revenue contribution của INV-10/10=0.
4. June revenue target 12.600.000 cho copy đang phát hành.
5. No duplicate REV/INV business keys.
6. Source/target/cutoff/timezone ghi rõ.
7. WBS-20 không nằm test population.
8. FIX-2 no new rows nhưng đúng existence/value.

Chỉ kiểm total project revenue mà thiếu keys chưa đủ; một duplicate có thể bù một missing event.

## 9. Kiểm chứng trên SAP theo objects và accounts

### 9.1. Object map tối thiểu

| Business object DV-07 | Evidence cần nối |
|---|---|
| HD-07/KH-07 |Contract, customer/payer, company và currency |
| PS-07/WBS-10/20 |Project/WBS identifiers và account assignments |
| TS-10/TS-20/TS-20R |Actual time entries, approvals, history và original references |
| EX-07 |Expense postings, WBS và reimbursable classification |
| AC-06/AC-07 |Customer acceptance, scope, amount và date |
| REV-06/10 |Recognition event/journal line, account và source AC-06 |
| INV-10/INV-20 |Final billing/FI I Ds và acceptance/WBS references |
| PAY-07 |Payment, clearing và allocation references |
| CM-07 |Approved reduction, credit/FI và original invoice |
| Copy runs |Source/target keys, counts, logs và cutoffs |

Không match chỉ theo amount 12,6: acceptance, recognition, invoice và reclass cùng value nhưng khác event. Accounting keys còn cần company/fiscal year theo đối tượng.

### 9.2. Approval khác acceptance

TS approval là internal validation; AC là customer acceptance theo DV-07. Evidence tháng 6 phải chỉ ra TS-10 approved 12, TS-20 actual 8/approved 5/returned 3, AC-06 accepted WBS-10 và postponed toàn WBS-20.

Nếu tenant không có một standard object cho AC, ghi controlled reference/attachment/status workflow của lab và limitation. Không bịa một checkbox chuẩn SAP tự diễn giải mọi biên bản.

### 9.3. Recognition account set

Engine có thể dùng recognized revenue, billed revenue, revenue adjustment, accrued/unbilled, deferred hoặc clearing accounts. Map roles trước khi SUM.

Invoice credit billed revenue 12,6 cùng adjustment debit 12,6 có net July 0 nếu full chain đúng. Chọn một account riêng có thể overstate hoặc negative sai nghĩa.

Giữ đầy đủ lines, categories, signs và WBS. Không xóa dòng để làm total đẹp.

### 9.4. Project-billing worklist

Eligible/unbilled time-and-expense postings trên một app không tự đồng nghĩa recognized accounting balance theo customer-acceptance rule.

SAP Project Billing FAQ mô tả eligible unbilled postings và các updates theo scenario; phải đối chiếu với chosen process. [Billing for Projects: FAQ — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/29cf986299714386847f4d4c9bb86994/855903f8d7614ee092e6d998ff450325.html?locale=en-US).

DV-07 có 17 approved hours tháng 6 nhưng chỉ 12 accepted. Acceptance gate cần được enforced hoặc simulated có evidence, không lấy toàn worklist làm revenue.

### 9.5. WBS và customer-item mapping

Revenue/cost/recognition lines phải assigned đúng PS-07/WBS. Header project đúng nhưng revenue WBS sai vẫn fail.

Customer debit có thể aggregate nhiều source lines và không mang mọi WBS detail. Dùng billing/recognition item contributions để phân bổ, không gán full AR 12,6 cho từng WBS trong join.

### 9.6. Dates

Đọc actual work date, approval, acceptance, recognition posting, billing/FI posting, load timestamp và report cutoff riêng.

DV-07 chốt REV posted 30/06 lúc 17:00; INV posted 02/07 lúc 09:00; cutoff 18:00 Việt Nam; TS-20R approved 04/07 nhưng work 26/06; CM signed 12/07.

Không dùng load 03/07 đổi REV sang July. Không dùng work June để recognize WBS-20 trước AC-07.

### 9.7. Cost và currency scope

Main VND, bỏ thuế, không FX. Không thêm exchange differences vào balances đã cho.

Cost 20 actual hours cộng expenses thuộc June 9 triệu. Nếu tenant chỉ post cost sau approval, lab phải có supported process hoặc simulated cost ledger bảo đảm đúng fixture. Không bỏ 3 returned hours khỏi cost, không repost khi TS-20R chỉ đổi approval status.

### 9.8. Billing state

Saved invoice và posted reclassification có thể khác. Chốt trigger unbilled release của chosen method và đọc actual journals.

Trong two-copy test, source INV-10/10 đã posted reclass đúng theo context. Không thay thành failed-FI case để giải thích missing REV.

## 10. Thuật toán đối chiếu theo kỳ

### 10.1. Event ledger có nhiều measures

Mỗi row giữ business key, reference, type, posting date, WBS, amount/currency và contributions cho revenue, billing, unbilled, AR, cash, cost.

INV-10 amount 12,6 có revenue 0, billing+12,6, unbilled−12,6 và AR+12,6 trong direct model. REV-06 có revenue+12,6/unbilled+12,6, không billing/AR. Một amount field không thay các measures đó.

### 10.2. Classification của main

Đơn vị triệu:

| Event | Revenue | Net billing | Unbilled movement | AR movement | Cash | Cost |
|---|---:|---:|---:|---:|---:|---:|
| June actual hours/expenses |0 |0 |0 |0 |0 |9 |
| AC-06/REV-06 |12,6 |0 |12,6 |0 |0 |0 |
| INV-10 |0 |12,6 |−12,6 |12,6 |0 |0 |
| TS-20R |0 |0 |0 |0 |0 |0 |
| AC-07 |8 |0 |8 |0 |0 |0 |
| INV-20 |0 |8 |−8 |8 |0 |0 |
| PAY-07 |0 |0 |0 |−18,6 |18,6 |0 |
| CM-07 |−0,5 |−0,5 |0 |−0,5 |0 |0 |

Hours/expenses có thể nhiều source lines; bảng aggregate không thay line-level evidence. AC-07 và INV-20 cùng 8 không thành revenue 16.

### 10.3. Period aggregation

Flows grouped theo posting period của measure; balances roll forward opening+movements.

June revenue 12,6/billing 0; July revenue 7,5/billing 20,1. Across scope cả hai 20,1 nhưng từng kỳ khác hợp lệ.

Total project 20,1 chưa đủ: June 0/July 20,1 cũng sum đúng nhưng sai acceptance timing. Cần period checks và event keys.

### 10.4. Completeness

So source keys với target:

- Source only: missing event.
- Target only: extra/orphan hoặc scope sai.
- Key match nhưng amount/date/WBS/type sai: content mismatch.
- Duplicate key: potential duplicate economic effect.
- Row đúng nhưng report excluded: selection/measure issue.
- Pending transfer: state có log và owner.

Duplicate 12,6 có thể bù missing 12,6 trong total. Keys, counts và contents đều cần kiểm.

### 10.5. Idempotency

Same business key replay không tạo second effect. Key theo context gồm PS-07, WBS-10, year 2026, document và line; run ID không làm event mới.

Legitimate source revision cần rule/document/version riêng. FIX-2 chỉ đọc lại same key sau FIX-1, không change amount hoặc new correction version.

### 10.6. Timezone/cutoff

Cutoff 18:00 Việt Nam phải được lưu cùng timezone. Nếu storage UTC, convert theo tooling đúng một lần; không gắn nhãn Việt Nam lên timestamp chưa đổi.

REV 17:00 và INV 09:00 đều trước cutoff của ngày tương ứng. Không dùng ingestion date thay business posting date.

### 10.7. Invoice revenue 0 vẫn cần row

INV-10/10 revenue 0 nhưng billing/AR/unbilled movements khác 0. Filter chung revenue!=0 có thể làm mất invoice/reclass evidence.

Giữ event row và measure contributions. Trước report release cần chứng minh invoice contribution 0, không chỉ invoice row bị loại khỏi query.

### 10.8. Source repair khác target repair

Source REV đã posted June. FIX-1 là backfill target, không tạo revenue journal nguồn thêm.

Nếu source chưa posted, cần accounting correction với authority/period/method riêng. Không dùng data-load repair để invent source transaction; cũng không mở June hoặc journal thêm khi chỉ target thiếu row.

## 11. Runbook hai bản sao DV-07

### 11.1. Chuẩn bị

Dùng independent copies theo lab process, scope PS-07/WBS-10/year 2026. Baseline target rỗng cho exact two keys; ghi copy ID và source state.

Nếu copy đã có data, không overwrite/reset tùy ý. Dùng supported reset hoặc ghi state khác trước khi test. Bài không claim đã chạy copies trên SAP.

### 11.2. OK-1

Input REV-06/10,12.600.000, posting 30/06, event 17:00; cutoff 18:00.

Expected source 1/new 1, target key count 1, June revenue 12.600.000. June billing 0 là timing difference hợp lệ khi recognition row đã đủ.

Lưu key, amount, date, type và write result, không chỉ total.

### 11.3. OK-2

Input INV-10/10 reclass 12.600.000, posting 02/07, event 09:00; cutoff 18:00.

Expected source 1/new 1; target có cả REV và INV. June revenue giữ 12,6; July billing 12,6 và INV revenue 0. WBS-10 unbilled được giải phóng theo complete model.

Invoice row mới không replace recognition history.

### 11.4. ERR-1

Fault injection dừng trước write REV: source 1/new 0, key absent, June revenue 0.

Test fault injection có thể đạt mục tiêu tái hiện lỗi, nhưng dataset chưa đủ để release report. Phân biệt result của test với quality state của data.

### 11.5. ERR-2

Chỉ load INV: source 1/new 1; REV vẫn absent, June revenue 0.

June billing 0 giống copy Đủ chưa proof completeness. Flag missing recognition và orphan-reclass context theo actual target ledger.

Không tự tạo REV từ invoice amount. Context có source REV đúng nên backfill exact source key.

### 11.6. FIX-1

03/07 nạp bù REV đúng key/date/amount/WBS. Expected source 1/new 1, June target revenue 12,6.

Readback full row; INV vẫn có và revenue contribution 0. Processing date 03/07 khác business date 30/06.

Nếu target accounting architecture không cho kỳ cũ, recovery cần authorized process/design phù hợp; không silently chuyển revenue sang July.

### 11.7. FIX-2

Read lại same REV key. Expected source 1/new 0, key count 1, June revenue 12,6, không 25,2.

New 0 là desired result khi target existence/content đúng. Nếu actual new 1 và duplicate, dừng report release; sửa idempotency/key mapping theo supported process.

Không subtract manual 12,6 trên dashboard để che duplicated target.

### 11.8. Release và resume

Verify both keys/content/dates/signs, INV revenue 0, June 12,6, no duplicates, đúng cutoff và WBS scope. Giữ source-target diff/evidence.

Sau timeout/failure, tra last committed keys và target trước retry. Không suy write success từ run count. Không merge copies rồi sum/dedup để che copy lỗi.

## 12. Sai lệch thường gặp

### 12.1. June revenue 0/billing 0

Trong DV-07, source REV 12,6 đã posted nên target June 0 cần investigation. Không kết luận đúng chỉ vì invoice chưa tạo.

Tra key và acceptance; missing row sửa data-load layer, row có nhưng excluded sửa report selection/measure. Giữ expected June 12,6.

### 12.2. July revenue 20,1/project 32,7

Có thể INV-10 prior-recognized 12,6 bị tính thêm. Kiểm contribution, full recognition adjustments và account set.

Không xóa June revenue để project về 20,1; cách đó làm sai kỳ. Correct July incremental contribution của INV-10 về 0 theo chosen model.

### 12.3. June revenue 17,6

17 approved hours+0,6 expense đã bỏ acceptance gate của 5 giờ WBS-20. Expected June 12,6.

Sửa trigger/report classification, không sửa AC-06 để bịa acceptance. WBS-20 vẫn postponed toàn bộ.

### 12.4. July cost 1,2/project 10,2

TS-20R bị tính thêm 3 hours cost thay status update của existing time. Trace original time/cost keys.

Expected July 0/project 9. Không giảm June cost để bù duplicate July; sửa exact duplicated event/mapping.

### 12.5. Dispute giảm revenue 2 triệu

08/07 chưa có signed reduction nên WBS-20 revenue 8 vẫn giữ. CM-0712/07 mới giảm 0,5.

Impairment/write-off khác nếu được yêu cầu cần facts/authority riêng. Context giữ remaining 1,5 là AR, không âm thầm đóng.

### 12.6. Unbilled 12,6 còn sau INV

Kiểm final billing/FI/reclass, recognition clearing/period-end step, WBS, accounts, date/cutoff.

Invoice number chưa đủ chứng minh asset cleared. Main không FX, full expected chain phải giải phóng 12,6. Actual method khác cần map net effects, không generic journal bù.

### 12.7. Copy lỗi có unbilled âm

Có thể invoice-reclass về trước missing recognition opening. Flag theo actual ledger và source-target evidence.

Context chỉ chốt June target revenue 0 trước fix; không invent mọi target balance. Backfill correct source khi source đã đầy đủ, không gọi missing-data artifact là real overbilling.

### 12.8. AR 2 triệu sau CM

CM chưa posted/included hoặc cutoff trước 12/07. Tra credit source/billing/FI state và selection.

Saved credit chưa tự có FI effect. Fix/release existing credit nếu pending; không tạo credit thứ hai để total về 1,5.

### 12.9. Project closed nhưng AR 1,5

Technical status khác customer obligation. Giữ AR open độc lập như context; không auto-write-off khi project completed/settled.

### 12.10. Total đúng, keys sai

Duplicate/missing WBS events có thể bù nhau. Total 20,1 chưa thay date/WBS/reference/sign checks.

Row 12,6 posted July thay June vẫn sai timing dù project total đúng. Diagnosis phải đi từ event mapping tới aggregates.

## 13. Runbook đối chiếu toàn PS-07

### 13.1. Trước chốt tháng 6

1. Xác nhận HD-07, KH-07, VND, bỏ thuế và phương pháp SAP/mô phỏng đã chọn.
2. Đọc TS-10 12 giờ thực làm/được duyệt và TS-20 8 giờ thực làm,5 duyệt,3 trả.
3. Đọc cost postings theo ngày phát sinh và EX-07.
4. Chốt labor 8 triệu+expenses 1 triệu=cost 9 triệu tháng 6.
5. Đọc AC-06: nghiệm thu 12 giờ WBS-10 và 600.000 chi hộ; hoãn toàn WBS-20.
6. Kiểm recognition source REV-06/10 đúng 12.600.000 ngày 30/06.
7. Kiểm hóa đơn June 0, AR June 0 và khoản chưa billing 12,6.
8. Lưu cutoff/timezone, object/account/line keys và evidence.

Không đưa đề nghị 2 giờ chưa duyệt vào main. Không biến 17 giờ approved thành 17 giờ accepted.3 giờ bị trả vẫn có cost trong 8 giờ thực làm.

### 13.2. Khi INV-10 xuất hiện tháng 7

1. Tra acceptance/recognition source và WBS-10.
2. Đọc final billing/FI/reclass ngày 02/07, amount 12,6.
3. Kiểm INV-10/10 có revenue contribution 0 theo sổ minh họa và two-copy semantics.
4. Nếu engine credit billed revenue, nối adjustments/clearing để chứng minh net July 0 cho portion cũ.
5. Đọc unbilled giảm 12,6 và AR tăng 12,6 trong full model.
6. Kiểm cumulative revenue WBS-10 vẫn 12,6 và cost vẫn 5,4.
7. Lưu source→billing→FI→recognition map.

Không ghi thêm accrual July 12,6 vì invoice mới về. Không xóa June recognition để revenue đi theo invoice date khi rule DV-07 vẫn là acceptance.

### 13.3. TS-20R và AC-07/INV-20

Trace TS-20R đúng 3 giờ của TS-20: no new actual work/cost. Xác nhận 8 giờ đã approved trước AC-07 ngày 05/07.

AC-07 tạo 8 triệu revenue July; INV-20 chuyển cùng 8 triệu từ unbilled sang AR. Closing unbilled WBS-20 bằng 0, không revenue 16.

Cost WBS-20 vẫn 3,6 tháng 6, tháng 7 bằng 0. Same-day acceptance vàinvoice không làm mất nhu cầu giữ evidence của cả hai events.

### 13.4. PAY-07

Đọc payment 18,6 và allocation 12,6 hết INV-10/6 cho INV-20. Tra customer/clearing item states theo method thật.

Remaining INV-20 trước CM là 2 triệu. Cumulative revenue trước signed reduction là 20,6, unbilled 0. Tranh chấp được ghi như state/reason của receivable, không là revenue reversal.

Nếu tenant dùng partial payment hoặc residual item, ghi đúng method/states. Cùng net balance không chứng minh original invoice đã cleared.

### 13.5. CM-07 và chốt tháng 7

1. Đọc signed reduction 500.000 ngày 12/07 cho INV-20.
2. Kiểm credit/correction posting state.
3. Giảm July revenue 0,5 và AR 0,5, không giảm June WBS-10.
4. Kiểm closing AR 1,5 và unbilled 0.
5. So July revenue 7,5/billing 20,1/cash 18,6/cost 0.
6. So project revenue 20,1/cost 9/profit 11,1.
7. So WBS margins 7,2 và 3,9.
8. Kiểm không duplicate hours, cost, revenue hoặc credits.

Credit saved nhưng chưa FI là pending accounting state. Nếu report chọn posted entries, không dùng saved credit như effect đã hoàn tất; giữ commercial/accounting bridge riêng.

### 13.6. Gate phát hành báo cáo

Kiểm cả kỳ, WBS, event keys và totals. Two-copy test phải có REV và INV, June 12,6, INV revenue 0, correct copy/cutoff vàno duplicates.

Copy lỗi trước fix chưa đủ để phát hành. Không merge copies để một copy đủ bù copy thiếu. Report release trong bài là tiêu chí thực hành, không phải yêu cầu tự gửi/publish tài liệu ra ngoài.

## 14. Evidence và bản ghi thực hành

### 14.1. Evidence map

| Mã | Nội dung cần giữ |
|---|---|
| E-SCOPE |Product/release/scenario/method, currency/ledger/view/cutoff |
| E-MAP |HD-07/KH-07/PS-07/WBS và exact SAP/simulation I Ds |
| E-TIME |Actual hours, approval/returned history,TS-20R original link |
| E-COST |Labor/expenses, WBS, date, cost-document references |
| E-ACCEPT |AC-06/AC-07, customer acceptance, scope, amount, date, sequence |
| E-RECOG |Recognition journal/event, account roles, amount, date, net effects |
| E-BILL |INV-10/20 I Ds, source refs, dates, amounts, posting states |
| E-RECLASS |Unbilled decrease/AR increase hoặc full engine chain |
| E-PAY |PAY-07 amount, allocation, customer/clearing references |
| E-CREDIT |CM-07 signed authority,INV-20 link, credit/FI effects |
| E-COPY |Copy ID, source/target keys, counts, run results, cutoffs |
| E-REPORT |Population, grain, signs, period/balance rules, diff report |
| E-RESULT |Expected/actual, deviation, owner, result, limitations |

Một screenshot 12,6 không phân biệt recognition, invoice, unbilled hay AR. Evidence phải có keys/context. Dùng dữ liệu lab, không credentials hoặc customer production details ngoài phạm vi chia sẻ.

### 14.2. Execution record

~~~text
Case/copy:
Product/deployment/release:
Chosen solution/method và limitations:
Executor/role:
Currency/ledger/view/timezone/cutoff:

Project/WBS/year:
Document/line/source references:
Event type và business meaning:
Work/approval/acceptance/posting/load dates:
Quantity/Uo M:
Source amount và measure contributions:
Recognition/billing/unbilled/AR/cost account roles:
Source/target existence/count/content:
Status/log/request/run:

Expected:
Actual:
Evidence I Ds:
Result:
Cause confirmed hay hypothesis:
Owner/next action:
Report-release state:
~~~

Tách outcome của fault-injection test với quality state của dataset. ERR-1 có thể tái hiện lỗi đúng mục tiêu nhưng dataset vẫn thiếu revenue để report.

### 14.3. Defect mẫu: missing REV

~~~text
Title:
Copy Lỗi thiếu REV-06/10 dù source recognition đã posted June.

Scope:
PS-07/WBS-10/year 2026, copy Lỗi.
Cutoff 18:00 Việt Nam ngày 30/06 và 02/07.

Source:
REV-06/10:12.600.000, posted 30/06 lúc 17:00.
INV-10/10: reclass 12.600.000, posted 02/07 lúc 09:00, revenue 0.

Expected:
Cả hai keys tồn tại; June revenue 12.600.000.

Actual:
ERR-1 source 1/new 0, target REV absent.
ERR-2 invoice new 1, REV vẫn absent, June revenue 0.

Request:
Backfill exact source REV key/date/amount.
Readback rồi replay same key không insert thêm.

Acceptance:
FIX-1 new 1, June 12,6.
FIX-2 new 0, REV count 1, June 12,6.
~~~

Mẫu bám dữ kiện context, không claim đã chạy tenant. Không gọi lỗi này là “invoice đến muộn” vì source revenue đã có nhưng target thiếu.

### 14.4. Defect mẫu: double recognition

Expected June 12,6 và INV-10 July net revenue 0; project revenue 20,1. Actual invoice portion 12,6 bị đưa thêm vào recognized measure mà không có offset/clearing trong selected scope.

Evidence cần source recognition, billing/adjustment journals, account roles, periods và report filters. Impact có thể July 20,1 thay 7,5/project 32,7 thay 20,1.

Yêu cầu owner xác định lỗi posting hay report scope rồi sửa đúng layer. Không xóa June REV để ép project total.

### 14.5. Blocker mẫu: method chưa phù hợp

Tenant có project-billing worklist nhưng chưa chứng minh recognition trigger chờ customer acceptance. Default method có thể dùng cost/time event khác DV-07.

Có thể hoàn thành expected ledger, object map và evidence requirements. Actual posting test vẫn BLOCKED cho tới khi owner chọn supported gate/method hoặc approved simulation.

Không gán một standard key bất kỳ để bỏ blocker. Simulation được ghi rõ không có nghĩa native SAP automation đã được kiểm chứng.

### 14.6. Result meanings

PASS: có actual/evidence đáp ứng expected. FAIL: discrepancy confirmed. BLOCKED: thiếu prerequisite/capability/role/data. NOT RUN: chưa thực hiện/outside scope. UNKNOWN: state chưa xác minh, không đồng nghĩa no posting.

Total match nhưng missing key/wrong period không PASS. Screen không đủ quyền đọc target là giới hạn evidence, cần nêu rõ.

## 15. Ma trận kiểm chứng đề xuất

Các tests là thiết kế lab, không execution log. Giữ main, copy Đủ, copy Lỗi và extensions riêng.

| ID | Tình huống | Expected trọng tâm |
|---|---|---|
| T 01 |Scope DV-07 |Đúng HD-07/KH-07/PS-07/WBS, VND, bỏ thuế, cutoff Việt Nam |
| T 02 |June actual hours |20, không 22 |
| T 03 |June approved hours |17, không 20 |
| T 04 |June accepted/billable hours |12, không 17 |
| T 05 |TS-20 returned 3 |Cost vẫn thuộc 8 actual hours June |
| T 06 |TS-20R |Approval 3 giờ cũ, no new work/cost |
| T 07 |EX-07 |Recoverable 0,6 WBS-10/internal 0,4 WBS-20 |
| T 08 |June cost |9, total WBS 5,4/3,6 |
| T 09 |AC-06 |Revenue 12,6,WBS-20 revenue 0 |
| T 10 |June balances |Billing 0/AR 0/unbilled 12,6 |
| T 11 |Chosen method |Acceptance gate đúng hoặc simulation documented |
| T 12 |Project worklist |Approved/unbilled worklist khác recognized balance |
| T 13 |INV-10 |Billing/AR 12,6, revenue contribution 0 |
| T 14 |Engine representation |Full billed/adjustment/reclass chain net đúng |
| T 15 |WBS-10 sau INV |Cumulative revenue 12,6, unbilled 0 |
| T 16 |AC-07 sequence |Sau AC-06,8 giờ accepted July |
| T 17 |INV-20 |Reclass 8, không revenue lần hai |
| T 18 |PAY-07 allocation |12,6 cho INV-10 và 6 cho INV-20 |
| T 19 |Dispute 08/07 |AR 2 trước CM, revenue WBS-20 vẫn 8 |
| T 20 |CM-07 |July−0,5 revenue/AR, remaining AR 1,5 |
| T 21 |Period revenue |June 12,6/July 7,5 |
| T 22 |Period billing |June 0/July 20,1 net |
| T 23 |July cost |0, không 1,2 |
| T 24 |Project profit |20,1−9=11,1 |
| T 25 |WBS profits |7,2 và 3,9 |
| T 26 |Balances qua kỳ |Không cộng closing AR/unbilled giữa hai tháng |
| T 27 |Copy key |Project/WBS/year/document/line đủ context |
| T 28 |OK-1 |Source 1/new 1, June 12,6 |
| T 29 |OK-2 |Source 1/new 1, June 12,6, INV revenue 0 |
| T 30 |ERR-1 |Source 1/new 0, REV absent, June 0, report blocked |
| T 31 |ERR-2 |INV loaded nhưng REV missing, June 0 |
| T 32 |FIX-1 |Backfill REV, new 1, June 12,6 |
| T 33 |FIX-2 |Same key, new 0, count 1, June 12,6 |
| T 34 |Copies isolated |Không sum/dedup chung để che copy lỗi |
| T 35 |Copy-test WBS |Không include WBS-20 |
| T 36 |Business/load dates |REV thuộc June kể cả backfill 03/07 |
| T 37 |Invoice revenue 0 row |Không bỏ invoice evidence vì một measure 0 |
| T 38 |Source/target repair |Không journal nguồn mới khi chỉ target missing |
| T 39 |Total đúng/key sai |Fail completeness/timing dù project total đúng |
| T 40 |Report grain |Không nhân amount qua accounts/logs/items |
| T 41 |Cutoff 18:00 |Đúng timezone, source times, selection |
| T 42 |Technical status/AR |AR 1,5 độc lập trạng thái kỹ thuật project |
| T 43 |Invoice/credit FI pending |Saved khác posted effects, readback đúng layer |
| T 44 |Final release |Two keys, INV revenue 0, periods/balances/evidence đủ |

### 15.1. Negative tests

Không bịa message/error text chung cho mọi SAP release. Method/permissions/period chưa chuẩn bị có thể là BLOCKED.

T 30 đạt mục tiêu fault injection khi failure được tái hiện và flag đúng; copy dataset vẫn không đủ để phát hành. T 33 new 0 là desired replay, khác ERR-1 dù cùng newly-written count.

T 39 yêu cầu đúng periods, không chỉ project total 20,1. Những tests thay state cần fixture ownership và supported cleanup, không sửa technical statuses để reset.

### 15.2. Nhánh ngoài scope

Planning overlap 3 giờ, budget/settlement vàrepair SC-07 không cộng vào main; chưa chạy nên không claim PASS.

Milestone 12/8 triệu hoặc fixed 19 triệu là alternative contract pricing. Nếu so sánh, dùng copy riêng và chốt timing riêng; không thay T&M values của DV-07.

## 16. Bài tập tự làm

Giải trước khi đọc phần tự đối chiếu. Đơn vị triệu đồng trừ khi đề nói khác. Mỗi copy test độc lập, không cộng bản Đủ và bản Lỗi.

### A. Bốn loại giờ

Tháng 6 có TS-10 12 giờ approved; TS-20 8 giờ actual với 5 approved/3 returned; AC-06 chỉ accepted WBS-10.

Tính actual, approved, accepted và billable hours. Nếu report revenue 17,6 từ approved hours và chi hộ 0,6, lỗi nằm ở gate nào?

### B. Cost theo kỳ

Tính labor cost và total cost từng WBS từ 400.000 đồng/actual hour,EX-07 chi hộ 0,6 WBS-10 và internal 0,4 WBS-20.

TS-20R ngày 04/07 duyệt 3 giờ cũ có tạo cost mới 1,2 không? Giải thích July cost 0.

### C. June close

AC-06 accepted 12 giờ×1 triệu và chi hộ 0,6; chưa có invoice June.

Tính revenue, billing, cash, cost, profit, closing AR và accepted-unbilled. Billing 0 có chứng minh revenue 0 không?

### D. INV-10 kỳ sau

02/07 INV-10/10 chuyển 12,6 từ khoản chưa billing sang AR.

Tính movements của unbilled, AR, revenue riêng event này và cumulative revenue WBS-10. Nếu actual billing journal credit billed revenue 12,6, cần tra thêm gì trước khi kết luận duplicate recognition?

### E. AC-07 và INV-20

TS-20R hoàn tất approval của giờ cũ; ngày 05/07 khách accepted và invoice 8 giờ.

Tính July revenue trước CM, unbilled movements của hai events và closing WBS-20 unbilled sauinvoice. Có được cộng AC 8+INV 8 thành revenue 16 không?

### F. Dispute và signed reduction

PAY-07 thu 18,6:12,6 hết INV-10 và 6 cho INV-20.08/07 remaining 2 đang tranh chấp; 12/07 signed reduction 0,5.

Tính AR trước/sau CM và July revenue trước/sau CM. Dispute có tự giảm 2 triệu revenue hoặc xóa remaining 1,5 không?

### G. Period và WBS

Lập bảng revenue, billing, cash, cost, profit cho June, July, toànproject và closing AR/unbilled cuối scope.

Tính margins WBS-10/WBS-20. Vì sao không cộng June closing unbilled 12,6 với July 0 để báo project closing 12,6?

### H. Copy Đủ

OK-1 load REV ngày 30/06, source 1/new 1. OK-2 load INV ngày 02/07, source 1/new 1.

June target revenue sau mỗi run là bao nhiêu? Hai exact keys nào phải có? INV-10/10 đóng góp revenue bao nhiêu?

### I. Copy Lỗi

ERR-1 dừng trước write REV, source 1/new 0. ERR-2 chỉ load INV, source 1/new 1; June target revenue 0.

June billing 0 giống copy Đủ có đủ kết luận timing difference hợp lệ không? Nêu missing key và repair layer.

### J. FIX-1 và FIX-2

03/07 FIX-1 backfill REV, source 1/new 1; sau đó FIX-2 read lại same key, source 1/new 0.

Tính June target revenue và REV key count mong muốn. Nếu dùng Run ID trong unique event key làm FIX-2 insert thêm, June value có thể ra bao nhiêu và lỗi gì?

### K. Backfill date

Source REV đã posted 30/06 lúc 17:00; FIX-1 processing 03/07.

Có được đưa 12,6 sang July vì load date không? Có cần source journal mới 12,6 để repair target không? Phân biệt case này với source chưa từng posted.

### L. Filter revenue khác 0

Query chỉ giữ rows có revenue!=0 nên bỏ INV-10/10. REV June đúng nhưng invoice/reclass row không được kiểm.

Vì sao report-release gate chưa đủ? INV row còn những measure contributions nào dù revenue 0?

### M. Total đúng nhưng kỳ sai

Report project revenue 20,1 nhưng June 0/July 20,1. Recognition June bị đưa toàn bộ sang invoice month.

Có đạt DV-07 không? Correct period split là gì? Có được xóa June REV hoặc đổi invoice date để che mapping issue không?

### N. Copy test sai scope

Loader nạp thêm AC-07/WBS-20 và merge copy Đủ/Lỗi trước đối chiếu June WBS-10.

Vì sao total matching không thay exact-scope rules? Nêu dimensions bắt buộc của isolated test và trường nào không được dùng để tạo business event mới.

### O. Chosen SAP method

Tenant có eligible project time-and-expense worklist nhưng chưa chứng minh recognition chờ customer acceptance. Người dùng muốn chọn một standard key bất kỳ và claim native PASS.

Cần gì để solution reviewable? Nêu simulation path có thể dùng và limitations phải ghi.

### P. AR và technical completion

PS-07 technical status completed nhưng remaining INV-20 sau CM là 1,5.

Có được report AR 0 theo project status không? Cần customer/accounting evidence nào và next owner nào để theo dõi khoản còn mở?

## 17. Tự đối chiếu

| Bài | Kết quả và lập luận chính |
|---|---|
| A |Actual 20, approved 17, accepted 12, billable 12. Revenue 17,6 đã bỏ customer-acceptance gate của 5 giờ WBS-20; expected 12,6. |
| B |WBS-10 labor 4,8+expense 0,6=5,4; WBS-20 labor 3,2+expense 0,4=3,6; project 9 June. TS-20R chỉ update approval, no new work/cost; July 0. |
| C |Revenue 12,6, billing 0, cash 0, cost 9, profit 3,6, AR 0, unbilled 12,6. Billing 0 không nghĩa revenue 0. |
| D |Unbilled−12,6, AR+12,6, revenue 0; cumulative WBS-10 revenue 12,6. Tra full recognition adjustment/clearing chain, method, account roles và period. |
| E |July revenue 8 trước CM; acceptance tăng unbilled 8/invoice giảm 8, closing 0. Không double revenue 16. |
| F |AR 2 trước CM/1,5 sau CM; July revenue 8→7,5. Dispute không tự đảo acceptance/revenue hoặc write-off remaining. |
| G |June 12,6/0/0/9/3,6; July 7,5/20,1/18,6/0/7,5; project 20,1/20,1/18,6/9/11,1. Closing AR 1,5/unbilled 0. Margins 7,2 và 3,9. Balances không additive qua kỳ. |
| H |June 12,6 sau cả OK-1 và OK-2. Keys PS-07/WBS-10/2026/REV-06/10 và INV-10/10; INV revenue 0. |
| I |Không. Target thiếu REV-06/10 dù source đã posted; đây là data-load completeness issue, không chỉ invoice ở kỳ sau. |
| J |June 12,6, REV count 1; FIX-2 new 0 là đúng. Insert lại có thể đưa June 25,2 do sai business-key/idempotency design. |
| K |Không đổi business posting month vì ingestion date; không tạo source journal mới. Backfill target từsource REV đã có. Source chưa posted là accounting-repair branch riêng. |
| L |Cần verify INV key tồn tại và revenue 0. INV contributions: billing+12,6, AR+12,6, unbilled−12,6; không bỏ event vì một measure 0. |
| M |Không đạt; June 12,6/July 7,5. Giữ source dates, sửa đúng reporting/posting layer có evidence; không xóa REV hoặc đổi dates để che issue. |
| N |Copy ID,PS-07,WBS-10, year 2026, document/line, cutoff/timezone; exclude WBS-20 vàothercopy. Run ID không làm business event mới. |
| O |Chốt product/scenario/method/gate/accounts và actual net effects. Nếu chưa hỗ trợ, dùng controlled service ledger/journal simulation được phép, ghi rõ không phải native automation và limitations. |
| P |Không. AR 1,5 độc lập technical status; tra invoice/credit/payment/clearing references và owner dispute/collections theo accounting facts. |

### 17.1. Số học nguồn cần giữ

~~~text
Actual hours 20×400.000=8.000.000 labor cost.
Expenses 600.000+400.000=1.000.000.
June cost 9.000.000.

June acceptance 12×1.000.000+600.000=12.600.000.
July acceptance 8×1.000.000=8.000.000.
July reduction 500.000.
Project recognized revenue 20.100.000.

Net invoices 12.600.000+8.000.000−500.000=20.100.000.
Cash 18.600.000.
Closing AR 1.500.000.
~~~

20 actual hours không là 20 triệu recognized June. TS-20R không thêm 3 actual hours. Không net chi hộ 0,6 ra khỏi totals đã chốt.

### 17.2. Lời giải chức năng cho D

“Doanh thu 12,6 đã ghi June bởi AC-06/REV-06. INV-10 July chuyển cùng amount từ khoản chưa billing sang AR; net revenue của full invoice chain phải 0. Nếu engine có billed-revenue line, cần đọc adjustments và clearing liên quan.”

Câu trả lời giữ business meaning nhưng không claim mọi SAP invoice journal trực tiếp credit unbilled. Actual method quyết định presentation.

### 17.3. Lời giải chức năng cho I/J

“ERR-1 và FIX-2 cùng new 0 nhưng khác target state. ERR-1 thiếu REV nên thiếu June revenue; FIX-2 key đã có đúng sau FIX-1 nên không được insert thêm.”

New-row count không là completeness measure độc lập. Cần key existence, contents và attempt context.

### 17.4. Lời giải chức năng cho F/P

“Tranh chấp không đảo acceptance. CM-07 mới giảm 0,5 đã ký; 1,5 còn lại vẫn AR dù project technical complete.”

Write-off, impairment hoặc refund sau đó nếu có là authorized event mới ngoài context, không tự suy từ dispute.

## 18. Reporting và các giới hạn

### 18.1. Grain của ledgers

| Ledger | Grain cần chốt |
|---|---|
| Timesheet |Project/WBS/person/work date/original entry line/status version |
| Cost |Company/year/document/line/WBS/posting date |
| Acceptance |AC/document line/WBS/accepted quantity-value/date |
| Recognition |Event/journal line/object/account role/principle/currency |
| Billing |Billing/item/reference/WBS contribution/posting state |
| Customer |Company/customer/document/year/item/clearing relation |
| Data load |Copy ID+business key; attempt/result không thay event identity |
| Report |Measure/period/cutoff/ledger/currency/scope |

Không SUM parent 12,6 sau join recognition với nhiều journal accounts hoặc attempts. Fail/retry 3 lần vẫn là một business event nguồn.

### 18.2. Flow và balance

Revenue, billing, cash, cost, profit là movements trong kỳ. AR/unbilled là point-in-time balances; dùng opening+movements tới cutoff.

June closing 12,6 và July opening 12,6 là cùng carry-forward balance. Daily snapshots 18:00 không được cộng để tìm period revenue.

### 18.3. Controls tối thiểu

- June recognition 12,6 với source REV key 1.
- INV-10 July revenue 0 và giải phóng unbilled WBS-10 12,6.
- AC-07 July revenue 8, CM−0,5.
- June cost 9, July 0.
- Net billing 20,1−cash 18,6=closing AR 1,5.
- Closing unbilled 0.
- WBS profits 7,2+3,9=project 11,1.
- Two-copy gate đúng keys/counts/dates, không duplicate.

Total match là một lớp; classifications, account roles, dates và object references vẫn cần evidence.

### 18.4. Timing hợp lệ không che missing data

Known difference June revenue 12,6/billing 0 được giải thích bằng AC/REV và later INV. Missing REV không được dán nhãn timing để đóng issue.

Một dataset có thể vừa có legitimate timing vừa thiếu target event. Phân loại từng event; load muộn không ngầm đổi accounting period.

### 18.5. Kỳ đã khóa

Historical target backfill đúng source date khác tạo new accounting journal ở kỳ cũ. Chốt architecture và report-restatement/correction process với owner.

Không mở kỳ hoặc backdate invoice chỉ để totals match. Nếu source accounting sai, cần plan riêng; DV-07 source REV đã đúng.

### 18.6. Các cách tính giá đối chứng

Context có alternative milestone 12/8 triệu hoặc fixed 19 triệu, chi hộ 0,6 tính riêng. Pre-reduction totals tương ứng 20,6 và 19,6 trong các copies độc lập.

Không thay 19,6 cho main T&M 20,6 hoặc dùng milestone amounts quyết định recognition timing khi chưa chốt rule của alternative. Main vẫn 12 giờ+8 giờ accepted, price 1 triệu/giờ và signed reduction 0,5.

Bài không cần chạy comparison để pass scope unbilled qua kỳ. Nếu thực hành, ghi rõ copy, pricing basis và acceptance/recognition timing riêng.

### 18.7. Các variants loại trừ

Planning NV-07 overlap, budget/settlement WBS-20 và warranty SC-07 là cases độc lập. Không đưa hours, cost, revenue hoặc postings thử của chúng vào PS-07 main.

Technical settlement balance 0 không xóa AR 1,5. Budget commitments không là recognized revenue. Warranty invoice 1,2/cost 1,3 không là adjustment của PS-07.

Nêu exclusions để giữ scope; không chép toàn bộ các variants thành nhiệm vụ bổ sung trong bài này.

### 18.8. Tolerance

Fixture VND, no tax/no FX, amounts exact. Không dùng tolerance cho missing 12,6, duplicate REV, wrong WBS, wrongperiod hoặc INV contribution khác 0.

Nếu actual engine có currency rounding, dùng documented measure/currency tolerance và reconcile mapping. Không âm thầm bỏ discrepancy để status PASS.

## 19. Triage và handoff

### 19.1. Bảng triệu chứng

| Symptom | Kiểm trước | Hướng xử lý |
|---|---|---|
| June billing 0/revenue 0 |REV key,AC-06, source posting |Timing hợp lệ chỉ khi recognition đầy đủ |
| June revenue 17,6 |Approved versus accepted |Acceptance gate |
| July revenue 20,1 |INV-10 contribution/adjustments |Không duplicate prior recognition |
| Project revenue 32,7 |Double 12,6, keys/account set |Sửa exact event hoặc report layer |
| July cost 1,2 |TS-20R original time/cost refs |Không new cost cho approval update |
| Unbilled 12,6 sauinvoice |FI/reclass/engine clearing/cutoff |Đúng method net effect |
| Copy Lỗi có INV, thiếu REV |Source-target key diff |Backfill đúng REV/date/amount |
| FIX-2 insert thêm |Unique key/run-ID misuse |Chặn duplicate, sửa idempotency |
| AR 2 sau CM |Credit posting/cutoff/filter |Post/include existing CM đúng scope |
| AR 0 do technical status |Customer accounting chain |Giữ remaining 1,5 |
| Total đúng, period sai |Posting/load dates/grouping |Sửa mapping, không xóa source |
| WBS profit lệch |Cost/revenue assignment |Trace contribution từng WBS |
| Timeout |Committed keys, target result |Tra trước retry |
| Engine lines khác bảng |Method, account roles, full chain |Map net effect, không ép presentation |

### 19.2. Câu hỏi trước correction

Expected đến từ DV-07 rule và method nào? Source đã posted hay mới accepted? Target missing hay report excluded? Cùng copy, WBS, year và cutoff chưa?

Invoice amount đang được đọc như billing hay recognized contribution? Full adjustments đủ chưa? Proposed fix sửa accounting hay data layer? Readback nào chứng minh không duplicate?

Chưa biết REV target existence thì chưa đủ căn cứ tạo journal 12,6. Source đã đúng thì không đổi posting date để bù ingestion failure.

### 19.3. Handoff có thể hành động

Ghi product/method/scope; exact keys/source posting dates; copy/cutoff; expected/actual flows/balances; source-target states; confirmed cause/hypothesis; owner/fix/reprocess scope; final key/amount/date checks.

Ví dụ:“Copy Lỗi 02/07 có INV-10/10 nhưng thiếu REV-06/10.Source REV đã posted 30/06 lúc 17:00.Cần backfill target đúng key/date/amount, không journal nguồn mới.FIX-2 same key phải new 0 và June 12,6.”

Handoff này phân biệt timing với missing data và giữ recovery reviewable.

### 19.4. Thiếu capability hoặc quyền

Có thể hoàn thành expected ledger/source evidence rồi BLOCKED actual recognition/release/load action. Nêu exact role/object/readback còn thiếu.

Không dùng admin/direct-table route vượt scope. Không claim native tenant PASS từ bảng expected hoặc manual simulation.

## 20. Acceptance và kết quả bàn giao

### 20.1. Main DV-07

Đạt khi có evidence cho:

- June actual/approved/accepted hours 20/17/12.
- Cost June 9/July 0, no duplicate TS-20R.
- AC-06 recognition 12,6 June và unbilled 12,6.
- INV-10 July full-chain revenue 0, AR+12,6/unbilled−12,6.
- AC-07 revenue 8 July,INV-20 không double.
- PAY 18,6 allocation và CM 0,5 đúng scope.
- July revenue 7,5/netbilling 20,1/AR 1,5/unbilled 0.
- Project revenue 20,1/cost 9/profit 11,1, WBS profits đúng.
- Không có excluded-variant transactions trong totals.
- Chosen method/simulation và limitations rõ.

Chỉ total 20,1 hoặc invoice posted không đủ. Acceptance gate và period placement là nội dung quyết định.

### 20.2. Two-copy test

Đạt khi copy Đủ vàcopy Lỗi sau FIX có exact two keys, REV June 12,6, INV revenue 0; FIX-2 new 0/keycount 1; copy Lỗi trướcfix được flagmissing; đúng timezone/cutoff; không WBS-20 hoặc merge copies.

June billing 0 không là sole acceptance. New-row count không là sole success/failure measure.

### 20.3. Final handoff

Bàn giao object/method map; main event ledger; revenue/billing/unbilled/AR/cost bridges; period/WBS results; two-copy keys/counts/logs; tests actual results; limitations/blockers; owners/next actions và evidence index.

Người khác phải trace được 12,6 từ AC-06 qua REV đến INV và AR mà không đếm revenue hai lần. Họ cũng phải giải thích được 5 approved hours WBS-20 chưa tạo revenue June và 3 returned hours vẫn có cost June.

### 20.4. Năng lực sau bài

Timing difference hợp lệ được chứng minh bằng recognition đúng kỳ và later billing không tạo revenue thêm. Missing data được chứng minh bằng source-target key/content difference.

Giữ event identity, posting date, object scope và measure meaning giúp chọn đúng repair layer, bảo toàn cả reported revenue và receivable history.

## 21. Nguồn tham khảo

PRACTICE_CONTEXT DV-07 là nguồn chính cho hours, dates, amounts vàrules. Các nguồn dưới đây hỗ trợ SAP solution context:

1. [Event-Based Revenue Recognition — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/89d896ca9cd64318b1667df5ec00e4b2/7fd9ad1108b94403a2871cf348d4b891.html?locale=en-US): scenarios, account-assignment objects và recognition adjustments.
2. [Revenue Recognition Methods for Service Order Items — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f63dd39a28bb4b90adbf9e608aff58ea/fc384c0a893e4f06a6c1b69cde2b1c2c.html?locale=en-US&q=revenue+recognition&state=PRODUCTION&version=2025.002): method-specific billing, recognition và period-end behavior.
3. [Billing for Projects: FAQ — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/29cf986299714386847f4d4c9bb86994/855903f8d7614ee092e6d998ff450325.html?locale=en-US): project-billing eligibility/updates, khác acceptance rule của fixture.
4. [Event-Based Revenue Recognition – Service Documents — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f63dd39a28bb4b90adbf9e608aff58ea/94a67aec39d04d6296aca4a72afbc6fb.html?locale=en-US): recognition analysis và individual postings theo accounting principles.

Chọn đúng product/deployment/release và method. Không lấy Oil&Gas accrual flow, old ERP transaction hoặc service-contract periodic method làm recipe cho PS-07 khi capability không phù hợp.

Các bảng expected/tests là thiết kế học tập, chưa là tenant results. Actual execution phải có readback/evidence; manual simulation phải được gọi rõ là simulation.
