# Loại trừ việc đếm hai lần khoản dự kiến đã chuyển thành dòng tiền thực tế

## 1. Mục tiêu: giữ đủ dòng tiền, mỗi phần nghĩa vụ chỉ tính một lần

Một doanh nghiệp dự kiến trả nhà cung cấp 120 triệu. Sau khi thanh toán, ngân hàng xác nhận đã ghi Nợ 120 triệu. Nếu báo cáo vẫn trừ cả dự kiến 120 và thực tế 120, vị thế tiền bị giảm giả thêm 120.

Vấn đề không được giải quyết bằng cách bỏ toàn bộ forecasts hoặc chỉ xem actual. Doanh nghiệp vẫn cần dự báo phần chưa thanh toán, khoản thu còn lại và những nghĩa vụ chưa đến ngân hàng. Cách làm đúng là xác định phần nào của dự kiến đã được thực tế xác nhận, phần nào còn hiệu lực và phần nào là sai số dự báo đã kết thúc.

Trong vai trò SAP Functional, bạn cần:

- Nối được forecast với chứng từ hoặc dòng ngân hàng thực tế bằng khóa và căn cứ nghiệp vụ.
- Phân biệt thay thế hoàn toàn, thực hiện một phần và chênh lệch không còn phải thu/chi.
- Kiểm accounting clearing, cash flow reconciliation, hiệu lực memo và phạm vi báo cáo.
- Chứng minh số dư nền không chứa lại chính các actual đang được cộng.
- Xử lý nguyên nhân dữ liệu trùng ở đúng lớp, giữ được dấu vết truy nguyên.

Bài tập trung SAP S/4HANA Cash and Liquidity Management cùng liên kết FI-AP/AR, MM, dữ liệu ngân hàng và memo records. Đây là bài về chất lượng dữ liệu và tính đúng của vị thế tiền; không thực hiện hay đề nghị thực hiện một lệnh thanh toán thực tế.

Các company code, mã tham chiếu và số tiền đều là ví dụ. Tên ứng dụng và khả năng reconciliation phụ thuộc edition, release, scope và cấu hình. Khi viện dẫn Public Edition 2608, không suy rằng mọi hệ thống SAP ERP hoặc S/4HANA cũ đều có cùng chức năng.

## 2. Đếm hai lần là gì và không phải là gì?

### 2.1. Trùng ảnh hưởng tiền khác với trùng dòng hiển thị

Hai bản ghi có thể là bằng chứng của cùng một dòng tiền ở các bước khác nhau. Ví dụ, invoice, payment và bank statement đều cần được lưu để truy nguyên. Việc chúng cùng tồn tại trong hệ thống không tự là lỗi.

Lỗi phát sinh khi một phép tính tiền có thể sử dụng hoặc số dư dự báo cộng nhiều lần các biểu hiện của cùng phần nghĩa vụ, mặc dù một biểu hiện đã thay thế hoặc xác nhận biểu hiện kia.

Ngược lại, hai khoản cùng số tiền có thể là hai nghiệp vụ độc lập. Loại một khoản chỉ vì trùng amount sẽ làm thiếu dòng tiền.

| Tình huống | Có đếm hai lần không? | Cách kiểm |
|---|---|---|
| Forecast chi 120 và actual chi 120 cùng nghĩa vụ đều bị trừ | Có, nếu không có quy tắc thay thế trong phép tính | Reference, trạng thái và phần giá trị |
| Invoice 120 và payment 120 cùng hiện trong hồ sơ truy nguyên | Chưa đủ để kết luận | Có bị cộng đồng thời vào cùng chỉ tiêu không? |
| Hai supplier khác nhau đều phải trả 120 | Không mặc nhiên | Khóa chứng từ và nghĩa vụ độc lập |
| Actual thu 70 và forecast thu còn lại 30 của khoản 100 | Không, nếu còn phải thu 30 | Căn cứ partial receipt và phần còn lại |
| Intraday báo một khoản, cuối ngày báo lại khoản ấy | Cần kiểm thay thế giữa các nguồn/ảnh chụp | Bank reference, phạm vi thời gian và hiệu lực |
| Hai tài khoản nội bộ có −50 và +50 | Không phải hai bản sao cùng chiều | Mỗi phía là một tài khoản, net theo phạm vi |
| Một dòng tổng và các dòng chi tiết cùng bị cộng | Có ở lớp dữ liệu báo cáo | Kiểm subtotal/total trong file xuất |

Không đặt quy tắc “mỗi amount chỉ giữ một dòng”. Đơn vị cần kiểm là phần nghĩa vụ và ảnh hưởng của nó trong một phạm vi tính toán.

### 2.2. Ba phép kiểm độc lập

Một hồ sơ cần kiểm ít nhất:

1. **Tính tồn tại:** actual có nguồn và chứng từ đủ để xem là thực tế trong ngữ cảnh cần phân tích không?
2. **Tính tương ứng:** actual đó xác nhận forecast nào, phần giá trị nào?
3. **Tính tiêu thụ dữ liệu:** báo cáo có loại phần forecast đã được xác nhận và có tránh cộng lại actual trong số dư nền không?

Tìm được một cặp đúng ở bước 2 chưa đủ nếu profile báo cáo vẫn tính cả hai. Ngược lại, việc một dòng biến mất khỏi màn hình không chứng minh nó đã được đối chiếu với đúng actual.

## 3. Bốn cơ chế phải phân biệt trong SAP

### 3.1. Cập nhật vòng đời ở ứng dụng nguồn

Một đơn mua hàng có thể tạo forecast; khi hóa đơn phát sinh, phần liên quan được điều chỉnh theo cơ chế tích hợp. Đây là quá trình cập nhật dự báo từ nguồn nghiệp vụ, không phải mọi trường hợp đều dùng cash flow reconciliation với sao kê.

