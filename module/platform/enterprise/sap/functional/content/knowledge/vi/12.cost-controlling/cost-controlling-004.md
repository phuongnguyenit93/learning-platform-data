# Activity type, giá hoạt động và phân bổ chi phí từ trung tâm nguồn

## 1. Mục tiêu và phạm vi

Một trung tâm bảo trì phát sinh lương, phụ tùng tiêu hao và khấu hao để cung cấp dịch vụ cho các bộ phận khác. Để ghi nhận bộ phận nào đã sử dụng bao nhiêu dịch vụ, SAP có thể phân bổ theo lượng hoạt động và giá hoạt động. Chi phí được ghi Nợ ở đối tượng sử dụng và ghi Có ở trung tâm cung cấp.

Sau bài học, người học cần:

- Phân biệt activity type, lượng hoạt động, giá hoạt động và tài khoản phân bổ.
- Xác định đầy đủ trung tâm nguồn, receiver và kỳ giá.
- Tính giá trị từ quantity, unit, rate và price unit.
- Đối chiếu sender credit với receiver debit mà không tạo thêm chi phí bên ngoài.
- Phân biệt actual quantity với plan rate, actual rate và revaluation.
- Khoanh vùng lỗi do lượng, giá, receiver, đơn vị hoặc nguồn ghi trùng.
- Giải thích số dư còn lại ở trung tâm nguồn trước khi kết luận sai.

Bài thuộc SAP Functional, tập trung cấu hình và kiểm chứng luồng chi phí nội bộ từ Cost Center Accounting sang đối tượng sử dụng. Tình huống CO04 là giả định học tập, tự chứa; chưa thực thi trên SAP. Các mã được dùng để giải thích, không phải bộ mã chuẩn SAP.

Công cụ, price indicator, phương pháp tính giá và khả năng revaluation phụ thuộc sản phẩm, edition, release và phạm vi đã triển khai. Phải ghi rõ hệ thống đích trước khi áp dụng, đặc biệt khi chuyển giữa SAP ERP, SAP S/4HANA on-premise/Private Edition và Public Edition.

## 2. Năm thành phần của một lần phân bổ hoạt động

| Thành phần | Câu hỏi trả lời | Ví dụ học tập |
| --- | --- | --- |
| Sender cost center | Ai cung cấp dịch vụ? | CC-MAINT, trung tâm bảo trì |
| Activity type | Loại dịch vụ có thể đo lường là gì? | MAINT-H, giờ bảo trì |
| Activity quantity/unit | Đã cung cấp bao nhiêu? | 12 H |
| Activity price/cost rate | Một đơn vị được định giá bao nhiêu trong phạm vi áp dụng? | 200.000 VND/1 H |
| Receiver | Ai hoặc việc gì sử dụng dịch vụ? | Cost center sản xuất, order hoặc WBS được hỗ trợ |

Tài khoản/cost element phân bổ là một thành phần khác cần xác nhận. Nó cho biết luồng giá trị nội bộ được ghi dưới account nào, không thay activity type hoặc receiver.

Dạng kiểm tra:

```text
Nguồn: CC-MAINT
Hoạt động: MAINT-H
Lượng: 12 H
Giá được chọn: 200.000 VND cho 1 H
Receiver: CC-PROD-A
Giá trị: 2.400.000 VND
```

Không chỉ nhập “12” và “200.000” mà bỏ qua H, đồng tiền, price unit hoặc ngày hiệu lực.

### 2.1. Activity type không phải cost center

Cùng một activity type “giờ bảo trì” có thể được nhiều trung tâm cung cấp với giá khác nhau. Một trung tâm cũng có thể cung cấp nhiều activity type như bảo trì cơ khí, bảo trì điện hoặc kiểm định, nếu thiết kế có nhu cầu đó.

Giá vì vậy cần được xác định theo tổ hợp phù hợp, không mặc định chỉ có một giá toàn công ty cho một activity type.

### 2.2. Activity type không phải bản chất chi phí đầu vào

Trung tâm bảo trì có thể phát sinh lương, khấu hao, vật tư. Những account nguồn trả lời “đã tiêu hao gì”. MAINT-H trả lời “đã cung cấp loại hoạt động nào”.

Tại receiver, phân bổ MAINT-H thường xuất hiện dưới secondary cost account được thiết kế cho allocation, không phải mỗi lần tự chép nguyên tất cả tài khoản lương, vật tư, khấu hao từ nguồn.

### 2.3. Activity type khác statistical key figure

Cả hai có thể dùng lượng như giờ, diện tích hoặc số người, nhưng mục đích khác nhau:

- Activity type mô tả hoạt động được cung cấp và định giá trong luồng activity allocation.
- Statistical key figure có thể là căn cứ chia chi phí trong một cơ chế phân bổ khác.
- Một số lượng chỉ dùng thống kê chưa tự tạo một hoạt động được định giá quantity × rate.

Không gọi mọi driver phân bổ là activity type. Cần xác nhận loại dữ liệu và phương pháp đang dùng.

## 3. Dữ liệu chủ và cấu hình cần kiểm tra

### 3.1. Master data của activity type

SAP mô tả activity type có activity unit, category, cost center categories, allocation cost element và các price indicator. Một số trường phụ thuộc năm hoặc khoảng hiệu lực, nên phải kiểm tra đúng thời gian của posting. [SAP Help — Activity Type Master Data](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE_UPA/cd100ef6721d4f9f96df2960a0601f64/c10ad553088f4308e10000000a174cb4.html?version=2022.3_UPA)

Phiếu kiểm tra:

