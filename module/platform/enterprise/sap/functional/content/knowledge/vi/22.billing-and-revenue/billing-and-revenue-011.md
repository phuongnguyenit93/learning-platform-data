# Xác định sự kiện ghi nhận doanh thu theo loại hợp đồng, phương pháp và phạm vi giải pháp được kích hoạt

## 1. Mục tiêu và phạm vi

Để xác định một sự kiện ghi nhận doanh thu, người làm SAP Functional phải trả lời đồng thời ba câu hỏi: hợp đồng quy định điều kiện gì, phương pháp đang áp dụng tính giá trị như thế nào, và giải pháp thực tế đã được cấu hình để xử lý sự kiện nào. Chỉ biết tên hợp đồng hoặc nhìn thấy một billing document chưa đủ để kết luận doanh thu thuộc kỳ nào.

Bài thuộc chương **Billing và doanh thu**, tập trung vào cách xác định, ánh xạ và kiểm chứng sự kiện doanh thu. Bài dùng **DV-07 · Dự án dịch vụ qua hai kỳ**, ngữ cảnh **du-an-dich-vu**, để thử các điều kiện biên: đã thực làm nhưng chưa duyệt, đã duyệt nhưng chưa nghiệm thu, nghiệm thu trước hóa đơn, phê duyệt lại giờ cũ, tranh chấp sau nghiệm thu, giảm giá và dữ liệu ghi nhận tới đích bị thiếu.

Sau bài học, người học có thể:

- Phân biệt sự kiện kinh doanh, sự kiện nguồn, điều kiện ghi nhận, phép tính và thời điểm posting.
- Lập ma trận hợp đồng–đối tượng–phương pháp–sự kiện–bằng chứng.
- Kiểm tra recognition key, fulfillment type/event type và phạm vi tích hợp khi giải pháp có hỗ trợ.
- Xác định những sự kiện không được tạo doanh thu trong một tình huống cụ thể.
- Phân biệt dữ liệu được nhận, giá trị được tính và bút toán đã post.
- Đề xuất mô phỏng có kiểm soát nếu hệ thống không có chức năng tương ứng.
- Kiểm chứng kết quả DV-07 mà không ghi trùng, đổi kỳ hoặc cộng các bản sao độc lập.

Quy tắc doanh thu của DV-07 là quy ước học tập: doanh thu khi khách nghiệm thu, chi phí theo tháng phát sinh và không vốn hóa. Đây không phải chính sách kế toán bắt buộc của mọi hợp đồng hoặc mọi sản phẩm SAP. Các bút toán trong bài là mô hình kinh tế để giải thích kết quả; tên tài khoản, loại chứng từ, ledger và phương pháp cụ thể phải được xác định trong môi trường thực. Hợp đồng HD-07 bằng VND và **bỏ qua thuế** đúng dữ kiện.

## 2. “Sự kiện ghi nhận doanh thu” gồm nhiều lớp

### 2.1. Từ sự kiện thật đến bút toán

| Lớp | Câu hỏi | Ví dụ trong DV-07 |
| --- | --- | --- |
| Sự kiện kinh doanh | Điều gì đã xảy ra giữa các bên? | Khách nghiệm thu 12 giờ và chi hộ tại AC-06 |
| Chứng cứ | Ai xác nhận, xác nhận phần nào và ngày nào? | Biên bản AC-06 ngày 30/06 |
| Sự kiện nguồn | Dữ liệu nào được tạo/gửi để biểu diễn sự kiện? | Dòng nguồn tham chiếu AC-06, rồi REV-06/10 |
| Điều kiện phương pháp | Dữ liệu này có đủ điều kiện để được tính không? | Giờ đã duyệt và đã nghiệm thu |
| Phép tính | Giá trị doanh thu hợp lệ là bao nhiêu? | 12 × 1 triệu + 0,6 triệu = 12,6 triệu |
| Recognition result | Giá trị được xác định cho kỳ/đối tượng nào? | WBS-10, tháng 6/2026 |
| Posting | Journal entry nào đã ghi vào sổ? | REV-06/10 có ngày hạch toán 30/06 theo ca |
| Báo cáo đích | Báo cáo đã có đủ và đúng dữ liệu chưa? | Bản đủ nhận dòng, bản lỗi có thể thiếu |

Một dấu “accepted” ở tầng truyền tin không chứng minh tất cả các lớp sau đã hoàn tất. Một kết quả recognition trong engine cũng cần được phân biệt với giá trị đã post vào G/L nếu giải pháp có bước posting riêng.

### 2.2. Trigger và điều kiện đủ khác nhau

**Trigger** là sự kiện khiến hệ thống kiểm tra hoặc tính lại. **Điều kiện đủ** quyết định tại thời điểm đó có được ghi nhận và ghi bao nhiêu.

Ví dụ, ghi nhận giờ có thể kích hoạt tính lại trong một phương pháp dự án. Nhưng nếu quy tắc của DV-07 yêu cầu khách nghiệm thu, việc ghi giờ chưa đủ để tạo doanh thu. Ngược lại, AC-06 có thể đủ về nghiệp vụ nhưng nếu không có cơ chế ánh xạ tới giải pháp thì hệ thống chưa tự tạo bút toán.

Khi mô tả cấu hình, cần viết cả hai:

~~~text
Sự kiện kích hoạt:
Điều kiện đủ để tạo/điều chỉnh doanh thu:
Giá trị đầu vào và cách tính:
Đối tượng và kỳ nhận kết quả:
Cách tạo bút toán:
~~~

Không dùng câu “time confirmation là event” để bỏ qua câu hỏi giờ nào được coi là billable hoặc đã hoàn thành theo hợp đồng.

### 2.3. Event không luôn có nghĩa một bút toán mới

Một cập nhật có thể:

- Tạo doanh thu mới.
- Tính lại giá trị lũy kế rồi chỉ post phần chênh.
- Chuyển số dư giữa khoản chưa hóa đơn và phải thu.
- Thay đổi giá giao dịch hoặc giảm khoản đã ghi nhận.
- Cập nhật trạng thái nhưng không tạo giá trị.
- Được nhận nhưng không liên quan tới phương pháp/đối tượng đang xử lý.
- Được đọc lại cùng khóa và không tạo dòng mới.

Trong DV-07, INV-10 tạo hóa đơn/phải thu nhưng doanh thu mới ròng bằng 0. TS-20R chỉ duyệt ba giờ cũ, không thêm chi phí. FIX-2 đọc lại dữ liệu đã có, không tạo thêm recognition.

## 3. Bắt đầu bằng điều kiện hợp đồng

### 3.1. Ma trận đặc tả trước cấu hình

| Nội dung | Cần xác định | Câu trả lời của DV-07 |
| --- | --- | --- |
| Đối tượng hợp đồng | Hàng/dịch vụ, phạm vi, đối tác | HD-07/KH-07, PS-07 |
| Đơn vị thực hiện | Giờ, sản phẩm, kỳ dịch vụ hoặc mốc | Giờ tư vấn/triển khai và chi hộ được duyệt |
| Điều kiện được tính phí | Phần nào có quyền yêu cầu thanh toán? | Giờ được duyệt và khách nghiệm thu |
| Điều kiện doanh thu của bài | Sự kiện nào tạo giá trị trong kỳ? | Khách nghiệm thu |
| Giá và phân bổ | Theo đơn vị, giá cố định hay giá phân bổ? | 1.000.000 VND/giờ; chi hộ thu đúng giá |
| Điều kiện phụ thuộc | Có phải hoàn tất phần trước không? | WBS-20 nghiệm thu sau WBS-10 |
| Chi phí | Theo thực làm, được duyệt hay được thu? | Mỗi giờ thực làm 400.000; chi phí tháng phát sinh |
| Giảm giá/thay đổi | Khi nào được điều chỉnh? | Khi hai bên ký giảm giá |
| Tranh chấp | Có tự đảo phần đã nghiệm thu không? | Không |
| Billing/payment | Tạo doanh thu hay chỉ tạo nghĩa vụ/thu tiền? | Tách theo lịch và ngữ nghĩa riêng |

Trong triển khai thật, chủ chính sách và chủ hợp đồng phải xác định cách kế toán phù hợp; functional ánh xạ và kiểm thử cách hệ thống thực hiện. Không chọn phương pháp trước rồi diễn giải lại hợp đồng để khớp phương pháp.

### 3.2. Loại giá không tự xác định sự kiện

| Hình thức thương mại | Thông tin nó cung cấp | Thông tin vẫn phải xác định |
| --- | --- | --- |
| Tính theo giờ/tài nguyên | Cách định giá phần được tính phí | Giờ nào đủ điều kiện, sự kiện xác nhận nào |
| Giá cố định | Giá trị thỏa thuận cho phạm vi | Cách đo tiến độ/hoàn thành, phân bổ và điều chỉnh |
| Theo mốc thanh toán | Lịch hoặc điều kiện billing từng mốc | Mốc đó có phải điều kiện recognition không |
| Dịch vụ định kỳ | Khoảng thời gian cung cấp dịch vụ | Kỳ phân bổ và sự kiện bắt đầu/kết thúc/ngừng |
| Thu theo sử dụng | Cơ sở lượng tiêu dùng | Nguồn usage hợp lệ, chốt lượng và phương pháp |
| Bán hàng hóa | Giá bán và hàng cần chuyển | Điều kiện giao/hoàn thành, giải pháp và event hỗ trợ |

“T&M” không có nghĩa mọi giờ khai đều thành doanh thu. “Fixed price” không có nghĩa luôn đợi hóa đơn cuối. “Milestone billing” không có nghĩa số tiền invoice từng mốc luôn bằng revenue của kỳ. Các kết luận phải có phương pháp và cấu hình đi kèm.

### 3.3. Tránh lẫn tên hợp đồng kinh doanh với mã hệ thống

HD-07 là mã hợp đồng của tình huống. Nó không tự xác định contract type, item category hoặc recognition key trong SAP. PS-07 và WBS-10 là đối tượng nghiệp vụ của bài; không tự suy chúng là customer project theo một scope cụ thể hay mỗi WBS là một POB.

Hồ sơ cần ánh xạ riêng:

~~~text
Hợp đồng HD-07
→ sales/service/project object thực tế
→ billing element hoặc item
→ đối tượng recognition
→ phương pháp/key hiệu lực
→ event và luồng dữ liệu
~~~

Nếu thiếu ánh xạ, chỉ có thể kết luận về mô hình học tập, chưa thể kết luận hệ thống đã tự động xử lý đúng.

## 4. Phương pháp quy định cách biến sự kiện thành giá trị

### 4.1. Các họ phương pháp cần phân biệt

| Họ phương pháp | Cơ sở tính thường gặp | Sự kiện/điều kiện phải kiểm tra | Điểm dễ nhầm |
| --- | --- | --- | --- |
| Theo phần được hoàn thành/ nghiệm thu | Lượng hoặc giá trị đã đáp ứng điều kiện | Chứng cứ hoàn thành hợp lệ | Dùng duyệt nội bộ thay khách nghiệm thu |
| Theo tài nguyên đủ điều kiện | Giờ/chi phí billable và pricing | Confirmation, chi phí, trạng thái billability | Mọi actual cost đều được thu/ghi revenue |
| POC theo chi phí | Actual/EAC và doanh thu dự kiến theo phương pháp | Actual, plan/EAC, revaluation/closing | Có actual là có đủ dữ liệu POC |
| POC theo lượng | Actual quantity/planned quantity | Lượng nguồn hợp lệ và kế hoạch | Dùng giờ làm khi hợp đồng yêu cầu nghiệm thu |
| Theo thời gian | Thời gian đã cung cấp trong thời hạn | Ngày bắt đầu/kết thúc, lịch kỳ | Ngày invoice luôn là ngày revenue |
| Completed contract theo phương pháp sản phẩm | Trạng thái hoàn thành và quy tắc nhận diện | Đúng completion/final billing/closing của scope | Một checkbox kỹ thuật luôn đủ |
| Theo invoice nếu phương pháp quy định | Giá trị invoice và allocation | Invoice được chấp nhận và quan hệ hợp đồng | Áp cho mọi hợp đồng vì billing có tiền |

Bảng là khung đặt câu hỏi, không phải cấu hình mặc định. Những gì được hỗ trợ phải xác minh theo giải pháp/release.

### 4.2. Dữ liệu lũy kế và phần chênh

Một phương pháp có thể xác định giá trị được ghi nhận lũy kế:

~~~text
Doanh thu điều chỉnh kỳ này
= Doanh thu lũy kế theo kết quả phương pháp mới
− Doanh thu lũy kế đã ghi trước đó có hiệu lực
~~~

Nếu đầu vào là lũy kế 12 giờ rồi lần cập nhật sau vẫn 12 giờ, không cộng thêm 12 giờ chỉ vì nhận thêm message. Nếu giao diện truyền delta, cần đọc đúng delta và khóa của nó. Hợp đồng dữ liệu phải nói rõ loại nào.

DV-07 dùng các sự kiện có ngữ nghĩa được nêu: AC-06 là phần WBS-10, AC-07 là phần WBS-20; TS-20R không phải delta giờ mới. Phép thử REV/INV giữ khóa chứng từ-dòng để tránh cùng một sự kiện bị ghi lại.

### 4.3. Chi phí và doanh thu có thể có quy tắc khác nhau

DV-07 yêu cầu chi phí theo tháng phát sinh, không vốn hóa. Vì vậy, một phương pháp mặc định hoãn cả chi phí và doanh thu tới completion có thể không đáp ứng ca, dù nó là phương pháp hợp lệ trong sản phẩm cho một scenario khác.

Kiểm thử cần đọc cả cost treatment. Không chỉ làm revenue tháng 6 đúng 12,6 rồi chấp nhận engine đã hoãn 3,6 triệu cost WBS-20 trái dữ kiện.

### 4.4. Planned value không phải sự kiện thực tế

BG-07 dự kiến 20 giờ. Đề nghị thêm 2 giờ chưa duyệt không nằm trong bảng giờ. Các số này không tự là actual fulfillment, actual cost hoặc doanh thu.

Trong bản sao lập kế hoạch, NV-07 có 8 giờ trống nhưng được xếp 8 giờ cho PS-07 và 3 giờ cho PS-08. Phải giải quyết 3 giờ trùng trước chốt kế hoạch; không biến xung đột lịch thành thêm 3 giờ thực làm hoặc revenue PS-07. Phép thử lịch và sổ actual là hai phạm vi riêng.

## 5. Kiểm tra phạm vi giải pháp được kích hoạt

### 5.1. “Có chức năng” chưa có nghĩa “đang xử lý đối tượng này”

Cần kiểm tra chuỗi bằng chứng:

1. Sản phẩm/edition/release nào đang chạy?
2. Scope nghiệp vụ nào đã được triển khai và có quyền sử dụng?
3. Đối tượng hiện tại có thuộc scope đó không?
4. Điều kiện derivation hoặc relevance nào chọn phương pháp?
5. Phương pháp hiệu lực theo company code/accounting principle là gì?
6. Nguồn tài khoản, lượng hoặc plan nào được tính?
7. Sự kiện nào phát dữ liệu và kênh nào chuyển nó?
8. Sự kiện đã được xử lý hay bị loại/bỏ qua?
9. Giá trị đã tính và giá trị đã post có khớp không?
10. Báo cáo đang đọc đúng ledger/kỳ/đối tượng không?

Một tile app có thể nhìn thấy không đủ chứng minh HD-07 được tích hợp. Một recognition key tồn tại trong Customizing không đủ chứng minh nó được chọn cho billing element của PS-07.

### 5.2. Billing và FI thông thường

Billing tạo chứng từ yêu cầu thanh toán theo nguồn và copy control. Posting sang FI tạo journal entry khi điều kiện đáp ứng. Nếu không có recognition riêng, bút toán revenue theo invoice có thể là hành vi của luồng được thiết kế; nhưng không được áp hành vi này để thay quy tắc nghiệm thu của DV-07.

Trong phạm vi SAP mô tả, posting billing thành công có trạng thái và journal entry tương ứng. [SAP Help — Posting Billing Documents to Financial Accounting](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/b170b6535fe6b74ce10000000a174cb4.html)

Nếu DV-07 cần revenue trước invoice, phải có accrual/recognition và cơ chế invoice adjustment phù hợp hoặc mô phỏng được nêu rõ. Không gọi khoảng chờ tới invoice là “đúng SAP” để bỏ revenue tháng 6 của bài.

### 5.3. Event-Based Revenue Recognition cho dự án