SAP mô tả forecast MM được điều chỉnh bởi invoicing, cùng việc trừ invoice verification/down payment liên quan khỏi forecast PO trong phạm vi hỗ trợ tại [Materials Management in One Exposure from Operations, Public Edition 2608](https://help.sap.com/docs/SAP_S4HANA_CLOUD/186460fdc35a4b64a713da9bb00deb1e/27fbca0f32da40d39bb66ef161008d27.html?locale=en-US).

Nếu PO 200 mới invoicing 120, phần chưa xử lý 80 có thể vẫn còn dự báo hợp lệ. Không xóa toàn bộ PO 200 chỉ vì đã có một invoice 120; cũng không cộng nguyên PO 200 với invoice 120 như hai nghĩa vụ độc lập.

### 3.2. Accounting clearing

Accounting clearing nối và xử lý các khoản mục kế toán theo quy trình FI. Nó ảnh hưởng trạng thái mở/đã clearing và là một nguồn quan trọng để cash management cập nhật.

Tuy nhiên, clearing một invoice bằng payment document có thể xảy ra trước khi tiền được ngân hàng thực hiện. SAP nêu trường hợp chứng từ thanh toán được posted trước phê duyệt BCM trong [KBA 3155242](https://userapps.support.sap.com/sap/support/knowledge/en/3155242).

Vì vậy, hóa đơn đã clearing không tự chứng minh có actual bank debit. Nếu dòng tương ứng đang là cash in transit hoặc payment order, phải xem đúng trạng thái và mô hình thanh toán.

### 3.3. Cash flow reconciliation

Cash flow reconciliation nối bank statement flows với forecasted flows để tránh tiếp tục tính forecasts đã được xác nhận. Nó phục vụ cash position; không tự thay cho việc hạch toán và clearing trên FI.

SAP cung cấp chức năng đối chiếu intraday hoặc end-of-day, theo bank account hoặc item, cùng khả năng giữ residual forecast trong [Reconcile Cash Flows, Public Edition 2608](https://help.sap.com/docs/SAP_S4HANA_CLOUD/186460fdc35a4b64a713da9bb00deb1e/eb100328e8464540b2616356eec2f62f.html).

Kết quả đối chiếu có thể được lưu thành bundle hoặc trạng thái liên quan. Người dùng cần kiểm các dòng tham gia, số tiền và ảnh hưởng báo cáo, không chỉ nhìn nhãn account-level Reconciled.

### 3.4. Quản lý hiệu lực memo và tiêu thụ trong báo cáo

Memo có thể bổ sung dự báo trước khi nguồn chính thức xuất hiện. Khi đã có thông tin thay thế, cần cơ chế hiệu lực, expiry, reconciliation hoặc deactivation phù hợp với loại memo và release.

SAP mô tả Memo Records 2.0 hỗ trợ actual và forecast chưa được hệ thống sinh, cùng category Residual Forecast cho phần dư trong [Memo Record 2.0, Best Practices 2608](https://help.sap.com/docs/s4hana-cloud-best-practices/basic-cash-operations-bfb-pl/memo-record-2-0?locale=en-US&state=PRODUCTION&version=2608).

Không mặc định mọi memo tự hết hiệu lực khi có một khoản ngân hàng cùng số tiền. Một memo lương dự kiến và một khoản thu khách hàng bằng số đó không có quan hệ thay thế.

Cuối cùng, app/profile phải dùng đúng kết quả reconciliation. Đây là lớp thứ tư khác với nguồn, clearing và việc tạo bundle; không kiểm lớp này có thể khiến số đã đối chiếu vẫn bị đưa vào phép tính.

## 4. Xác định “cùng khoản” bằng bằng chứng

### 4.1. Thứ tự kiểm tra

Khởi đầu bằng reference trực tiếp, sau đó dùng các thuộc tính phụ để xác nhận:

| Nhóm | Thông tin cần giữ | Vai trò |
|---|---|---|
| Tổ chức | Origin system, company code | Tránh ghép chéo công ty/hệ thống |
| Chứng từ | Invoice/PO/payment document, fiscal year, item | Nhận diện phần nghĩa vụ |
| Ngân hàng | Bank account, bank reference, end-to-end hoặc mã lệnh | Nối với dòng thực tế |
| Giá trị | Amount có dấu, currency, phí/thuế liên quan | Kiểm tổng và phần thực hiện |
| Thời gian | Expected/value/posting date, thời điểm nguồn cập nhật | Khoanh đúng khoảng, xử lý lệch ngày |
| Đối tác | Supplier/customer/payment recipient nếu có | Xác nhận quan hệ, không phải khóa đủ |
| Dòng dự báo | Source, certainty, planning level, liquidity item | Biết giai đoạn và loại thông tin |
| Kết quả xử lý | Clearing, reconciliation bundle, hiệu lực memo | Chứng minh phần đã được thay thế |

Không ghép chỉ bằng amount và ngày. Hai lệnh lặp định kỳ có cùng số tiền/người nhận nhưng thuộc hai tháng khác nhau. Ngày ghi Nợ có thể khác ngày dự kiến vì cut-off hoặc lịch làm việc.

### 4.2. Khóa đầy đủ và mức độ chi tiết

Với FI, dùng company code, fiscal year, document và item; số document đứng riêng chưa đủ. Với PO, giữ item và lịch/đợt liên quan nếu cần. Với nguồn từ xa, giữ origin system để tránh hai hệ thống có khóa nội bộ trùng nhau.

Một payment có thể trả nhiều invoice, một invoice có thể được trả nhiều đợt. Phép nối phải hỗ trợ một-nhiều hoặc nhiều-một có căn cứ, thay vì buộc mỗi dòng forecast chỉ có đúng một dòng actual cùng amount.

Ví dụ: hai forecast chi 60 và 40 được ngân hàng ghi Nợ gộp 100. Nếu reference chứng minh cùng lệnh/hai nghĩa vụ, có thể đối chiếu tổng 100. Không bỏ qua chỉ vì không có forecast riêng 100; cũng không gán nguyên actual 100 cho cả hai dòng.

### 4.3. Giữ dấu và loại tiền

Quy ước của bài: thu dương, chi âm. So cùng currency hoặc có cầu nối quy đổi đã xác nhận.

Một forecast chi −100 không được ghép với actual thu +100 chỉ vì trị tuyệt đối bằng nhau. Khoản thu đó có thể là hoàn trả, khoản vay hoặc nghiệp vụ khác; cần đọc bản chất.

Nếu invoice bằng USD nhưng bank statement bằng VND, cần amount tiền nguồn, payment/settlement currency, tỷ giá và phí. Không lấy hiệu số hai con số khác currency để tạo residual forecast.

### 4.4. Bằng chứng actual phải phù hợp mục tiêu

Nếu câu hỏi là tiền ngân hàng thực hiện, dùng sao kê hoặc xác nhận tương ứng; payment proposal hoặc payment medium không đủ.

Nếu mục tiêu là actual cash flow trong một app SAP, đọc source và certainty thực tế theo cơ chế tích hợp. Sau xử lý sao kê, actual có thể gắn với bank ledger document; SAP nêu cách truy tại [KBA 3215652](https://userapps.support.sap.com/sap/support/knowledge/en/3215652).

Không suy một source bank statement luôn được biểu diễn giống nhau trước và sau posting. Giữ cả liên kết sao kê và chứng từ kế toán để biết dòng đang được app dùng từ đâu.

## 5. Phương trình kiểm soát: actual cộng phần còn lại, không cộng lại tổng gốc

### 5.1. Thực hiện đủ

Forecast chi ban đầu −120, actual xác nhận −120 và không còn nghĩa vụ:

~~~
Actual của khoản đó                     −120
Forecast còn hiệu lực                      0
Ảnh hưởng cần tính                       −120
~~~

Nếu giữ −120 forecast + −120 actual, ảnh hưởng thành −240 và thiếu giả 120.

### 5.2. Thực hiện một phần

Forecast thu +200, actual +130, còn quyền thu +70 được xác nhận:

~~~
Actual đã thu                            +130
Forecast còn phải thu                     +70
Tổng ảnh hưởng của toàn khoản             +200
~~~

Cần giữ một biểu hiện của +70, không giữ nguyên forecast +200 cùng actual +130. Cũng không giữ cả nguồn AR còn +70 và một residual memo +70 nếu chúng cùng đại diện phần còn lại trong cùng báo cáo.

### 5.3. Dự báo khác actual nhưng nghĩa vụ đã kết thúc

Dự báo lương −80, thực chi −78, payroll xác nhận đã hoàn tất và không còn khoản phải chi:

~~~
Actual                                    −78
Forecast tương lai còn hiệu lực              0
Sai lệch dự báo so actual                     2
~~~

2 là sai lệch ước tính, không tự là residual chi −2. Nếu phần 2 được xác nhận vẫn phải trả, cách xử lý mới là giữ −2. Cùng chênh số học nhưng khác bản chất.

### 5.4. Không ép mọi chênh thành residual

Cần phân biệt ít nhất bốn nhóm:

| Phần chênh | Có giữ forecast không? |
|---|---|
| Phần nghĩa vụ còn phải thu/chi | Giữ phần có căn cứ |
| Sai số ước tính đã kết thúc | Đóng dự báo, giữ chênh cho phân tích độ chính xác |
| Phí hoặc chênh lệch thực tế độc lập | Phân loại actual theo chứng từ; không mặc định là nghĩa vụ còn lại |
| Chưa xác minh được | Giữ ngoại lệ điều tra, chưa chốt matching hoặc residual tùy tiện |

Một mức tolerance trong job chỉ xác định điều kiện kỹ thuật chấp nhận khác biệt. Nó không phê duyệt xóa nợ, bỏ một khoản phải trả hoặc tự quyết định phần chênh không còn giá trị kinh tế.

## 6. Số dư nền là nơi dễ tạo một lần đếm đôi khác

### 6.1. Hai cách dựng cùng một vị thế

Giả sử đầu kỳ trước giao dịch là 1.000, actual trong kỳ là −40 và forecast còn lại là −30.

Có hai cách tính nhất quán:

~~~
Cách A — từ số dư trước actual:
1.000 + (−40 actual) + (−30 còn lại) = 930

Cách B — từ số dư đã có actual:
960 + (−30 còn lại) = 930
~~~

Không dùng 960 rồi cộng lại actual −40 và forecast −30; kết quả 890 sẽ trừ actual hai lần. Đây là lỗi khác với việc giữ forecast gốc sau actual, nhưng hai lỗi có thể xảy ra cùng lúc.

### 6.2. Phải biết balance đã chứa item nào

Một bank closing balance cuối ngày thường đã phản ánh các giao dịch thuộc cơ sở booked của ngày đó. Nếu bắt đầu dự báo từ số dư đó, không cộng lại tất cả statement items đã tạo ra chính số dư ấy.

Tuy nhiên, bank value date balance, bank available balance và một số dư kế toán có thể chứa ảnh hưởng khác nhau. Phải kiểm loại số dư và ngày cơ sở trước khi quyết định một dòng đã nằm trong nền hay chưa.

SAP phân biệt các balance types và cách điều chỉnh theo ngày giá trị trong [Manage Bank Account Balances, Public Edition 2608](https://help.sap.com/docs/SAP_S4HANA_CLOUD/e5ec5859d8e54df98492d80564a734c0/c0efe436b251410e845329449db6e73e.html?locale=en-US&state=PRODUCTION&version=2608.500). Không lấy một dòng tiền đã nằm trong booked balance rồi cộng lại khi đến value date mà không đổi cơ sở tính.

Một hồ sơ nên có cột “đã nằm trong số dư nền?” cho tập dòng đang phân tích. Câu trả lời phải dựa trên loại balance, cutoff và trạng thái nguồn, không chỉ dựa vào ngày giao dịch.

### 6.3. Actual không phải khoản cộng thêm vĩnh viễn

Một báo cáo quá khứ có thể cần hiển thị actual để phân tích thu/chi. Một báo cáo tương lai có thể dùng số dư hiện tại và chỉ cộng phần dự kiến còn lại. Hai mục tiêu đó có cách tiêu thụ cùng dữ liệu khác nhau.

Không xóa actual khỏi hệ thống vì nó không cần được cộng trong một công thức forecast cụ thể. Chỉ chọn đúng phạm vi báo cáo và giữ bằng chứng về sự bao gồm trong nền.

## 7. Kiểm cash flow reconciliation và cấu hình tiêu thụ kết quả

### 7.1. Tách profile đối chiếu và profile hiển thị

Một reconciliation profile xác định loại sao kê và các nhóm planning levels được xét trong matching. Một cash position profile điều khiển cách trình bày/tính vị thế và việc tiêu thụ kết quả reconciliation.

Có profile đối chiếu đúng không bảo đảm report đang dùng kết quả đó. Ngược lại, bật tùy chọn “consider reconciliation” không tạo ra matching còn thiếu.

SAP mô tả reconciliation profile gồm intraday/end-of-day strategy, planning levels và kiểu residual trong [Define Profiles for Cash Flow Reconciliation, Best Practices 2608](https://help.sap.com/docs/s4hana-cloud-best-practices/advanced-cash-operations-j78-cn/define-profiles-for-cash-flow-reconciliation?locale=en-US&state=PRODUCTION&version=2608).

Không sao chép các planning level ví dụ từ test script thành mã chuẩn bắt buộc cho doanh nghiệp. Phải chọn đúng các level đã được dòng tiền thực tế sử dụng.

### 7.2. Điều kiện dùng FI forecast với end-of-day

Trong phạm vi Public Edition 2608 được SAP mô tả, end-of-day reconciliation có thể xét các nhóm forecast như memo 2.0, residual và FI flows PAY_N, REC_N, SI_CIT; FI flows còn phụ thuộc accounting scope phù hợp và các điều kiện tích hợp.

Vì vậy, nếu không thấy một FI flow trong worklist, kiểm eligibility, scope, planning level, bank assignment và date range. Không đổi certainty hoặc tạo thêm memo trước khi biết vì sao nguồn gốc không được chọn.

Các ứng dụng/release cũ có thể hỗ trợ tập nguồn hoặc mô hình reconciliation khác. Không coi hướng dẫn của app Reconcile Cash Flows phiên bản mới là hướng dẫn thay thế trực tiếp cho mọi app intraday cũ.

### 7.3. Tự động hóa cần xử lý trường hợp mơ hồ

[Schedule Jobs for Cash Flow Reconciliation, Public Edition 2608](https://help.sap.com/docs/SAP_S4HANA_CLOUD/186460fdc35a4b64a713da9bb00deb1e/3c3d2ae8bb5e4c76a1e26b9e86004f0b.html) hỗ trợ rules, time range, tỷ giá và tolerance. SAP nêu khi tìm thấy nhiều match cho một bank statement flow, hệ thống không tự đối chiếu dòng đó và có thể cần xử lý thủ công.

Đây là hành vi có ích: hai forecast cùng 50 không nên được chọn ngẫu nhiên để ghép với một actual 50. Người thực hiện phải tìm reference hoặc căn cứ phân bổ.

Khi thiết kế rule, bắt đầu từ điều kiện định danh đáng tin cậy, sau đó bổ sung amount/currency/date phù hợp. Một khoảng ngày rộng và tolerance lớn có thể tăng số match nhưng cũng tăng nguy cơ ghép sai.

Giữ log job và kết quả các bước. “Job completed” không có nghĩa mọi dòng đã được đối chiếu đúng hoặc không còn ngoại lệ.

### 7.4. Residual và “không tạo residual”

Trong chức năng hỗ trợ, có thể chọn giữ chênh lệch thành residual forecast hoặc đối chiếu không giữ residual. Cần quyết định từ bản chất còn phải thu/chi, không chỉ từ một nút đề xuất.

SAP minh họa thao tác đối chiếu có residual, không residual và kiểm reconciliation bundles trong [Reconcile Unmatched Transactions, Best Practices J78](https://help.sap.com/docs/s4hana-cloud-best-practices/advanced-cash-operations-j78-au/reconcile-unmatched-transactions).

Ví dụ:

| Forecast và actual | Bằng chứng nghiệp vụ | Kết quả mong muốn trong vị thế |
|---|---|---|
| Thu 200, đã thu 130 | Còn phải thu 70 | Giữ đúng một biểu hiện +70 |
| Dự kiến chi lương 80, đã chi 78 | Lương đã hoàn tất, không còn nợ 2 | Không giữ forecast −2 |
| Dự kiến chi 100, ngân hàng ghi Nợ 102 | Chuyển 100 và phí riêng 2 | Actual −102; không tạo forecast +2 như “tiền sắp thu” |
| Dự kiến thu 100, nhận 99 | Chưa biết phí, khấu trừ hay còn nợ | Chưa quyết định residual tùy tiện |

Nếu hệ thống đã có dòng nguồn còn lại +70 và bạn tạo thêm memo residual +70, phải kiểm chúng có đang cùng được tính không. Mục tiêu là phần còn lại được phản ánh một lần; không phải bắt buộc mọi tình huống đều cần một residual memo.

Residual của cash flow reconciliation khác residual item FI-AR/AP. Cả hai có thể dùng từ “phần dư” nhưng thuộc các đối tượng và cơ chế khác nhau.

### 7.5. Bật tiêu thụ kết quả trong đúng ứng dụng

SAP mô tả Short-Term Cash Positioning có tùy chọn xét end-of-day/intraday reconciliation result để loại forecast đã được xác nhận, còn Check Cash Flow Items có bộ lọc liên quan trong [Cash Flows Reconciliation, Best Practices J78](https://help.sap.com/docs/s4hana-cloud-best-practices/advanced-cash-operations-j78-gb/cash-flows-reconciliation).

Khi kiểm, lưu profile/filter và so hai trạng thái trên đúng tập thử: có xét kết quả và không xét kết quả. Chênh lệch phải được giải thích bằng các forecast đã đối chiếu.

Không giả định mọi app cash management dùng cùng một bộ lọc hoặc hiển thị residual giống nhau. Với Cash Flow Analyzer, kiểm mô hình reconciliation và release thực tế. Tài liệu [Cash Flow Analyzer, Public Edition 2608](https://help.sap.com/docs/SAP_S4HANA_CLOUD/6b39bd1d0e5e4099a5b65d835c29c696/cd6705281eef4230b81ef5a7b1ec54ee.html?locale=ja-JP&state=PRODUCTION&version=2608.500) mô tả nguồn One Exposure và các góc nhìn báo cáo; không suy một checkbox của app khác tự áp cho nó.

### 7.6. Undo reconciliation là sửa matching, không đảo tiền ngân hàng

Nếu ghép sai cặp, dùng chức năng được hỗ trợ để undo bundle và kiểm lại các item/residual liên quan. Việc hủy một quan hệ đối chiếu không có nghĩa lệnh ngân hàng đã được hủy hoặc journal entry đã được đảo.

Sau undo, phải kiểm báo cáo có đưa forecast trở lại tính không và actual vẫn được phản ánh ra sao. Không sửa trực tiếp trạng thái trên dữ liệu để tạo kết quả mong muốn.

## 8. Ca số chính: tránh vừa giữ tổng dự kiến vừa cộng thực tế

### 8.1. Giả định và dữ liệu

Company code D100 phân tích giai đoạn 01–07/12/2026. Đơn vị triệu VND; thu dương, chi âm. Snapshot sau khi đã nhận và xác minh các actual dưới đây. Số dư đầu kỳ trước các actual là 1.000.

Không có tỷ giá, thuế, overdraft hoặc biến động khác ngoài bảng. Số tiền dự kiến và actual cùng currency. Các reference đã được kiểm để xác định quan hệ, không suy từ amount.

| Nhóm | Forecast ban đầu | Actual đã xác minh trong kỳ | Trạng thái tại snapshot |
|---|---:|---:|---|
| A — Trả vật liệu | −120 | −120 | Hoàn tất đúng nghĩa vụ A |
| B — Thu khách hàng | +200 | +130 | Còn phải thu 70 |
| C — Chi lương | −80 | −78 | Payroll xác nhận hoàn tất, không còn khoản chi 2 |
| D — Tiện ích | −40 | 0 | Chưa thực hiện, còn dự kiến chi 40 |
| E — Mua thiết bị | −90 | 0 | Lệnh bị ngân hàng từ chối trước ghi Nợ; nghĩa vụ vẫn còn |
| F — Thu khách hàng khác | +30 | 0 | Chưa thu; chưa có actual cùng nghĩa vụ |
| G — Hoàn trả từ đối tác khác | 0 | +30 | Actual độc lập, không liên quan F |
| H — Phí ngân hàng | 0 | −2 | Actual phí riêng, chưa có forecast |

Lệnh E có payment document trong mô hình đang dùng, nhưng ngân hàng xác nhận không ghi Nợ. Trong bảng chuẩn hóa, E không được đưa vào actual; trạng thái kế toán/lệnh cũ vẫn cần được bộ phận phụ trách xử lý đúng quy trình.

Các dòng của bảng là các nhóm nghiệp vụ đã chuẩn hóa để học phép tính. Không giả định chúng là cấu trúc dòng mặc định của một app SAP hoặc mọi actual đến từ cùng một technical source.

### 8.2. Phần nào được thay thế?

| Nhóm | Phần forecast không còn tính thêm | Forecast còn hiệu lực | Giải thích |
|---|---:|---:|---|
| A | −120 | 0 | Actual −120 đã xác nhận đủ |
| B | +130 trong tổng +200 | +70 | Chỉ thực hiện một phần |
| C | Toàn forecast −80 | 0 | Actual −78 là kết quả cuối; chênh 2 là sai số dự báo |
| D | 0 | −40 | Chưa có actual |
| E | 0 | −90 | Không có dòng tiền ra thực tế; còn nghĩa vụ |
| F | 0 | +30 | Không ghép với G dù cùng số tiền |
| G/H | Không có forecast tương ứng | 0 | Chỉ tính actual độc lập |

Đối với B, +70 là giá trị còn lại cần phản ánh một lần. Nó có thể được biểu diễn từ nguồn kế toán hoặc residual theo thiết kế được hỗ trợ; hồ sơ cần biết loại nào đang được báo cáo sử dụng.

Đối với C, nếu tự tạo residual −2 chỉ từ phép trừ, báo cáo sẽ dự kiến thêm một khoản chi không còn tồn tại. Cần giữ 2 trong phân tích sai lệch dự báo, không trong danh sách nghĩa vụ tương lai của ca này.

### 8.3. Tổng actual và phần còn lại

~~~
Actual ròng
  = −120 + 130 − 78 + 30 − 2
  = −40

Forecast còn lại
  = +70 − 40 − 90 + 30
  = −30

Ảnh hưởng toàn kỳ đã chuẩn hóa
  = −40 + (−30)
  = −70
~~~

Số dư cuối kỳ dự tính:

~~~
1.000 đầu kỳ − 40 actual − 30 còn dự kiến = 930
~~~

Hoặc dùng số dư sau actual 960 rồi cộng forecast còn lại −30 để ra 930. Không cộng lại actual −40 khi đã dùng nền 960.

### 8.4. Sai số nếu cộng nguyên dự kiến với actual

Tổng forecast ban đầu:

~~~
−120 + 200 − 80 − 40 − 90 + 30 = −100
~~~

Nếu cộng −100 với actual −40, người dùng tạo ảnh hưởng −140 và số dư cuối 860. Kết quả thấp hơn đúng 930 là 70.

Nhưng 70 ròng không thể hiện đầy đủ các khoản sai:

| Sai khi giữ forecast gốc | Ảnh hưởng trùng/sai thêm |
|---|---:|
| A vẫn bị trừ thêm | −120 |
| B vẫn cộng cả phần đã thu | +130 |
| C vẫn giữ toàn dự kiến dù đã kết thúc | −80 |
| Tổng sai ròng | −70 |

Tổng trị tuyệt đối các ảnh hưởng sai là 330. Chỉ kiểm net sẽ không thấy một phần sai giảm tiền đang bị một phần sai tăng tiền bù lại.

### 8.5. Vì sao không loại F khi thấy G bằng 30?

F là phải thu khách hàng chưa nhận. G là khoản hoàn trả từ đối tác khác có bank reference riêng. Cùng amount +30 không tạo quan hệ thay thế.

Nếu ghép F với G và xóa dự báo F, số dư cuối kỳ sẽ thành 900 thay vì 930, thiếu giả 30. Nếu gán G là khoản thu F, phân loại thanh khoản cũng có thể sai dù tổng actual không đổi.

Cần giữ F +30 trong forecast và G +30 trong actual như hai nghiệp vụ độc lập. G vẫn cần mục đích đúng theo hồ sơ, không tự mang liquidity item của F.

### 8.6. Vì sao không dùng chứng từ payment E làm actual?

Đề cho E chưa bị ngân hàng ghi Nợ và lệnh bị từ chối. Chứng từ thanh toán tại FI là dấu vết của quy trình, không phải actual bank outflow.

Nếu dự báo dùng cash in transit của E làm biểu hiện hiện hành, không giữ thêm AP/memo cùng −90 trong cùng tập tính. Nhưng vẫn không được bỏ nghĩa vụ −90 chỉ vì payment document đã được tạo hoặc invoice đã clearing.

Việc xử lý lại payment/clearing là việc riêng theo bằng chứng ngân hàng và quy trình được hỗ trợ. Không tạo hóa đơn mới −90 chỉ để “đưa forecast trở lại”, vì có thể tăng nghĩa vụ lần thứ hai.

### 8.7. Bảng bàn giao ca số

| Chỉ tiêu | Số đúng | Bằng chứng cần nối |
|---|---:|---|
| Actual thu | 160 | B +130 và G +30 |
| Actual chi theo trị tuyệt đối | 200 | A 120, C 78, H 2 |
| Actual net | −40 | Tổng các actual đã xác minh |
| Forecast thu còn lại | 100 | B 70, F 30 |
| Forecast chi còn lại | 130 | D 40, E 90 |
| Forecast net | −30 | Phần còn hiệu lực |
| Số dư sau actual | 960 | 1.000 − 40 |
| Số dư cuối kỳ dự tính | 930 | 960 − 30 |
| Sai số dự báo đã kết thúc | 2 tiết kiệm so dự kiến ở C | Hồ sơ payroll, không tạo residual |

930 chưa phải số ngân hàng đã xác nhận cho cuối 07/12. Đây là vị thế dự tính từ actual đã có và các giả định còn lại.

## 9. Thực hiện một phần, phí và hoàn trả: không xử lý bằng một công thức duy nhất

### 9.1. Partial payment và residual item FI

Trong FI-AR/AP, partial payment có thể để hóa đơn gốc và khoản thanh toán cùng mở; residual item có thể clearing chứng từ gốc và tạo khoản mở mới cho phần còn lại. SAP mô tả tại [Partial Payments Versus Residual Items](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/279bad94d6414e05aab0cacf42eb3803.html?locale=en-US).

Ví dụ hóa đơn phải thu 200 đã nhận 130:

| Cách xử lý FI | Dấu vết cần đọc | Số còn lại chuẩn hóa |
|---|---|---:|
| Partial payment | Invoice Nợ 200 và payment Có 130 còn mở theo quy trình | 70 |
| Residual item | Chứng từ gốc đã clearing, còn khoản dư Nợ 70 | 70 |

Không lấy invoice gốc 200 cộng residual 70 thành forecast 270. Cũng không nhìn invoice partial còn mở 200 rồi bỏ qua khoản thu 130 khi tính nghĩa vụ còn lại.

Đường tạo cash flows và reconciliation phải được kiểm theo mô hình tích hợp thực tế; bảng này chỉ giải thích giá trị còn lại về nghiệp vụ.

### 9.2. Phí không mặc nhiên là phần nghĩa vụ còn thiếu

Hóa đơn 100 được thanh toán đủ, ngân hàng ghi Nợ 102 gồm phí 2 riêng. Actual tiền ra là 102; forecast cho nghĩa vụ gốc không còn, phí thuộc dòng actual riêng.

Ngược lại, khách hàng chuyển 100 nhưng tài khoản chỉ nhận 99 có thể do phí, khấu trừ hoặc còn phải thu. Không tự kết luận phần dư 1 là khoản thu tương lai nếu chưa có quyết định nghiệp vụ.

Dùng payment advice, điều kiện phí, chứng từ kế toán và hồ sơ xác nhận. Tolerance matching có thể chấp nhận khác amount nhưng không tự thay thế các căn cứ này.

### 9.3. Khoản trả lại không xóa dòng tiền đã xảy ra

Một lệnh chi 50 đã được ngân hàng ghi Nợ rồi hoàn lại 49 sau khi trừ phí 1. Hai actual −50 và +49 tạo net −1. Nếu nghĩa vụ với supplier 50 vẫn phải thanh toán, cần phản ánh đúng phần đó như nghĩa vụ hiện hành sau xử lý.

Không xóa actual −50 vì “lệnh không thành công cuối cùng”. Dòng tiền ra đã xảy ra và cần nối với dòng hoàn trả. Cũng không giữ forecast cũ −50 lẫn một forecast mới −50 cho cùng nghĩa vụ khi trả lại.

SAP mô tả các bước xử lý returned payments và chứng từ liên quan trong [Overview on Processing Returned Payments](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/e4a674b11d0c4dc18fe6cca3a84d7acf.html). Phải phân biệt trả lại sau ghi Nợ với reject trước ghi Nợ như nhóm E của ca chính.

### 9.4. Một forecast gộp, nhiều actual hoặc ngược lại

Dự báo lương 100 có thể được thực hiện bằng ba khoản 40, 35 và 25. Actual gộp 100 cũng có thể thanh toán nhiều hóa đơn. Cần tổng hợp theo nhóm có reference/căn cứ, giữ từng dòng để kiểm count và amount.

Nếu mới có 40 + 35, không tự loại cả forecast 100; cần xác nhận phần 25 còn phải chi hay đã được điều chỉnh kết thúc. Khi có dòng 25 mới, chỉ thay phần tương ứng một lần.

## 10. Intraday, cuối ngày và dữ liệu đến chậm

Cùng giao dịch có thể được thông báo trong intraday rồi xuất hiện trên sao kê cuối ngày. Không coi hai lần ngân hàng báo là hai lần tiền thu/chi.

Cần đọc loại message, bank reference, trạng thái, thời điểm và cơ chế thay thế/inactivation của hệ thống. Với một nguồn intraday gửi số lũy kế, không cộng mỗi ảnh chụp như các delta mới. Nếu nguồn gửi delta, cũng không dùng nó như tổng số dư cuối.

Một snapshot được lưu trước khi actual đến có thể đúng ở thời điểm đó và không được sửa thành “sai dữ liệu” chỉ vì hiện tại actual đã biết. Khi so forecast accuracy, giữ dự báo lịch sử và actual riêng; khi tính vị thế hiện hành, dùng tập hiện hành sau thay thế.

Tương tự, hai bản sao của cùng message từ kênh tích hợp cần kiểm duplicate ID và xử lý nhập liệu. Đây là trùng kỹ thuật, khác với hai bản ghi lifecycle cùng nghĩa vụ. Không xử lý cả hai bằng cách xóa một dòng cash flow tùy ý.

## 11. Quy trình xử lý một nghi vấn đếm hai lần

### Bước 1 — Chốt câu hỏi và phạm vi tính toán

Ghi rõ app/report, company code, bank accounts, currency, khoảng ngày, snapshot và date basis. Xác định đang phân tích biến động hay tính số dư cuối.

Viết số dư nền cùng nguồn và cutoff. Nếu chưa biết nền chứa actual nào, chưa thể kết luận phải loại forecast hay loại actual khỏi phép tính.

Ví dụ: “Tính vị thế từ bank balance cuối 02/12 đến 07/12” khác với “Phân tích toàn bộ actual + forecast từ 01/12 đến 07/12”. Hai báo cáo không được dùng cùng số dư đầu mà bỏ qua thời điểm.

### Bước 2 — Drill-down từ dòng tổng bị nghi ngờ

Lấy chi tiết các flows tạo tổng, giữ cả source, certainty, planning level, liquidity item, bank account, amount có dấu, currency và ngày.

Dùng chức năng như [Check Cash Flow Items](https://help.sap.com/docs/SAP_S4HANA_CLOUD/ac319d8fa4ea4624b40a58d23e3c4627/c76d8054f87c033de10000000a441470.html) để truy original documents và account assignments trong phạm vi được cấp quyền.

Không chỉ xuất các cột amount/date. Thiếu source/reference, việc xác định trùng sẽ dễ trở thành chọn tùy ý.

### Bước 3 — Chứng minh actual và trạng thái nguồn

Kiểm dòng ngân hàng, payment reference và chứng từ kế toán liên quan. Xác định payment đã gửi/chấp nhận/ghi Nợ hay chỉ posted tại FI.

Nếu trạng thái bank response và giao diện SAP khác nhau, giữ cả hai cùng timestamp. Có thể là lỗi cập nhật hoặc reference, chưa phải bằng chứng có thêm giao dịch tiền.

Với actual từ nguồn khác, xác định ngữ nghĩa của nguồn đó và mức độ bằng chứng phù hợp với mục tiêu báo cáo. Không đổi source/certainty để giải quyết chênh số học.

### Bước 4 — Lập bảng đối chiếu theo phần nghĩa vụ

Một bảng làm việc nên có:

| Nhóm nghĩa vụ | Forecast gốc | Actual liên quan | Phần còn lại xác nhận | Chênh đã kết thúc | Reference |
|---|---:|---:|---:|---:|---|
| Thu khách hàng | +200 | +130 | +70 | 0 | Invoice/payment/bank |
| Lương | −80 | −78 | 0 | +2 so dự báo | Payroll/bank |
| Chi bị reject | −90 | 0 | −90 | 0 | Lệnh/reject/source |
| Khoản chưa ghép | Giá trị nguồn | Chưa xác định | Chưa chốt | Chưa chốt | Ngoại lệ cần kiểm |

Đối với phần chưa xác định, không đưa một số residual mặc định vào để làm khớp tổng. Cần ghi rõ câu hỏi còn thiếu và nguồn sẽ kiểm tiếp.

### Bước 5 — Xác định cơ chế cần xử lý

- Nguồn PO/invoice chưa cập nhật: kiểm follow-up và quy trình tạo flow.
- Accounting clearing chưa đúng: xử lý nghiệp vụ kế toán ở đúng chứng từ.
- Forecast cần đối chiếu sao kê: dùng cash flow reconciliation phù hợp.
- Memo đã có nguồn thay thế: xử lý hiệu lực/reconciliation theo loại memo.
- Kết quả đối chiếu có nhưng report vẫn tính: kiểm filter/profile và app.
- Actual đã nằm trong nền: sửa phạm vi công thức/báo cáo, không xóa actual.

Các nhánh có thể cùng xuất hiện. Một khoản có cả FI source sai trạng thái và một memo trùng vẫn cần xử lý cả hai nguyên nhân.

### Bước 6 — Kiểm phạm vi matching và phần dư

Kiểm bank account, currency, planning levels, khoảng ngày và thông tin nguồn được profile chọn. Xem job/rule đã tìm thấy một hay nhiều candidates.

Quyết định giữ phần còn lại dựa trên nghĩa vụ, không dựa vào việc hệ thống đề xuất một con số. Nếu dùng residual, bảo đảm không có nguồn khác cùng đại diện phần đó trong report.

Nếu chọn không residual vì dự báo đã kết thúc, lưu căn cứ như quyết toán payroll hoặc xác nhận hóa đơn đã xử lý đủ. Không dùng tùy chọn ấy để bỏ một khoản nợ chưa có quyết định hợp lệ.

### Bước 7 — Xử lý bằng chức năng được hỗ trợ

Thực hiện thay đổi trong phạm vi quyền và quy trình của doanh nghiệp. Giữ số bundle, log, trạng thái memo hoặc chứng từ source liên quan.

Không sửa trực tiếp bảng One Exposure hoặc thay amount để tạo kết quả khớp. Khi phải cập nhật/rebuild dữ liệu, khoanh phạm vi và biết điều kiện nguồn đã được sửa chưa.

SAP ghi nhận xóa PAY_N/REC_N có thể không giải quyết nguyên nhân vì Flow Builder có thể tạo lại dữ liệu nếu cơ sở clearing chưa đúng trong [KBA 3639886](https://userapps.support.sap.com/sap/support/knowledge/en/3639886). Do đó, xóa dòng phân tích không phải cách thay thế cho xử lý nguồn.

### Bước 8 — Kiểm tiêu thụ kết quả trên chính report đích

Chạy lại đúng profile/filter và snapshot theo mục tiêu. Đối chiếu danh sách flows được tính, không chỉ số dư cuối.

Cần thấy phần forecast đã được actual xác nhận không còn được tính thêm; phần còn lại vẫn tồn tại đúng một lần. Actual phải nằm ở đúng khoảng hoặc được phản ánh trong nền, theo công thức đã chọn.

Nếu hai app khác nhau, kiểm chính sách tiêu thụ kết quả và loại nguồn của từng app. Không dùng kết quả một app để khẳng định app khác đã xử lý tương tự.

### Bước 9 — Kiểm cả gross, net và số dòng

Lập tổng thu, chi và ròng trước/sau. Với thay đổi loại trùng, giải thích từng phần chênh và reference.

Net bằng nhau có thể che lỗi +100 và −100. Count giảm cũng chưa đủ, vì có thể đã loại nhầm một khoản độc lập cùng amount. Kiểm nhóm nghiệp vụ và dòng chi tiết bị thay đổi.

Với nhiều currency, kiểm riêng từng currency trước khi quy đổi tổng. Một chênh lệch tỷ giá hiển thị không phải bằng chứng duplicate.

### Bước 10 — Bàn giao phần đã giải thích và phần còn mở

Kết luận cần nêu:

- Nghĩa vụ nào đã được actual xác nhận, phần giá trị và bằng chứng.
- Forecast nào được giữ lại, vì sao và biểu hiện hiện hành ở nguồn nào.
- Chênh nào là forecast error đã kết thúc, phí hoặc khoản chưa xác minh.
- Số dư nền nào được dùng và actual nào đã nằm trong nền.
- Phần chưa hoàn tất, số tiền và người chịu trách nhiệm.

Không viết “đã loại hết trùng” nếu mới kiểm một tài khoản hoặc một khoảng ngày nhưng báo cáo toàn công ty còn nguồn khác chưa đối chiếu.

## 12. Bảng chẩn đoán và hướng xử lý

| Dấu hiệu | Khả năng cần kiểm | Bằng chứng quyết định | Hướng xử lý |
|---|---|---|---|
| Số dư giảm thêm đúng khoản vừa trả | Forecast cũ và actual cùng bị trừ | Reference cùng nghĩa vụ | Xử lý thay thế/đối chiếu, kiểm report |
| Sau trả một phần vẫn giữ toàn invoice forecast | Chưa phản ánh partial hoặc đọc sai tập mở | Invoice, payment và phần còn lại | Giữ đúng phần còn phải thu/chi |
| Bỏ toàn forecast sau một payment nhỏ | Loại quá mức | Tổng nghĩa vụ và amount thực hiện | Khôi phục phần còn hiệu lực bằng cơ chế phù hợp |
| Khoản đã clearing nhưng chưa có bank actual | Lệnh còn chuyển tiếp/chờ duyệt/reject | Payment, batch và bank status | Không coi clearing là bank settlement |
| Matching thành công nhưng report không đổi | Report không xét kết quả hoặc khác phạm vi | Profile/filter và dòng được tính | Kiểm lớp tiêu thụ kết quả |
| Job hoàn tất nhưng còn dòng chưa match | Nhiều candidate hoặc rule không khớp | Log và candidate references | Xử lý ngoại lệ, không ghép tùy ý |
| Hai khoản bằng tiền bị ghép sai | Matching chỉ dựa amount/date | Đối tác/reference/nguồn | Undo đúng bundle và đối chiếu lại |
| Chênh nhỏ luôn sinh residual | Dùng công thức thay quyết định nghiệp vụ | Căn cứ còn nợ hay đã kết thúc | Tách residual thật với forecast error |
| Actual 102 đối forecast 100 tạo thu dự kiến 2 | Phí bị biến thành residual sai | Dòng phí và payment details | Phân loại actual/phí đúng |
| PO và invoice cùng bị cộng toàn phần | Source lifecycle chưa đúng hoặc dữ liệu thủ công trộn lịch sử | PO item, phần invoiced | Giữ phần PO còn lại, xử lý nguồn |
| Memo vẫn tính sau nguồn chính thức | Chưa expiry/reconcile/deactivate đúng loại | Category/type và reference | Xử lý memo, không xóa nguồn chính thức |
| Số dư hiện tại đã có actual nhưng lại cộng actual | Sai số dư nền | Balance date/type và item inclusion | Sửa công thức/phạm vi báo cáo |
| Intraday và EoD cùng tạo gross flow | Hai ảnh phản ánh cùng giao dịch | Bank reference và hiệu lực nguồn | Kiểm cơ chế thay thế/nguồn được tính |
| Xóa flow rồi dữ liệu xuất hiện lại | Nguồn vẫn tạo cùng flow | Clearing/source và generation log | Chữa nguyên nhân nguồn |
| Sau return không còn forecast dù vẫn nợ supplier | Chỉ giữ lịch sử thanh toán, bỏ nghĩa vụ hiện hành | Return, xử lý FI và xác nhận nợ | Phản ánh lại đúng một nghĩa vụ |
| Forecast net 0 nên bị bỏ hết | Chỉ kiểm net, bỏ gross | Tổng thu/chi và danh sách nghĩa vụ | Giữ cả hai phía còn hiệu lực |

Các dấu hiệu là điểm bắt đầu điều tra. Không coi một nguyên nhân tìm được là giải thích toàn bộ chênh lệch nếu vẫn còn phần khác chưa nối được.

## 13. Kiểm soát ngăn lỗi tái diễn

### 13.1. Reference đi xuyên vòng đời

Khi tạo memo hoặc tích hợp dữ liệu dự báo, cần reference đủ để nối với nghĩa vụ nguồn. Một mô tả chung “chi supplier tháng 12” khó đối chiếu khi cùng supplier có nhiều khoản.

Không bắt buộc mọi ứng dụng chia sẻ một mã duy nhất, nhưng phải có đường nối rõ giữa các mã. Với payment gộp, giữ danh sách invoice/nguồn tạo tổng; với actual chia nhiều đợt, giữ liên kết về phần forecast.

### 13.2. Quy tắc phần còn lại và người chịu trách nhiệm

Mỗi loại forecast nên có cách cập nhật khi actual xuất hiện: nguồn tự điều chỉnh, đối chiếu, expiry hoặc quy trình kiểm thủ công. Nêu rõ ai xác nhận phần dư là nghĩa vụ thật hay forecast error.

Memo không nên tiếp tục hiệu lực vô thời hạn chỉ vì chưa có ai xem. Đồng thời, expiry theo ngày không tự chứng minh khoản đã được thực hiện; một khoản hết hiệu lực kỹ thuật nhưng vẫn còn nghĩa vụ phải được xử lý trong nguồn hiện hành phù hợp.

### 13.3. Trình tự tải dữ liệu và mốc báo cáo

Nếu bank statement đã nhập nhưng reconciliation hoặc flow update chưa hoàn tất, báo cáo ở giữa chuỗi có thể tạm tính dữ liệu chưa đồng nhất. Cần ghi mức độ cập nhật và chạy theo lịch vận hành phù hợp.

Không gọi mọi khác biệt trong khoảng thời gian xử lý là sai nghiệp vụ; cũng không coi chúng đương nhiên sẽ tự hết nếu log đang báo lỗi. Phải kiểm mốc hoàn tất thực tế của từng bước.

### 13.4. Bảng theo dõi ngoại lệ

| Nhóm ngoại lệ | Nội dung nên theo dõi |
|---|---|
| Có actual chưa tìm được forecast | Amount, bank/source reference, mục đích và có cần forecast liên quan không |
| Có forecast quá hạn chưa actual | Nghĩa vụ còn tồn tại, ngày kỳ vọng cập nhật và trạng thái source |
| Match nhiều candidate | Danh sách candidates và dữ kiện cần xác minh |
| Partial chưa chốt phần dư | Amount thực hiện, số còn nợ và người xác nhận |
| Report còn tính forecast đã reconciled | Profile/app, bundle và dòng tổng bị ảnh hưởng |
| Actual/forecast bị trùng kỹ thuật | Message/flow identifiers và thời điểm load |

Không đặt mục tiêu số ngoại lệ bằng 0 bằng cách ghép hàng loạt các cặp mơ hồ. Mục tiêu là mọi khoản có kết luận hoặc người xử lý rõ.

## 14. Bài thực hành độc lập

### 14.1. Dữ kiện

Company code D200 phân tích một kỳ gồm actual đã phát sinh và forecast còn lại. Đơn vị triệu VND; thu dương, chi âm. Số dư đầu kỳ trước actual là 800.

Không có ngoại tệ, thuế, overdraft hoặc dòng tiền khác. Căn cứ đã xác nhận các quan hệ trong bảng; hai khoản cùng amount không được coi là liên quan nếu đề không nêu.

Các forecast gốc:

| Mã | Nội dung | Giá trị | Tình trạng tại snapshot |
|---|---|---:|---|
| Q1 | Chi vật liệu cho supplier A | −160 | Đã được A1 thực hiện đủ |
| Q2 | Thu khách hàng B | +240 | A2 mới thu 150, còn phải thu 90 |
| Q3 | Chi lương | −100 | A3 chi 96; payroll xác nhận đã hoàn tất, không còn nợ 4 |
| Q4 | Chi tiện ích | −50 | Chưa thực hiện, còn dự kiến |
| Q5 | Thu khách hàng C | +40 | Chưa thu, không liên quan A4 |
| Q6 | Chi thiết bị | −80 | Có lệnh nhưng reject trước ghi Nợ, nghĩa vụ vẫn còn |
| Q7 | Memo cũ của chính Q1 | −160 | Hồ sơ xác nhận trùng, không phải nghĩa vụ mới |

Các actual trong kỳ:

| Mã | Nội dung | Amount | Căn cứ |
|---|---|---:|---|
| A1 | Thanh toán đủ Q1 | −160 | Reference supplier/payment/bank khớp |
| A2 | Thu một phần Q2 | +150 | Invoice/remittance/bank khớp |
| A3 | Chi lương Q3 | −96 | Payroll và bank xác nhận hoàn tất |
| A4 | Hoàn trả từ đối tác khác | +40 | Nghiệp vụ độc lập, không phải Q5 |
| A5 | Phí ngân hàng riêng | −3 | Statement xác nhận |

Giả định sau xử lý đúng, Q2 có một biểu hiện phần còn lại +90 được báo cáo sử dụng; không đồng thời giữ thêm một nguồn khác cũng +90.

Một người dùng đề xuất: “Cứ cộng tất cả forecast và actual để không bỏ sót; forecast net 0 thì cũng có thể bỏ toàn bộ phần dự báo.” Bạn cần kiểm hai phần của nhận định này bằng số.

### 14.2. Yêu cầu tự giải

1. Chọn actual và forecast còn hiệu lực sau khi loại trùng; giải thích từng forecast bị thay thế hoặc giữ lại.
2. Tính actual thu, actual chi và net; tính số dư sau actual.
3. Tính forecast thu còn lại, forecast chi còn lại và net. Net bằng 0 có nghĩa hết nghĩa vụ tương lai không?
4. Tính số dư cuối kỳ dự tính bằng cả nền đầu kỳ và nền sau actual.
5. Nếu cộng toàn bộ bảy forecast gốc với năm actual, kết quả sẽ là bao nhiêu? Phân tích phần sai.
6. Vì sao không ghép Q5 với A4, hoặc coi lệnh Q6 là actual?
7. Xử lý chênh Q3 là 4 như thế nào trong báo cáo dự kiến và trong phân tích forecast accuracy?
8. Nêu các kiểm tra cần làm nếu reconciliation đã có bundle nhưng report vẫn tính Q1 hoặc Q7.
9. Giả sử hiện còn FI residual source +90 của Q2 và người dùng tạo thêm residual memo +90 cùng phạm vi. Sai lệch số dư là bao nhiêu và cần kiểm gì trước khi xử lý?

Tự lập bảng trước khi đọc đáp án. Không tạo bút toán kế toán chỉ để đáp ứng công thức của bài tập.

## 15. Đáp án và diễn giải

### 15.1. Tập được tính

Giữ cả năm actual A1–A5 vì chúng là các dòng thực tế độc lập đã được xác minh.

Forecast còn hiệu lực:

| Khoản còn lại | Giá trị | Lý do |
|---|---:|---|
| Q2 phần chưa thu | +90 | 240 − 150, còn phải thu theo căn cứ |
| Q4 | −50 | Chưa thực hiện |
| Q5 | +40 | Chưa thu, khác A4 |
| Q6 | −80 | Lệnh bị reject trước ghi Nợ, còn nghĩa vụ |
| Tổng forecast còn lại | 0 ròng | Vẫn có cả thu và chi |

Q1 không còn tính thêm vì A1 đã thực hiện đủ. Q3 không còn forecast vì A3 là kết quả cuối cùng theo hồ sơ. Q7 không tính vì trùng Q1.

Tập chuẩn hóa có năm actual và bốn phần forecast còn hiệu lực. Đây là số nhóm phục vụ phép tính, không khẳng định mọi hệ thống SAP luôn có đúng chín dòng kỹ thuật cho dữ kiện này.

### 15.2. Actual và nền sau actual

~~~
Actual thu = 150 + 40 = 190
Actual chi theo trị tuyệt đối = 160 + 96 + 3 = 259
Actual net = 190 − 259 = −69
Số dư sau actual = 800 − 69 = 731
~~~

Phí 3 được giữ trong actual, không bị bỏ vì không có forecast trước đó. Actual +40 của A4 cũng được giữ, không tự mang danh nghĩa khoản thu Q5.

### 15.3. Forecast ròng bằng 0 vẫn còn việc phải theo dõi

~~~
Forecast thu còn lại = 90 + 40 = 130
Forecast chi còn lại = 50 + 80 = 130
Forecast net = 130 − 130 = 0
~~~

Có 130 dự kiến thu và 130 dự kiến chi. Bỏ toàn bộ vì net 0 sẽ mất thông tin theo ngày, theo đối tác và theo tài khoản cần tiền. Nếu thu đến sau chi, vị thế theo ngày còn có thể thiếu tiền dù tổng kỳ bằng 0.

### 15.4. Hai cách tính số dư

~~~
Từ đầu kỳ:
800 + (−69 actual) + 0 forecast net = 731

Từ nền sau actual:
731 + 0 forecast net = 731
~~~

Nếu dùng nền 731 rồi trừ actual −69 thêm lần nữa, sẽ ra 662 và thiếu giả 69. Actual vẫn được giữ để phân tích quá khứ, nhưng không cộng lại vào nền đã chứa nó.

### 15.5. Kết quả nếu cộng mọi forecast gốc

Không tính Q7 trước, sáu forecast Q1–Q6 có tổng:

~~~
−160 + 240 − 100 − 50 + 40 − 80 = −110
~~~

Thêm memo trùng Q7 −160 làm tổng forecast trong bảng sai thành −270. Cộng actual −69:

~~~
Ảnh hưởng nếu cộng mọi dòng = −270 − 69 = −339
Số dư cuối bị tính sai = 800 − 339 = 461
~~~

Kết quả đúng là 731, chênh 270. Các ảnh hưởng giữ thừa:

| Phần sai | Ảnh hưởng |
|---|---:|
| Q1 vẫn bị trừ sau khi A1 thực hiện | −160 |
| Q2 vẫn cộng cả phần đã thu 150 | +150 |
| Q3 vẫn giữ forecast cũ dù đã kết thúc | −100 |
| Q7 memo trùng Q1 | −160 |
| Tổng sai ròng | −270 |

Chênh 270 không phải khoản tiền mất tại ngân hàng. Nó đến từ cách chọn dữ liệu sai. Không tạo bút toán bù 270 để chữa report.

### 15.6. Q5/A4 và Q6

Q5 và A4 cùng +40 nhưng thuộc hai nghiệp vụ riêng, reference và đối tác khác nhau. Ghép chúng sẽ làm mất forecast thu +40 còn hợp lệ, khiến số dư dự tính giảm sai từ 731 xuống 691.

Q6 có lệnh nhưng không có bank debit và bị reject. Nó không thuộc actual ngân hàng trong đề. Nghĩa vụ −80 vẫn phải được thể hiện đúng một lần qua nguồn hiện hành, sau khi trạng thái payment/clearing cũ được xử lý nhất quán theo quy trình.

Không giữ vừa AP −80 vừa cash in transit −80 vừa memo −80 cho cùng nghĩa vụ nếu cả ba đều được report tính.

### 15.7. Chênh lương 4

Dự báo −100, actual −96, payroll xác nhận không còn nợ 4. Forecast còn lại là 0. Mức 4 được giữ như sai lệch ước tính thuận lợi trong phân tích accuracy của ca học.

Nếu tự tạo residual −4, forecast net sẽ thành −4 và số dư dự tính còn 727, sai so với căn cứ đề. Việc không tạo residual không tự là nghiệp vụ xóa nợ; đề đã xác nhận không còn khoản phải chi.

### 15.8. Bundle có nhưng report còn tính dòng cũ

Cần kiểm bundle gồm đúng Q1/A1 hay không, amount/currency/bank account và date range; kiểm trạng thái hiện tại và có undo không.

Sau đó xem report có dùng đúng profile và xét reconciliation result không, đang đọc snapshot nào và có bao gồm nguồn memo Q7 như một dòng riêng chưa được xử lý không. Đối chiếu Q1 không tự bảo đảm Q7 cũng được loại nếu memo là một đối tượng độc lập.

Nếu report dùng nguồn hoặc mô hình không tiêu thụ cùng kết quả, phải xử lý theo chức năng/phạm vi release đó. Không sửa label của dòng thành “reconciled” trong file xuất rồi coi hệ thống đã được chữa.

### 15.9. Residual bị tạo thêm hai lần

Q2 chỉ còn phải thu 90. Nếu report tính source +90 và residual memo +90 cùng đại diện phần này, dư thêm +90; số dư cuối thành 821 thay vì 731.

Trước khi xử lý, kiểm chúng có thật sự cùng nghĩa vụ và cùng phạm vi, nguồn nào phải tiếp tục được dùng, quan hệ bundle và cơ chế hiệu lực của memo/source. Không xóa dòng FI hoặc sửa invoice giảm 90 chỉ để bỏ một memo phân tích bị tạo thừa.

## 16. Hồ sơ hoàn tất cần chứng minh điều gì?

| Thành phần | Bằng chứng cần có |
|---|---|
| Phạm vi báo cáo | App/profile, company code, bank account, currency, date basis và snapshot |
| Số dư nền | Nguồn, loại balance, cutoff và actual đã được bao gồm |
| Quan hệ forecast–actual | Khóa nguồn, bank/payment reference và phần giá trị |
| Phần còn lại | Nghĩa vụ còn phải thu/chi, nguồn hiện hành và ngày kỳ vọng |
| Phần chênh không còn dự báo | Phí, sai số ước tính, điều chỉnh hoặc kết luận có căn cứ |
| Cơ chế SAP | Clearing, reconciliation bundle, memo validity hoặc source update liên quan |
| Kết quả | Tổng thu, chi, net, số dư trước/sau và danh sách dòng không còn tính thêm |
| Ngoại lệ | Phần chưa xác minh, số tiền, người phụ trách và bước tiếp theo |

Kết luận đạt yêu cầu không chỉ nói “số cuối đã khớp”. Nó phải chỉ ra mỗi phần nghĩa vụ đang được tính bằng biểu hiện nào, phần nào đã được actual xác nhận và vì sao không còn được tính như một forecast bổ sung.

Giữ dấu vết lịch sử giúp giải thích quá trình; chọn đúng tập còn hiệu lực giúp tính đúng vị thế hiện tại và tương lai. Hai yêu cầu này cần được đáp ứng cùng nhau.