| Thuộc tính | Cần ghi |
| --- | --- |
| Controlling area và activity type | ID thật và mô tả |
| Unit | H, MIN hoặc đơn vị thực tế |
| Hiệu lực | Đúng ngày/năm của ca |
| Activity type category | Cách nhập/phân bổ được hỗ trợ |
| Sender category | Trung tâm nguồn có thuộc loại được phép không |
| Allocation cost element | Account thật và category phù hợp |
| Price indicator | Cách có giá kế hoạch/thực tế |
| Lock/status | Có cho phép nghiệp vụ đang thử không |

Không sao chép một bộ indicator từ tài liệu khác edition. Một giá trị xuất hiện trong value help chưa đủ chứng minh được hỗ trợ trong phạm vi giải pháp đang dùng.

### 3.2. Allocation cost element

SAP nêu cost element category 43 cho activity allocation trong checklist tương ứng. Với SAP S/4HANA, cost element là một phần G/L account; kiểm tra account type/category và dữ liệu liên quan của hệ thống đích. [SAP Help — Checklist for Creating Activity Types](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/d40ad553088f4308e10000000a174cb4.html)

Trong bài, dùng nhãn `ALLOC-MAINT` cho tài khoản phân bổ. Đây không phải số G/L chuẩn.

Không dùng account lương làm account allocation chỉ vì chi phí nguồn chủ yếu là lương. Phải kiểm tra luồng và cấu hình được hỗ trợ. Cũng không dùng secondary account để ghi một supplier invoice mới theo cách không đúng loại giao dịch.

### 3.3. Kiểm tra sender và receiver

Sender cần đúng:

- Controlling area/company code theo thiết kế.
- Hiệu lực, category và lock.
- Activity type được phép sử dụng.
- Giá và lượng của kỳ.
- Các dữ liệu dẫn xuất như profit center nếu liên quan.

Receiver cần:

- Loại đối tượng được nghiệp vụ hỗ trợ.
- ID, company code và trạng thái.
- Vai trò nhận thực theo thiết kế.
- Kỳ được mở và dữ liệu cho phép posting.
- Không bị chọn nhầm một đối tượng cùng mô tả.

Order hoặc WBS có thể cần bước revaluation/settlement khác cost center. Không lấy một kết quả receiver cost center để cam kết mọi loại receiver có cùng quy trình cuối kỳ.

### 3.4. Account trong master chưa chắc là toàn bộ giá trị hiệu lực