Trong Professional Services, SAP cung cấp các phương pháp theo loại billing element như Time and Expenses, Fixed Price và Periodic Services, được chọn qua recognition key. Một số key có cách tính theo tài nguyên, POC hoặc completion khác nhau. [SAP Learning — Explaining Revenue Recognition Methods](https://learning.sap.com/courses/exploring-sales-intercompany-processes-in-sap-s-4hana-cloud-public-edition-professional-services/explaining-revenue-recognition-methods_c6dca6c7-0ef8-4eec-b07e-4844136a08e0)

Đối với dự án dùng EBRR, ghi nhận:

- Billing element/item thực tế và nguồn của nó.
- Recognition key được derive cho đúng tổ hợp dữ liệu.
- Có replacement key theo accounting principle không.
- Method và assignment rule hiệu lực.
- Source accounts/plan sources và cách xử lý billable amount.
- Các tài khoản accrued/deferred/adjustment.
- Sự kiện nào thật sự tạo recognition.
- Các bước period-end/revaluation cần làm.

SAP Learning mô tả derivation key dự án theo company code, contract type và material trong scope Public Edition tương ứng; đồng thời assignment rule, source và accounting principle ảnh hưởng cách xử lý. [SAP Learning — Configuration for Event Based Revenue Recognition](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition-professional-services/configuration-for-event-based-revenue-recognition_db4c31ff-0c8d-48af-ab38-be78e49b7498)

Đừng dùng “SPTM là mặc định” như đáp án cuối. Cần chứng minh 5 giờ WBS-20 đã duyệt nhưng chưa nghiệm thu không trở thành revenue tháng 6 trái DV-07. Nếu dữ liệu billable/nguồn event không diễn tả được điều kiện đó, phải xác định khoảng trống thiết kế.

### 5.4. RAR: loại fulfillment và event type

Trong Revenue Accounting and Reporting, performance obligation có thể được thực hiện theo event-based, time-based hoặc các cách được hỗ trợ. Với event-based fulfillment, event type cùng thuộc tính quantity/value quy định cách sự kiện tác động. [SAP Help — Event-Based Fulfillment](https://help.sap.com/docs/SAP_REVENUE_ACCOUNTING_AND_REPORTING/1020692d4e45458e8ecf5dc35bc37b88/184f0453043e6177e10000000a44538d.html?version=1.3+FP07)

Cần kiểm tra:

| Thuộc tính | Câu hỏi xác minh |
| --- | --- |
| Contract/POB mapping | HD-07 và các phần dịch vụ được mô hình hóa ra sao? |
| Fulfillment type | Theo event, thời gian, POC hoặc kiểu nào có hiệu lực? |
| Event type | Sự kiện nguồn có khớp loại POB đang đợi không? |
| Quantity/value semantics | Nhận lượng, giá trị, tỷ lệ hay dữ liệu lũy kế/delta? |
| Allocation | Giá trị phân bổ dùng tính revenue là gì? |
| Invoice integration | INV và CM được nhận theo luồng nào? |
| Posting | Cần run nào, trạng thái nào chứng minh đã post? |
| Reversal/change | Điều chỉnh, đảo hoặc thay đổi hợp đồng được kiểm soát thế nào? |

Một event được gửi vào RAR không tự đủ để POB nhận fulfillment. Tài liệu SAP nêu trường hợp event type của fulfillment RAI không khớp POB có thể bị bỏ qua kèm warning trong phạm vi release được mô tả. [SAP Help — Ignore Fulfillment Revenue Accounting Items](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f5d3e1005efd4e86acf9a65abf428082/68fbccacfa7747319922c394bdcf30e8.html?locale=en-US&q=FO8J&state=PRODUCTION&version=2022.000)

Vì vậy, “message đã tới” và “fulfillment đã được áp” là hai mốc cần kiểm chứng riêng.

### 5.5. Khi cần xác nhận của khách

SAP mô tả manual fulfillment trong RAR cho các tình huống cần xác nhận của khách; accountant nhập phần fulfillment theo cấu hình thích hợp. Đây là khả năng sản phẩm trong scope của nguồn, không phải chứng nhận HD-07 đã dùng đúng chức năng đó. [SAP Help — Manual Fulfillment](https://help.sap.com/docs/SAP_REVENUE_ACCOUNTING_AND_REPORTING/de5c3a7ada6e41d482ce9ecdbd93aba1/05560453043e6177e10000000a44538d.html?version=1.3.3)

Nếu chọn hướng này để thực hành DV-07, cần:

- Thiết kế POB và cách nhập lượng/giá trị có thể kiểm chứng.
- Gắn AC-06/AC-07 như chứng cứ phê duyệt.
- Phân quyền người nhập và người kiểm soát.
- Ngăn ghi lặp cùng biên bản.
- Kiểm tra dependency của WBS-20 sau WBS-10 theo thiết kế.
- Xác định posting run và đối chiếu G/L.
- Giữ invoice event riêng, không coi nhập fulfillment đã tạo AR.

Nếu cần tự động hóa AC thành fulfillment event, kiểm tra adapter và cơ chế mở rộng được hỗ trợ. Nguồn SAP mô tả customer-defined fulfillment event trong một số release, với yêu cầu sender tạo fulfillment RAI đúng event type. Chỉ cấu hình tên event chưa tạo ra dữ liệu. [SAP Help — Fulfillment by Customer-Specific Event Type](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e296651f454c4284ade361292c633d69/f152e1ef0bf64aeda3eb27c28305e78b.html?locale=en-US&state=PRODUCTION&version=2023.001)

### 5.6. Universal Revenue Recognition và cơ chế kết hợp

SAP có phạm vi Universal Revenue Recognition cho customer project, kết hợp EBRR và Contract-Based Revenue Recognition với billing element được biểu diễn trong revenue contract/POB theo thiết kế. [SAP Help — Universal Revenue Recognition for Customer Projects](https://help.sap.com/docs/SAP_S4HANA_CLOUD/89d896ca9cd64318b1667df5ec00e4b2/ff5d981154a1486ea554686564dfe32b.html?locale=en-US)

Không bật nhiều engine để cùng ghi revenue cho một sự kiện mà chưa xác định vai trò. Hệ thống kết hợp được hỗ trợ có quy tắc phối hợp riêng; nó không giống việc một bảng mô phỏng tự ghi thêm vào kết quả EBRR.

Kiểm tra scope/release thực có, phạm vi accounting principle và cơ chế loại hoặc chuyển xử lý để tránh chồng lấn. Không copy một key hoặc chỉ dẫn tắt recognition từ scenario khác sang DV-07 mà chưa chứng minh quan hệ.

## 6. Cây quyết định chọn sự kiện

~~~mermaid
flowchart TD
    A["Xác định hợp đồng và đối tượng"] --> B["Chốt điều kiện được ghi nhận"]
    B --> C["Chọn phương pháp và cơ sở giá trị"]
    C --> D{"Giải pháp đang triển khai hỗ trợ đúng điều kiện?"}
    D -->|Có| E["Xác minh key/method/event mapping và nguồn"]
    D -->|Chưa đủ bằng chứng| F["Lập khoảng trống, thiết kế kiểm thử hoặc mô phỏng"]
    E --> G["Thử event được nhận và event phải bị giữ"]
    F --> G
    G --> H["Kiểm tra kết quả tính, posting, kỳ và adjustment"]
    H --> I["Đối chiếu invoice, AR, cash và chi phí riêng"]
    I --> J["Kết luận phạm vi đã chứng minh"]
~~~

### 6.1. Những câu trả lời bắt buộc

Một quyết định sự kiện đạt yêu cầu có thể được ghi như sau:

~~~text
Hợp đồng và điều kiện:
Đối tượng nhận recognition:
Phương pháp tính và giá trị cơ sở:
Giải pháp/release/scope:
Key hoặc fulfillment method/type hiệu lực:
Sự kiện nguồn đủ điều kiện:
Sự kiện nguồn chưa đủ điều kiện:
Ngày hiệu lực và quy tắc kỳ:
Cách xử lý invoice đã/ chưa recognition:
Cách xử lý giảm giá, đảo và đọc lại:
Bằng chứng event đã áp và journal entry đã post:
Giới hạn hoặc bước mô phỏng:
~~~

Không bỏ trống “chưa đủ điều kiện”. Kịch bản âm thường phát hiện việc engine nhận doanh thu quá sớm: duyệt giờ nhưng chưa nghiệm thu, claim chưa ký hoặc invoice chỉ chuyển số dư.

### 6.2. Ca kiểm tra đối nghịch

Để kiểm chứng một rule, cần ít nhất một sự kiện nên được chấp nhận và một sự kiện gần giống phải được giữ:

| Rule DV-07 | Event được chấp nhận | Event gần giống không được thay thế |
| --- | --- | --- |
| Nghiệm thu tạo revenue | AC-06 | TS-10 đã duyệt nhưng chưa có AC tương ứng |
| Nghiệm thu WBS-20 sau WBS-10 | AC-07 ngày 05/07 | 5 giờ TS-20 đã duyệt cuối tháng 6 |
| Giảm giá có thỏa thuận | CM-07 | Tranh chấp sau PAY-07 |
| Chi phí theo actual work | TS-20 8 giờ | TS-20R duyệt lại ba giờ cũ |
| Invoice kỳ sau không ghi trùng | INV-10 chuyển chưa invoice sang AR | Ghi Có revenue 12,6 lần nữa mà không adjustment |
| Nạp bù đúng sự kiện thiếu | FIX-1 của REV-06/10 | Đổi ngữ nghĩa INV-10 để che thiếu REV |

Nếu chỉ chạy AC-06 đúng một lần và thấy 12,6 triệu, chưa đủ chứng minh rule không nhận sớm từ TS hoặc không ghi trùng từ INV.

## 7. DV-07: lập danh mục sự kiện trước khi tính

### 7.1. Dữ kiện cần dùng

HD-07 của KH-07 dùng VND, không xét thuế. PS-07 gồm WBS-10 tư vấn và WBS-20 triển khai. BG-07 dự kiến 20 giờ; chỉ giờ được duyệt và khách nghiệm thu mới được tính phí, giá 1.000.000 VND/giờ. Chi phí nội bộ 400.000 VND/giờ thực làm. Chi hộ được khách duyệt thu lại đúng giá.

Lịch liên quan:

| Ngày năm 2026 | Chứng từ | Nội dung |
| --- | --- | --- |
| 25/06 | TS-10 | 12 giờ WBS-10, duyệt đủ |
| 26/06 | TS-20 | 8 giờ WBS-20, duyệt 5 và trả lại 3 do thiếu biên bản |
| 28/06 | EX-07 | Chi hộ WBS-10 600.000 thu lại; nội bộ WBS-20 400.000 tự chịu |
| 30/06 | AC-06 | Nghiệm thu 12 giờ WBS-10 và 600.000 chi hộ, hoãn toàn WBS-20 |
| 02/07 | INV-10 | Hóa đơn cho AC-06 |
| 04/07 | TS-20R | Duyệt đúng 3 giờ cũ, không thêm giờ/chi phí |
| 05/07 | AC-07 và INV-20 | Nghiệm thu và invoice 8 giờ WBS-20 |
| 08/07 | PAY-07 | Trả 18.600.000, hết INV-10 và 6.000.000 INV-20 |
| 12/07 | CM-07 | Hai bên duyệt giảm 500.000 cho INV-20 |

Tháng chốt theo giờ Việt Nam. Chỉ CM-07 mới điều chỉnh giá trị revenue trong tình huống giảm giá; tranh chấp không tự đảo nghiệm thu.

### 7.2. Ma trận quyết định event của ca

| Sự kiện | Có tạo revenue mới không? | Giá trị/ảnh hưởng | Căn cứ |
| --- | --- | --- | --- |
| TS-10 | Chưa, nếu chỉ xét bước ghi/duyệt giờ | Có actual labor cost 4,8 triệu tháng 6 | Còn cần nghiệm thu theo rule |
| TS-20 | Không tạo revenue tháng 6 | Actual labor cost 3,2 triệu | WBS-20 hoãn nghiệm thu |
| EX-07 | Chưa tự tạo revenue lúc ghi chi phí | Cost 0,6 WBS-10 và 0,4 WBS-20 | Chỉ phần chi hộ được AC-06 duyệt thu |
| AC-06 | Có | Revenue 12,6 triệu WBS-10 tháng 6 | Đủ điều kiện giờ/chi hộ được nghiệm thu |
| INV-10 | Không tạo revenue mới ròng | Chuyển 12,6 triệu chưa invoice sang AR | Revenue đã theo AC-06 |
| TS-20R | Không | Chỉ cập nhật duyệt ba giờ cũ | Không thêm actual work/cost |
| AC-07 | Có | Revenue 8 triệu WBS-20 tháng 7 | Đủ 8 giờ được duyệt và nghiệm thu |
| INV-20 | Không tạo thêm ngoài phần AC-07 | Invoice/AR 8 triệu | Cùng phần dịch vụ đã nhận revenue |
| PAY-07 | Không | Cash và giảm AR 18,6 triệu | Sự kiện thanh toán |
| Tranh chấp còn 2 triệu sau trả | Không tự giảm | AR vẫn 2 triệu trước CM | Chưa ký giảm giá |
| CM-07 | Có điều chỉnh giảm | Revenue và AR giảm 0,5 triệu tháng 7 | Thỏa thuận hai bên |
| Phần còn chưa trả sau CM | Không tự giảm thêm | AR 1,5 triệu | Vẫn là nghĩa vụ phải thu |

“Không tạo revenue mới” không có nghĩa event không được xử lý. INV, PAY và TS-20R vẫn có vai trò quan trọng trong sổ và kiểm soát. Đừng loại chúng khỏi dữ liệu chỉ vì contribution doanh thu bằng 0.

### 7.3. Điều kiện nghiệm thu của từng WBS

WBS-10 có đủ 12 giờ duyệt và được AC-06 nghiệm thu ngày 30/06. WBS-20 có 8 giờ thực làm, nhưng cuối tháng 6 chỉ 5 giờ duyệt và không giờ nào được AC-06 nghiệm thu.

Sau TS-20R ngày 04/07, WBS-20 đã đủ 8 giờ duyệt nhưng event revenue vẫn chờ AC-07 ngày 05/07. Điều kiện WBS-20 sau WBS-10 cũng được đáp ứng theo lịch AC-06 trước AC-07.

Nếu hệ thống không có dependency chuẩn tương ứng, mô phỏng cần bước kiểm soát đối chiếu ngày và chứng cứ, hoặc thiết kế chức năng phù hợp. Không ghi “dependency đã cấu hình” chỉ vì lịch mẫu đang đúng.

## 8. Phương pháp mô phỏng được chọn cho DV-07

### 8.1. Quyết định áp dụng trong bài

Bài chọn **sổ sự kiện dịch vụ có kiểm soát** để người học giải được ca mà không giả định EBRR/RAR đã được kích hoạt. Sổ liên kết HD-07/KH-07/PS-07, WBS, năm, chứng từ và dòng.

Phương pháp được nêu rõ:

- Chi phí từ actual TS và EX theo tháng phát sinh.
- Revenue từ AC thỏa điều kiện.
- Khoản đã nghiệm thu chưa invoice được ghi trước billing khi cần.
- INV chuyển số dư tương ứng sang AR.
- PAY giảm AR theo phân bổ.
- CM đã ký điều chỉnh revenue/AR đúng kỳ.
- Mỗi sự kiện giữ khóa, ngày nghiệp vụ, posting date và timestamp nạp riêng.
- Nhận lại cùng khóa/nội dung không tạo doanh thu lần hai.
- Nếu thực hành SAP, dùng cơ chế hỗ trợ thực có rồi lưu bằng chứng cấu hình và posting.

Đây là mô phỏng logic, chưa phải xác nhận cấu hình hoặc chạy thật SAP. Nó cũng không thay việc đánh giá chính sách kế toán của một hợp đồng thật.

### 8.2. Cấu trúc một bản ghi event

~~~text
contract_id
customer_id
project_id
wbs_id
fiscal_year
source_document
source_line
event_kind
business_date
posting_date
source_timestamp
ingestion_timestamp
quantity_and_unit
recognized_revenue_delta
billed_amount_delta
cash_applied_delta
cost_delta
unbilled_balance_delta
receivable_balance_delta
approval_or_acceptance_reference
correction_or_reversal_reference
replica_id
processing_result
~~~

Đây là schema khái niệm, không phải tên field chuẩn của SAP. Khi giao diện thực tế dùng cumulative amount, phải có quy tắc chuyển đổi rõ; không tự gán nó vào field delta.

### 8.3. Quy tắc quyết định trong mô phỏng

~~~text
Nếu event là actual time/cost:
    ghi cost ở ngày phát sinh phù hợp dữ kiện
    không tự ghi revenue nếu chưa có AC hợp lệ

Nếu event là AC:
    kiểm tra giờ đã được duyệt, khách nghiệm thu và điều kiện WBS
    tính phần được nghiệm thu theo giá đã chốt
    ghi revenue và khoản chưa invoice của đúng phần

Nếu event là INV:
    lập nghĩa vụ hóa đơn và AR
    chuyển phần revenue đã ghi trước đó
    revenue mới ròng của phần đã recognition = 0

Nếu event là PAY:
    ghi tiền và phân bổ AR
    không tạo revenue

Nếu event là giảm giá đã ký:
    ghi giảm revenue/AR theo đúng phần và kỳ
    giữ lịch sử nghiệm thu, trừ khi có sự kiện đảo riêng được phê duyệt

Nếu đọc lại cùng khóa khớp:
    không tạo thêm tác động
~~~

Bài không dùng một nút “đã duyệt” cho mọi loại chứng cứ. Approval nội bộ, acceptance của khách và approval giảm giá là ba loại sự kiện riêng.

### 8.4. Tương ứng khi chọn RAR manual fulfillment

Nếu môi trường có RAR phù hợp và chọn manual fulfillment cho điều kiện xác nhận khách, thiết kế thực hành cần giữ:

- Contract/POB và cách lượng/giá trị được mô hình hóa.
- Event/manual input tham chiếu đúng AC.
- Phần hoàn thành đúng ngày và đúng đối tượng.
- Quan hệ giá phân bổ đã được chốt, không tự đồng nhất mọi WBS với POB.
- Invoice/credit event riêng.
- Posting run và đối chiếu G/L.
- Kiểm soát không nhập hai lần cùng AC.

Phương án này là một hướng triển khai để đánh giá, không phải chỉ dẫn rằng nhập 12 giờ vào bất kỳ POB nào cũng tạo 12 triệu. Nếu allocation hoặc effective quantity khác, phép tính engine có thể khác; phải xác minh mapping với giá trị DV-07 yêu cầu.

### 8.5. Tương ứng khi đánh giá EBRR

Với EBRR, bài không chỉ định một key chắc chắn đáp ứng nghiệm thu-driven. Người học phải chứng minh:

1. Key/method hiệu lực đúng phạm vi dự án.
2. Dữ liệu nguồn được phép tính chỉ gồm phần đạt điều kiện.
3. TS-20 chưa nghiệm thu không tạo revenue tháng 6.
4. TS-20R không tạo giờ/cost mới.
5. AC hoặc bước kiểm soát tương ứng được thể hiện bằng cơ chế hỗ trợ.
6. Billing/adjustment giữ INV-10 revenue ròng bằng 0.
7. Cost 9 triệu vẫn ở tháng 6, không bị hoãn trái ca.
8. Closing và báo cáo cuối kỳ hoàn tất.

Nếu không đạt, báo khoảng trống cụ thể và giữ mô phỏng đúng dữ kiện. Không nhận một key “gần giống” để bỏ điều kiện khách nghiệm thu.

## 9. Tính giá trị từ các event đã được chọn

### 9.1. Tháng 6

~~~text
Giờ thực làm = 12 + 8 = 20 giờ
Giờ duyệt = 12 + 5 = 17 giờ
Giờ khách nghiệm thu = 12 giờ

Revenue theo AC-06
= 12 × 1.000.000 + 600.000
= 12.600.000 VND

Cost WBS-10
= 12 × 400.000 + 600.000
= 5.400.000 VND

Cost WBS-20
= 8 × 400.000 + 400.000
= 3.600.000 VND

Tổng cost = 9.000.000 VND
Lãi gộp = 12.600.000 − 9.000.000 = 3.600.000 VND
~~~

Chưa có invoice hoặc payment tháng 6. Theo mô hình, khoản đã nghiệm thu chưa invoice là 12,6 triệu và AR bằng 0. Doanh thu không bằng invoice là kết quả đúng của event đã chọn.

### 9.2. Tháng 7

~~~text
Revenue mới AC-07 = 8 × 1.000.000 = 8.000.000
Revenue điều chỉnh CM-07 = −500.000
Revenue thuần tháng 7 = 7.500.000 VND

Invoice thuần
= INV-10 12.600.000 + INV-20 8.000.000 − CM-07 500.000
= 20.100.000 VND

Cash applied = 18.600.000 VND
AR cuối = 20.100.000 − 18.600.000 = 1.500.000 VND
Cost mới tháng 7 = 0
Lãi gộp tháng 7 = 7.500.000 VND
Khoản chưa invoice cuối = 0
~~~

PAY-07 trả hết 12,6 triệu của INV-10 và 6 triệu INV-20. Trước CM còn 2 triệu; sau CM còn 1,5 triệu. Không có event được phê duyệt để giảm tiếp phần này.

### 9.3. Kết quả theo kỳ

Đơn vị triệu VND. Revenue và invoice thuần đã trừ giảm giá đúng kỳ.

| Kỳ | Doanh thu | Hóa đơn thuần | Thu tiền | Chi phí | Lãi gộp | Phải thu cuối kỳ | Đã nghiệm thu chưa invoice |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Tháng 6 | 12,6 | 0 | 0 | 9 | 3,6 | 0 | 12,6 |
| Tháng 7 | 7,5 | 20,1 | 18,6 | 0 | 7,5 | 1,5 | 0 |
| Cả dự án | 20,1 | 20,1 | 18,6 | 9 | 11,1 | 1,5 | 0 |

Không cộng hai số dư cuối kỳ. Dòng cả dự án dùng số dư cuối tháng 7, không cộng 12,6 của tháng 6 với 0 tháng 7.

### 9.4. Kết quả theo WBS

| Đối tượng | Revenue thuần | Cost | Lãi gộp |
| --- | ---: | ---: | ---: |
| WBS-10 | 12,6 | 5,4 | 7,2 |
| WBS-20 | 7,5 | 3,6 | 3,9 |
| PS-07 | 20,1 | 9 | 11,1 |

Khoản 600.000 chi hộ được thu lại có cả revenue và cost theo quy ước bài nên không tạo lãi riêng. Khoản 400.000 WBS-20 tự chịu chỉ có cost, không được đưa vào revenue. CM-07 thuộc WBS-20, không giảm WBS-10.

## 10. Kiểm chứng bút toán của event, không chỉ tổng tiền

### 10.1. Mô hình kinh tế trực tiếp

~~~text
30/06 — AC-06:
Nợ Khoản đã nghiệm thu chưa hóa đơn:12.600.000
    Có Doanh thu WBS-10:            12.600.000

02/07 — INV-10:
Nợ Phải thu KH-07:                  12.600.000
    Có Khoản chưa hóa đơn:          12.600.000

05/07 — AC-07:
Nợ Khoản đã nghiệm thu chưa hóa đơn: 8.000.000
    Có Doanh thu WBS-20:             8.000.000

05/07 — INV-20:
Nợ Phải thu KH-07:                   8.000.000
    Có Khoản chưa hóa đơn:           8.000.000

08/07 — PAY-07:
Nợ Tiền nhận:                      18.600.000
    Có Phải thu KH-07:              18.600.000

12/07 — CM-07:
Nợ Giảm doanh thu WBS-20:              500.000
    Có Phải thu KH-07:                 500.000
~~~

Tên khoản chưa hóa đơn là nhãn mô phỏng theo dữ kiện, không khẳng định mọi SAP account có cùng phân loại. Chi phí tháng 6 được ghi từ các nguồn phù hợp, với tổng 9 triệu và chi tiết WBS đã nêu; không bịa toàn bộ đối ứng là cash.

### 10.2. Nếu hệ thống dùng billing và adjustment

Một phương án khác có invoice chuẩn ghi Có billed revenue rồi có adjustment bù revenue và xử lý accrued/deferred theo engine. Khi đó phải đọc kết quả **ròng** của toàn chuỗi, cùng closing theo thiết kế.

Ví dụ kinh tế cho INV-10:

~~~text
Billing:
Nợ AR 12,6 / Có Billed revenue 12,6

Adjustment của phương án được thiết kế:
Nợ Billed revenue 12,6 / Có khoản chưa hóa đơn 12,6

Ảnh hưởng ròng:
Nợ AR 12,6 / Có khoản chưa hóa đơn 12,6
Revenue mới ròng = 0
~~~

Đây là cách giải thích thay thế, không phải một bộ dòng cần cộng thêm vào mô hình trực tiếp. Nếu ghi cả chuyển trực tiếp và toàn chuỗi này, sẽ chuyển số dư hai lần.

Một engine có thể dùng nhiều tài khoản accrued/deferred/adjustment và netting khác ví dụ. Hãy đối chiếu tổng tác động theo hợp đồng, kỳ và nguồn trước khi kết luận. Không yêu cầu tất cả hệ thống phải tạo đúng một dòng Có khoản chưa hóa đơn từ invoice.

### 10.3. Tổng đúng có thể che event sai

Nếu bỏ REV tháng 6 và lấy invoice thuần tháng 7 làm revenue, toàn dự án vẫn có thể là 20,1 triệu, nhưng tháng 6 revenue thành 0 và tháng 7 thành 20,1. Phân kỳ và margin sai dù tổng lifetime bằng đáp án.

Nếu giữ REV tháng 6 rồi lại nhận đủ invoice tháng 7 không adjustment:

~~~text
Revenue sai = 12,6 + 12,6 + 8 − 0,5 = 32,7 triệu
Revenue đúng = 20,1 triệu
Ghi trùng = 12,6 triệu của INV-10
~~~

Nếu tổng dự án đúng nhưng WBS-10/WBS-20 bị đảo tham chiếu, margin từng WBS vẫn sai. Kiểm tra event, ngày, đối tượng và contribution, không chỉ một tổng.

## 11. So sánh phương pháp bằng chính những trường hợp không trùng mốc

### 11.1. Vì sao một số tổng cuối dự án chưa đủ chọn phương pháp?

Đến cuối dự án, cả invoice thuần và revenue thuần của DV-07 đều là 20,1 triệu. Nếu chỉ kiểm tổng lifetime, một phương pháp theo invoice sai kỳ có thể trông giống phương pháp theo nghiệm thu.

Muốn phân biệt, dùng các mốc có dữ liệu khác nhau:

| Mốc | Điều kiện DV-07 | Kết quả nhận diện cần thấy |
| --- | --- | --- |
| Sau TS-20 cuối tháng 6 | 20 giờ làm, 17 duyệt, 12 nghiệm thu | Revenue công chỉ 12 triệu |
| Sau AC-06, trước INV-10 | Có nghiệm thu 12,6 nhưng chưa invoice | Có revenue và khoản chưa invoice, AR 0 |
| Sau TS-20R, trước AC-07 | Duyệt đủ giờ nhưng còn chờ khách | Không thêm revenue/cost mới từ TS-20R |
| Sau INV-10 | Invoice kỳ sau cho phần đã nhận | Revenue mới ròng 0 |
| Sau PAY-07, trước CM | Còn tranh chấp 2 triệu | Không tự giảm revenue |
| Sau CM-07 | Có giảm giá được ký 0,5 | Revenue tháng 7 và AR giảm đúng 0,5 |

Các mốc này giúp kiểm tra phương pháp theo bản chất dữ kiện, thay vì chỉ theo tên key.

### 11.2. Không đủ dữ liệu để tự tính một POC thay thế

BG-07 có 20 giờ dự kiến nhưng chưa nêu đầy đủ EAC, plan cost source, giá phân bổ và quy tắc phương pháp POC thực tế của một giải pháp. Không tự chọn actual cost 9 chia một số kế hoạch tự bịa để tính revenue.

Ngay cả phép 20/20 = 100% theo giờ làm cũng không đáp ứng điều kiện nghiệm thu của DV-07: WBS-20 bị hoãn tại 30/06. Số phần trăm dựa actual hours và số phần trăm phần được nghiệm thu là hai chỉ tiêu khác nhau.

### 11.3. Completed contract cần đúng completion của scope

Nếu một phương pháp yêu cầu hoàn tất toàn hợp đồng mới nhận revenue, việc AC-06 chỉ nghiệm thu WBS-10 có thể chưa đáp ứng điều kiện đó. Vì vậy, không thể áp nó mà vẫn mặc định giữ revenue 12,6 triệu tháng 6.

Ngược lại, nếu thiết kế có các nghĩa vụ riêng đủ điều kiện nhận từng phần, cần mô hình hóa rõ và chứng minh. Không dùng hai WBS như bằng chứng tự động cho hai nghĩa vụ độc lập; cách phân tách là quyết định thiết kế và chính sách.

### 11.4. Đối chứng hình thức thương mại của DV-07

Đối chứng chỉ xét **tiền công trước giảm giá**, chi hộ 0,6 triệu tính riêng như nhau:

| Phương án | Tiền công trước giảm | Chi hộ | Tổng trước giảm |
| --- | ---: | ---: | ---: |
| Theo giờ: 20 × 1 triệu | 20 | 0,6 | 20,6 triệu VND |
| Theo hai mốc 12 và 8 triệu | 20 | 0,6 | 20,6 triệu VND |
| Trọn gói | 19 | 0,6 | 19,6 triệu VND |

Các phương án độc lập không được cộng vào ca chính. Không tự chia 19 triệu theo tỷ lệ 12/8 để tạo revenue WBS/tháng nếu chưa có quy tắc phân bổ. Cùng tổng tiền công 20 triệu của hai hình thức đầu không chứng minh mọi method/event của chúng phải giống nhau.

## 12. Event tới đích không có nghĩa doanh thu đã đầy đủ

### 12.1. Phép thử hai bản sao chỉ dùng WBS-10

DV-07 cung cấp hai bản sao sổ dịch vụ: **Đủ** và **Lỗi**. Khóa đối chiếu gồm:

~~~text
PS-07 + WBS-10 + năm 2026 + chứng từ + dòng
~~~

Hai dòng nguồn được cố định:

| Khóa chứng từ/dòng | Sự kiện nguồn | Thời điểm nguồn theo giờ Việt Nam | Posting date | Tác động recognition |
| --- | --- | --- | --- | --- |
| REV-06/10 | Theo AC-06 | 17:00 ngày 30/06 | 30/06/2026 | Revenue tháng 6 +12.600.000 |
| INV-10/10 | Chuyển chưa invoice sang AR | 09:00 ngày 02/07 | 02/07/2026 | Revenue mới 0; chuyển 12.600.000 |

Mỗi lượt quan sát chốt lúc 18:00 giờ Việt Nam. Không đưa WBS-20 hoặc bản sao khác vào tập thử, không thay posting date bằng ingestion date.

### 12.2. Bảng kết quả lượt

| Bản sao | Lượt/ngày | Hành động | Dòng nguồn | Dòng ghi mới | Revenue tháng 6 tại đích |
| --- | --- | --- | ---: | ---: | ---: |
| Đủ | OK-1, 30/06 | Nạp REV-06/10 | 1 | 1 | 12.600.000 |
| Đủ | OK-2, 02/07 | Nạp INV-10/10 | 1 | 1 | 12.600.000 |
| Lỗi | ERR-1, 30/06 | Dừng trước khi ghi REV-06/10 | 1 | 0 | 0 |
| Lỗi | ERR-2, 02/07 | Chỉ nạp INV-10/10 | 1 | 1 | 0 |
| Lỗi | FIX-1, 03/07 | Nạp bù REV-06/10 | 1 | 1 | 12.600.000 |
| Lỗi | FIX-2, 03/07 | Đọc lại cùng khóa sau FIX-1 | 1 | 0 | 12.600.000 |

Cột revenue là trạng thái của báo cáo tại lượt, không phải sáu khoản doanh thu để cộng. Không cộng 12,6 của OK-1 với 12,6 của OK-2; không cộng bản đủ và bản lỗi.

### 12.3. Xác định đúng nguyên nhân theo tầng

**Bản đủ:** revenue tháng 6 12,6 và invoice tháng 6 0. Điều kiện nghiệm thu đã xảy ra và dữ liệu đã về đúng. Đây là khác kỳ hợp lệ giữa AC và invoice.

**Bản lỗi sau ERR-2:** invoice tháng 7 đã có nhưng REV tháng 6 thiếu, revenue tháng 6 tại đích 0. Điều kiện nghiệp vụ không thiếu; dữ liệu recognition thiếu. Không gọi đây chỉ là chênh kỳ.

**Sau FIX-1:** giữ REV-06/10 12,6 triệu với posting date 30/06, timestamp nạp bù ngày 03/07. Revenue tháng 6 tại bản lỗi về 12,6.

**Sau FIX-2:** dòng ghi mới 0 vì khóa đã có và khớp; không phải thiếu event. Revenue giữ 12,6 và không tạo trùng.

### 12.4. Kiểm tra bắt buộc trước phát hành

~~~text
Có đúng REV-06/10 ở PS-07/WBS-10/năm 2026?
REV có amount 12.600.000 và posting date 30/06?
Có đúng INV-10/10?
INV có doanh thu mới ròng 0?
INV chuyển đúng 12.600.000 chưa invoice sang AR?
Không có WBS-20 hoặc bản sao khác trong tập thử?
Không có khóa trùng hoặc khóa khác đối tượng dùng thay?
Báo cáo chốt đúng 18:00 giờ Việt Nam?
~~~

Cả hai bản có invoice tháng 6 bằng 0, nên chỉ đối chiếu invoice không phát hiện lỗi. Cần kiểm tra đủ hai loại sự kiện có tác động khác nhau.

### 12.5. Phân biệt ba lý do “new row = 0”

| Lý do | Bằng chứng cần đọc | Cách xử lý |
| --- | --- | --- |
| Lỗi trước ghi, như ERR-1 | Khóa còn thiếu, log dừng | Sửa nguyên nhân và bù đúng dòng |
| Đọc lại dữ liệu đã có, như FIX-2 | Khóa tồn tại, nội dung khớp | Không ghi thêm, xác nhận đã đầy đủ |
| Event không phù hợp rule/đối tượng | Có log loại/skipped, type/condition không khớp | Kiểm tra mapping/phương pháp, không chỉ retry |

Không biến mọi trường hợp new row 0 thành lỗi kết nối hoặc mọi warning thành thành công nghiệp vụ. Đọc nội dung và kết quả cuối.

### 12.6. Nạp bù khác sửa chính sách

FIX-1 bù dòng đã có ở nguồn; không đổi điều kiện nghiệm thu, amount hoặc ngày nguồn. Nếu một rule tính revenue sai, chỉ nạp lại cùng dữ liệu không tự sửa rule.

Trong môi trường thật, nếu kỳ nguồn đã đóng, cách điều chỉnh cần theo quy trình và thẩm quyền. Sổ mô phỏng giữ ngày nguồn để kiểm thử tính đầy đủ; bài không cho phép tự mở kỳ hoặc backdate trên SAP production.

## 13. Từ recognition result đến posting và báo cáo

### 13.1. RAR có bước posting cần kiểm tra

SAP mô tả fulfillment được theo dõi theo POB và revenue được xử lý trong revenue posting job theo quy trình, thường ở kỳ. Vì vậy, cần phân biệt trạng thái fulfillment, kết quả tính và bút toán G/L. [SAP Help — Fulfillment of Performance Obligations](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f63dd39a28bb4b90adbf9e608aff58ea/49c13dabf0814dddb9c986af9e85557a.html)

Nếu AC đã ánh xạ đúng fulfillment nhưng job post lỗi, nguyên nhân nằm sau mốc nhận event. Không tạo AC thứ hai để thử ép revenue; hãy kiểm tra log và posting đúng đối tượng.

### 13.2. EBRR vẫn cần kiểm soát đóng kỳ

SAP nêu một số thay đổi không có source document, như plan data, không tạo recognition real-time ngay; period-end run cập nhật và hoàn chỉnh kết quả theo scope. [SAP Help — Event-Based Revenue Recognition](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f63dd39a28bb4b90adbf9e608aff58ea/7fd9ad1108b94403a2871cf348d4b891.html)

“Event-based” không cho phép bỏ qua closing cần thiết của giải pháp. Tuy nhiên, cũng không được tự thêm một job bất kỳ mà chưa biết phương pháp có cần không. Ghi checklist theo hệ thống thực tế.

### 13.3. Cách đối chiếu nhiều lớp

| Lớp | Bằng chứng |
| --- | --- |
| Hợp đồng/chấp thuận | Điều kiện và AC/CM có thẩm quyền |
| Nguồn thực hiện | TS/EX, duyệt và ngày phát sinh |
| Event tích hợp | Khóa, event type, lượng/giá trị, timestamp |
| Đối tượng recognition | Key/method/POB và kết quả nhận sự kiện |
| Calculation | Cơ sở giá, allocation/plan nếu áp dụng và delta tính |
| Posting | Journal entry, company code/năm, ledger, ngày và tài khoản |
| Báo cáo | Kỳ, WBS, bản sao, currency và mốc chốt đúng |

Revenue Schedule/Revenue Explanation trong phạm vi CBRR có thể trình bày recognized, posted, fulfillment và chi tiết chứng từ để giải thích kết quả. Chọn công cụ tương ứng với sản phẩm thực có. [SAP Help — Verification and Explanations](https://help.sap.com/docs/SAP_S4HANA_CLOUD/89d896ca9cd64318b1667df5ec00e4b2/cbc1b43d78464e48ad8b14e0887ba1e0.html)

Một báo cáo có chỉ tiêu “revenue” cần định nghĩa nó là billed revenue, recognized revenue, posted recognized revenue hay một tổng ròng sau adjustment. Không dùng cùng nhãn cho các số ở các tầng khác nhau rồi yêu cầu chúng luôn bằng nhau.

### 13.4. Những cân đối phù hợp DV-07

Trong ca không có billing trước nghiệm thu hoặc liability khác:

~~~text
Revenue kỳ
= Invoice thuần kỳ + Unbilled cuối − Unbilled đầu

AR cuối
= AR đầu + Invoice thuần − Cash applied

Gross profit
= Revenue thuần − Cost
~~~

Tháng 7: revenue = 20,1 + 0 − 12,6 = 7,5; AR = 0 + 20,1 − 18,6 = 1,5 triệu. Invoice thuần đã trừ CM, nên không trừ 0,5 lần nữa. Khi dữ kiện có loại số dư khác, phải bổ sung cầu nối phù hợp, không áp công thức giản lược này cho mọi hợp đồng.

## 14. Chẩn đoán sai sự kiện và sai phạm vi

| Triệu chứng | Giả thuyết cần kiểm tra | Bằng chứng quyết định |
| --- | --- | --- |
| Revenue trước khách nghiệm thu | Nguồn confirmation được tính không đúng điều kiện DV-07 | Key/method hiệu lực và dòng nguồn đã tính |
| Đã AC nhưng chưa có recognition result | Event chưa phát, mapping sai hoặc điều kiện đối tượng không đạt | AC, message, type và processing log |
| Event tới nhưng fulfillment không tăng | Type không khớp, duplicate hoặc bị loại | POB, event type, khóa và warning |
| Result đúng nhưng G/L thiếu | Posting job/chuyển kế toán chưa hoàn tất | Run log, journal entry và posting status |
| Revenue tháng 7 tăng thêm 12,6 | Invoice không được bù adjustment hoặc report thiếu adjustment | Chuỗi REV/INV/adjustment |
| Thêm cost từ TS-20R | Approval event bị biến thành actual time mới | Tham chiếu TS-20 gốc và unique key |
| Revenue tự giảm khi tranh chấp | Dispute status bị dùng như price reduction event | Quyết định ký giảm và rule mapping |
| CM giảm sai WBS | Contract/item/POB reference không đúng | CM-07 → INV-20 → WBS-20 |
| Tháng 6 revenue 0 ở đích | Thiếu REV hay rule theo invoice sai? | Nguồn REV, khóa đích, định nghĩa report |
| Tổng dự án đúng nhưng kỳ sai | Dùng ingestion/invoice date thay event/posting date | Dòng sự kiện và các field ngày |
| Hai engine cùng nhận một event | Phạm vi ownership chồng lấn | Cấu hình relevance, journal entries và nguồn |
| Đổi key không đổi result | Key không hiệu lực cho object, chưa revaluate hoặc dữ liệu khác | Derived/replacement key thực tế, lịch sử và run |
| New row 0 | Đã có, lỗi trước ghi hay skipped? | Key, nội dung, log và kết quả cuối |
| Margin bị dời theo invoice | Cost treatment không đúng quy tắc ca | Cost posting tháng 6, adjustment/deferral nếu có |
| Bản đủ và bản lỗi cộng chung | Sai phạm vi bản sao | Replica ID và filter báo cáo |

### 14.1. Thứ tự điều tra

1. Chốt sự kiện kinh doanh và chứng cứ thật.
2. Chốt quy tắc hợp đồng được áp dụng.
3. Xác định đối tượng và phương pháp hiệu lực.
4. Đọc dữ liệu nguồn và ngữ nghĩa amount/quantity.
5. Kiểm tra event đã tới và được áp hay chưa.
6. Kiểm tra calculation và phần chênh cần post.
7. Kiểm tra journal entry/closing.
8. Kiểm tra report filters và định nghĩa chỉ tiêu.
9. Sửa đúng tầng có lỗi rồi xử lý lại theo chức năng được hỗ trợ.
10. Đọc lại kết quả, kiểm tra không nhận sớm hoặc ghi trùng.

Đừng sửa chính sách ở bước 2 chỉ để che lỗi dữ liệu ở bước 5. Đừng tạo event mới ở bước 4 khi lỗi thực tế là posting chưa hoàn tất ở bước 7.

### 14.2. Không thay đổi key như cách sửa tạm mọi chênh lệch

Key có thể ảnh hưởng nhiều đối tượng và các kỳ. Trước khi thay, xác định phạm vi dùng chung, quy tắc đối với dữ liệu đã post, yêu cầu revaluation và cách giữ lịch sử. Một kết quả 12,6 triệu sau thay không chứng minh an toàn nếu các object khác đã đổi cost treatment hoặc kỳ revenue.

Nếu nguyên nhân là thiếu một REV tại đích, giải pháp là bù đúng dòng theo quy trình, không chọn một key ghi invoice thành revenue để “khớp tổng”.

### 14.3. Giữ các nhánh thử độc lập

Biến thể ngân sách/settlement của WBS-20 và hồ sơ bảo hành SC-07 không cộng vào cost 9 triệu của PS-07. Các giao dịch thử trong bản sao không được làm tăng revenue/cost actual của ca chính.

Nếu dùng SC-07 để học thêm, approvals phát hành lệnh, ký nhận hiện trường và billing là các mốc cần đánh giá theo phương pháp của chính hồ sơ đó. Không tự kế thừa rule revenue của HD-07 chỉ vì cùng KH-07. Bài này không lập sổ SC-07.

## 15. Hồ sơ quyết định và nghiệm thu sự kiện

### 15.1. Mẫu quyết định sự kiện cho DV-07

~~~text
Phạm vi: HD-07/KH-07, PS-07, WBS-10 và WBS-20, VND, không thuế.
Quy tắc: revenue khi khách nghiệm thu; cost tháng phát sinh, không vốn hóa.
Phương pháp bài học: sổ sự kiện mô phỏng có kiểm soát.
Giải pháp SAP nếu áp dụng: phải nêu sản phẩm/release/scope và bằng chứng cấu hình.
Recognition events: AC-06, AC-07; CM-07 giảm giá trị đúng phần.
Không tạo revenue mới: TS, EX khi chưa AC; TS-20R; INV cho phần đã nhận; PAY; tranh chấp chưa ký.
Recognition amount: 12,6 triệu tháng 6; 8 triệu tháng 7 trước CM; CM −0,5.
Invoice treatment: INV-10 chuyển 12,6 sang AR, revenue mới ròng 0.
Cost treatment: 9 triệu tháng 6, không thêm cost TS-20R tháng 7.
Dữ liệu/khóa: hợp đồng/dự án/WBS/năm/chứng từ/dòng và ngày nguồn.
Kiểm tra cuối: revenue 20,1; cost 9; margin 11,1; AR 1,5; unbilled 0.
~~~

Mẫu là kết quả thiết kế của mô phỏng. Để đổi thành biên bản triển khai SAP, phải bổ sung key/method, mapping, object, run và journal entry thực tế; không chỉ thay tên dòng “giải pháp”.

### 15.2. Bằng chứng cấu hình cần lưu

| Hướng áp dụng | Bằng chứng cốt lõi |
| --- | --- |
| EBRR dự án | Object/billing element, derived/replacement key, method, source/usage, account rule, closing |
| RAR event-based/manual | Contract/POB, fulfillment/event type, quantity/value semantics, allocation, event/entry log, posting |
| Customer-defined event | Release/scope hỗ trợ, nguồn phát event, mapping và RAI hợp lệ, lỗi/duplicate handling |
| Cơ chế combined | Ranh giới mỗi engine, scope/accounting principle, chứng từ phối hợp và chống trùng |
| Accrual/mô phỏng kiểm soát | Quy tắc, chứng cứ, sổ event, phê duyệt, reconciliation và giới hạn automation |

Không cần chép toàn bộ cấu hình vào một phiếu lỗi. Lưu đủ thông tin để người khác tái hiện đúng đường xử lý và xác minh kết luận.

### 15.3. Phân công trách nhiệm

| Vai trò | Quyết định/xác nhận |
| --- | --- |
| Chủ hợp đồng/kế toán chính sách | Điều kiện recognition, phương pháp được chấp thuận và thay đổi giá |
| Quản lý dự án/dịch vụ | TS, WBS, actual cost và chứng cứ nghiệm thu |
| Billing functional | Invoice/CM, tham chiếu và giá trị đủ điều kiện |
| Revenue functional/accountant | Object, key/method, fulfillment và posting/revaluation |
| FI/CO | Tài khoản, ledger, kỳ, journal entry và cost treatment |
| FI-AR | Phân bổ PAY-07, clearing và AR còn mở |
| Tích hợp | Event type, business key, thứ tự, bù dữ liệu và chống trùng |
| Chủ báo cáo | Chỉ tiêu recognized/billed/posted, kỳ, bản sao và mốc chốt |

Không để nhóm tích hợp tự quyết định tranh chấp có làm giảm revenue. Cũng không để chủ hợp đồng coi message “đã gửi” là bằng chứng G/L đã được post.

## 16. Ma trận kiểm thử

Đây là thiết kế kiểm thử; bài không xác nhận đã chạy các chức năng SAP trên hệ thống.

| Mã | Điều kiện/hành động | Kết quả cần chứng minh |
| --- | --- | --- |
| T01 | Xác định HD-07 và scope thực có | Có hồ sơ contract/object/method/event, không chỉ tên app |
| T02 | TS-10 trước AC | Cost theo actual; không nhận revenue sớm trái rule |
| T03 | TS-20 8 giờ, duyệt 5, hoãn nghiệm thu | Cost 3,2 triệu; revenue WBS-20 tháng 6 bằng 0 |
| T04 | EX-07 có hai loại chi | Cost 0,6/0,4 đúng WBS; chỉ 0,6 được AC cho thu |
| T05 | AC-06 | Revenue/unbilled 12,6 triệu tháng 6 |
| T06 | INV-10 | AR +12,6; unbilled giảm tương ứng; revenue mới ròng 0 |
| T07 | TS-20R | Không tăng giờ thực làm hoặc cost |
| T08 | AC-07 và INV-20 | Revenue mới 8, không 16 triệu; giữ hai chứng cứ |
| T09 | PAY-07 | Cash/AR 18,6, không revenue mới |
| T10 | Tranh chấp sau trả trước CM | Không tự đảo AC hoặc giảm revenue 2 triệu |
| T11 | CM-07 | Revenue/AR giảm 0,5 đúng WBS-20/tháng 7 |
| T12 | Kết quả theo kỳ | Khớp bảng DV-07 và cost không bị dời tháng |
| T13 | Kết quả theo WBS | Margin 7,2 và 3,9; không chuyển giảm giá sang WBS-10 |
| T14 | Đọc lại AC hoặc invoice cùng khóa | Không tạo doanh thu/AR trùng |
| T15 | Event type không khớp khi dùng RAR | Log/skipped được phát hiện; không coi chỉ nhận là áp thành công |
| T16 | Fulfillment có nhưng posting chưa hoàn tất | Phân biệt result với posted revenue và xử lý đúng bước |
| T17 | Hai bản sao OK/ERR | Phát hiện thiếu REV dù invoice đã tới |
| T18 | FIX-1/FIX-2 | Bù đúng ngày/khóa, sau đọc lại revenue tháng 6 vẫn 12,6 |
| T19 | Method mặc định không đáp ứng nghiệm thu/cost rule | Ghi khoảng trống, không tuyên bố đã đáp ứng DV-07 |
| T20 | Đối chứng theo mốc/trọn gói | Giá trước giảm đúng, không tự suy allocation/event hoặc cộng vào ca chính |

### 16.1. Các kết quả phải thất bại trong nghiệm thu

- Nhận revenue từ 17 giờ duyệt cuối tháng 6 thay 12 giờ được nghiệm thu.
- Nhận lại revenue từ INV-10 mà không có adjustment ròng thích hợp.
- Phát sinh thêm cost 1,2 triệu từ TS-20R.
- Xóa revenue vì khách chưa trả phần tranh chấp.
- Tạo thêm một event REV với khóa khác chỉ để bỏ qua duplicate control.
- Cộng hai bản sao hoặc cộng các số dư cuối kỳ.
- Gọi mô phỏng thủ công là cấu hình recognition SAP đã chạy thành công.
- Chỉ kiểm tra tổng dự án mà bỏ kỳ, WBS và chuỗi event.

### 16.2. Điều kiện hoàn tất kiểm thử thực tế

Một kết luận đạt cần có dữ liệu đầu vào, quy tắc kỳ vọng, bằng chứng phương pháp hiệu lực, event được áp/không được áp, bút toán/closing theo scope và đối chiếu số liệu cuối. Nếu thiếu chức năng, kết luận nêu phần mô phỏng và giới hạn.

Không dùng việc một phương pháp có trong tài liệu release khác làm bằng chứng hệ thống hiện tại đã bật. Việc đọc nguồn giúp lựa chọn hướng, còn trạng thái triển khai phải được xác minh tại môi trường được phép.

## 17. Bài tập tự luyện

Làm phần đề trước khi đọc đáp án. Các câu về bản sao chỉ dùng PS-07/WBS-10/năm 2026 và hai khóa đã nêu. Không cộng giao dịch ngân sách hoặc SC-07 vào sổ PS-07.

1. Phân biệt sự kiện kinh doanh, event nguồn, điều kiện đủ, calculation và posting. Dùng AC-06 làm ví dụ cho từng lớp.

2. Vì sao “hợp đồng theo giờ” chưa đủ để kết luận mọi confirmation đều tạo doanh thu? Điều kiện thêm của HD-07 là gì?

3. Tại cuối tháng 6, tổng giờ thực làm, duyệt và nghiệm thu là bao nhiêu? Số nào dùng tính cost lao động và số nào dùng tính tiền công revenue?

4. TS-20 có 5 giờ đã duyệt nhưng WBS-20 bị hoãn nghiệm thu. Một key đang nhận revenue 5 triệu từ phần này có đáp ứng DV-07 không? Cần điều tra tầng nào?

5. Nêu những bằng chứng phải có để nói EBRR đang xử lý PS-07, thay vì chỉ nói hệ thống có app EBRR.

6. Khi dùng RAR, vì sao event type ở fulfillment RAI cần được đối chiếu với POB? Nhận message thành công đã đủ chứng minh fulfilled/posted chưa?

7. Nếu chọn manual fulfillment cho điều kiện khách xác nhận, hãy nêu kiểm soát cần có quanh AC-06/AC-07. Có được tự coi mỗi WBS là một POB khi chưa thiết kế không?

8. Tính cost WBS-10, WBS-20, toàn dự án tháng 6 và revenue theo AC-06.

9. Viết ảnh hưởng kinh tế của INV-10 ngày 02/07 trong mô hình trực tiếp. Revenue mới bằng bao nhiêu và vì sao?

10. Nếu invoice chuẩn Có billed revenue 12,6 triệu, cơ chế adjustment cần đạt kết quả ròng gì? Vì sao không ghi thêm chuyển trực tiếp nữa?

11. TS-20R ngày 04/07 là approval ba giờ cũ. Tính tổng actual hours và cost mới sau sự kiện này. Khi nào AC-07 mới được tính theo lịch?

12. Tính invoice/revenue trước CM của WBS-20, AR còn sau PAY-07 và AR sau CM-07. Tranh chấp có phải event giảm revenue không?

13. Tính revenue, invoice thuần, cost, margin tháng 7 và toàn PS-07. Vì sao invoice tháng 7 20,1 không phải revenue tháng 7?

14. Một completed-contract method hoãn toàn bộ cost đến completion. Có thể mặc định phù hợp DV-07 không? Điều kiện nào của bài đang bị ảnh hưởng?

15. BG-07 có 20 giờ. Có thể tự tính POC theo chi phí từ cost 9 triệu mà không có plan/EAC/method được xác minh không? Hai giờ đề nghị thêm có đi vào actual không?

16. So tiền công trước giảm của ba phương án theo giờ, mốc 12/8 và trọn gói 19; cộng riêng chi hộ 0,6. Có tự phân bổ trọn gói theo tỷ lệ 12/8 được không?

17. Sau ERR-2, invoice đã có nhưng revenue tháng 6 tại đích 0. Vì sao đây không chỉ là chênh kỳ đúng? Nêu hai khóa và ngữ nghĩa của mỗi khóa.

18. FIX-1 nạp REV ngày 03/07 cần giữ posting date nào? FIX-2 source row 1/new row 0 khác ERR-1 new row 0 như thế nào?

19. Một report dùng invoice thuần làm revenue và bỏ REV nên tổng dự án vẫn 20,1. Chỉ ra sai lệch revenue và margin tháng 6/tháng 7 so với DV-07.

20. Hãy lập một kết luận ngắn cho người quản lý: event nào tạo revenue DV-07, event nào chỉ chuyển/thu tiền, phương pháp đang dùng trong bài là gì và cần thêm gì để gọi là triển khai SAP đã xác minh.

## 18. Đáp án và gợi ý đối chiếu

1. Sự kiện kinh doanh là khách nghiệm thu; chứng cứ AC-06 xác nhận 12 giờ và 0,6 triệu; event nguồn biểu diễn việc đó và REV-06/10; điều kiện đủ là phần giờ duyệt/nghiệm thu hợp lệ; calculation 12 × 1 triệu + 0,6 = 12,6; posting là dòng ngày 30/06 ghi giá trị vào sổ. Nhận dữ liệu và post là các mốc riêng.

2. Loại giá chỉ nêu cách tính. HD-07 yêu cầu giờ được duyệt và khách nghiệm thu; giờ khai hoặc duyệt nội bộ chưa đủ. Phương pháp và nguồn billability phải thể hiện điều kiện này.

3. 20 actual, 17 duyệt, 12 nghiệm thu. Cost lao động dùng 20 × 0,4 = 8 triệu; tiền công revenue tháng 6 dùng 12 × 1 = 12 triệu, cộng chi hộ được AC-06 duyệt 0,6.

4. Không đáp ứng nếu không có điều chỉnh/kiểm soát làm revenue ròng về 0 cho WBS-20 tháng 6. Kiểm tra rule hợp đồng, method/key hiệu lực, nguồn actual/billable và event mapping, không chỉ nhãn T&M.

5. Cần object/billing element, derived/replacement key, method theo company code/accounting principle, sources/assignment rule, event/recognition postings và closing/report đúng đối tượng. Tile app hoặc key tồn tại không đủ.

6. Type không khớp có thể làm event bị skipped/không áp trong phạm vi sản phẩm. Cần processing log, fulfillment result và posting status/job/journal entry. Chuyển tin thành công chưa đủ cho cả chuỗi.

7. Cần mapping contract/POB/giá, chứng cứ AC, quyền/duyệt, ngày/amount/quantity đúng, dependency và chống nhập trùng; invoice riêng và posting được đối chiếu. Không tự đồng nhất mỗi WBS với một POB khi chưa có thiết kế.

8. WBS-10 cost 4,8 + 0,6 = 5,4 triệu. WBS-20 3,2 + 0,4 = 3,6. Tổng 9. Revenue AC-06 12 + 0,6 = 12,6 triệu; margin tháng 6 3,6.

9. Nợ AR/Có khoản đã nghiệm thu chưa hóa đơn 12,6 triệu. Revenue mới ròng 0 vì đã nhận theo AC-06 tháng 6. INV không xóa chứng cứ recognition cũ.

10. Tổng invoice và adjustment phải chỉ chuyển 12,6 từ chưa hóa đơn sang AR, revenue mới ròng 0. Nếu còn ghi thêm chuyển trực tiếp, sẽ chuyển số dư hai lần. Đọc đúng toàn chuỗi của phương pháp đã chọn.

11. Actual hours vẫn 20; cost mới 0. Ba giờ đã có trong TS-20 và cost tháng 6. AC-07 ngày 05/07 sau duyệt đủ và sau AC-06 là event revenue 8 triệu của WBS-20 theo lịch.

12. Revenue/invoice WBS-20 trước CM 8 triệu. Sau PAY còn 2 triệu, sau CM giảm 0,5 còn 1,5 triệu AR. Tranh chấp chưa ký không là event giảm trong DV-07; CM-07 là căn cứ điều chỉnh.

13. Tháng 7: revenue 7,5; invoice thuần 20,1; cost 0; margin 7,5 triệu. Toàn dự án: revenue 20,1; invoice thuần 20,1; cash 18,6; cost 9; margin 11,1; AR 1,5. Invoice tháng 7 chứa 12,6 đã nhận revenue tháng 6 nên không được nhận lại.

14. Không mặc định phù hợp. DV-07 giữ chi phí theo tháng phát sinh, không vốn hóa; cost tháng 6 phải là 9 triệu. Cũng cần kiểm tra phương pháp có cho phần nghiệm thu WBS-10 tạo revenue tháng 6 hay đợi toàn hợp đồng.

15. Không đủ dữ liệu và chưa chọn method để tính POC cost-based. Hai giờ chỉ đề nghị, không có trong TS/AC nên không vào actual, cost hoặc revenue của ca. Không tạo kế hoạch/EAC tự bịa.

16. Tiền công lần lượt 20, 20 và 19 triệu; cộng riêng 0,6 thành 20,6; 20,6; 19,6 triệu. Chưa có quy tắc phân bổ trọn gói/obligation nên không tự chia 19 theo 12/8 để ra recognition từng kỳ.

17. Nguồn đã có REV nhưng đích thiếu, còn invoice không tạo lại revenue theo ngữ nghĩa. Hai khóa là PS-07/WBS-10/2026/REV-06/10 và INV-10/10. REV +12,6 revenue tháng 6; INV chuyển 12,6 sang AR, revenue mới 0.

18. Giữ posting date 30/06/2026, amount 12,6 triệu và timestamp nạp bù 03/07 riêng. FIX-2 đã có khóa khớp từ FIX-1 nên không ghi thêm; ERR-1 dừng trước ghi nên khóa còn thiếu. Cùng inserted 0 nhưng kết quả khác.

19. Sai report cho tháng 6 revenue 0 thay 12,6 và margin −9 thay 3,6 triệu. Tháng 7 revenue/margin thành 20,1 thay 7,5, cao hơn 12,6. Lifetime total bằng nhau che sai kỳ; cần REV đúng kỳ và INV-10 revenue mới ròng 0.

20. Có thể ghi: “Revenue theo AC-06/AC-07 và giảm theo CM-07; INV chuyển phần đã nhận sang AR, PAY giảm AR, TS/approval chưa đủ không tạo revenue. Bài dùng sổ event mô phỏng; muốn xác minh SAP phải có scope/release, object, method/key/event mapping, log, posting/closing và reconciliation thực tế.” Không dùng chữ “đã cấu hình” khi chưa có các bằng chứng đó.

## 19. Tài liệu tham khảo

Các nguồn là tài liệu theo sản phẩm/release được ghi trên trang. Quy tắc DV-07 do ngữ cảnh bài tập cung cấp; không suy thành phương pháp mặc định của các giải pháp dưới đây.

1. [SAP Help — Posting Billing Documents to Financial Accounting](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/b170b6535fe6b74ce10000000a174cb4.html).
2. [SAP Learning — Explaining Revenue Recognition Methods](https://learning.sap.com/courses/exploring-sales-intercompany-processes-in-sap-s-4hana-cloud-public-edition-professional-services/explaining-revenue-recognition-methods_c6dca6c7-0ef8-4eec-b07e-4844136a08e0).
3. [SAP Learning — Configuration for Event Based Revenue Recognition](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition-professional-services/configuration-for-event-based-revenue-recognition_db4c31ff-0c8d-48af-ab38-be78e49b7498).
4. [SAP Help — Event-Based Fulfillment, RAR](https://help.sap.com/docs/SAP_REVENUE_ACCOUNTING_AND_REPORTING/1020692d4e45458e8ecf5dc35bc37b88/184f0453043e6177e10000000a44538d.html?version=1.3+FP07).
5. [SAP Help — Ignore Fulfillment Revenue Accounting Items](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f5d3e1005efd4e86acf9a65abf428082/68fbccacfa7747319922c394bdcf30e8.html?locale=en-US&q=FO8J&state=PRODUCTION&version=2022.000).
6. [SAP Help — Manual Fulfillment](https://help.sap.com/docs/SAP_REVENUE_ACCOUNTING_AND_REPORTING/de5c3a7ada6e41d482ce9ecdbd93aba1/05560453043e6177e10000000a44538d.html?version=1.3.3).
7. [SAP Help — Fulfillment by Customer-Specific Event Type](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e296651f454c4284ade361292c633d69/f152e1ef0bf64aeda3eb27c28305e78b.html?locale=en-US&state=PRODUCTION&version=2023.001).
8. [SAP Help — Universal Revenue Recognition for Customer Projects](https://help.sap.com/docs/SAP_S4HANA_CLOUD/89d896ca9cd64318b1667df5ec00e4b2/ff5d981154a1486ea554686564dfe32b.html?locale=en-US).
9. [SAP Help — Fulfillment of Performance Obligations](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f63dd39a28bb4b90adbf9e608aff58ea/49c13dabf0814dddb9c986af9e85557a.html).
10. [SAP Help — Event-Based Revenue Recognition](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f63dd39a28bb4b90adbf9e608aff58ea/7fd9ad1108b94403a2871cf348d4b891.html).
11. [SAP Help — Verification and Explanations, CBRR](https://help.sap.com/docs/SAP_S4HANA_CLOUD/89d896ca9cd64318b1667df5ec00e4b2/cbc1b43d78464e48ad8b14e0887ba1e0.html).
