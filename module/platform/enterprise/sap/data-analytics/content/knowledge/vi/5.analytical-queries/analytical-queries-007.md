# So sánh kết quả khi thay đổi thứ tự tổng hợp

> Thứ tự tổng hợp chỉ có nghĩa khi mỗi bước nêu rõ đang giữ những chiều nào, tính trên tập chứng từ nào và trả lời câu hỏi nghiệp vụ gì. Hai ô dùng cùng công thức chữ nhưng tính ở hai cấp chi tiết có thể cho hai kết quả hợp lệ khác nhau; không sửa tổng cho giống nhau trước khi xác định hợp đồng của từng ô.

## Mục tiêu học tập

- Mô tả chuỗi chọn dữ liệu, tổng hợp cơ sở, tính công thức và tổng hợp ngoại lệ bằng cấp chi tiết đầu vào–đầu ra.
- Tính độc lập kết quả của các chuỗi `SUM`, tỷ lệ, điều kiện và `MAX` trên cùng một bộ chứng từ có dấu.
- Phân biệt thay vị trí chiều trên màn hình với thay chiều tham chiếu hoặc thứ tự xử lý thực sự của chỉ tiêu.
- Thiết kế đối chiếu ở dòng đóng góp, subtotal và total để phát hiện kết quả đúng tình cờ.
- Ghi nhận khác biệt giữa query SAP, mô hình kho và công thức của consumer mà không suy một cơ chế cho mọi sản phẩm.

## 1. Đổi thứ tự nào, đổi câu hỏi nào?

Một yêu cầu như “đưa công ty lên trước tháng rồi kiểm tra tổng” có thể chỉ đổi cách sắp bảng. Một yêu cầu khác như “lấy doanh thu cao nhất của từng công ty, sau đó cộng lại” đã định nghĩa một chỉ tiêu mới. Hai thao tác này không tương đương.

| Điều được thay đổi | Ví dụ | Điều phải giữ hoặc xác nhận |
|---|---|---|
| Vị trí trình bày | Đổi hàng Công ty–Tháng thành Tháng–Công ty | Cùng tập dữ liệu và measure thì total cộng được phải giữ nguyên |
| Mức drilldown | Bỏ Customer khỏi hàng, chỉ giữ Company | Công thức phải được tính lại đúng grain; total tỷ lệ không nhất thiết bằng tổng các tỷ lệ vừa nhìn thấy |
| Cấp tính công thức | Tính biên ở dòng hay tính từ hai tổng Revenue/Cost | Hợp đồng biên tổng quyết định cách đúng |
| Chiều tham chiếu ngoại lệ | Giữ Company và Month trước khi áp MAX | Không để mất chiều cần cho bước tiếp theo |
| Thứ tự các bước ngoại lệ | MAX theo Month rồi SUM theo Company, hoặc đảo hai bước | Có thể tạo hai chỉ tiêu khác nhau, cần nhãn khác nhau |
| Phạm vi thực sự | Filter, quyền, ngày, currency hoặc trạng thái thay đổi | Không còn là phép thử chỉ thay thứ tự |
| Cách tính ở consumer | Query đã trả tỷ lệ, story lại lấy trung bình | Phải truy được tầng nào chịu trách nhiệm tính chỉ tiêu |

Trong bài này, *grain* là ý nghĩa của một bản ghi hay một ô: dòng hạch toán, công ty–khách hàng, công ty–tháng hoặc toàn phạm vi. Viết grain đầy đủ hữu ích hơn câu “tính trước tổng hợp”, vì “trước” có thể là trước bước tổng hợp này nhưng sau một bước khác.

Các tên như `Q-ORDER`, `REV-A` và số chứng từ trong ví dụ là định danh học tập, không phải CDS hay App ID chuẩn của SAP.

## 2. Khi nào được đổi chỗ và khi nào không?

### 2.1. Tổng có dấu có thể cộng qua các nhóm rời nhau

Với cùng tập dòng, cùng đơn vị, không mất hoặc lặp bản ghi và không làm tròn giữa chừng, tổng doanh thu theo công ty rồi theo tháng bằng tổng theo tháng rồi theo công ty. Đó là phép phân hoạch lại một tổng cộng được, không phải quyền bỏ qua đối soát.

Một nhóm doanh thu có `+100` và `−20` phải đóng góp `80`. Lọc số dương trước rồi cộng trả `100`; đó là đổi tập đóng góp chứ không phải chỉ đổi thứ tự cộng. Giữ nguyên dấu và bộ khóa là điều kiện đầu vào của phép so sánh.

Không suy tính chất này cho số dư, số khách hàng, giá bình quân hoặc tỷ lệ. Chúng có thể cộng được theo một chiều nhưng không theo chiều khác.

### 2.2. Tỷ lệ là phép chia của đúng hai tập tổng

Với hợp đồng biên lợi nhuận minh họa:

```text
MarginAmount(g) = SUM(Revenue trong g) − SUM(Cost trong g)
MarginRate(g)   = MarginAmount(g) / SUM(Revenue trong g)
```

`g` có thể là công ty hoặc toàn bộ hai công ty. Mẫu số phải cùng phạm vi với tử số. Trung bình các tỷ lệ dòng là một chỉ tiêu khác, thường cho mỗi dòng trọng số bằng nhau. Nó không tự trở thành biên tổng.

Với phép chia, phải có quyết định về mẫu số bằng 0, âm hoặc chưa đủ dữ liệu. Một hàm xử lý chia 0 của công cụ chỉ tạo một hành vi kỹ thuật; nó không phê duyệt nghĩa nghiệp vụ của số 0 trên báo cáo.

### 2.3. Điều kiện phải áp ở cấp được định nghĩa

“Khách hàng có doanh thu ròng dương” yêu cầu cộng các dòng của khách hàng trước rồi kiểm dấu. “Dòng doanh thu dương” kiểm từng dòng. Một khách hàng có `+25` và `−25` có một dòng dương nhưng doanh thu ròng bằng 0.

Cũng cần chốt Customer có phạm vi duy nhất nào. Đếm khách hàng trong từng công ty rồi cộng có thể khác đếm một đối tượng khách hàng toàn doanh nghiệp. Không bỏ Company khỏi khóa chỉ để làm số nhỏ đi.

### 2.4. MAX và SUM không thể đổi chỗ tùy ý

- `SUM theo công ty của MAX theo tháng` trả tổng mức cao nhất riêng của từng công ty. Các mức cao nhất có thể xảy ra ở hai tháng khác nhau.
- `MAX theo tháng của SUM theo công ty` trả tháng có tổng toàn doanh nghiệp cao nhất.