SAP mô tả các default của activity type có thể được dùng hoặc thay theo dữ liệu planning tương ứng. Khi điều tra tài khoản hay giá được chọn, xem cả master và dữ liệu có hiệu lực của sender/activity/kỳ, không chỉ một màn hình master. [SAP Help — Processing Activity Types](https://help.sap.com/docs/SAP_ERP/b42281c1645049a4b07c0ab25ec8b899/5d2ec6535e601e4be10000000a174cb4.html)

Ghi kết quả “account/rate thực sự được dùng trên posting” làm bằng chứng cuối, rồi lần ngược quy tắc đã cung cấp nó.

## 4. Giá hoạt động là giá nào?

### 4.1. Một quantity actual có thể được định giá bằng plan rate

Trong kỳ, lượng dịch vụ đã thực hiện là actual quantity, nhưng giá dùng để ghi có thể là giá kế hoạch hoặc giá tiêu chuẩn được duy trì. Không gọi toàn bộ posting là plan chỉ vì rate là plan.

Ví dụ:

```text
Lượng thực tế đã sử dụng: 12 H
Giá kế hoạch đang được chọn: 200.000 VND/H
Giá trị actual activity allocation: 2.400.000 VND
```

Chứng từ ghi actual, còn nguồn rate là plan. Hai thông tin cần được báo cáo riêng.

### 4.2. Giá kế hoạch và giá thực tế

| Thuật ngữ | Ý nghĩa | Cần kiểm tra |
| --- | --- | --- |
| Plan cost rate | Giá được hoạch định/duy trì cho phạm vi kế hoạch | Sender, activity, kỳ, nguồn giá |
| Actual cost rate | Giá thực tế được nhập hoặc tính theo cơ chế đã triển khai | Chi phí/lượng, method và scope |
| Giá đã dùng trên posting | Giá trị hiệu lực khi allocation được ghi | Chứng từ và kết quả định giá |
| Revaluation | Điều chỉnh định giá các hoạt động đã ghi theo quy trình | Đối tượng được xử lý và chênh lệch |

Việc lưu rate mới không tự chứng minh mọi allocation quá khứ đã được điều chỉnh. Cần kiểm tra bước tính/cập nhật/revaluation thực tế.

### 4.3. Công cụ rate có mục đích khác nhau

SAP phân biệt Manage Cost Rates – Services, Plan và Actual, với receiver và phạm vi sử dụng khác nhau. Đường chọn rate có thể xem xét actual, service hoặc plan rate tùy cấu hình và đối tượng; không mặc định giá vừa nhập ở Plan luôn được mọi posting dùng. [SAP Help — Cost Rates](https://help.sap.com/docs/r/c56f622a2edf491b9f1b596b55587009/latest/en-US/4afcaa181c3b46a7aabfa1b95a62ff08.html)

Trước chạy ca thử, ghi:

```text
Rate source dự kiến:
Sender cost center:
Activity type:
Kỳ/năm hoặc ngày hiệu lực:
Currency:
Price unit:
Receiver type:
Ledger:
Plan category/version nếu áp dụng:
Có actual/service rate khác ưu tiên không:
```

Không xóa một rate khác chỉ để ca khớp đáp án. Trước hết xác định vì sao rate đó được ưu tiên và phạm vi thử có phù hợp không.

### 4.4. Fixed và variable portions

Một rate có thể được chia fixed và variable trong công cụ tương ứng. Nếu mô hình đã xác nhận sử dụng cả hai, tổng rate phải được hiểu cùng price unit và đơn vị.

Ví dụ độc lập, do bài học đặt ra:

```text
Fixed rate:    120.000 VND/H
Variable rate:  80.000 VND/H
Tổng:         200.000 VND/H
```

Không lấy tổng 200.000 rồi cộng thêm fixed 120.000 thành 320.000. Cũng không suy rằng fixed rate là một hóa đơn độc lập mới của receiver.

SAP Manage Cost Rates – Plan cho phép duy trì các phần fixed/variable và có lựa chọn ledger theo phiên bản được mô tả. Dùng dữ liệu đúng của hệ thống đích. [SAP Help — Manage Cost Rates – Plan](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c56f622a2edf491b9f1b596b55587009/bd39911453324bf7900cccb4531e206e.html?version=2608.500)

## 5. Tính quantity × rate đúng đơn vị

### 5.1. Công thức kiểm tra

Với trường hợp tuyến tính đơn giản:

```text
Giá trị phân bổ
= Lượng đã quy về đơn vị của rate
× Giá cho một price unit
÷ Price unit
```

Nếu rate đã biểu diễn cho một H thì price unit bằng 1.

Ví dụ:

```text
12 H × 200.000 VND /1 H = 2.400.000 VND
```

Đọc cả amount, currency, unit và “per”. Không chỉ so hai con số.

### 5.2. Rate tính cho nhiều đơn vị

Ví dụ độc lập:

```text
Rate được lưu: 2.000.000 VND per 10 H
Lượng sử dụng: 4 H

Giá trị =4 ×2.000.000 /10 =800.000 VND
```

Nếu bỏ qua per 10 và coi rate cho 1 H, kết quả sai thành 8 triệu. Đây là lỗi price unit, không phải lỗi receiver hoặc supplier invoice.

Tên và cách biểu diễn trường trong app có thể khác; kiểm tra layout thực tế rồi chuẩn hóa để tính tay.

### 5.3. Phút và giờ

```text
240 MIN =4 H
4 H ×200.000 =800.000 VND
```

Không nhập 240 vào lượng H nếu nguồn là phút. Ngược lại, không chia thêm 60 nếu hệ thống đã chuyển đơn vị trước đó.

Một timesheet 1,5 giờ là 90 phút; chuỗi 1:30 không được tự đọc như số thập phân 1,30. Xác nhận định dạng và unit nguồn khi tích hợp.

### 5.4. Số lượng, amount và capacity

Ba khái niệm khác nhau:

- Quantity đã cung cấp: căn cứ phân bổ thực tế.
- Capacity: khả năng cung cấp theo mô hình nguồn.
- Cost amount: giá trị tiêu hao hoặc phân bổ.

Capacity 800 giờ không có nghĩa có thể phân bổ 800 giờ khi chứng từ sử dụng chỉ có 600 giờ. Không tăng quantity để làm nguồn hết số dư.

Nếu lượng bằng 0, một phép chia cost/quantity không xác định. Đừng tự đặt rate bằng 0 hoặc chia chi phí cho receiver không sử dụng chỉ để có kết quả.

## 6. Luồng giá trị từ sender sang receiver

### 6.1. Chi phí nguồn và allocation

Giả sử CC-MAINT có 12 triệu chi phí nguồn và phân bổ 8 triệu hoạt động:

```text
Chi phí bên ngoài/nội bộ đầu vào tại CC-MAINT: +12
Credit allocation tại CC-MAINT:               -8
Net còn lại tại sender:                       +4

Debit allocation tại receivers:               +8
```

Đơn vị: triệu VND.

Trong cùng phạm vi và cùng cơ sở định giá:

```text
Sender net4 + receiver debit8 =12
```

Không cộng primary cost12 và receiver allocation8 thành20 rồi gọi là chi phí mới của công ty.

### 6.2. Bút toán CO minh họa

```text
Nợ ALLOC-MAINT / Receiver
    Có ALLOC-MAINT / CC-MAINT
```

Đây là mô tả sender/receiver của luồng nội bộ, không phải payment cho supplier. Trong SAP S/4HANA có thể xem journal entry liên quan theo công cụ được triển khai.

Allocation không tự trả lương, không tự clear invoice và không làm ngân hàng giảm chỉ vì đã chuyển chi phí quản trị.

### 6.3. Chi phí gốc và tài khoản tại receiver

Receiver có thể thấy ALLOC-MAINT thay vì các account lương/phụ tùng/khấu hao nguồn. Muốn giải thích rate, cần truy nguồn cost pool và cách tính giá.

SAP phân biệt activity allocation với các phương pháp giữ original cost element như distribution. Không dùng kết quả tài khoản của một phương pháp để đánh giá phương pháp khác. [SAP Help — Overview: Allocation Methods](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/ef0dd153c9684608e10000000a174cb4.html)

Không suy rằng chi phí gốc đã mất khỏi toàn hệ thống chỉ vì nó không hiện dưới cùng account ở receiver.

## 7. Tình huống chính CO04: 600 giờ bảo trì

### 7.1. Dữ kiện và giả định

- Company code CO04, controlling area phù hợp.
- Kỳ 06/2026, đồng tiền VND.
- Sender: CC-MAINT.
- Activity type: MAINT-H, unit H.
- Allocation account: ALLOC-MAINT, đúng category cần thiết theo thiết kế.
- Ba receiver đều là cost center nhận thực: CC-PROD-A, CC-PROD-B, CC-WH.
- Chưa có lượng hoặc allocation đầu kỳ trong phạm vi ca.
- Không có activity exchange vòng tròn, không có sender khác cung cấp vào CC-MAINT.
- CC-MAINT chỉ có một activity type thuộc cost pool đang xét.
- Không có thuế, tỷ giá, intercompany, rounding hoặc predetermined fixed-cost treatment ngoài dữ kiện.
- Phân tích một ledger đã chọn; nếu công cụ ghi nhiều ledger, kiểm tra từng ledger bị tác động riêng.
- Đường chọn rate đã được xác nhận dùng 200.000 VND/1 H ở lần posting đầu; không có rate khác ghi đè trong ca.
- Đây là mô hình học tập đơn giản, không tự đại diện cho mọi phương pháp tính giá SAP.

Giá kế hoạch được chọn:

```text
Plan cost pool: 120.000.000
Plan activity: 600 H
Plan rate kiểm tra: 120.000.000 /600 =200.000 VND/H
```

Chi phí thực tế tại sender:

| Bản chất nguồn | Số tiền |
| --- | ---: |
| Nhân công | 96.000.000 |
| Phụ tùng/vật tư tiêu hao | 24.000.000 |
| Khấu hao | 12.000.000 |
| Tổng cost pool thực tế của ca | 132.000.000 |

Các khoản này được giả định đã ghi nhận đúng CC-MAINT, chưa phân bổ hoạt động. Bài không tạo lại nguồn bằng chứng từ mới.

Lượng sử dụng đã được xác nhận:

| Tham chiếu học tập | Receiver | Lượng |
| --- | --- | ---: |
| AC-041 | CC-PROD-A | 360 H |
| AC-042 | CC-PROD-B | 200 H |
| AC-043 | CC-WH | 40 H |
| Tổng | | 600 H |

Tham chiếu AC-041–043 là nhãn để nối chứng từ, không phải khóa chống lặp chuẩn SAP.

### 7.2. Đề bài

1. Kiểm tra tổng lượng và unit.
2. Tính giá trị từng receiver theo rate 200.000.
3. Viết sender credit/receiver debit.
4. Tính net sender sau phân bổ lần đầu.
5. Đối chiếu tổng chi phí trong phạm vi nguồn và receiver.
6. Giải thích vì sao sender còn 12 triệu chưa tự chứng minh sai quantity.
7. Tính actual rate trong giả định một activity type, toàn bộ cost pool phù hợp và periodic calculation đơn giản.
8. Tính phần revaluation của từng receiver nếu giải pháp hỗ trợ và đã chọn quy trình áp dụng.
9. Tách kết quả dự kiến khỏi kết quả quan sát trên SAP.

## 8. Tự đối chiếu CO04 tại rate ban đầu

### 8.1. Quantity và giá trị

```text
360 +200 +40 =600 H
```

| Receiver | Quantity | Rate VND/H | Giá trị VND |
| --- | ---: | ---: | ---: |
| CC-PROD-A | 360 | 200.000 | 72.000.000 |
| CC-PROD-B | 200 | 200.000 | 40.000.000 |
| CC-WH | 40 | 200.000 | 8.000.000 |
| Tổng | 600 | | 120.000.000 |

Lượng actual đúng 600 giờ. Rate được chọn là rate kế hoạch theo dữ kiện; đây vẫn là actual activity allocation.

### 8.2. Sender và receiver

```text
Debit receivers:
CC-PROD-A   72.000.000
CC-PROD-B   40.000.000
CC-WH        8.000.000
Tổng       120.000.000

Credit sender CC-MAINT:
             120.000.000
```

Các dòng dùng ALLOC-MAINT theo thiết kế. Không ghi Nợ supplier hoặc Có BANK từ chính allocation này.

### 8.3. Số dư nguồn

```text
Chi phí nguồn thực tế: 132.000.000
Credit theo rate đầu: 120.000.000
Net sender còn:        12.000.000
```

Trong giả định lượng không đổi giữa plan và actual, toàn bộ chênh 12 triệu ở phép tính này đến từ actual cost pool lớn hơn plan cost pool.

Không tăng thêm 60 giờ allocation để ép credit thành 132 triệu ở rate 200.000. Nếu không có hoạt động thật, việc đó làm sai lượng receiver.

### 8.4. Kiểm tra tổng không tính trùng

```text
Sender net       12.000.000
Receivers       120.000.000
Tổng            132.000.000
```

Tổng chi phí kinh tế trong phạm vi ca là 132 triệu. Nếu cộng chi phí nguồn 132 với receiver 120 thành 252 triệu mà bỏ credit sender 120, phép tổng hợp đã sai.

Báo cáo cần nêu đang xem gross cost, allocated credit, receiver debit hay net balance. Một con số không có định nghĩa có thể bị đọc sai dù dữ liệu posting đúng.

## 9. Nhánh cuối kỳ: actual rate và revaluation

### 9.1. Điều kiện của phép tính 132 triệu/600 giờ

Chỉ dùng phép chia đơn giản vì ca đã giả định:

- Một activity type.
- Toàn bộ 132 triệu thuộc cost pool được phân bổ.
- Không có luồng cung cấp chéo cần iterative calculation.
- Quantity 600 hoàn tất và đúng.
- Không có chi phí cần loại riêng.
- Cùng kỳ, đồng tiền và ledger phân tích.

```text
Actual rate đơn giản =132.000.000 /600
                     =220.000 VND/H
```

Nếu thiếu các điều kiện trên, không lấy toàn bộ sender cost chia tổng giờ một cách máy móc.

SAP mô tả actual price calculation dùng actual costs và activities, có thể xem xét quan hệ hoạt động giữa các trung tâm và revaluation theo cơ chế được triển khai. [SAP Help — Actual Price Calculations](https://help.sap.com/docs/SAP_ERP/b42281c1645049a4b07c0ab25ec8b899/fc318953d7363d58e10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=6.18.latest)

Không gọi kết quả tính tay 220.000 là “giá SAP đã tính” khi chưa chạy hoặc đọc kết quả thật.

### 9.2. Chênh giá

```text
Actual rate: 220.000
Rate đã dùng:200.000
Chênh rate:   20.000 VND/H
```

| Receiver | H đã phân bổ | Chênh rate | Điều chỉnh VND | Tổng sau revaluation |
| --- | ---: | ---: | ---: | ---: |
| CC-PROD-A | 360 | 20.000 | 7.200.000 | 79.200.000 |
| CC-PROD-B | 200 | 20.000 | 4.000.000 | 44.000.000 |
| CC-WH | 40 | 20.000 | 800.000 | 8.800.000 |
| Tổng | 600 | | 12.000.000 | 132.000.000 |

Revaluation điều chỉnh giá trị, không tạo thêm 600 giờ dịch vụ. Quantity gốc vẫn 600 H theo ca.

### 9.3. Bút toán chênh lệch về mặt kinh tế

```text
Nợ ALLOC-MAINT / các receiver       12.000.000
    Có ALLOC-MAINT / CC-MAINT                   12.000.000
```

Sau hoàn tất nhánh trong các giả định:

```text
Sender cost 132 - total credit 132 =0
Receivers total =132
Quantity =600 H
```

Số dư 0 là kết quả của điều kiện ca này. Không đặt mục tiêu mọi trung tâm ở thực tế phải bằng0 bằng bất kỳ cách nào.

### 9.4. Tính actual rate khác với hoàn tất mọi revaluation

Các công cụ có thể tính/cập nhật rate và revalue receiver theo các bước khác nhau. Với một số giải pháp, receiver cost center được điều chỉnh trong update run, còn order/material có đường xử lý tiếp riêng.

SAP mô tả quy trình Actual Cost Rate Calculation hiện hành có splitting, iterative calculation, test/update và cách sử dụng kết quả cho receiver. Xác nhận hành vi của run trước khi tạo thêm một lần điều chỉnh thủ công. [SAP Help — Run Actual Cost Rate Calculation – Cost Centers](https://help.sap.com/docs/SAP_S4HANA_CLOUD/4032610758dc437089f0c28320eec93f/ad684145bb694cacad1e4d0b50d0fd50.html?version=latest)

Trong CO04, ba receiver là cost center để giới hạn ca. Nếu sandbox dùng order hoặc WBS thay thế, phải ghi lại phạm vi được revalue và các bước còn thiếu; không tự tuyên bố toàn bộ receiver đã thành132 triệu.

### 9.5. Không ghi trùng adjustment

Nếu update run đã tạo thêm 12 triệu, không post tay thêm 12 triệu nữa. Trước khi chạy lại hoặc sửa, kiểm tra:

- ID run và phạm vi.
- Test hay update.
- Các journal entry đã tạo.
- Rate đã có hiệu lực.
- Receiver đã được xử lý.
- Tổng credit sender hiện tại.
- Kết quả rerun được công cụ hỗ trợ.

Một run có thể lưu kết quả phân tích nhưng chưa ghi giá trị; một update run có thể đã ghi một phần/đúng phạm vi. Đọc log và chứng từ, không suy từ tên run.

## 10. Thực hiện và kiểm chứng trên SAP

### 10.1. Phiếu xác nhận đường giá

Trước chạy:

```text
Sản phẩm / edition / release:
Company code / controlling area:
Sender:
Activity:
Unit:
Period/year:
Rate app/source:
Rate amount /currency/per:
Ledger hoặc ledger-independent:
Receiver types:
Price indicator:
Actual rate/revaluation scope:
```

Nếu không có giá200.000 như ca, dừng so kết quả với bảng72/40/8 để xác định rate thật. Không sửa quantity để bù rate khác.

### 10.2. Kiểm tra nguồn quantity

Quantity có thể được nhập trực tiếp hoặc đến từ timesheet/confirmation/quy trình khác. Chọn một nguồn đã xác nhận cho từng hoạt động.

Kiểm tra:

- Người/nhóm thực hiện.
- Ngày cung cấp dịch vụ.
- Lượng và đơn vị.
- Sender và activity type.
- Receiver.
- Trạng thái duyệt/xác nhận.
- Tham chiếu nghiệp vụ.
- Chứng từ allocation đã được tạo chưa.

Nếu confirmation đã tạo activity allocation, không nhập thêm cùng giờ bằng direct allocation chỉ để “đưa vào CO”. Phải kiểm tra kết quả của nguồn trước.

### 10.3. Ghi allocation và đọc chứng từ

SAP Manage Direct Activity Allocation hỗ trợ tạo, xem, đảo và repost theo chức năng; có thể xem journal entry và allocation flow. Phải dùng đúng phiên bản của hệ thống. [SAP Help — Manage Direct Activity Allocation](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c56f622a2edf491b9f1b596b55587009/25defac4a09b432b8e155d30f5c1c2df.html)

Sau ghi mỗi dòng, kiểm tra:

| Thuộc tính | Kỳ vọng CO04 |
| --- | --- |
| Sender | CC-MAINT |
| Activity | MAINT-H |
| Quantity/unit | 360/200/40 H theo đúng receiver |
| Rate hiệu lực | 200.000 VND/1 H ở giai đoạn đầu |
| Account | ALLOC-MAINT |
| Receiver | Đúng CC-PROD-A/B/WH |
| Debit/credit | Receiver debit bằng sender credit |
| Tổng | 600 H,120 triệu trước revaluation |
| Tham chiếu | Nối được AC-041–043 với chứng từ thực |

Một allocation có thể được biểu diễn bằng nhiều dòng kỹ thuật. Tiêu chí là đúng lượng/giá/đối tượng và luồng, không bắt buộc mỗi nhãn học tập đúng một journal entry.

### 10.4. Ledger và currency

Ở chức năng SAP được mô tả, direct activity allocation có thể ghi tất cả ledger với cùng quantity nhưng giá trị khác nhau nếu rate ledger-specific khác. Vì vậy, không lấy kết quả một ledger để kết luận mọi ledger đều bằng nhau. [SAP Help — Manage Direct Activity Allocation, ledger-specific rates](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c56f622a2edf491b9f1b596b55587009/25defac4a09b432b8e155d30f5c1c2df.html)

Trong ca CO04, số kiểm soát thuộc một ledger phân tích và VND. Khi tool tác động thêm ledger, ghi kết quả riêng. Không cộng cùng quantity 600 của hai ledger thành 1.200 giờ kinh tế.

Nếu currency rate khác nguồn, cần cầu nối quy đổi và làm tròn; chưa có dữ kiện đó thì không kết luận amount sai chỉ vì so khác đơn vị tiền.

### 10.5. Bảng quan sát

| Hạng mục | Dự kiến | Quan sát thật |
| --- | --- | --- |
| Primary cost sender | 132 triệu | Người học điền |
| Quantity trước revaluation | 600 H | Người học điền |
| Sender credit ban đầu | 120 triệu | Người học điền |
| Receiver A/B/WH ban đầu | 72/40/8 triệu | Người học điền |
| Sender net ban đầu | 12 triệu | Người học điền |
| Actual rate của nhánh | 220.000 VND/H | Người học điền |
| Adjustment của nhánh | 7,2/4/0,8 triệu | Người học điền |
| Receiver sau nhánh | 79,2/44/8,8 triệu | Người học điền |
| Sender net sau nhánh | 0 trong giả định | Người học điền |
| Quantity sau nhánh | Vẫn600 H | Người học điền |

Nếu chỉ chạy giai đoạn đầu, không đánh dấu revaluation đạt. Nếu giải pháp không hỗ trợ nhánh actual rate/revaluation đã nêu, ghi rõ phần phân tích trên giấy và phần đã chạy.

## 11. Tính actual rate khi nguồn có nhiều hoạt động

### 11.1. Cần splitting trước khi chia

Giả sử một cost center cung cấp cơ khí và điện. Tổng cost 132 triệu và tổng600 giờ chưa đủ để kết luận cả hai activity có cùng rate 220.000.

Cần biết:

- Cost nào gắn trực tiếp từng activity.
- Cost độc lập activity được chia theo quy tắc nào.
- Quantity của từng activity.
- Fixed/variable và phương pháp được áp dụng.
- Hoạt động nhận từ trung tâm khác nếu có.
- Phạm vi method periodic/cumulative.

SAP mô tả splitting structure dùng để phân chia costs cho activity types trong actual cost rate calculation và có kết quả cảnh báo cần đọc. Không dùng một phép chia tổng thay cho cấu hình splitting. [SAP Help — Run Actual Cost Rate Calculation – Cost Centers, New Version](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c56f622a2edf491b9f1b596b55587009/fc318953d7363d58e10000000a174cb4.html)

Bài không yêu cầu cấu hình một splitting structure mới. Người thực hành chỉ cần xác nhận cấu trúc hiện hành phù hợp với cost pool đang kiểm tra.

### 11.2. Hoạt động trao đổi giữa các trung tâm

Nếu bảo trì dùng dịch vụ CNTT và CNTT cũng dùng bảo trì, giá thực tế có thể cần iterative calculation theo quan hệ. Không tự áp hai phép chia độc lập rồi khẳng định đó là giá SAP cuối cùng.

Cần lưu bằng chứng liên kết sender/receiver và phạm vi run, đồng thời phân biệt giá trước và sau vòng tính. Ca CO04 cố ý loại quan hệ này để phép tính tự chứa.

### 11.3. Periodic và cumulative

Một rate kỳ hiện tại có thể khác rate tính lũy kế. Phải biết method của run trước khi so.

Ví dụ độc lập:

```text
Tháng 1: cost100 triệu,500 H
Tháng 2: cost60 triệu,200 H

Rate riêng tháng2 =60 triệu/200 =300.000 VND/H
Rate lũy kế tới tháng2 =160 triệu/700 ≈228.571,43 VND/H
```

Hai kết quả khác nhau vì mẫu số/phạm vi khác, chưa đủ để kết luận sai dữ liệu.

SAP mô tả các phương pháp actual price calculation như periodic và cumulative trong tài liệu tương ứng. Chọn đúng method và kỳ của hệ thống đích. [SAP Help — Actual Price Calculation: Determination Method](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c56f622a2edf491b9f1b596b55587009/99f93cbadd0e48779791419e87c25b8f.html?locale=pt-BR)

## 12. Số dư nguồn còn lại cần giải thích thế nào?

### 12.1. Những nguyên nhân khác nhau

| Nguyên nhân có thể có | Bằng chứng cần kiểm tra |
| --- | --- |
| Plan rate thấp/cao hơn chi phí thực tế trên lượng thực | Rate đã dùng, cost pool và quantity |
| Quantity thiếu hoặc sai | Timesheet/confirmation và allocation history |
| Có quantity nhưng sai unit | Đơn vị nguồn, quy đổi và price unit |
| Cost chưa hoàn tất | Invoice/accrual/posting còn thiếu hoặc muộn |
| Splitting không phù hợp | Mapping cost element/activity và log |
| Một receiver chưa được revalue | Phạm vi run và loại receiver |
| Chi phí không thuộc pool được phân bổ | Chính sách và cấu hình |
| Idle/capacity hoặc xử lý fixed cost | Method được chọn, không tự tăng giờ |
| Currency/rounding/ledger | Cơ sở tiền và rate từng ledger |
| Nguồn đã bị ghi trùng hoặc đảo | Chuỗi chứng từ |

Không coi “sender phải bằng0” là lý do để tạo quantity hoặc giá không có căn cứ.

### 12.2. Ít giờ hơn kế hoạch

Nhánh độc lập, giữ cost thực132 triệu nhưng lượng thực chỉ500 H; rate ban đầu 200.000:

```text
Credit ban đầu =500 ×200.000 =100 triệu
Net sender =132 -100 =32 triệu
```

Nếu và chỉ nếu thiết kế quyết định toàn bộ132 triệu được phân bổ trên500 H trong mô hình một activity đơn giản:

```text
Actual rate kiểm tra =132 triệu/500 =264.000 VND/H
```

Không mặc định đó là cách phải xử lý chi phí công suất nhàn rỗi ở mọi doanh nghiệp. Cần chính sách và method trước khi đẩy toàn bộ vào receiver.

### 12.3. Không có lượng

Nếu actual quantity 0 nhưng có cost, không có cơ sở dùng công thức cost/0. Ghi ngoại lệ, kiểm tra nguồn quantity và phạm vi hoạt động.

Nếu thực tế không cung cấp hoạt động, không nhập một lượng tượng trưng để phân bổ chi phí. Cần xử lý số dư theo thiết kế khác được phê duyệt.

## 13. Sửa sai receiver, quantity và rate là các việc khác nhau

### 13.1. Sai receiver nhưng lượng/giá đúng

Ví dụ độc lập: 10 H đã bị gán CC-PROD-B thay vì CC-PROD-A. Giá200.000, amount2 triệu đúng.

Kết quả sửa mong muốn:

```text
Receiver cũ: giảm 10 H và2 triệu theo đường repost được hỗ trợ
Receiver đúng: tăng 10 H và2 triệu
Tổng cung cấp của nghĩa vụ: vẫn 10 H
Sender net effect của riêng việc đổi receiver: không tăng allocation mới
```

Giữ liên kết chứng từ cũ/sửa. Không tạo thêm 10 H tại A rồi bỏ nguyên10 H tại B.

### 13.2. Sai quantity

Ví dụ nhập14 H nhưng thực tế12 H, cùng rate 200.000:

```text
Đã ghi: 14 ×200.000 =2.800.000
Đúng:   12 ×200.000 =2.400.000
Phần ghi thừa:2 H và400.000
```

Cần sửa theo quy trình của nguồn/loại allocation. Nếu từ confirmation, xem cơ chế hủy/sửa confirmation. Nếu manual allocation, xem chức năng đảo/tạo lại phù hợp.

Không sửa rate xuống để amount đúng trong khi quantity 14 vẫn sai. Giá trị tiền đúng không cứu được dữ liệu sử dụng sai.

### 13.3. Sai rate hoặc kỳ giá

Nếu actual12 H nhưng dùng180.000 thay200.000:

```text
Đã ghi2.160.000
Đúng theo giả định2.400.000
Chênh240.000
```

Trước sửa, xác nhận200.000 thật sự là rate đúng theo receiver, kỳ, ledger và nguồn giá. Không chỉ dựa một màn hình có rate 200.000 ở kỳ khác.

Sau sửa master/rate, kiểm tra chứng từ cũ có cần revaluation hoặc đảo/tạo lại theo chức năng. Không giả định nó tự đổi.

### 13.4. Repost không phải công cụ thay mọi thuộc tính

SAP nêu trong chức năng repost của Manage Direct Activity Allocation, có thể sửa account assignment nhưng không đổi quantity/amount bằng chính thao tác repost đó. Phải dùng đúng đường sửa cho lỗi lượng hoặc tiền. [SAP Help — Manage Direct Activity Allocation, Reposting Activity Allocations](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c56f622a2edf491b9f1b596b55587009/25defac4a09b432b8e155d30f5c1c2df.html)

Nếu app không hỗ trợ thay quantity, không tìm cách chỉnh trường khác để lách. Ghi lỗi ở đâu, tác động cần đảo/sửa và bằng chứng kết quả sau xử lý.

### 13.5. Ghi lại cùng hoạt động từ hai nguồn

Một giờ có thể bị ghi qua timesheet và confirmation, rồi còn được upload trực tiếp. Hệ thống không thể được giả định luôn biết đó là cùng một sự kiện chỉ vì amount giống nhau.

Kiểm tra nguồn nghiệp vụ, reference, người thực hiện, ngày, sender, activity và receiver. Bài thử lặp phải giữ cùng nghĩa vụ và chứng minh net allocation không tăng; không chỉ so số file đã nhận.

## 14. Bộ kiểm thử và bài tập độc lập

### 14.1. Bộ kiểm thử tối thiểu

| Ca | Điều cần chứng minh |
| --- | --- |
| Quantity/rate chuẩn | Đúng tiền và debit/credit |
| Unit khác nguồn | Quy đổi một lần, đúng amount |
| Price unit khác 1 | Không bỏ mẫu số per |
| Kỳ giá khác | Chọn đúng rate theo ngày/kỳ |
| Receiver khác loại | Đúng rate access và phạm vi được hỗ trợ |
| Sender/activity không hợp lệ | Có kiểm soát, không đổi đối tượng tùy ý |
| Repost receiver | Không tạo thêm quantity kinh tế |
| Đảo/sửa quantity | Nguồn và kết quả giữ liên kết |
| Actual rate branch | Tính và revaluation đúng scope, không double adjustment |
| Nguồn lặp | Không phân bổ cùng hoạt động hai lần ngoài chủ đích |
| Ledger | Cùng lượng, giá trị theo rate từng ledger nếu áp dụng |
| Cost pool/quantity chưa đủ | Chưa kết luận giá cuối kỳ hoàn tất |

### 14.2. Đề bài

Các ca dưới độc lập, không cộng vào600 H của CO04.

**Ca A — đơn vị.** Nguồn 240 phút, activity dùngH, rate 200.000 VND/H. Tính lượng chuẩn và amount.

**Ca B — per 10.** Rate2 triệu cho 10 H, quantity 12 H. Tính amount và lỗi nếu hiểu rate cho 1 H.

**Ca C — thiếu giờ.** Cost 132 triệu, quantity 500 H, rate dùng200.000. Tính credit/net sender. Có được tự nhập thêm160 H để sender hết dư không?

**Ca D — thực tế giảm giá.** Một nhánh có cost 114 triệu, quantity 600 H, đã phân bổ120 triệu theo plan rate. Trong mô hình toàn bộ pool một activity, tính actual rate và chiều revaluation.

**Ca E — sai receiver.** Allocation 20 H,200.000 đúng amount nhưng sai cost center. Cần sửa trường nào và giữ những số nào?

**Ca F — sai lượng.** Ghi 30 H thay 3 H. Rate200.000. Hãy tính phần dư và giải thích vì sao không giảm rate một phần mười để chữa.

**Ca G — hai ledger.** Cùng 100 H; rate ledger A 200.000, ledger B 210.000. Tính amount từng ledger. Có được cộng thành 200 H để báo sử dụng không?

**Ca H — receiver order.** Actual rate đã tính, cost center receiver đã được điều chỉnh nhưng order receiver chưa có thay đổi. Có thể kết luận toàn bộ luồng hoàn tất không?

### 14.3. Tự đối chiếu

**Ca A.** 240/60=4 H; amount800.000 VND. Kiểm tra hệ thống đã quy đổi chưa để không chia60 hai lần.

**Ca B.** 12 ×2.000.000/10=2.400.000. Nếu dùng per 1 sẽ thành24 triệu, gấp10.

**Ca C.** Credit100 triệu, net32 triệu. Không thêm giờ không có bằng chứng. Kiểm traquantity, cost pool, rate/method và cách xử lý idle/fixed cost trước khi định giá tiếp.

**Ca D.**

```text
Actual rate =114 triệu/600 =190.000 VND/H
Chênh so200.000 =-10.000 VND/H
Total revaluation =600 ×(-10.000) =-6 triệu
```

Theo mô hình, receiver được giảm 6 triệu; sender credit giảm tương ứng/được debit lại để net đúng. Không mặc định revaluation luôn làm receiver tăng.

**Ca E.** Sửa account assignment receiver theo chức năng được hỗ trợ, giữ nghĩa vụ 20 H và 4 triệu trong giả định. Không tăng thêm 20 H mà không đảo/repost phần cũ.

**Ca F.** Đã ghi6 triệu, đúng600 nghìn; dư 27 H và5,4 triệu. Giảmrate che lỗi amount nhưng vẫn làm lượng sử dụng sai, ảnh hưởng tính giá và báo cáo năng suất.

**Ca G.** A 20 triệu; B 21 triệu. Quantity kinh tế vẫn 100 H. Hai ledger là hai cơ sở giá trị cho cùng hoạt động, không phải hai lần cung cấp.

**Ca H.** Chưa. Kiểm tra đường revaluation của order và các bước tiếp theo được hệ thống hỗ trợ. Kết quả tính rate không tự chứng minh mọi receiver đã được cập nhật; không post tay toàn bộ trước khi xem phạm vi và chứng từ đã có.

## 15. Hồ sơ kiểm chứng và tiêu chí hoàn thành

### 15.1. Mẫu hồ sơ

```text
Mã ca:
Sản phẩm / edition / release:
Company code / controlling area:
Kỳ/năm:
Currency và ledger:
Thời điểm kiểm tra:

Sender:
Activity type:
Unit:
Category/validity/lock:
Allocation account:
Receiver type/ID/status:

Nguồn lượng:
Source document/item/reference:
Quantity gốc/unit:
Quantity sau quy đổi:
Duyệt/xác nhận:
Allocation đã tạo từ nguồn khác chưa:

Rate:
Nguồn/app:
Amount/currency/per:
Plan/actual:
Fixed/variable nếu áp dụng:
Kỳ hiệu lực:
Ledger/version/category:
Rate thực tế được chọn trên posting:

Posting:
Document/item:
Receiver debit:
Sender credit:
Quantity:
Account:
Journal entry/flow:

Cuối kỳ nếu có:
Cost pool:
Splitting/method:
Quantity hoàn tất:
Test/update run:
Calculated actual rate:
Revaluation scope/documents:
Remaining sender balance:
Các receiver chưa xử lý:

Đối chiếu:
Kỳ vọng:
Quan sát:
Tổng debit-credit:
Không tính lặp:
Chênh lệch và nguyên nhân:
Phần chưa xác minh:
```

### 15.2. Nghiệm thu CO04

Ca đạt giai đoạn đầu khi có bằng chứng:

- Đúng CC-MAINT/MAINT-H và đúng ba receiver.
- Quantity 600 H có nguồn, không phải capacity hoặc lượng được thêm để cân tiền.
- Rate200.000 VND/1 H thực sự được chọn.
- Debit receiver72/40/8 triệu và sender credit 120 triệu.
- Sender còn12 triệu được giải thích với cost 132 triệu.
- Tổng net nguồn và receiver bằng132 triệu trong phạm vi ca.
- Không có payment hoặc bank movement mới từ allocation.

Nhánh actual rate chỉ được xác nhận khi đã kiểm tra điều kiện, scope và kết quả công cụ: rate 220.000 trong mô hình đơn giản, chênh12 triệu được phản ánh đúng một lần, quantity vẫn 600 H, receiver79,2/44/8,8 triệu và sender net 0 theo các giả định.

Nếu mới tính trên giấy, ghi “kết quả dự kiến”. Nếu chưa chạy nhánh cuối kỳ, giữ kết luận ở giai đoạn rate ban đầu. Một báo cáo allocation đúng phải giải thích được dịch vụ gì, do ai cung cấp, ai sử dụng, lượng bao nhiêu và giá nào đã được áp dụng, cùng dấu vết từ quantity nguồn đến các bút toán nội bộ.
