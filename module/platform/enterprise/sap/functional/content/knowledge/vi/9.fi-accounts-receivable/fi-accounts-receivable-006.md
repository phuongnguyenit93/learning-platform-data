# Thiết lập điều kiện nhắc nợ cùng quy trình xử lý khoản quá hạn

## Mục tiêu và phạm vi

Một khoản phải thu đã quá hạn chưa chắc được đưa vào lần nhắc nợ đang chạy. Ngày đến hạn, điều kiện của dunning procedure, lần nhắc trước, các block, khoản thu/credit liên quan và tham số của run đều có thể ảnh hưởng kết quả.

Bài này hướng dẫn SAP Functional FI-AR: thiết lập và kiểm chứng điều kiện nhắc nợ, giải thích proposal, rồi nối kết quả với quy trình xử lý khoản quá hạn. Mục tiêu là nhắc đúng khoản, đúng người nhận, đúng mức và đúng thời điểm theo quy trình được tổ chức chấp nhận.

Sau bài học, người học có thể:

- Phân biệt due date, days in arrears, grace days, dunning interval và dunning level.
- Đọc dunning data trong customer/BP theo company code và dunning area khi được dùng.
- Phân biệt dunning block của account, item và thay đổi chỉ áp dụng cho proposal hiện tại.
- Kiểm tra các tham số run, proposal, log, output và history.
- Xử lý các trường hợp đã thu nhưng chưa clearing, tranh chấp, trả thiếu và sai hạn trước khi tiếp tục nhắc nợ.
- Viết kết luận giải thích vì sao một khoản quá hạn được chọn hoặc bị loại.

Phạm vi là **FI-AR dunning cho customer accounts**, không phải FI-CA/Contract Accounting. Các sản phẩm này có thuật ngữ gần nhau nhưng cách gán procedure, chạy activity hoặc hạch toán phí có thể khác. Không lấy hướng dẫn FI-CA áp trực tiếp vào bài FI-AR.

Các giá trị cấu hình, mã và số tiền dưới đây là giả lập. Ca chính không tính phí, lãi, thuế, ngoại tệ hoặc xử lý pháp lý. Những lựa chọn đó chỉ được dùng khi có yêu cầu nghiệp vụ và quy trình thích hợp; bài không quy định mức phạt hoặc quyền thu phí.

Tên ứng dụng theo SAP S/4HANA; ECC, on-premise, Private Edition và Public Edition có thể khác giao diện, output và phạm vi chức năng. Bài chỉ hướng dẫn thiết kế/kiểm chứng trong môi trường học tập; không yêu cầu phát hành thư hoặc liên hệ khách hàng thật.

## 1. Quá hạn và đủ điều kiện nhắc nợ là hai phép kiểm tra

### 1.1. Quá hạn bắt đầu từ hạn thanh toán của khoản mục

Đọc net due date của invoice/open item từ chứng từ. Hạn này phụ thuộc baseline date, payment terms và các điều kiện thực tế đã được lưu, không chỉ ngày in invoice.

Phép tính đơn giản cho ca dùng ngày lịch:

```text
Days in arrears trước các điều kiện dunning
    = Dunning date − Net due date
```

Ngày 15/12, invoice đến hạn 12/12 có chênh 3 ngày; invoice đến hạn 20/12 chưa quá hạn. Không dùng “đã tạo invoice 30 ngày” để thay thế due date nếu payment terms cho phép hạn khác.

Dunning date là ngày dùng để tính trong lần chạy, không mặc định luôn bằng ngày người dùng bấm nút.

### 1.2. Dunning eligibility còn có nhiều điều kiện

| Kiểm tra | Câu hỏi |
|---|---|
| Phạm vi run | Đúng company code, customer, cutoff và các điều kiện chọn chưa? |
| Master data | Có procedure phù hợp ở company code/dunning area đang dùng không? |
| Dunning interval | Đã đủ thời gian từ lần nhắc trước theo lịch sử áp dụng chưa? |
| Item | Có còn mở, đến hạn, qua grace days và không bị block không? |
| Account | Đã đạt điều kiện tối thiểu của account và các kiểm tra balance chưa? |
| Level | Ngưỡng ngày, lịch sử level, giới hạn và minimum amount/percentage cho kết quả nào? |
| Output | Có điều kiện tạo notice và cấu hình người nhận/form đúng không? |
| Nghiệp vụ hiện tại | Có tiền chưa phân bổ, credit, dispute hoặc thay đổi sau proposal cần xử lý không? |

Một báo cáo aging liệt kê overdue items là đầu vào kiểm tra, không phải bản sao dunning proposal.