Một bên là tổng các đỉnh riêng, một bên là đỉnh đồng thời của tổng. Cả hai có thể có ích, nhưng không được dùng chung một nhãn “doanh thu tháng cao nhất”.

Tương tự, `AVG` của các trung bình nhóm chỉ đúng cho trung bình toàn tập trong những điều kiện trọng số phù hợp. Nếu các nhóm có số dòng khác nhau, phải giữ số lượng hoặc trọng số cần thiết, không chỉ giữ cột bình quân đã tính.

## 3. Đọc thứ tự trong SAP mà không áp một cơ chế cho mọi engine

### 3.1. Query trên ABAP analytical engine

Tài liệu SAP về Aggregation Steps phân biệt tổng hợp cơ sở, xử lý currency/unit, tổng hợp ngoại lệ và công thức. Để giải thích một kết quả, phải đọc cấu hình của base measure, công thức và các chiều tham chiếu, không chỉ đọc tên hàm trên ô cuối.

Với formula exception aggregation, chiều tham chiếu giữ lại mức chi tiết cần thiết cho phép tính trước khi kết quả được gom tiếp. Vì vậy, hai measure có cùng biểu thức nhưng khác chiều tham chiếu có thể khác nhau khi bỏ một chiều khỏi drilldown. Việc engine thực hiện một phần xử lý ở cơ sở dữ liệu hay ở lớp phân tích là chi tiết thực thi; hợp đồng đối chiếu vẫn là chuỗi logic và grain đã khai báo.

Để kiểm một formula dùng `#FORMULA`, [SAP mô tả thứ tự giữ chiều rồi tính công thức](https://help.sap.com/docs/ABAP_Cloud/abap-analytics/9c8fa069ca1f49a6bbba82aa16ea45b5.html?locale=en-US&state=PRODUCTION&version=s4_hana) như sau. Áp vào chỉ tiêu khách hàng ròng dương của mục5:

| Điểm kiểm | Grain và phép tính trong bộ mẫu | Bằng chứng cần thấy |
|---|---|---|
| Sau standard aggregation | Giữ các chiều tham chiếu Company+Customer; SUM Revenue có dấu | Sáu CustomerKey, trong đó B/C5 có net0 |
| Khi tính formula | Đánh cờ `Revenue net > 0` tại grain còn giữ chiều tham chiếu | Sáu cờ `1,1,0,1,1,0`, chưa phải cờ của total190 |
| Sau các bước ngoại lệ | Tổng hợp kết quả formula theo đúng chuỗi bước đã khai báo | A2, B2, total4, kể cả khi không hiển thị Customer |

Đây là ánh xạ logic để đối chiếu, không phải đoạn annotation sẵn sàng triển khai. Nếu intermediate chỉ còn A110/B80 trước khi đánh cờ, việc SUM các cờ sẽ trả2; thêm Customer vào màn hình không thay thế cho việc sửa định nghĩa thiếu chiều tham chiếu.

Trong CDS analytical query có cơ chế khai báo các bước ngoại lệ qua `AnalyticsDetails.exceptionAggregationSteps`. Kiểu query, phiên bản ABAP, hàm hỗ trợ và cách khai báo công thức phải được xác minh trên tài liệu của đúng môi trường. Không sao chép nguyên cú pháp query cổ điển sang query dạng mới chỉ vì cùng xuất hiện chữ “formula”.

Đặc biệt, hàm đếm hoặc cách bỏ qua giá trị 0/null không được suy từ tên `COUNT`. Nếu cần đếm khách hàng có doanh thu ròng dương, hãy đặc tả rõ bước SUM theo khách hàng, điều kiện `> 0` và cách cộng các cờ. Sau đó kiểm tra xem cấu hình của công cụ có thực hiện đúng chuỗi đó không.

### 3.2. Custom Analytical Queries

Ứng dụng cung cấp các thiết lập cho field, restricted/calculated measure và exception aggregation tùy chức năng hỗ trợ. Điều cần bàn giao là định nghĩa chỉ tiêu cùng chiều tính, không phải một ảnh nút bấm dùng cho mọi release.

Trong lần kiểm tra, ghi tên ứng dụng/phiên bản, data source, measure cơ sở, công thức, aggregate function và chiều được chọn. Nếu môi trường không hỗ trợ chuỗi cần thiết, ghi khoảng thiếu hoặc chọn nơi tính được hỗ trợ. Không ghép hai tùy chọn không tương thích rồi ghi “đã cấu hình” khi chưa chạy được.

### 3.3. SAP BW/4HANA

Trong BW/4HANA, exception aggregation bổ sung một quy tắc theo chiều tham chiếu bên cạnh tổng hợp thông thường. Một bình quân cần biết đang bình quân trên tập ô nào; một số tồn cần biết chiều thời gian và quy tắc kỳ cuối.

Các phép tính cục bộ trên result set hoặc lựa chọn tính lại dòng tổng phải được phân biệt với định nghĩa measure trong query. Tài liệu về local calculations có phạm vi riêng, gồm cả nội dung của các công cụ BW/BEx trước đây. Không coi một tổng đã sửa ở giao diện là chứng minh query gốc đã đổi ngữ nghĩa, và không áp hành vi của công cụ cổ điển cho mọi consumer hiện tại.

Trong triển khai ABAP được [SAP Support mô tả](https://help.sap.com/docs/SUPPORT_CONTENT/bwplaolap/3789752170.html), local calculation thay giá trị hiển thị, còn formula tiếp theo vẫn dùng giá trị gốc do analytic manager tính. Vì thế, một ô total nhìn như đã sửa không chứng minh formula phụ thuộc đã dùng total mới; cần đối chiếu cả measure nguồn lẫn formula phụ thuộc trong đúng frontend.

### 3.4. Datasphere và SAP Analytics Cloud

Nếu công thức chuyển sang analytic model trong Datasphere hoặc model/story của SAC, phải đọc lại aggregation, exception aggregation, chiều tham chiếu, kiểu model và connection. Chức năng áp dụng cho model nhập dữ liệu không tự có nghĩa rằng một live connection cho phép thay mọi quy tắc đã định nghĩa ở nguồn.

Một query trả Revenue và Cost để consumer tính biên khác với query đã trả MarginRate mà story lại tính trung bình nó. Phải lưu bảng ranh giới: cột nào là base measure, cột nào là derived, và total do nguồn hay consumer tính.

Không tính công thức lần hai chỉ vì nhãn giống nhau. Ví dụ query đã chuẩn hóa dấu FI âm thành Revenue dương thì tầng sau không được đảo dấu lại vì thấy account type là revenue.

## 4. Thiết kế phép thử thay đúng một biến

Trước khi chạy Q-A và Q-B, khóa các điều kiện dưới đây. Nếu một điều kiện chưa xác minh được, phép so sánh phải ghi “chưa đủ căn cứ”, không gán lỗi cho thứ tự tổng hợp.

| Nhóm điều kiện | Nội dung cần ghi |
|---|---|
| Nguồn và phiên bản | System, client, edition/release, cube/provider, query/model, phiên bản công thức |
| Tập đóng góp | Company, ledger, account, posting date/kỳ, document state, currency role, cutoff |
| Khóa/grain | Khóa dòng nguồn; chiều trung gian và grain đầu ra của từng bước |
| Danh tính | Tài khoản chạy, phạm vi dữ liệu được duyệt, quyền xem tổng và chi tiết |
| Measure cơ sở | Ý nghĩa dấu, đơn vị, phép tổng hợp mặc định, quy tắc missing |
| Điều thay đổi | Duy nhất một công thức, thứ tự ngoại lệ, chiều tham chiếu hoặc mức drilldown |
| Kết quả độc lập | Dòng/khóa, số cơ sở, kết quả từng bước, subtotal và total |
| Consumer | Query trực tiếp, công cụ kiểm tra được cấp quyền, SAC story hoặc export cùng thời điểm |

Quy trình so sánh:

```mermaid
flowchart TD
    A["Chốt câu hỏi và nhãn chỉ tiêu"] --> B["Khóa scope, dữ liệu và danh tính"]
    B --> C["Đối chiếu khóa và base measures"]
    C --> D["Viết grain cho từng bước"]
    D --> E["Tính expected độc lập"]
    E --> F["Chạy Q-A theo chuỗi A"]
    E --> G["Chạy Q-B chỉ đổi một biến"]
    F --> H["So dòng, subtotal, total và ngoại lệ"]
    G --> H
    H --> I{"Cùng câu hỏi nghiệp vụ?"}
    I -->|"Có"| J["Kết luận cấu hình nào đáp ứng contract"]
    I -->|"Không"| K["Đặt hai tên và hai contract riêng"]
    J --> L["Lưu evidence và người xác nhận"]
    K --> L
```

Đây là luồng kiểm nghiệm, không phải sơ đồ nội bộ engine. Chỉ ghi PASS cho ca đã có bằng chứng thực thi ở môi trường được nêu; các số trong phần tiếp theo là expected từ dữ liệu học tập.

## 5. Sản phẩm mẫu: một bộ chứng từ, bốn thứ tự và bốn câu hỏi

### 5.1. Hợp đồng nguồn và dữ kiện

Doanh nghiệp giả định có công ty A và B, dùng ledger 0L. Phạm vi R0 là các dòng đã ghi sổ vào tháng 11/2026, tiền tệ công ty VND, tại cutoff đã được nhóm nghiệp vụ chốt. Các amount trong bảng tính bằng **triệu VND**, không trộn document currency.

Bảng là phép chiếu dữ liệu kiểm soát từ chứng từ SAP đã được ánh xạ: `Revenue` dương làm tăng doanh thu, âm làm giảm; `Cost` dương làm tăng chi phí tương ứng, âm làm giảm. Raw FI của nhóm tài khoản doanh thu có dấu ngược với `Revenue`. Cost được nguồn kiểm soát ghép đúng quan hệ với dòng trong mẫu này; đây không phải chỉ dẫn nối mọi dòng Revenue FI với mọi dòng Cost theo header.

Khóa rút gọn R1–R8 đại diện cho tuple nguồn đầy đủ gồm source/client/company/fiscal year/journal/ledger/item theo đối tượng đã chọn. CustomerKey của phép đếm trong mẫu là **Company + Customer**, không chỉ mã Customer.

| Dòng/khóa | Company | Customer | Ngày hạch toán | Revenue | Cost | Diễn giải kiểm soát |
|---|---|---|---|---:|---:|---|
| R1 | A | C1 | 03/11 | +100 | +60 | Ghi nhận ban đầu |
| R2 | A | C1 | 08/11 | −20 | −12 | Điều chỉnh giảm cùng khách hàng |
| R3 | A | C2 | 12/11 | +40 | +20 | Giao dịch độc lập |
| R4 | A | C3 | 18/11 | −10 | −4 | Giảm trừ được phép trong chỉ tiêu |
| R5 | B | C1 | 04/11 | +50 | +30 | C1 trong công ty B |
| R6 | B | C4 | 16/11 | +30 | +15 | Giao dịch độc lập |
| R7 | B | C5 | 20/11 | +25 | +10 | Ghi nhận sau đó đảo |
| R8 | B | C5 | 22/11 | −25 | −10 | Dòng đảo có khóa riêng |

Không được bỏ R7/R8 vì cặp có net 0. Chúng chứng minh bộ khóa, trạng thái và xử lý đảo. Các nhánh sửa lỗi hoặc thay dữ liệu ở dưới đều bắt đầu độc lập từ R0, trừ khi ghi rõ R1 mới.

### 5.2. Base measures phải khớp trước khi so công thức

| Phạm vi R0 | Dòng/khóa | Revenue | Cost | MarginAmount | FI signed revenue |
|---|---:|---:|---:|---:|---:|
| A | 4/4 | 110 | 64 | 46 | −110 |
| B | 4/4 | 80 | 45 | 35 | −80 |
| A+B | 8/8 | 190 | 109 | 81 | −190 |

Cầu nối của tổng:

```text
A Revenue = 100 − 20 + 40 − 10 = 110
B Revenue = 50 + 30 + 25 − 25 = 80
A Cost = 60 − 12 + 20 − 4 = 64
B Cost = 30 + 15 + 10 − 10 = 45
Total MarginAmount = (110 − 64) + (80 − 45) = 81
```

Q-A theo Company–Customer và Q-B theo Customer–Company phải cùng Revenue190/Cost109 nếu chỉ đổi vị trí trình bày và cùng phạm vi. Nếu không khớp, chưa tới bước kết luận formula exception aggregation: phải kiểm filter, keys, duplicate, currency, dấu và cutoff trước.

### 5.3. So biên tổng với trung bình các biên

Tính tỷ lệ từng dòng theo `(Revenue−Cost)/Revenue`, với tất cả tám Revenue khác 0. Lần lượt là 40%, 40%, 50%, 60%, 40%, 50%, 60%, 60%. Trung bình tám tỷ lệ bằng **50%**.

Nhưng câu hỏi của chủ chỉ tiêu là “trong Revenue ròng của toàn phạm vi, MarginAmount chiếm bao nhiêu?”. Kết quả:

| Chuỗi tính | A | B | Total A+B | Câu hỏi thực sự |
|---|---:|---:|---:|---|
| Cộng Revenue/Cost ở grain ô rồi chia | 46/110 ≈ 41,8182% | 35/80 = 43,75% | 81/190 ≈ **42,6316%** | Biên của từng phạm vi |
| Trung bình không trọng số của tỷ lệ dòng | 47,5% | 52,5% | **50%** | Bình quân tỷ lệ của các dòng, mỗi dòng một trọng số |
| Trung bình hai tỷ lệ công ty | Không áp dụng | Không áp dụng | ≈ **42,7841%** | Bình quân hai tỷ lệ công ty, mỗi công ty một trọng số |
| Cộng hai tỷ lệ công ty | Không áp dụng | Không áp dụng | ≈ **85,5682%** | Không phải biên tổng trong contract này |

Số 50% không chứng minh hệ thống cộng sai. Nó cho thấy đang tính một công thức tại grain khác. Với contract đã chốt, measure có nhãn `MarginRate` phải trả 42,6316% ở total; nếu cần bình quân tỷ lệ dòng, dùng tên khác và lưu grain/trọng số của nó.

Không dùng trọng số Revenue dương sau khi loại các dòng âm để “cứu” kết quả. Điều đó thay tập đóng góp và bỏ ý nghĩa điều chỉnh. Phép đối chiếu của mẫu sử dụng các tổng có dấu đúng phạm vi.

### 5.4. So điều kiện trước và sau tổng hợp khách hàng

Kết quả trung gian theo CustomerKey:

| Company | Customer | Revenue ròng | Số dòng dương | Cờ Revenue ròng > 0 |
|---|---|---:|---:|---:|
| A | C1 | 80 | 1 | 1 |
| A | C2 | 40 | 1 | 1 |
| A | C3 | −10 | 0 | 0 |
| B | C1 | 50 | 1 | 1 |
| B | C4 | 30 | 1 | 1 |
| B | C5 | 0 | 1 | 0 |
| **Total** | **6 CustomerKey** | **190** | **5** | **4** |

Contract `PositiveCustomerCountByCompany` là SUM Revenue theo Company+Customer, kiểm `>0`, sau đó cộng cờ: A=2, B=2, total=4. Đếm dòng Revenue dương cho 5 và đếm Company có Revenue dương chỉ cho 2. Ba số không thể thay thế nhau.

Nếu một chỉ tiêu mới dùng Customer toàn doanh nghiệp đã được xác minh hợp nhất, C1 của A và B cùng một đối tượng thì số khách hàng có Revenue dương là 3. Đó là thay khóa nghiệp vụ và phạm vi đếm, không phải sửa code để đạt 4.

Một biến thể khác giúp phân biệt công thức:

- `SUM(MAX(Revenue,0))` tính trên từng dòng trả 245.
- Cộng theo CustomerKey, giữ phần dương của từng tổng khách hàng, rồi cộng trả 200.
- Cộng Revenue có dấu toàn phạm vi trả 190.

Số 200 loại phần ròng âm của A/C3 sau khi đã net theo khách hàng. Nó không được gắn nhãn “doanh thu đã ghi sổ”190. Các biểu thức trên mô tả toán học, không cam kết tên hàm/khả năng cấu hình của một query cụ thể.

### 5.5. So thứ tự MAX theo tháng và SUM theo công ty

Bộ kiểm soát mở rộng dùng R0 tháng 11 và **hai dòng riêng của tháng 12**: R9 thuộc A có Revenue70, R10 thuộc B có Revenue140. Scope hai tháng có 10 khóa và Revenue400. Không dùng Cost của tháng 12 vì ca này chỉ thử Revenue.

| Company | Tháng 11 | Tháng 12 | SUM hai tháng | MAX tháng của từng công ty |
|---|---:|---:|---:|---:|
| A | 110 | 70 | 180 | 110 |
| B | 80 | 140 | 220 | 140 |
| Total đồng thời | 190 | 210 | 400 | Không lấy cột này bằng phép cộng tùy ý |

Hai chuỗi có cùng đầu vào Company×Month nhưng mục tiêu khác:

| Measure được đặt tên rõ | Bước 1 | Bước 2 | Expected |
|---|---|---|---:|
| Tổng đỉnh riêng của từng công ty | Giữ Company, lấy MAX qua hai Month | SUM hai đỉnh theo Company | 110+140 = **250** |
| Đỉnh tháng toàn doanh nghiệp | Giữ Month, SUM các Company | MAX hai tổng tháng | MAX(190,210) = **210** |

Đỉnh A xảy ra tháng11, đỉnh B tháng12. Số250 không phải doanh thu của bất kỳ tháng nào trong bộ này. Nếu yêu cầu là năng lực/đỉnh riêng thì250 có thể là đầu ra phù hợp; nếu yêu cầu là tháng toàn công ty cao nhất thì210 mới đúng. Đổi thứ tự bước ngoại lệ mà giữ cùng nhãn là lỗi hợp đồng.

Trong triển khai, phải giữ lại Company và Month ở mức trung gian cần thiết. Khi Month bị tổng hợp mất thành A180/B220, không còn dữ liệu để tái dựng MAX110/140 chỉ từ hai con số đó.

### 5.6. Ba quyết định thiết kế

1. **So base measures trước derived measures:** Revenue190/Cost109 và tám khóa là điểm neo chung. Nó giúp tách lỗi dữ liệu khỏi khác biệt grain công thức.
2. **Đặt tên cho thứ tự và grain:** `MarginRateAtCell`, `PositiveCustomerCountByCompany`, `SumOfCompanyMonthlyPeaks` và `PeakMonthlyEnterpriseRevenue` là bốn contract. Tên mô tả khiến250 và210 không còn bị so sai.
3. **Giữ chiều trung gian và dấu vết:** dòng đảo, Company+Customer, Company×Month và tuple nguồn đều phải có trong bằng chứng tương ứng. Một total khớp nhưng mất cặp net-zero vẫn không đủ nghiệm thu.

### 5.7. Phiếu bàn giao hoàn chỉnh của case

Mẫu dưới đây là hồ sơ nghiệp vụ minh họa, không phải schema import hoặc annotation SAP có thể chạy ngay.

```yaml
comparison_id: AGG-ORDER-R0
service: SAP_DATA_ANALYTICS
source_scope:
  ledger: '0L'
  document_state: posted
  period: '2026-11'
  companies: [A, B]
  amount_role: company_currency
  currency: VND
  amount_scale: million
  cutoff_id: R0
base_grain: source_qualified_accounting_contribution
base_expected:
  rows: 8
  distinct_keys: 8
  revenue: {A: 110, B: 80, TOTAL: 190}
  cost: {A: 64, B: 45, TOTAL: 109}
  margin_amount: {A: 46, B: 35, TOTAL: 81}
contracts:
  margin_rate:
    intermediate: sum_revenue_and_cost_at_output_cell
    formula: '(Revenue - Cost) / Revenue'
    total_fraction: '81/190'
    zero_denominator: requires_business_decision
  positive_customer_count:
    intermediate_dimensions: [Company, Customer]
    steps: [sum_signed_revenue, flag_positive_net, sum_flags]
    expected: {A: 2, B: 2, TOTAL: 4}
  sum_company_peaks:
    scope: '2026-11_and_2026-12'
    intermediate_dimensions: [Company, Month]
    steps: [sum_base_revenue, max_month_within_company, sum_company]
    expected: 250
  enterprise_monthly_peak:
    scope: '2026-11_and_2026-12'
    intermediate_dimensions: [Company, Month]
    steps: [sum_base_revenue, sum_company_within_month, max_month]
    expected: 210
approval_state: expected_defined_not_a_real_tenant_pass
owners:
  metric_definition: business_metric_owner
  query_semantics: analytical_query_owner
  consumer_total: reporting_model_owner
```

### 5.8. Ngoại lệ sau cutoff và quyền

**Nhánh dữ liệu mới độc lập:** sau R0, nguồn có R11 của A/C2, Posting Date trong tháng11, Revenue−5 và Cost−2. Đây là một chứng từ mới có khóa riêng, không phải giao lại R3. R1 mới có chín khóa, A Revenue105/Cost62/Margin43; B giữ80/45/35; total185/107/78. Biên tổng mới là `78/185 ≈ 42,1622%`.

Giữ R0=190/109/81 cùng cutoff gốc. Chỉ công bố R1 theo quy trình điều chỉnh được duyệt và có bằng chứng nguồn. Không đổi công thức biên để ép R1 ra42,6316% của R0.

| Người thử | Scope R0 được duyệt | Expected | Điều không được lộ |
|---|---|---|---|
| U-A | A | Revenue110, Cost64, Margin46; biên46/110; đếm khách hàng dương2 | B và total190/109 nếu không có quyền tổng |
| U-B | B | Revenue80, Cost45, Margin35; biên35/80; đếm2 | A và thông tin ngoài scope |
| U-AB | A+B | 190/109/81; biên81/190; đếm4 | Phạm vi nguồn/khách hàng chưa được duyệt |
| U-0 | Không có scope của bộ thử | Không lộ dữ liệu được bảo vệ qua total, drill, export | Không trả total190 hoặc dùng số0 để chứng minh doanh thu thật bằng0 |

Ở ca MAX hai tháng, expected theo U-A là đỉnh riêng110 và đỉnh tháng trong scope A110. U-AB có250/210. Hai số của U-A bằng nhau không chứng minh rằng engine bỏ qua thứ tự; đó là dữ liệu chỉ có một công ty. Đây là lý do cần cả ca đa công ty.

## 6. Các phép thử biên phải tách khỏi baseline

| Ca độc lập | Thay đổi | Expected hoặc dấu hiệu lỗi | Bằng chứng cần giữ |
|---|---|---|---|
| AG-01 bố cục | Đổi Company–Customer thành Customer–Company, giữ mọi điều kiện | Base190/109 không đổi; biên total81/190 | Actual selection, definition hash/version và subtotal |
| AG-02 mất net-zero | Bỏ R7/R8 | Revenue190/Cost109 vẫn khớp nhưng chỉ6 khóa | Anti-join hai khóa, đếm dòng theo B; FAIL độ đầy đủ |
| AG-03 nhận lại | Giao lại R5 cùng khóa/phiên bản/nội dung vào current state | Vẫn8 khóa/190/109; append sai240/139 | Delivery log khác fact hiện hành |
| AG-04 tỷ lệ | Consumer lấy AVG tám tỷ lệ dòng | Ra50%, không phải81/190 | Tỷ lệ từng dòng và vị trí tính derived measure |
| AG-05 cờ | Đếm dòng dương thay vì khách hàng ròng dương | 5 thay vì4 | B/C5 có+25/−25, grain trước điều kiện |
| AG-06 MAX/SUM | Đổi hai chuỗi của hai tháng |250 và210 phải có hai nhãn/contract riêng | Company×Month intermediate và thứ tự bước |
| AG-07 thay quyền | U-A chạy cùng selection tên như U-AB | Expected theo A, không so với190 toàn phạm vi | Identity, effective data scope và negative tests |
| AG-08 dữ liệu muộn | R11 vào nguồn sau cutoff | R1=185/107/78; biên78/185 | Hai run/cutoff, chín khóa và chứng từ−5/−2 |

### 6.1. Quy đổi trước hoặc sau gom tiền phải theo hợp đồng tỷ giá

Bộ thử riêng, không cộng vào case VND: X1 có100USD, tỷ giá25.000VND/USD; X2 có200USD, tỷ giá26.000 theo ngày quy đổi đã chốt. Quy đổi theo từng ngày rồi cộng cho `2.500.000 + 5.200.000 = 7.700.000VND`.

Nếu contract khác yêu cầu quy đổi toàn300USD theo tỷ giá ngày chốt26.000 thì expected là7.800.000VND. Nó không sai chỉ vì khác7.700.000; nó trả lời một quy tắc ngày khác. Tuy nhiên, nếu contract đã chốt theo từng ngày mà mô hình gom mất ngày rồi dùng26.000 thì FAIL. Lấy bình quân đơn giản25.500 rồi nhân300 còn cho7.650.000, không phù hợp cả hai contract trên.

Một rate bình quân có trọng số có thể tái tạo kết quả trong những điều kiện nhất định, nhưng phải có chứng minh và quy tắc nguồn; không lấy trung bình rate tùy tiện. Currency role, rate type, ngày và làm tròn phải nằm trong hồ sơ của phép thử.

### 6.2. ROUND không được dùng để che khác biệt

Bộ thử riêng với hai khoản1,49 triệu VND, quy tắc minh họa làm tròn đến triệu: làm tròn từng khoản rồi cộng trả2; cộng chính xác2,98 rồi làm tròn total trả3. Cả hai là chính sách khác nhau. Nếu hợp đồng là total từ amount chính xác, không cộng các nhãn đã hiển thị để bác bỏ total3.

Lưu raw precision và precision hiển thị riêng. Đừng nới tolerance một cách không có căn cứ để cho các ca khác grain cùng PASS.

### 6.3. Missing không phải số 0

Nếu Revenue của một khách hàng chưa đủ vì một lượt nạp lỗi, không tự xem phần chưa có là0 rồi quyết định cờ dương hoặc tỷ lệ. Tương tự, “tháng không có snapshot” khác với “snapshot cuối tháng xác nhận số dư0”. Việc dùng LAST, AVG hoặc bỏ giá trị chưa booked phải có phạm vi và chính sách rõ, không dựa vào số đang nhìn thấy đẹp hơn.

## 7. Mang phép đối chiếu qua query, kho và SAC

| Ranh giới | Câu hỏi kiểm soát | Thử tối thiểu |
|---|---|---|
| Chứng từ → cube/provider | Đã giữ đủ khóa, dấu, state và grain? | R0 tám khóa; tổng190/109; ca mất cặp net-zero phải bị bắt |
| Provider → analytical query | Bước nào giữ Company/Customer/Month, công thức áp lúc nào? | So4 khách hàng dương với5 dòng dương;250 với210 |
| Query → Datasphere/BW nếu có | Nhận base hay nhận dữ liệu đã tổng hợp, còn chiều cần thiết không? | Không cố dựng đỉnh tháng từ A180/B220 đã mất Month |
| Query/model → SAC live | Logic nào nằm ở nguồn, consumer có phép tính bổ sung nào? | Mở Company và total, so81/190 với kết quả độc lập |
| SAC imported model | Công thức và exception dimensions đã cấu hình ở model nào? | Giữ definition version, refresh/cutoff, drill tương ứng |
| Màn hình → export | Tệp có raw, subtotal hay local calculated cells? | Không cộng lặp subtotal; ghi precision và phạm vi export |

Cần cả một ô total không drill và bảng chi tiết có chiều tham chiếu. Nếu chỉ thêm chiều vào hàng mới làm kết quả có vẻ đúng, đó là bằng chứng cần điều tra, không phải cách chữa bằng cách khóa bố cục cho người dùng.

Định nghĩa logic phải được kiểm bằng công cụ nguồn được cấp quyền. Nếu chỉ có quyền xem một story, có thể mô tả kết quả story nhưng không khẳng định đã xác minh cấu hình query bên trong. Ghi rõ phần nào được quan sát, phần nào đọc metadata và phần nào chưa truy cập được.

## 8. Lỗi thường gặp và cách sửa

| Cách làm sai hoặc biểu hiện | Hệ quả | Cách sửa kiểm chứng được |
|---|---|---|
| Chỉ viết “tính trước tổng hợp” | Không biết trước bước nào, còn chiều nào | Ghi input grain, function, reference dimensions và output grain cho từng bước |
| Đổi hàng/cột rồi cho rằng đã đổi thứ tự engine | Kết luận sai dù chỉ đổi presentation | Lưu hai định nghĩa và actual requests, chỉ ra thuộc tính xử lý thực sự thay đổi |
| Cộng các tỷ lệ dòng | Mẫu ra một số không phải biên tổng | Tính Revenue/Cost ở cùng grain ô rồi chia; kiểm81/190 |
| AVG tỷ lệ dòng thành total | Mẫu50% thay vì42,6316% | Chốt trọng số hoặc đổi nhãn; không thay biên tổng bằng bình quân không trọng số |
| Tính điều kiện dương trên dòng | Đếm B/C5 dù net0, ra5 thay vì4 | Tổng hợp theo CustomerKey rồi áp điều kiện; kiểm bảng cờ |
| Bỏ Company khỏi CustomerKey không được duyệt | Đếm3 thay vì4 do gộp C1 | Chốt miền duy nhất và chỉ tiêu doanh nghiệp riêng nếu cần |
| Đổi MAX/SUM nhưng giữ tên |250 bị dùng như tháng toàn doanh nghiệp cao nhất | Giữ intermediate Company×Month, đặt hai contract250/210 |
| Chỉ nhìn amount khớp | Mất R7/R8 vẫn được chấp nhận | So khóa, dòng và ngữ cảnh cùng tiền; ca net-zero là bắt buộc |
| Tính lại derived measure trong consumer | Trọng số/đơn vị/cấp tính đổi sau query | Lập bản đồ base/derived; giữ một nguồn định nghĩa cho mỗi chỉ tiêu |
| Gom mất ngày trước quy đổi | Dùng rate sai hợp đồng,7,7 thành7,8 triệu | Giữ grain cần cho rate; so cả raw currency và converted amount |
| Cộng nhãn đã làm tròn |2 bị so với total3 rồi cho total sai | Dùng precision gốc và chính sách round được xác nhận |
| Đổi scope/quyền trong lúc thử thứ tự | Kết quả khác do dữ liệu hoặc role, bị gán nhầm formula | Khóa run identity và thực hiện từng ca độc lập |

## 9. Bài thực hành

### Bài 1. Chốt thứ tự cho hai yêu cầu

Một tập Company×Month có A: tháng1=60, tháng2=100; B: tháng1=90, tháng2=30. Có hai yêu cầu: “tổng đỉnh riêng của các công ty trong hai tháng” và “tháng tổng doanh nghiệp cao nhất”. Viết bảng gồm tên measure, grain trung gian, hai bước và expected. Cho biết vì sao không được dùng chung một nhãn “MAX Revenue”.

### Bài 2. Tỷ lệ ở ba cấp

Ba dòng nguồn cùng currency có `(Revenue,Cost)` lần lượt `(100,80)`, `(50,10)`, `(−20,−5)`. Tất cả thuộc một công ty và cùng kỳ. Hãy tính Revenue, Cost, MarginAmount, MarginRate từ tổng; tính tỷ lệ từng dòng và AVG không trọng số. Nêu kết quả nào phù hợp với hợp đồng “biên của Revenue ròng”. Bổ sung một ca riêng Revenue=0/Cost=5 và chỉ ra điều phải xin quyết định, không tự gán tỷ lệ0%.

### Bài 3. Điều kiện của khách hàng

Trong cùng kỳ, Company A/Customer X có hai dòng+70/−70; A/Y có+30; B/X có+40/−10. CustomerKey của bài là Company+Customer. Tính số dòng Revenue dương, số CustomerKey có tổng ròng dương và tổng phần dương sau khi net theo CustomerKey. Sau đó giả định X của A và B thực sự cùng một khách hàng toàn doanh nghiệp đã được xác minh: số khách hàng toàn doanh nghiệp có net dương là bao nhiêu? Trình bày intermediate để phân biệt count bằng nhau tình cờ với cùng định nghĩa.

### Bài 4. Nghiệm thu một thay đổi query và story

R0 của case mục5 đã có tám khóa, Revenue190/Cost109/Margin81. Query Q1 trả ba base measures và formula MarginRate=`81/190`. Story S1 có total50% từ AVG các tỷ lệ dòng. Query Q2 cho PositiveCustomerCount=5 vì áp điều kiện trước net. Một run của U-A có110/64 nhưng người thử so với total190/109 của U-AB. Sau đó nguồn nhận R11: A/C2 Revenue−5/Cost−2, cùng kỳ nhưng sau cutoff.

Viết biên bản ngắn gồm: trạng thái chấp nhận Q1/S1/Q2 và phép so quyền; expected R0/R1; phần bằng chứng còn cần trước khi công bố; ba ca hồi quy có đầu vào và kết quả mong đợi. Không coi expected của bài là một phép chạy SAP thật đã PASS.

## 10. Câu hỏi tự kiểm tra

1. Vì sao SUM theo Company rồi Month có thể giữ total, nhưng SUM của MAX theo Month lại khác MAX của SUM theo Company?
2. Một query trả biên đúng khi có Customer trên hàng nhưng sai khi bỏ Customer. Cần kiểm gì trước khi “sửa total” ở story?
3. Vì sao giữ chiều tham chiếu có thể cần thiết ngay cả khi chiều đó không hiển thị?
4. Hai bản xuất có Revenue190 và Cost109 giống nhau. Có đủ để khẳng định toàn bộ phép đối chiếu đã đạt không?
5. Khi hai tầng cùng có một measure tên MarginRate, thông tin nào giúp xác định có bị tính lại ở consumer không?

## 11. Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành</summary>

**Bài 1.** Intermediate bắt buộc là Company×Month, không bắt đầu từ tổng hai tháng của từng công ty.

| Measure | Bước1 | Bước2 | Expected |
|---|---|---|---:|
| Tổng đỉnh riêng từng công ty | MAX Month trong A=100, trong B=90 | SUM qua Company |190 |
| Đỉnh tháng của doanh nghiệp | SUM Company tại tháng1=150, tháng2=130 | MAX qua Month |150 |

Đỉnh của A và B khác tháng, nên190 không phải doanh thu của tháng nào. Tên chung MAX Revenue che việc đang giữ chiều nào khi lấy MAX. Nếu chỉ đổi hàng/cột mà cùng measure cộng được, tổng hai tháng vẫn280.

**Bài 2.** Revenue=`100+50−20=130`; Cost=`80+10−5=85`; MarginAmount45. Biên từ tổng=`45/130≈34,6154%`. Tỷ lệ dòng là20%,80%,75%; AVG=`175/3≈58,3333%`. Biên Revenue ròng dùng34,6154%, không phải58,3333% hay tổng175%.

Ca Revenue0/Cost5 có MarginAmount−5 nhưng phép chia tỷ lệ không xác định theo toán học thông thường. Cần chủ chỉ tiêu quyết định biểu diễn, nhãn, thông báo và ảnh hưởng tới total. Có thể ghi không áp dụng hoặc hành vi khác đã duyệt; không tự trả0% chỉ để tránh lỗi công cụ. Phải phân biệt0 được xác nhận với amount chưa đầy đủ.

**Bài 3.** Các dòng dương là A/X+70, A/Y+30, B/X+40: ba dòng. Sau net theo Company+Customer:

| CustomerKey | Revenue net | Cờ >0 | Phần dương sau net |
|---|---:|---:|---:|
| A/X |0 |0 |0 |
| A/Y |30 |1 |30 |
| B/X |30 |1 |30 |
| Total |60 |2 |60 |

Ở cấp khách hàng toàn doanh nghiệp đã xác minh, X=`0+30=30` và Y30 nên có2 khách hàng net dương. Hai phép đếm đều bằng2 ở dữ liệu này nhưng khác khóa và intermediate. Một ca bổ sung X có net dương ở cả A và B sẽ tách được hai định nghĩa; không dùng sự trùng2 để bỏ Company khỏi contract gốc.

**Bài 4.** Biên bản phù hợp nêu rõ đây là đánh giá expected/logic, chờ bằng chứng tenant cho các phần chưa chạy:

| Thành phần | Quyết định theo contract R0 | Expected hoặc điều kiện |
|---|---|---|
| Q1 logic MarginRate | Phù hợp công thức biên tổng; chưa đủ để xác nhận runtime | Revenue190/Cost109/Margin81; tỷ lệ81/190, cùng scope/quyền/cutoff |
| S1 total50% | Không phù hợp nhãn biên tổng | Bỏ AVG tỷ lệ dòng hoặc đổi thành chỉ tiêu bình quân riêng được duyệt; không sửa base để đạt50% |
| Q2 count5 | Không phù hợp khách hàng net dương | SUM theo Company+Customer, flag>0, SUM flags: A2/B2/tổng4 |
| So U-A với U-AB | Phép so chưa hợp lệ vì scope khác | U-A110/64/46 và46/110; không dùng190/109 làm expected của A |
| R1 sau R11 | Là bản dữ liệu khác R0 | Chín khóa; A105/62/43, B80/45/35, total185/107/78; biên78/185 |
| Công bố | Chưa thay R0 chỉ bằng một ảnh tổng mới | Lưu định nghĩa, actual selection, identity/role, query/model version, cutoff, tuple set và chủ chỉ tiêu xác nhận |

Ba ca hồi quy cụ thể:

| Ca | Đầu vào | Kết quả mong đợi và bằng chứng |
|---|---|---|
| REG-RATE | R0, U-AB, drill Company rồi bỏ Company | A46/110, B35/80; total81/190 ở cả đường bố cục phù hợp; giữ base totals và formula metadata, không dùng AVG dòng50% |
| REG-COUNT | R0, giữ B/C5+25/−25 | Tám khóa, Revenue190; A2/B2/tổng4; intermediate sáu CustomerKey và cờ chứng minh không đếm dòng dương |
| REG-CUTOFF | Chạy R0 rồi bản R1 có đúng R11 bằng danh tính U-A/U-AB | Giữ R0, R1 có chín khóa và185/107/78; U-A chỉ105/62/43, U-0 không lộ dữ liệu; lưu log cập nhật và negative-test evidence |

Chủ query xác nhận sequence/reference dimensions; chủ model/story xác nhận total và không tính lại sai; chủ nghiệp vụ chấp nhận định nghĩa/phạm vi phiên bản; nhóm phân quyền xác minh ca âm tính trên đường tiêu thụ thực tế.

</details>

<details>
<summary>Đáp án Câu hỏi tự kiểm tra</summary>

1. Hai SUM trên các nhóm rời nhau của cùng tập có dấu chỉ phân hoạch lại tổng cộng được. MAX chọn một tập con/phần tử theo chiều đang giữ, nên đổi thứ tự MAX/SUM đổi ý nghĩa và có thể trả250 thay vì210.
2. Kiểm grain công thức, chiều tham chiếu, base aggregation, actual selection, dữ liệu và quyền. Đồng thời xem story đang dùng formula từ nguồn hay tự tạo calculated measure. Không sửa total trước khi biết bước nào mất chiều.
3. Chiều đó có thể xác định cấp tính formula hoặc ngoại lệ, ví dụ net theo Customer trước khi đánh cờ. Không hiển thị không có nghĩa là được phép gom mất trước phép tính.
4. Chưa. Có thể thiếu cặp net-zero, sai phân bổ, khác quyền, khác cutoff hoặc sai derived measure. Cần tập khóa/dòng, subtotal và expected của từng contract, không chỉ hai amount.
5. Định danh kỹ thuật, lineage/base operands, formula version, aggregation/reference dimensions, nguồn của total và tính chất live/import. Đối chiếu một fixture ở dòng/subtotal/total sẽ chỉ ra consumer đang tiêu thụ giá trị đã tính hay tính lại bằng quy tắc khác.

</details>

## 12. Checklist nghiệm thu thay đổi thứ tự tổng hợp

- [ ] Câu hỏi nghiệp vụ, tên measure và đơn vị được chốt riêng cho các chuỗi khác nghĩa.
- [ ] Source/client, ledger, state, ngày/kỳ, cutoff và danh tính được cố định giữa hai run so sánh.
- [ ] Bộ khóa nguồn và grain của từng bước trung gian được lưu, không chỉ total.
- [ ] Revenue, Cost và dấu đã khớp trước khi đánh giá công thức biên.
- [ ] Công thức tỷ lệ tại total tính từ đúng tử số/mẫu số; có ca mẫu số0, âm và missing phù hợp phạm vi.
- [ ] Điều kiện theo khách hàng được áp sau net ở CustomerKey đã duyệt, không đếm nhầm dòng.
- [ ] MAX/SUM có Company×Month intermediate và hai expected riêng250/210 trong bộ kiểm soát.
- [ ] Ca mất cặp net-zero và nhận lại cùng khóa không bị che bởi tổng tiền khớp.
- [ ] Đã phân biệt thay layout với thay reference dimension, formula hoặc bước ngoại lệ.
- [ ] Currency/unit, ngày tỷ giá và precision/rounding được chốt; không cộng nhãn hiển thị thay raw amount.
- [ ] Query, kho/model và consumer có bản đồ base/derived, không tính lại ngoài hợp đồng hoặc lộ scope ngoài quyền.
- [ ] Hồ sơ ghi observed khác expected, nguồn bằng chứng, người xác nhận và trạng thái chưa kiểm chứng; không biến phép tính học tập thành kết quả tenant đã chạy.

## 13. Ghi nhớ

Thứ tự tổng hợp không phải một tùy chọn để làm số “đẹp” hơn. Hãy đi từ tập chứng từ có khóa, qua các grain trung gian, tới một câu hỏi có tên rõ ràng. Khi hai kết quả khác nhau, trước tiên phân biệt khác định nghĩa với sai thực thi; khi hai kết quả bằng nhau, vẫn cần ca phản ví dụ để loại việc đúng tình cờ.

## Tài liệu tham khảo

Các nguồn sau là tài liệu SAP chính thức đã được xác minh theo tiêu đề và định danh trang. Chọn product/release, loại query/model và connection đúng trước khi áp dụng; phần dữ kiện và các expected trong bài là bộ học tập tự chứa, không phải số liệu hay kết quả nghiệm thu của một hệ thống thật.

1. [SAP ABAP Analytics — Aggregation Steps](https://help.sap.com/docs/abap-cloud/abap-analytics/4930a72d0f794b0f99d2f66320ad39ae.html). Tra chuỗi xử lý tổng hợp cơ sở, currency/unit, ngoại lệ và formula; dùng để định vị bước cần so sánh trong analytical engine.
2. [SAP ABAP Analytics — (Formula) Exception Aggregation](https://help.sap.com/docs/ABAP_Cloud/abap-analytics/9c8fa069ca1f49a6bbba82aa16ea45b5.html?locale=en-US&state=PRODUCTION&version=s4_hana). Tra vai trò chiều tham chiếu và danh sách bước ngoại lệ; không suy cùng cú pháp cho mọi loại query.
3. [SAP — AnalyticsDetails Annotations, phạm vi tài liệu phiên bản 2023 FPS02](https://help.sap.com/docs/btp/fc4c71aa50014fd1b43721701471913d/362d98c100ed4497aead426b72a64e16.html?version=202310.002). Tra các phần tử của exceptionAggregationSteps và cấp tính; phải xác nhận phần annotation được hỗ trợ ở môi trường đang dùng.
4. [SAP S/4HANA Cloud Public Edition — Configuring Fields of the Query](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0f69f8fb28ac4bf48d2b57b9637e81fa/cc4f03e7e20a4542bd8c19e9b70ae039.html). Tra calculated/restricted measure, field properties và tùy chọn exception aggregation của ứng dụng phù hợp release.
5. [SAP BW/4HANA — Aggregation Steps](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/3ece4163110d44a1bd78a9f8ee2a05f7.html). Tra thứ tự xử lý và tương tác với currency/unit trong phạm vi BW; không lấy một thuộc tính ở consumer thay bằng chứng query.
6. [SAP Datasphere — Create a Calculated Measure](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/cf6bd0884d6b4b7b8ace669488941719.html). Tra thuộc tính calculated measure và exception aggregation trong analytic model khi xác định tầng sở hữu công thức.
7. [SAP Analytics Cloud — About Dimensions and Measures](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/60ecbe219c894261bbf205892e3913d0.html). Tra default/exception aggregation, chiều tham chiếu và phạm vi kiểu model/connection; kiểm tương thích trước khi đưa logic query sang SAC.
8. [SAP Support Content — OLAP: Local Calculations and Priority Rules](https://help.sap.com/docs/SUPPORT_CONTENT/bwplaolap/3789752170.html). Tra phép tính trên result set và các quy tắc ưu tiên của local calculations trong ngữ cảnh BW tương ứng; dùng để phân biệt logic nguồn với tính lại ở lớp hiển thị.