SAP Learning nêu các lý do khoản quá hạn không xuất hiện trong proposal, như thiếu procedure, account/item block, chưa đủ interval, còn grace days hoặc balance không phù hợp. [SAP Learning — Executing the Dunning Process](https://learning.sap.com/courses/closing-activities-in-receivables-management/executing-the-dunning-process_d355e4f8-e5cc-485e-b887-3a3ad51ca0a1).

### 1.3. Nhắc nợ không thay thế xử lý công nợ

Một notice không phải incoming payment và không tự clearing invoice. Trong ca không phí/lãi của bài, tạo proposal hoặc notice không phải bút toán thu tiền, xóa nợ hoặc credit memo.

Nếu khách đã chuyển tiền nhưng payment chưa được phân bổ, cần kiểm chứng và xử lý khoản thu. Nếu invoice sai, cần giải quyết chứng từ nguồn. Gửi thêm notice không sửa các vấn đề đó.

## 2. Ba nơi đặt điều kiện: cấu hình, master data và line item

SAP mô tả dunning settings nằm ở cấu hình/chương trình, customer master và document. Phải đọc cả ba lớp để giải thích kết quả, thay vì chỉ tìm một trường procedure. [SAP Help — Settings for Dunning: Overview, SAP S/4HANA on-premise](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/d56edf94353d4beeabb7f9b90adf081a/0ceecd53d7667514e10000000a174cb4.html).

### 2.1. Cấu hình dunning procedure

Procedure là bộ quy tắc cách nhắc nợ. Những nhóm cần xác nhận gồm:

| Nhóm | Điều cần quyết định/kiểm tra |
|---|---|
| Interval | Khoảng tối thiểu giữa các lần account được nhắc |
| Levels | Số cấp và ngưỡng days in arrears của từng cấp |
| Grace/minimum arrears | Điều kiện ở item và account |
| Amount thresholds | Minimum amounts/percentages theo level và currency phù hợp |
| Repeat notice | Khi dữ liệu không đổi có tiếp tục nhắc theo Always Dun không? |
| Text/form | Nội dung, mức nhắc, ngôn ngữ, company code và grouping |
| Người nhận/người gửi | Customer/alternative recipient, clerk, sender data |
| Special G/L | Loại nào được đưa vào dunning khi phạm vi triển khai sử dụng |
| Phí/lãi | Có dùng không, theo điều kiện nào; không tự bật từ ví dụ |
| Cấu hình company code | Nhóm notice theo account/area/level và các tùy chọn liên quan |

SAP FI-AR hỗ trợ procedure có nhiều levels, tối đa chín trong phạm vi chuẩn được tài liệu mô tả. Không cần dùng đủ chín cấp; thiết kế phải phản ánh quy trình thu hồi công nợ. [SAP Learning — Configuring the Dunning Program](https://learning.sap.com/courses/configuring-additional-settings-in-financial-accounting-in-sap-s-4hana/configuring-the-dunning-program).

### 2.2. Customer/BP master data

Trong S/4HANA, đọc FI Customer theo đúng company code, phần correspondence/dunning hoặc vùng tương ứng của ứng dụng. Những dữ liệu cần chú ý:

- Dunning procedure.
- Dunning block nếu có.
- Last dunning date và dunning level từ lịch sử áp dụng.
- Dunning clerk, recipient hoặc grouping khi được dùng.
- Dunning area và dữ liệu tương ứng nếu hệ thống sử dụng.
- Các thông tin nhận diện, địa chỉ/ngôn ngữ và phạm vi customer liên quan.

SAP nêu procedure được gán cho customer ở company code level; dunning block có thể đặt tại customer hoặc tại line item. [SAP Learning — Identifying Key Fields for Dunning](https://learning.sap.com/courses/closing-activities-in-receivables-management/identifying-key-fields-for-dunning_e3259ef6-4334-411e-a923-4122a43fe7ac).

Có procedure ở V100 không chứng minh dữ liệu V200 đã tương tự. Nếu payer/customer trên FI khác sold-to trên nguồn SD, đọc đúng account đang mang khoản phải thu.

### 2.3. Line item data

| Trường/thuộc tính | Vì sao cần |
|---|---|
| Net due date, baseline/payment terms | Xác nhận khoản thực sự quá hạn tại dunning date |
| Open/cleared status | Không nhắc như khoản còn nợ nếu đã được xử lý theo phạm vi |
| Amount, currency, debit/credit | Tính nghĩa vụ và credit/payments liên quan |
| Dunning block | Ngăn riêng khoản mục khi phù hợp |
| Dunning key | Hạn chế hoặc cách hiển thị đặc thù theo cấu hình |
| Dunning level/date | Đọc lịch sử và khả năng tăng cấp |
| Dunning area | Đảm bảo item thuộc đúng phạm vi nhắc |
| Invoice reference/source | Nối credit, partial/residual và lý do tranh chấp |

Dunning block khác posting block, payment block hoặc sales/billing block. Chúng có thể có ảnh hưởng liên quan trong một số nhánh, nhưng không được coi là cùng một trường.

## 3. Phân biệt các điều kiện về ngày

### 3.1. Dunning interval là khoảng cách giữa các lần nhắc

Interval không phải số ngày kể từ invoice date. Nó kiểm tra khoảng thời gian từ lần nhắc trước của account/phạm vi đang xét.

Ví dụ độc lập: last dunning date 01/12, interval 14 ngày. Ngày 14/12 mới 13 ngày, chưa đạt; ngày 15/12 đạt 14 ngày. Việc có invoice mới quá hạn không tự bỏ qua interval.

SAP mô tả interval là số ngày tối thiểu phải trôi qua trước khi account được dunned lại; nếu chưa đủ thì account không được nhắc dù có overdue items. [SAP Help — Dunning Frequency and Dunning Interval, SAP ERP](https://help.sap.com/docs/SAP_ERP_SPV/72b431fb78a649da9c8b46951e64fb88/baebd353ca9f4408e10000000a174cb4.html).

Trong Public Edition, thông báo “dunning frequency not reached” cũng cần được giải thích bằng procedure và last dunning date. Không giảm interval chung chỉ để một customer xuất hiện ngay trong run. [SAP Support — KBA 3338192](https://userapps.support.sap.com/sap/support/knowledge/en/3338192).

### 3.2. Grace days là điều kiện nhắc ở cấp item

Grace days cho phép một khoảng xử lý sau due date trước khi khoản mục được coi là phù hợp để nhắc trong nhánh đó.

Ví dụ độc lập: dunning date 15/12, due date 12/12, grace 5 ngày. Khoản mục mới chênh 3 ngày và còn trong grace theo điều kiện đã cho. Không gọi nó là lỗi vì aging đã ghi 3 ngày overdue nhưng proposal chưa chọn.

Đặt grace không có nghĩa sửa net due date đã lưu trên invoice. Khi giải thích, ghi riêng hạn gốc và điều kiện dunning.

### 3.3. Minimum days in arrears của account là kiểm tra khác

Account có thể chỉ được nhắc khi ít nhất một item đạt mức tối thiểu cho account. Sau khi account đủ điều kiện, các item khác vẫn được đánh giá theo grace và điều kiện item riêng; không dùng minimum của account làm một bộ lọc độc lập giống nhau cho mọi dòng.

SAP Help phân biệt line item grace days với minimum days in arrears của account, và minh họa việc account đạt điều kiện nhờ khoản quá hạn lâu nhất, còn chỉ các item đủ điều kiện riêng được nhắc. [SAP Help — Grace Days for Line Items and Minimum Days in Arrears for Accounts, SAP ERP](https://help.sap.com/docs/SAP_ERP/72b431fb78a649da9c8b46951e64fb88/bdebd353ca9f4408e10000000a174cb4.html).

Khi có cả hai tham số, xem log và tài liệu field để biết cách hệ thống áp dụng. Không tự cộng/trừ chúng thành một ngưỡng chung rồi dùng cho mọi trường hợp.

## 4. Levels, lịch sử và số tiền

### 4.1. Ngưỡng ngày không phải kết luận duy nhất về level

Một item có days in arrears phù hợp ngưỡng cấp cao vẫn cần được đối chiếu với lịch sử và các giới hạn. Trong hành vi chuẩn được SAP mô tả, dunning program chỉ tăng level của line item từng cấp từ level trước; proposal cũng có giới hạn chỉnh level.

SAP Help giải thích cách xác định level theo ngưỡng ngày, lịch sử tăng cấp và việc lưu level khi in notice. Không tự suy “quá hạn 60 ngày nên lần đầu chắc chắn nhảy thẳng cấp cao nhất”. [SAP Help — Determining Dunning Levels, SAP ERP](https://help.sap.com/docs/SAP_ERP/72b431fb78a649da9c8b46951e64fb88/c6ebd353ca9f4408e10000000a174cb4.html).

Dunning key của item có thể đặt hạn chế theo thiết kế; nếu có, đọc cùng procedure. Không chỉnh dunning history thủ công chỉ để làm thư có giọng mạnh hơn.

### 4.2. Minimum amount/percentage có thể ảnh hưởng cấp nhắc

Một khoản quá hạn nhỏ có thể không đạt điều kiện amount cho một level dù đủ ngày. Kiểm tra currency, amount threshold và percentage tương ứng; không coi mọi threshold đều là bộ lọc “có/không có thư” theo cùng cách.

Trong ví dụ chính, các ngưỡng amount/percentage được giả định không làm giảm hoặc loại level. Nếu hệ thống thật có ngưỡng, phải dùng giá trị và log thực tế trước khi so kết quả.

### 4.3. Level account và level từng item

Khi các item được gộp thành một notice theo account, account có thể mang mức cao nhất của các item được nhắc và text theo mức đó. Cấu hình tách notice theo level/area/grouping tạo cách trình bày khác.

Do đó, một thư cấp 2 không có nghĩa mọi item trong thư đều đã đạt cấp 2. Cần xem level ở từng dòng và quy tắc grouping.

### 4.4. Always Dun và Print All Items không cùng mục đích

Always Dun liên quan việc có tạo notice khi dữ liệu không đổi, vẫn chịu interval. Print All Items liên quan những dòng được in; một dòng xuất hiện như thông tin không mặc nhiên là một overdue item đang bị nhắc.

SAP mô tả các lựa chọn này theo level, bao gồm việc in thêm items và thời hạn thanh toán ghi trên notice. [SAP Help — Dunning Levels: Additional Specifications, SAP ERP](https://help.sap.com/docs/PRODUCT_ID/72b431fb78a649da9c8b46951e64fb88/d2ebd353ca9f4408e10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=6.06.latest).

Không đếm mọi dòng trên bản in rồi coi đó là toàn bộ danh sách phải thu quá hạn hoặc toàn bộ danh sách items đã dunned.

## 5. Thiết lập một quy trình nhắc nợ có thể kiểm chứng

### 5.1. Chuyển yêu cầu nghiệp vụ thành điều kiện cụ thể

Trước khi nhập cấu hình, cần có bộ quyết định đủ rõ:

| Quyết định | Cách diễn đạt kiểm chứng được |
|---|---|
| Phạm vi | Customer của company code nào; normal items hay có special G/L? |
| Thời điểm bắt đầu | Due date nào, grace bao nhiêu, minimum arrears account bao nhiêu? |
| Tần suất | Interval tối thiểu từ lần nhắc trước |
| Mức nhắc | Số levels, ngưỡng ngày và cách tăng cấp theo lịch sử |
| Khoản nhỏ | Amount/percentage thresholds và currency liên quan |
| Ngoại lệ | Ai xác nhận tranh chấp, block ở account hay item, khi nào rà soát lại? |
| Nội dung | Form/text/ngôn ngữ, người nhận, sender và thông tin thanh toán |
| Phát hành | Ai kiểm tra proposal, output và history theo quy trình tổ chức? |
| Sau nhắc | Ai theo dõi tiền về, lời hứa trả, dispute hoặc bước phối hợp tiếp? |

Không dùng “nhắc khách chậm trả” như đặc tả đủ để cấu hình. Cần biết chậm so với ngày nào, đối tượng nào bị block và lần trước đã nhắc khi nào.

### 5.2. Tạo/điều chỉnh procedure đúng môi trường

Ở on-premise/Private Edition, có thể dùng nhánh IMG cho Accounts Receivable and Accounts Payable → Business Transactions → Dunning theo quyền cấu hình. Ở Public Edition, dùng configuration activity được cung cấp cho release và role của dự án.

Một trình tự học tập phù hợp:

1. Xác nhận procedure tham chiếu có gần yêu cầu không.
2. Tạo/điều chỉnh procedure test theo quy định naming/transport của môi trường.
3. Duy trì general settings, levels, thresholds và những tùy chọn output cần dùng.
4. Xác nhận company code-specific settings và form/text/người gửi.
5. Gán procedure vào đúng customer/company code hoặc area.
6. Chuẩn bị các item có due date, history và block đã biết.
7. Chạy proposal giới hạn phạm vi rồi so expected result với log.
8. Chỉ kiểm chứng notice/output trong phạm vi test được phép.

Không đổi procedure dùng chung đang phục vụ nhiều customer chỉ để giải quyết một ngoại lệ cục bộ. Nếu thật sự thay đổi chính sách chung, cần đánh giá phạm vi khách hàng và lần chạy bị ảnh hưởng.

### 5.3. Dunning area là tùy chọn tổ chức

Dunning area được dùng khi trong một company code có nhiều đơn vị phụ trách nhắc nợ và cần xử lý riêng. Nó có thể tương ứng một division hoặc sales organization, nhưng không tự động đồng nghĩa với sales area.

SAP nêu thông thường có thể dunning theo company code, không bắt buộc tạo dunning areas. Khi dùng area, procedure và notice có thể được kiểm soát riêng theo area. [SAP Help — Dunning Areas, SAP S/4HANA on-premise](https://help.sap.com/docs/sap_s4hana_on-premise/3cb1182b4a184bdd93f8d62e3f1f0741/e4ebd353ca9f4408e10000000a174cb4.html).

Khi area được triển khai, kiểm tra cả assignment trên item và dữ liệu master tương ứng. SAP ERP mô tả item cần có dunning area phù hợp để được xem xét trong run theo area đó; dữ liệu có thể được nhập hoặc chuyển từ ứng dụng nguồn theo thiết kế. [SAP Help — Assigning Line Items to Dunning Areas, SAP ERP](https://help.sap.com/docs/SAP_ERP/72b431fb78a649da9c8b46951e64fb88/f3ebd353ca9f4408e10000000a174cb4.html?q=account+field+status+group&version=6.17.latest).

Không thêm một area tùy ý vào item chỉ để làm nó xuất hiện trong proposal.

### 5.4. Block cần có lý do và điểm rà soát

| Nhu cầu | Phạm vi thường cần xem |
|---|---|
| Chỉ một invoice đang tranh chấp | Item-level block hoặc loại trừ run hiện tại theo quy trình |
| Toàn account cần tạm ngừng nhắc | Account-level block nếu được chấp nhận |
| Chỉ lần chạy này cần chờ xác nhận | Thay đổi trong proposal hiện tại, phân biệt với master/item lâu dài |
| Vấn đề đã được giải quyết | Xác minh dữ liệu nguồn, gỡ block đúng phạm vi và chạy kiểm chứng lại |

Block không xóa khoản phải thu và không tự tạo credit memo. Danh sách blocked items vẫn phải được quản lý để tránh khoản quá hạn bị quên.

Nếu chỉ block trong proposal, đừng báo với nhóm nghiệp vụ rằng customer đã được block lâu dài trong master. Hai nơi có vòng đời khác nhau.

## 6. Tham số của dunning run

| Tham số | Vai trò |
|---|---|
| Run date / Run-on date | Nhận diện/lập lịch run theo chức năng |
| Identification | Phân biệt các run cùng ngày |
| Dunning date | Ngày dùng tính arrears và thể hiện trên notice theo nhánh |
| Documents posted up to | Cutoff theo posting date của chứng từ được xem xét |
| Company code | Phạm vi kế toán |
| Customer/account restrictions | Giới hạn đối tượng cho run |
| Free selections | Các điều kiện bổ sung có thể làm tập chọn hẹp hơn |
| Log/output options | Bằng chứng kiểm tra và xử lý output |

SAP Help mô tả dunning date là cơ sở tính days in arrears, còn Documents posted up to dùng posting date làm cutoff; các điều kiện chọn bổ sung tiếp tục giới hạn tập account/documents. [SAP Help — Setting Dunning Parameters, SAP ERP](https://help.sap.com/docs/PRODUCT_ID/72b431fb78a649da9c8b46951e64fb88/34ecd353ca9f4408e10000000a174cb4.html).

Đổi dunning date không chỉ đổi chữ trên thư; nó có thể đổi kết quả ngày quá hạn. Copy run cũ cũng có thể giữ lại customer restrictions hoặc free selections không còn phù hợp.

Trong test, giới hạn một số customer và dùng additional log có mục tiêu. Không bật log chi tiết cho mọi account lớn chỉ để tìm một item nếu có thể tái hiện nhỏ hơn.

## 7. Ca chính: phải thu mở 20 triệu, chỉ 12 triệu đủ điều kiện

### 7.1. Procedure và phạm vi giả lập

Company code V100, customer C100 có procedure ZDUN. Các giá trị sau được dựng cho bài, không phải mã procedure chuẩn của SAP:

| Thuộc tính | Giả định của ca |
|---|---|
| Dunning date | 15/12/2026 |
| Documents posted up to | 14/12/2026 |
| Run identification | AR01 |
| Phạm vi | Chỉ V100/C100, normal customer items |
| Dunning area | Không dùng |
| Last dunning date account | 01/12/2026 |
| Interval | 7 ngày |
| Grace days item | 0 |
| Minimum days in arrears account | 7 ngày |
| Ngưỡng level 1/2/3 | 1 / 15 / 30 ngày |
| Amount/percentage thresholds | Không làm giảm/loại kết quả level trong dữ kiện |
| Phí/lãi | Không sử dụng |
| Blocks account | Không có |
| Thu tiền tự động/payment method đặc biệt | Không có nhánh làm thay đổi selection |
| Grouping/output | Một notice cho account; không tách theo level, không in thêm items chưa đến hạn |
| Điều kiện tạo notice | Thỏa mãn trong ca vì có thay đổi level/item từ lần trước |

Các ngày quá hạn được tính bằng ngày lịch theo phép tính đơn giản. Không có ngoại tệ, credit items, special G/L, partial/residual, reversal hoặc ngoại lệ khác.

### 7.2. Dữ kiện khoản mục

Tất cả invoice actual đã post, nhưng cutoff và trạng thái có thể loại chúng khỏi run:

| Item | Amount (VND) | Net due date | Posting date | Trạng thái/lịch sử cần biết |
|---|---:|---|---|---|
| I1 | 10.000.000 | 25/11/2026 | Trước cutoff | Open; last item level 1 |
| I2 | 2.000.000 | 12/12/2026 | Trước cutoff | Open; chưa được dunned |
| I3 | 3.000.000 | 20/12/2026 | Trước cutoff | Open; chưa đến hạn |
| I4 | 4.000.000 | 01/12/2026 | Trước cutoff | Open; item dunning block do tranh chấp đã được ghi nhận |
| I5 | 1.000.000 | 10/12/2026 | 15/12/2026 | Open nhưng post sau cutoff 14/12 |
| I6 | 5.000.000 | 20/11/2026 | Trước cutoff | Đã được clearing ngày 13/12 |

Không có dữ kiện cần sửa due date. Block I4 đang có căn cứ và chưa được gỡ. I6 đã có bằng chứng clearing tương ứng, không chỉ là lời xác nhận chuyển tiền.

Tổng phải thu còn mở tại mốc dữ kiện là 10 + 2 + 3 + 4 + 1 = **20.000.000 VND**. I6 đã được xử lý nên không cộng vào open balance.

### 7.3. Kiểm tra account trước

Customer có procedure, không account block và đã qua 14 ngày từ last dunning date 01/12 tới 15/12, lớn hơn interval 7. I1 quá hạn 20 ngày và đạt điều kiện minimum arrears account 7 ngày.

Điều này mở khả năng nhắc account, không có nghĩa mọi item của account đều được nhắc.

### 7.4. Kiểm tra từng item và level

| Item | Chênh ngày tại 15/12 | Dự kiến của ca |
|---|---:|---|
| I1 | 20 ngày | Đủ điều kiện; từ level 1 lên level 2 theo ngưỡng/lịch sử đã cho |
| I2 | 3 ngày | Đủ điều kiện item, level 1; account đã đạt minimum nhờ I1 |
| I3 | Chưa đến hạn | Không đưa vào tập dunned items của ca |
| I4 | 14 ngày | Bị item block, không được nhắc trong trạng thái đã cho |
| I5 | 5 ngày | Ngoài cutoff posting date, không được chọn |
| I6 | Đã cleared | Không còn là open receivable của tập |

Điểm dễ nhầm là I2: nó chưa quá hạn 7 ngày nhưng 7 là minimum ở **account**, không phải ngưỡng riêng bắt mọi item đều phải đạt 7. Ca đã chọn grace 0 và level 1 từ 1 ngày, account được kích hoạt bởi I1.

Bảng này là expected result theo toàn bộ giả định, không phải công thức áp cho procedure có grace, minimum amounts, payment method hoặc history khác.

### 7.5. Proposal và preview dự kiến

Tập dunnable items của ca: I1 10 triệu và I2 2 triệu, tổng **12.000.000 VND**. Account level dự kiến 2 trong nhánh grouping của bài; I1 vẫn level 2 và I2 level 1.

Không kết luận “thiếu 8 triệu trên notice” chỉ vì open balance là 20 triệu. Phần 8 triệu có lý do riêng:

- I3 3 triệu chưa đến hạn.
- I4 4 triệu đang bị dunning block.
- I5 1 triệu ngoài cutoff của run.

I6 5 triệu đã cleared không nằm trong open balance 20 triệu ban đầu.

Preview cần cho thấy đúng recipient, company code, currency, invoice references, các amount và text của level áp dụng. Vì ca không phí/lãi, không có dòng phí/lãi phát sinh từ các tùy chọn đó.

### 7.6. Proposal chưa phải history đã cập nhật hoặc thư đã gửi

Ở giai đoạn proposal, level đã được xác định cho lần chạy nhưng chưa được đồng nhất với bước cập nhật cuối cùng. SAP mô tả dunning levels/date được ghi vào account/item khi tạo/in notice theo quy trình, sau phần proposal. [SAP Learning — Running the Dunning Program](https://learning.sap.com/courses/configuring-additional-settings-in-financial-accounting-in-sap-s-4hana/running-the-dunning-program).

Khi notice của ca được tạo đúng theo bước cuối, kiểm tra I1/I2 và history của run. Trong nhánh đã cho, dữ liệu phản ánh I1 level 2, I2 level 1, account level 2 và ngày nhắc 15/12 cho phần được xử lý.

Bút toán phải thu actual của ca không vì vậy giảm từ 20 xuống 8 hoặc về 0. Dunning không phải payment/clearing trong tình huống này.

Output đã được tạo/in cũng chưa tự chứng minh email hoặc bản thư đã đến đúng người nhận. Cần kiểm tra trạng thái kênh output được tổ chức sử dụng.

### 7.7. Một vài thay đổi làm kết quả khác

| Thay đổi độc lập | Điều cần kết luận |
|---|---|
| Last dunning date thành 12/12, interval vẫn 7 | Chưa đủ khoảng cách ngày trong ca; kiểm tra account selection |
| Customer không có procedure | Không dùng expected proposal cũ; bổ sung đúng master data nếu yêu cầu |
| I4 được giải quyết tranh chấp và gỡ block hợp lệ | Đánh giá lại run/proposal phù hợp, không tự coi proposal cũ đã cập nhật |
| I1 đã được thu và clearing sau khi proposal tạo | Kiểm tra dữ liệu mới, cutoff và proposal trước khi phát hành |
| Bật Print All Items hoặc grouping khác | Danh sách in có thể khác tập dunned items; đọc status/level từng dòng |
| Đổi minimum amounts/percentages | Cần tính lại kết quả level và log, không giữ bảng dự kiến 12 triệu một cách máy móc |

Các nhánh thay đổi độc lập không được cộng chung thành một lần chạy giả định mới.

## 8. Quy trình chạy và kiểm tra proposal trước notice

### Bước 1 — Kiểm tra dữ liệu công nợ nguồn

Đọc customer line items trong đúng company code và thời điểm. Xác nhận invoice actual, due date, amount/currency, credit memo, partial/residual, payment on account, clearing và reversal liên quan.

Nếu bắt đầu từ aging report, mở item cụ thể để biết hạn và số còn lại được tính thế nào. Không dùng ngày invoice hoặc số gross ban đầu thay cho nghĩa vụ còn mở sau các khoản đối ứng.

### Bước 2 — Kiểm tra master data và procedure

Mở FI Customer theo company code; kiểm tra procedure, account block, last dunning date, level và recipient/clerk. Nếu dùng dunning area, kiểm tra đúng area của item và master.

Đọc procedure thực tế được gán, không chỉ procedure mẫu trong tài liệu dự án. Một customer chưa được đổi assignment có thể vẫn chạy theo bộ quy tắc cũ dù cấu hình mới đã tồn tại.

### Bước 3 — Khóa tham số run

Lưu run date/ID, dunning date, posting cutoff, company code, customer restrictions và free selections. Đặc biệt khi copy run cũ, đọc lại từng điều kiện hạn chế.

Đối với kiểm thử, không bật tự động output ngay nếu mục tiêu là rà soát proposal. Nếu nhánh được cấu hình tạo/in notice ngay sau run, cơ hội chỉnh proposal theo quy trình đó có thể khác.

### Bước 4 — Tạo proposal và xem log

Xem account được chọn, item được chọn, level dự kiến và các danh sách blocked/exceptions. Khi thiếu một item, đi từ lý do trong log về master/item/parameter, không tự gỡ tất cả block.

SAP Help mô tả quá trình chọn account và items được nhắc theo các điều kiện của chương trình. Dùng danh sách/log để kiểm chứng quyết định của hệ thống thay vì chỉ so tổng tiền cuối. [SAP Help — Determining the Accounts and Items to be Dunned, SAP S/4HANA on-premise](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/a8ebd353ca9f4408e10000000a174cb4.html).

Bằng chứng tối thiểu cho một khoản bị loại nên có khóa FI/item, điều kiện đang áp dụng và thông báo/lý do cụ thể. “Không lên proposal” chỉ là quan sát, chưa phải nguyên nhân.

### Bước 5 — Rà soát ngoại lệ nghiệp vụ

Kiểm tra các khoản đang được đối chiếu payment, tranh chấp, chờ credit hoặc có lời hứa trả. Phân biệt:

- Dữ liệu actual đã thay đổi: có payment/clearing/credit posted.
- Thông tin nghiệp vụ đã được xác nhận nhưng chưa hạch toán: cần xử lý có theo dõi.
- Một lời báo chưa được kiểm chứng: chưa sửa số dư hoặc trạng thái kế toán chỉ từ lời báo đó.

Đừng phát hành một notice mà nhóm AR đã biết có vấn đề phân bổ, chỉ vì chương trình chưa tự phát hiện được vấn đề.

### Bước 6 — Chỉnh proposal đúng vòng đời

Trong nhánh proposal được rà soát, có thể block account/item cho run hiện tại hoặc điều chỉnh level trong giới hạn ứng dụng và quy trình. Các thay đổi đó không đồng nghĩa master/item đã được thay lâu dài.

SAP mô tả việc chỉnh dunning proposal là một phần riêng của quy trình; cần phân biệt dữ liệu proposal hiện tại với dữ liệu gốc. [SAP Help — Editing Dunning Proposals, SAP S/4HANA on-premise](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/3decd353ca9f4408e10000000a174cb4.html).

Nếu sửa master hoặc document sau khi proposal đã tạo, không mặc định proposal tự phản ánh mọi thay đổi. Xác minh cách refresh/tái tạo run chưa phát hành theo ứng dụng; giữ dấu vết để tránh nhắc trùng.

Proposal không dùng nữa cũng cần được xử lý đúng quy trình vì có thể giữ items trong phạm vi run. Không xóa lịch sử của notice đã phát hành chỉ để chạy lại với kết quả mong muốn.

### Bước 7 — Preview và kiểm tra output

So với source items và điều kiện đã duyệt:

| Nội dung | Kiểm tra |
|---|---|
| Recipient | Đúng customer/alternative recipient và địa chỉ/kênh phù hợp |
| Company/sender | Đúng đơn vị gửi, thông tin liên lạc và dữ liệu tài khoản nhận tiền |
| Ngôn ngữ và form | Đúng cấu hình, không dùng text nhầm level |
| Invoice list | Đúng reference, amount, due date và các credit/payments cần thể hiện |
| Tổng tiền | Khớp tập items và cách tính của notice |
| Phí/lãi | Chỉ có khi được sử dụng đúng trong phạm vi; ca chính không có |
| Level/text | Phù hợp item/account grouping, không coi mọi dòng cùng một level |
| Thời điểm | Phù hợp dunning date và dữ liệu mới nhất cần xét |

Preview không tự chứng minh notice đã được phát hành. Trong môi trường học tập, có thể dừng ở output test theo quyền được giao.

### Bước 8 — Tạo notice, kiểm tra history và kênh output

Sau bước cuối của nhánh được sử dụng, xác nhận status, log/output và dunning history. Kiểm tra last dunning date/level của account và các items thực sự được dunned.

SAP Public Edition có các nhánh automatic, semiautomatic và manual với Create Dunning Notices/My Dunning Proposals cùng chức năng xem history. Không áp một trình tự nút duy nhất cho mọi nhánh. [SAP Help — Creating Dunning Notices, Public Edition](https://help.sap.com/docs/SAP_S4HANA_CLOUD/f86dc2eb1f8b48c880a7607213104b27/6d8815a51b9541c8b0446e11ccdcdd19.html?locale=pt-BR&state=PRODUCTION&version=2608.500).

Đối với ECC và nhiều hệ thống on-premise/Private Edition, người dùng quen thuộc với F150; ở S/4HANA có thể thấy Create Dunning Notices qua Fiori/GUI for HTML. Tên ứng dụng không bảo đảm mọi output option đều giống nhau.

### Bước 9 — Theo dõi sau nhắc

Notice là một sự kiện trong hồ sơ thu hồi công nợ. Ghi tiếp payment received, allocation/clearing, dispute resolution, promise hoặc lần follow-up kế tiếp theo quy trình.

Khi tiền về, xử lý bằng nghiệp vụ incoming payment/clearing phù hợp. Không sửa dunning level thành 0 để làm như khoản phải thu đã được trả.

## 9. Quy trình xử lý khoản quá hạn theo nguyên nhân

### 9.1. Khách báo đã trả

Thu thập khóa/amount/ngày/reference của khoản chuyển được cung cấp, rồi kiểm tra:

1. Tiền có trong bằng chứng ngân hàng không?
2. FI đã ghi nhận payment chưa?
3. Payment vào đúng customer/company code hay G/L trung gian?
4. Có on-account credit hoặc partial payment chưa phân bổ không?
5. Invoice đã clearing đúng hay đang ghép với invoice khác?
6. Dunning proposal được tạo trước hay sau thay đổi đó?

Nếu tiền đã post mà chưa phân bổ, xử lý clearing đúng theo căn cứ. Không tạo payment mới chỉ để invoice biến mất khỏi danh sách quá hạn. Đồng thời xử lý proposal chưa phát hành cho phù hợp, thay vì coi notice cũ luôn đúng.

### 9.2. Chỉ thanh toán một phần

Invoice gross còn mở không luôn bằng số còn cần đòi. Với partial payment, invoice và credit payment có thể cùng mở; với residual item, invoice gốc cleared nhưng còn debit item mới.

Trong SAP, partial và residual có thể cùng cho một net balance nhưng cấu trúc items khác nhau. Cần kiểm tra invoice reference, các khoản đối ứng và due date/terms của khoản còn lại trước khi tính dunning. [SAP Help — Partial Payments Versus Residual Items, Public Edition](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/279bad94d6414e05aab0cacf42eb3803.html?locale=en-US).

Không nhắc cả invoice gốc như chưa có khoản thu nào nếu đã có payment phù hợp. Cũng không kết luận hết nợ chỉ vì invoice gốc đã được clearing theo nhánh residual.

### 9.3. Có credit memo hoặc khoản đang chờ credit

Credit memo đã post cần được đọc theo nguồn, amount, reference và điều kiện xử lý của run. Không trừ bất kỳ credit nào cùng customer một cách tùy ý.

“Credit đang được đề nghị” chưa phải actual posted credit. Nếu khoản tranh chấp cần tạm ngừng nhắc, dùng quy trình theo dõi/block được chấp nhận và ghi rõ owner, lý do, ngày rà soát. Không sửa số dư để giả lập một credit chưa tồn tại.

### 9.4. Tranh chấp hàng hóa, dịch vụ hoặc giá

Nối khoản phải thu về invoice/billing và chứng từ nghiệp vụ liên quan. Xác định phần tranh chấp là toàn bộ invoice hay một phần; có khoản không tranh chấp vẫn đến hạn cần theo dõi hay không.

Item-level block thường giúp khoanh phạm vi cụ thể hơn account block, nhưng lựa chọn phải phù hợp quy trình. Dunning block chỉ dừng/giới hạn việc nhắc ở phạm vi tương ứng, không công nhận khoản nợ sai hoặc tự xóa nghĩa vụ.

Khi dispute kết thúc, xác nhận credit/rebilling/payment nếu có và gỡ block đúng theo căn cứ. Không để danh sách blocked items không có ngày rà soát.

### 9.5. Sai hạn do dữ liệu hoặc điều kiện thanh toán

Đọc terms và baseline trên chứng từ, nguồn SD/FI và lịch sử thay đổi cần thiết. Không đổi payment terms trong BP rồi mặc định mọi invoice cũ có hạn mới.

Nếu invoice sai dữ liệu, xử lý theo quy trình chỉnh chứng từ được phép. Nếu có gia hạn/thỏa thuận mới, cần ghi nhận bằng cơ chế được chấp nhận của dự án; không tự “đẩy” due date chỉ để aging đẹp hơn.

### 9.6. Khách chưa trả và không có ngoại lệ

Theo dõi khoản còn phải thu, notice đã phát hành, phản hồi và mốc tiếp theo. Tăng cấp theo procedure/lịch sử và quy trình đã duyệt, không tăng thủ công chỉ vì muốn thúc nhanh.

Dunning level là dữ liệu xử lý trong hệ thống; nó không tự là quyết định write-off, chuyển xử lý pháp lý hoặc thay đổi hạn mức tín dụng. Các bước đó có quy trình chuyên biệt.

### 9.7. Phân công trách nhiệm để khoản không bị bỏ quên

Một bảng theo dõi nghiệp vụ có thể dùng:

| Khoản mục | Nguyên nhân hiện tại | Owner xử lý | Hành động tiếp theo | Ngày rà soát | Trạng thái bằng chứng |
|---|---|---|---|---|---|
| Invoice ... | Chờ phân bổ payment | AR/cash application | Xác minh và clearing đúng | ... | Payment FI ..., reference ... |
| Invoice ... | Tranh chấp giá | AR cùng nhóm bán hàng/nghiệp vụ | Đối chiếu nguồn và quyết định xử lý | ... | Hồ sơ dispute ... |
| Invoice ... | Không có phản hồi | AR phụ trách | Follow-up theo procedure | ... | Notice/history ... |
| Invoice ... | Block tạm thời | Người có trách nhiệm phê duyệt ngoại lệ | Rà soát/gỡ đúng phạm vi khi đủ căn cứ | ... | Lý do và ngày block ... |

Không cần triển khai thêm một phân hệ mới để hiểu bảng này. Nếu doanh nghiệp dùng SAP Collections/Dispute Management hoặc giải pháp khác, gắn các dữ liệu tương ứng theo phạm vi đã có.

## 10. Kiểm chứng điều kiện bằng các ca nhỏ

Trước khi áp dụng một bộ cấu hình mới trong phạm vi rộng, chuẩn bị dữ liệu test đủ để phân biệt các điều kiện. Mục tiêu là thấy hệ thống loại/chọn đúng và giải thích được log.

| Ca test | Expected result cần kiểm tra |
|---|---|
| Chưa có procedure | Không coi account đã sẵn sàng dunning; log/master chỉ ra khoảng thiếu |
| Chưa qua grace | Item không bị chọn như khoản đủ điều kiện nhắc theo ca |
| Chưa đủ interval | Account có overdue items vẫn chưa được nhắc lại |
| Chỉ một item đạt minimum account | Các items khác được đánh giá theo điều kiện item, không áp nhầm minimum account cho tất cả |
| Item bị block | Item đó bị loại/ghi danh sách block, không bỏ toàn account ngoài ý định |
| Account bị block | Không áp expected result của account không block |
| Credit/payment chưa phân bổ | Kiểm tra số được nhắc và căn cứ, không chỉ invoice gross |
| Cấp ngày cao nhưng history thấp | Kiểm tra quy tắc tăng cấp và giới hạn |
| Minimum amount/percentage ảnh hưởng | Xem level/kết quả bị điều chỉnh theo thiết lập thực tế |
| Sửa chỉ trong proposal | Run hiện tại đổi; master/item lâu dài được kiểm tra riêng |
| Source thay đổi sau proposal | Xác nhận cách tái tạo/refresh trước output |
| Notice được tạo | History/last date/levels và output đúng; không coi là đã thu tiền |

Không cần tạo lãi/phí hoặc nhánh pháp lý trong bài test nếu yêu cầu không sử dụng. Nếu tổ chức có dùng, thiết lập và kiểm thử phần đó riêng, gồm currency, điều kiện, text và ảnh hưởng nghiệp vụ.

SAP ERP cho phép dunning charges theo amount hoặc percentage và điều kiện tính interest theo minimum amount. Các khả năng này không phải đề xuất bật mặc định hoặc chọn một tỷ lệ chung. [SAP Help — Charges and Interest, SAP ERP](https://help.sap.com/docs/SAP_ERP/72b431fb78a649da9c8b46951e64fb88/d8ebd353ca9f4408e10000000a174cb4.html?q=account+field+status+group&version=6.17.latest).

## 11. Chẩn đoán khi kết quả khác dự kiến

| Quan sát | Kiểm tra ưu tiên |
|---|---|
| Quá hạn nhưng không lên proposal | Scope/cutoff, procedure, interval, grace, account/item block và log |
| Customer có procedure nhưng vẫn không được chọn | Đúng company code/area chưa; last dunning date và balance/nhánh thu tự động thế nào? |
| Tổng proposal nhỏ hơn open balance | Chưa đến hạn, block, cutoff, credit/payment và những item không thuộc phạm vi |
| Level thấp hơn ngưỡng ngày suy tính | History, giới hạn tăng cấp, dunning key, minimum amounts/percentages |
| Thư level cao chứa item mới quá hạn ít | Grouping/text theo account level và level từng item |
| Item chưa đến hạn xuất hiện trên bản in | Print All Items/information lines và cấu hình grouping |
| Block proposal xong, run sau lại nhắc | Block có chỉ áp dụng run hiện tại không? |
| Đã sửa master nhưng proposal không đổi | Proposal snapshot và quy trình tái tạo/refresh |
| Có notice trong history nhưng không thấy khách nhận | Output channel/status/recipient; phân biệt tạo/in với giao nhận |
| Khách báo đã trả nhưng vẫn bị nhắc | Payment actual, account, allocation/clearing, thời điểm proposal và cutoff |
| Invoice gốc cleared nhưng còn bị theo dõi | Residual item hoặc chứng từ khác còn mở |
| Dunning frequency not reached | Last dunning date và interval; không tự giảm procedure dùng chung |
| Không thấy dunning area | Có sử dụng area không, đúng company code/role/quyền/cấu hình chưa? |

Nếu không đủ quyền xem cấu hình, ghi khóa customer/company code/item và thông báo cụ thể cho người phụ trách. “Không xem được” chưa đủ để kết luận không có procedure hoặc lỗi chương trình.

## 12. Bài tập độc lập

### 12.1. Dữ kiện

Bài tập này độc lập với ca C100. Company code V200 có ba customer A, B và C. Dunning date 15/12/2026, posting cutoff 14/12/2026. Chỉ normal items, không phí/lãi, special G/L, ngoại tệ hoặc thu tiền tự động.

Procedure ZREM được mô tả cho bài:

| Thuộc tính | Giá trị giả lập |
|---|---|
| Số levels | Một level nhắc nợ |
| Ngưỡng level 1 | 1 ngày arrears |
| Grace item | 0 |
| Minimum days in arrears account | 5 |
| Interval | 10 ngày |
| Amount/percentage thresholds | Không làm loại hoặc thay đổi kết quả trong dữ kiện |
| Always Dun | Dùng cho level duy nhất, vẫn phải thỏa interval |
| Output | Không in thêm items chưa đến hạn; không dùng dunning area |

Master data:

| Customer | Procedure/block/history |
|---|---|
| A | ZREM; không account block; last dunning date 01/12 |
| B | ZREM; không account block; last dunning date 10/12 |
| C | Chưa có dunning procedure; không account block |

Khoản mục:

| Customer/item | Amount | Due date | Posting/status |
|---|---:|---|---|
| A1 | 8.000.000 | 05/12 | Post trước cutoff, open, không block |
| A2 | 2.000.000 | 13/12 | Post trước cutoff, open, không block |
| A3 | 3.000.000 | 20/12 | Post trước cutoff, open |
| A4 | 4.000.000 | 01/12 | Post trước cutoff, open, item dunning block do tranh chấp |
| A5 | 1.000.000 | 08/12 | Posting date 15/12, open |
| B1 | 6.000.000 | 01/12 | Post trước cutoff, open, không item block |
| C1 | 7.000.000 | 01/12 | Post trước cutoff, open, không item block |

Không có credit/payment hoặc reversal ngoài bảng. Với A, dữ liệu proposal/notice thỏa các điều kiện khác để nhắc trong ca.

Yêu cầu:

1. A, B, C có được xem là account đủ điều kiện cho run theo dữ kiện không? Nêu lý do riêng.
2. Những item A nào dự kiến được đưa vào tập dunned items? Tính tổng.
3. A2 chỉ chênh 2 ngày so với minimum account 5; vì sao vẫn cần được đánh giá theo điều kiện của ca?
4. Tổng phải thu mở của A là bao nhiêu, và vì sao khác tổng dunned?
5. Có được gỡ block A4 chỉ để notice phản ánh toàn bộ open balance không?
6. Nếu mới tạo proposal, có đủ cơ sở nói thư đã gửi và dunning history cuối đã cập nhật chưa?
7. Nếu chỉ block A2 trong proposal hiện tại, có thể nói đã block lâu dài trên item master/document không?
8. Sau proposal, có payment mới được xác minh cho A1. Cần làm gì trước khi phát hành notice?
9. Nếu khách B được đề nghị nhắc riêng ngay, có nên giảm interval chung của ZREM chỉ để B xuất hiện không?
10. Notice A được tạo đúng nhưng vẫn chưa thu tiền. Phải thu actual có giảm chỉ vì notice được tạo không?

### 12.2. Phần tự đối chiếu

**Câu 1.**

| Customer | Kết luận trong ca |
|---|---|
| A | Qua 14 ngày từ 01/12, đạt interval 10; có procedure và A1 đạt minimum account 5 ngày |
| B | Mới 5 ngày từ last dunning 10/12, chưa đủ interval 10 dù B1 quá hạn |
| C | Chưa có procedure nên chưa đủ thiết lập dunning theo dữ kiện |

**Câu 2.** A1 quá hạn 10 ngày và A2 quá hạn 2 ngày đều qua điều kiện item trong procedure giả lập; account đạt minimum nhờ A1. Tổng dunned = 8 + 2 = **10.000.000 VND**. A3 chưa đến hạn, A4 bị block, A5 ngoài posting cutoff.

**Câu 3.** Minimum 5 là điều kiện kích hoạt account, không phải một ngưỡng riêng bắt mọi item phải quá hạn 5 ngày. Ca dùng grace 0 và level 1 từ 1 ngày, nên A2 được xem xét khi account A đã đủ điều kiện.

**Câu 4.** Open balance A = 8 + 2 + 3 + 4 + 1 = **18.000.000 VND**. Dunned 10 triệu; phần còn lại 8 triệu có lý do chưa đến hạn/block/cutoff. Open balance không phải expected notice amount duy nhất.

**Câu 5.** Không. Block A4 có lý do tranh chấp đang hiệu lực. Cần giải quyết và rà soát đúng phạm vi, không bỏ kiểm soát để làm tổng thư bằng open balance.

**Câu 6.** Chưa đủ. Proposal là bước xác định/rà soát; cần kiểm tra bước tạo/in notice, history và output channel. Không đồng nhất proposal thành thư đã đến khách.

**Câu 7.** Không. Thay đổi chỉ trong proposal áp dụng cho run đó theo chức năng. Muốn biết item còn bị block ở run sau, phải xem dữ liệu nguồn và quy trình cập nhật tương ứng.

**Câu 8.** Xác nhận payment FI, account, amount, allocation/clearing và thời điểm/cutoff; rà soát lại proposal theo quy trình trước output. Không tự giữ yêu cầu đòi A1 đủ 8 triệu khi đã biết có khoản thu cần xử lý, cũng không giả định mọi thông tin mới tự cập nhật proposal cũ.

**Câu 9.** Không nên dùng một thay đổi procedure chung để xử lý một ngoại lệ chưa được đánh giá. Trước hết làm rõ nhu cầu, lịch sử và cách xử lý được tổ chức cho phép; nếu có thay đổi chính sách, đánh giá toàn bộ customer đang dùng ZREM.

**Câu 10.** Không. Trong ca không phí/lãi và chỉ tạo notice này, dunning không phải payment/clearing hoặc write-off. Phải thu actual chỉ thay đổi khi có nghiệp vụ kế toán tương ứng được post.

### 12.3. Câu hỏi vận dụng

Một người nói: “Khoản này quá hạn rồi, chỉ cần tăng dunning level lên cao nhất và gửi lại thư.” Hãy phản hồi trong ba câu.

Gợi ý:

> Cần kiểm tra due date, procedure, history, interval và block trước khi xác định level của lần chạy. Một khoản quá hạn lâu không tự bỏ qua giới hạn tăng cấp hoặc các ngoại lệ payment/dispute. Tôi sẽ đối chiếu proposal và nguồn công nợ, rồi xử lý notice theo quy trình được chấp nhận.

## 13. Phiếu kết luận cho một lần nhắc nợ

```text
Run date/ID:
Dunning date và posting cutoff:
Company code/customer/dunning area:
Procedure và điều kiện ngày/amount liên quan:
Items đủ điều kiện, level và amount:
Items không được chọn cùng lý do:
Payment/credit/dispute đã kiểm tra:
Thay đổi trong proposal:
Nguồn master/item có thay đổi riêng không:
Notice/output/history đã xác minh:
Khoản quá hạn còn theo dõi, owner và ngày rà soát:
Giới hạn bằng chứng:
```

Danh sách kiểm tra cuối:

- Due date lấy từ đúng khoản mục và nguồn.
- Procedure/area/interval được xác nhận theo đúng company code.
- Grace, minimum account và level được phân biệt.
- Account/item/proposal block không bị đồng nhất.
- Credits, payments, partial/residual và clearing đã được xem xét.
- Proposal amount được giải thích theo từng item.
- Text/recipient/output phù hợp với grouping và mức nhắc.
- Notice/history được kiểm tra riêng với bước giao nhận.
- Không coi dunning là thu tiền hoặc xóa nợ.
- Mỗi ngoại lệ quá hạn có người phụ trách và mốc xử lý.

Một quy trình nhắc nợ tốt không chỉ tạo được thư. Nó phải giải thích được **vì sao khoản được chọn, vì sao khoản khác bị loại, đang nhắc phần nghĩa vụ nào và sau đó ai xử lý nguyên nhân quá hạn**.
