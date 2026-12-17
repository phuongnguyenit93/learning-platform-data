# Chọn cube và query phù hợp chỉ tiêu cần kiểm chứng

> Chọn cube bằng loại dữ liệu và ngữ nghĩa mà nó bảo toàn; chọn query bằng cách nó biến dữ liệu đó thành câu trả lời cần nghiệm thu. Một query chạy được và cho đúng số tổng chưa chứng minh rằng grain, kỳ, tiền tệ, tập chứng từ, công thức tổng hợp và phạm vi quyền đều đúng.

## Mục tiêu học tập

- Phân biệt vai trò của analytical provider/cube với vai trò của analytical query trong một đường tiêu thụ SAP cụ thể.
- Viết hợp đồng chỉ tiêu đủ rõ để loại ứng viên sai nguồn, sai grain hoặc sai loại số đo trước khi so kết quả.
- Lập hồ sơ bằng chứng cho cặp cube–query, bao gồm phiên bản, phạm vi sử dụng, measure, dimensions, biến, quyền và đường kiểm chứng.
- Đối chiếu các subtotal, tập khóa đóng góp và tỷ lệ ở cấp tổng bằng một bộ chứng từ có đảo và điều chỉnh.
- Quyết định dùng chuẩn, bổ sung query có giới hạn hoặc chuyển yêu cầu sang phương án dữ liệu khác mà không cam kết vượt bằng chứng.

## 1. Quyết định cần đưa ra là chọn một cặp và một đường tiêu thụ

Yêu cầu “lấy doanh thu từ SAP rồi đưa lên SAC” còn thiếu những thông tin có thể làm đổi hẳn nguồn phù hợp. Doanh thu đã ghi sổ theo kỳ hạch toán khác doanh số thuần của hóa đơn theo ngày lập. Tỷ lệ thực hiện kế hoạch không phải chỉ là một cột phần trăm cạnh số actual. Bảng phát sinh cũng không phải bảng số dư cuối kỳ.

Sản phẩm của bài học là **phiếu lựa chọn một cặp provider/cube–query cho một chỉ tiêu**, kèm bộ kiểm chứng và phần chưa xác minh. Không phải danh sách càng nhiều CDS càng tốt và cũng không phải kết luận “cube có tên Revenue nên dùng được”.

Trong mô hình phân tích ABAP, SAP mô tả analytical provider dựa trên cube và analytical query; Analytical Engine tham gia xử lý mô hình nhiều chiều và tính toán measure. Đây là lý do phải kiểm tra cả cấu trúc nguồn lẫn hành vi qua consumer, thay vì chỉ đọc nhãn cột hoặc chạy một phép SELECT rồi coi là đã nghiệm thu [1].

| Câu hỏi | Bằng chứng phải tìm | Không thể suy ra chỉ từ |
|---|---|---|
| Dữ liệu nghiệp vụ nào được đưa vào? | Định nghĩa nguồn, bộ lọc, loại chứng từ, trạng thái và phạm vi tổ chức | Tên cube hoặc package |
| Một dòng nguồn có nghĩa gì? | Grain thực tế, khóa đủ ngữ cảnh, các quan hệ làm giàu và phép tổng hợp | Từ khóa `key` hoặc số dòng trên một trang preview |
| Một ô query có nghĩa gì? | Measure, restrictions, formula, dimensions và lựa chọn hiệu lực | Nhãn “Amount” hoặc vị trí cột |
| Tại sao tổng bằng hoặc khác nguồn? | Subtotal, tập dòng đóng góp, quy tắc dấu/đơn vị và cutoff giống nhau | Một ảnh màn hình total |
| Ai được dùng đường này? | Release/usage scope, quyền chức năng và quyền dữ liệu của đúng consumer | Người thiết kế mở được query |
| Có thể dùng làm nguồn sang kho không? | Hợp đồng extraction/integration riêng của đối tượng và kết nối | Query phân tích đã chạy thành công |

Một lựa chọn luôn có dạng: **đối tượng nào, ở hệ nào, cho consumer nào, với selection nào và cho danh tính nào**. Cùng một cube có thể có query tốt cho câu hỏi A nhưng query B lại không đủ dimensions để trả lời câu hỏi cần kiểm chứng.

## 2. Cube giữ mô hình dữ liệu; query định hình câu trả lời

### 2.1. Cube không chỉ là một bảng số đã cộng sẵn

Ở góc độ lựa chọn, cube cần cung cấp đúng sự kiện hoặc trạng thái nghiệp vụ, các measure cùng currency/unit, các chiều liên quan và các quy tắc của mô hình. Cần đọc các quan hệ và bộ lọc phía dưới để biết nó giữ được gì, không chỉ nhìn các trường xuất hiện ở lớp cuối.

Một cube có measure cộng được theo công ty vẫn có thể không phù hợp để cộng qua thời gian. Ví dụ, phát sinh doanh thu tháng 11 và tháng 12 có thể cộng khi cùng định nghĩa; số dư cuối ngày 29 và ngày 30 thì không tự trở thành “tổng công nợ của tháng” bằng phép cộng hai ảnh chụp.

Có ba câu hỏi tối thiểu cho provider:

1. **Đúng loại số đo không?** Posted revenue, billed sales, open receivable, balance hay plan là những đối tượng khác nhau.
2. **Đúng grain và ngữ cảnh không?** Dòng journal, dòng Billing, company–period và account–key-date không thay thế cho nhau.
3. **Đủ chiều để chứng minh không?** Có company, ledger, fiscal context, currency và đường truy vết phù hợp; không chỉ có total cuối.

### 2.2. Query không phải một tên khác của cube

Query chọn và tổ chức những phần dữ liệu cần dùng cho phân tích. Trong các công cụ thích hợp, nó có thể định nghĩa vị trí dimensions, measure bị giới hạn, measure tính toán và điều kiện đầu vào. Cần đọc cấu hình thực tế của query vì cùng một provider có thể phục vụ nhiều câu hỏi [4], [5].

| Lớp | Ví dụ trong một hồ sơ doanh thu | Điều phải kiểm |
|---|---|---|
| Provider/cube | Measure signed của dòng doanh thu đã ghi sổ, có Company Code và kỳ tài chính | Grain, selection, association, currency role, quyền |
| Query | Chọn hai công ty, kỳ 011, ledger 0L; biểu diễn revenue theo quy ước dương | Biến thực tế, dấu, restricted measure, công thức total |
| Consumer | Một ứng dụng phân tích hoặc SAC tiêu thụ query qua đường đã cấu hình | Bộ lọc bổ sung, làm mới, scaling, dimension được mở, quyền và giới hạn |
| Bằng chứng đối chiếu | Tập dòng nguồn được đọc hợp lệ, manifest và phép tính độc lập | Cùng scope/cutoff, khóa và trạng thái; không chỉ cùng nhãn |

Một query cố định công ty A không đáp ứng yêu cầu so A với B chỉ vì người dùng có quyền cả hai công ty. Ngược lại, một query có dimension Company Code ở trạng thái không hiển thị ban đầu chưa chắc không thể dùng để kiểm theo công ty; phải xem khả năng điều hướng của đúng query và consumer.

### 2.3. Nhận diện đúng thế hệ và loại đối tượng

Không gộp mọi tài liệu CDS vào cùng một công thức kỹ thuật. Tài liệu ABAP hiện hành có analytical projection view dạng `DEFINE TRANSIENT VIEW ENTITY` với provider contract `ANALYTICAL_QUERY`. Loại query này dùng runtime phân tích, không phải đối tượng để đọc bằng ABAP SQL; quy tắc access control của entity được project có vai trò riêng. Tài liệu cũng cho phép nguồn project là analytical cube hoặc analytical dimension. Bài này tập trung vào trường hợp chọn cube cho chỉ tiêu có measure, không tuyên bố rằng mọi query chỉ được dựa trên cube [2].

Với nội dung ở release/thế hệ cũ, cách khai báo và tên kỹ thuật có thể khác. Khi khảo sát, ghi đúng entity/query identifier và loại định nghĩa đang có. Không tự bổ sung annotation của thế hệ cũ vào ví dụ thế hệ mới, không thử SELECT một transient query rồi kết luận “SAP không có dữ liệu”.

Không cần sửa DDL để lập phiếu lựa chọn. Nếu chỉ được quyền công cụ key user, dùng metadata và khả năng tra cứu được cấp. Nếu cần xem chi tiết mà quyền hiện tại chưa cho phép, đánh dấu chưa xác minh và giao người có trách nhiệm cung cấp bằng chứng phù hợp.

## 3. Hợp đồng chỉ tiêu phải đi trước danh sách ứng viên

### 3.1. Khóa nghĩa của chỉ tiêu

Một hợp đồng ngắn nhưng đủ dùng phải trả lời được các dòng sau. Giá trị chưa được xác nhận phải ghi là chưa xác nhận, không lấp bằng một default đang hiện trên giao diện.

| Thành phần | Ví dụ nội dung cần chốt | Sai lầm thường gặp |
|---|---|---|
| Câu hỏi | Doanh thu đã ghi sổ trong kỳ 011 là bao nhiêu theo từng công ty? | Chỉ ghi “báo cáo doanh thu” |
| Nguồn nghiệp vụ | Dòng doanh thu FI đã posted, đúng nhóm tài khoản được duyệt | Dùng net Billing vì nhìn thấy invoice |
| Thời gian | Fiscal year/period theo lịch của công ty; Posting Date dùng kiểm biên | Đổi sang Document Date để số khớp |
| Phạm vi | Source/client, company, ledger, trạng thái và account set | Bỏ ledger hoặc lẫn client |
| Đơn vị | Amount trong company-code currency; case này chỉ VND | Cộng amount các currency role khác nhau |
| Dấu | Revenue dương = âm của signed REV trong mẫu | ABS mọi dòng hoặc đổi dấu hai lần |
| Tổng hợp | Cộng revenue; tính tỷ lệ từ tổng tử/mẫu cùng scope | Trung bình các phần trăm đã hiển thị |
| Grain kiểm chứng | Khóa dòng nguồn đủ ngữ cảnh; output query company–period–currency | Đòi output aggregate có một dòng/chứng từ |
| Quyền | Tập công ty và mức chi tiết được duyệt theo danh tính | Dùng admin làm mẫu cho mọi người |
| Cutoff | R0 được khóa theo manifest nguồn; bản mới có run/version khác | Dùng “hôm nay” cho bằng chứng kỳ cũ |
| Người xác nhận | Chủ chỉ tiêu, chủ nguồn, người phụ trách query và quyền | Chỉ có chữ ký người dựng story |

### 3.2. Tách chỉ tiêu gốc khỏi chỉ tiêu phát sinh

Nếu yêu cầu thêm tỷ lệ actual/plan, phải có hợp đồng mẫu số: plan version nào, kỳ nào, company nào, đồng tiền nào và được xác nhận ở đâu. Không coi một cube actual đủ điều kiện là bằng chứng rằng plan cũng có trong nguồn đó.

Nếu plan ở nguồn khác, lựa chọn có thể là:

- Query hiện có đã cung cấp actual và plan với grain phù hợp, có bằng chứng nguồn và cách tổng hợp.
- Query chỉ đủ cho actual; phần tỷ lệ được xây trong mô hình khác với ranh giới và phép kiểm riêng.
- Chưa có nguồn plan hoặc quyền sử dụng: chỉ chốt phần actual, chưa nghiệm thu tỷ lệ.

Không join số plan company–period vào từng dòng actual rồi cộng lại. Với một công ty có năm dòng actual, plan 150 không được biến thành 750 chỉ vì xuất hiện ở năm dòng sau join.

### 3.3. Dữ liệu cần tái hiện quyết định, không chỉ tái hiện hình ảnh

Một chỉ tiêu cần bằng chứng của các ca đảo, điều chỉnh, trường hợp biên ngày và nhóm không có dữ liệu. Nếu ứng viên đã tổng hợp mất khả năng kiểm những điều này, cần một đường tham chiếu khác được cấp quyền. Không nhất thiết phải mở mọi khóa dòng trên query sản xuất, nhưng hồ sơ nghiệm thu phải chỉ ra ai xác minh tập đóng góp và bằng chứng nào đủ thay thế.

## 4. Lập danh sách ngắn bằng cổng loại, không chấm điểm che lỗi

### 4.1. Thu thập metadata đúng đối tượng

View Browser, Query Browser hoặc công cụ phát triển được cấp quyền có thể cung cấp các góc nhìn khác nhau. Một tài liệu SAP về tìm nguồn chính mô tả việc đi từ query tới source cube và tra các trường trong công cụ thích hợp; không có nghĩa mọi tài khoản hoặc mọi edition đều có đủ cùng chức năng [8].

Ghi lại bằng chứng tối thiểu:

- Product/edition, release và hệ/client được khảo sát.
- Technical identity của provider/cube, query và consumer; không chỉ nhãn đã dịch.
- Supported capabilities/modeling pattern và thông tin phát hành theo đúng phạm vi sử dụng.
- Measures, currency/unit references, dimensions và những restrictions/parameters đã nhận diện.
- Quan hệ giữa query với provider thực tế; không suy từ tiền tố hoặc tên tương tự.
- Người đọc bằng chứng, thời điểm đọc và phần cần xác minh tiếp.

Supported capabilities giúp định hướng kịch bản tiêu thụ hiệu quả: `ANALYTICAL_PROVIDER` và `ANALYTICAL_QUERY` có mục đích khác nhau; một view có thể phù hợp nhiều kịch bản. Đây là hướng dẫn sử dụng, không thay cho kiểm tra release, quyền hoặc kết quả số liệu của tenant [3].

### 4.2. Dùng cổng cứng trước khi xét mức thuận tiện

| Cổng | PASS cần có | FAIL/chưa rõ thì làm gì? |
|---|---|---|
| G1 — Đúng nghiệp vụ | Nguồn và trạng thái phù hợp định nghĩa chỉ tiêu | Loại khỏi chỉ tiêu này hoặc tạo gap có chủ xác nhận |
| G2 — Đúng thời gian | Hiểu trường ngày, fiscal context, key date/cutoff và default | Chưa đối chiếu số bằng selection chưa xác định |
| G3 — Đúng measure | Dấu, currency role, aggregation và formula có bằng chứng | Không “sửa hiển thị” thay cho sửa hợp đồng |
| G4 — Đủ chiều/grain | Đối chiếu theo scope và giữ bằng chứng đóng góp | Tìm đường tham chiếu; ghi hạn chế nếu chưa có |
| G5 — Dùng hợp lệ | Release/usage scope và consumer được xác minh | Không tự dùng SQL preview hoặc extractor như đường thay thế |
| G6 — Quyền đúng | Danh tính được phép thấy đúng phạm vi, không rò dữ liệu | Chặn nghiệm thu quyền, không mở rộng tùy tiện |
| G7 — Kết quả kiểm chứng | Bộ mẫu có subtotal, key/counter và ngoại lệ đều đạt | Ghi lỗi cụ thể; không chấp nhận chỉ vì total trùng |

Sau khi qua các cổng phù hợp mới so chi phí mở rộng, khả năng vận hành, độ trễ và mức thuận tiện cho người dùng. Một ứng viên rất nhanh nhưng dùng số dư thay cho phát sinh không được “bù điểm” bằng tốc độ.

### 4.3. Đọc công thức ở cấp đúng

Cần xác định formula được đánh giá tại lớp nào, trước hay sau tổng hợp nào, và consumer có giữ nguyên hành vi không. Với measures bị giới hạn, phải lưu điều kiện giới hạn của từng cột, không chỉ global filter. Với số không cộng qua thời gian, phải chỉ ra dimension và quy tắc exception aggregation phù hợp; “lấy max ở đâu cũng được” không phải định nghĩa kỳ cuối [5], [6].

Ba ca thử ngắn giúp phát hiện nhiều lỗi:

1. Bỏ Company Code khỏi hàng, kiểm total tính lại đúng thay vì cộng/trung bình các tỷ lệ.
2. Thêm một dimension có nhiều đối tác hoặc text nhiều ngôn ngữ; số measure gốc không được tăng vô lý.
3. Đổi phạm vi quyền; tử và mẫu, subtotal và total phải cùng phạm vi đã duyệt, không lộ tổng qua tỷ lệ.

## 5. Luồng lựa chọn và kiểm chứng

```mermaid
flowchart TD
    A["Chốt câu hỏi và loại chỉ tiêu"] --> B["Khóa nguồn, kỳ, ledger, tiền tệ và grain"]
    B --> C["Tìm provider/cube theo đúng hệ và release"]
    C --> D{"Nguồn và measure phù hợp?"}
    D -- "Không hoặc chưa rõ" --> E["Ghi gap, bằng chứng thiếu và người xác nhận"]
    D -- "Có" --> F["Tìm query và consumer tương ứng"]
    F --> G["Đọc biến, restrictions, formula và dimensions"]
    G --> H["Chạy bộ mẫu với scope và cutoff đã khóa"]
    H --> I["So khóa đóng góp, subtotal, total và công thức"]
    I --> J["Kiểm quyền và các đường chi tiết hoặc export"]
    J --> K{"Các cổng và ngoại lệ đạt?"}
    K -- "Chưa" --> E
    K -- "Đạt trong phạm vi thử" --> L["Lập phiếu chấp nhận có phạm vi và hồi quy"]
```

Sơ đồ không cấp quyền chạy thử trên production. Trong bài học, các phép tính dưới đây dùng dữ liệu giả lập. Khi làm với hệ thật, dùng môi trường, người dùng và thao tác được phê duyệt; lưu kết quả quan sát, không chuyển “expected” thành “đã chạy PASS”.

## 6. Sản phẩm mẫu: chọn cặp cho doanh thu đã ghi sổ và tỷ lệ kế hoạch

### 6.1. Bối cảnh và phạm vi R0

Đội tài chính cần kiểm doanh thu posted kỳ 011/năm 2026 của hai công ty A100 và B200, ledger 0L, theo company-code currency VND. Trong case giả định, lịch tài chính đã xác nhận kỳ 011 trùng tháng 11. R0 là bản nguồn được đóng băng tại một cutoff đã lưu trong manifest; thời điểm chạy query và danh tính thử cũng phải ghi trong hồ sơ.

Chỉ tiêu revenue của bài bằng âm của FI signed trên dòng thuộc nhóm REV. Các mã tài khoản, khóa và tên ứng viên bên dưới là nhãn học tập, **không phải CDS chuẩn hoặc App ID do SAP công bố**.

Bộ tám dòng thuộc scope R0:

| Mã dòng mẫu | Company | Chứng từ/năm/dòng | Loại giải thích | FI signed, triệu VND | Revenue đóng góp |
|---|---|---|---|---:|---:|
| L1 | A100 | JA01/2026/002 | Ghi nhận ban đầu | −100 | +100 |
| L2 | A100 | JA02/2026/002 | Giao dịch hợp lệ khác | −50 | +50 |
| L3 | A100 | JA03/2026/002 | Đảo JA01 | +100 | −100 |
| L4 | A100 | JA04/2026/002 | Chứng từ thay thế | −90 | +90 |
| L5 | A100 | JA05/2026/002 | Điều chỉnh giảm posted | +20 | −20 |
| L6 | B200 | JB01/2026/002 | Ghi nhận doanh thu | −60 | +60 |
| L7 | B200 | JB02/2026/002 | Giao dịch hợp lệ khác | −30 | +30 |
| L8 | B200 | JB03/2026/002 | Điều chỉnh giảm posted | +10 | −10 |
| **Tổng** | **A100+B200** | **8 khóa dòng** | **Đúng scope R0** | **−200** | **+200** |

Khóa thật của một dòng trong case còn có source/client, company, fiscal year, journal entry, item và ledger theo hợp đồng fact đã chọn. Các nhãn L1–L8 chỉ rút gọn cách trình bày; không dùng số chứng từ đơn lẻ để khử trùng.

Ngoài scope có X1 của A100: revenue +12, Document Date tháng 11 nhưng Posting Date tháng 12; X2 của B200: revenue +7 ở ledger 2L; X3 của A100: dự kiến+25 nhưng còn parked; X4 của B200: 100 USD ở nhóm tiền tệ khác. Chúng là các ca kiểm độc lập, không cộng bốn giá trị này thành một số kiểm soát có đơn vị chung.

### 6.2. Tính expected trước khi đánh giá ứng viên

```text
A100 revenue = 100 + 50 - 100 + 90 - 20 = 120 triệu VND
B200 revenue = 60 + 30 - 10             =  80 triệu VND
R0 toàn scope = 120 + 80               = 200 triệu VND
FI signed = -120 + -80                 = -200 triệu VND
Số dòng REV/số khóa duy nhất = 8/8; A100=5/5; B200=3/3
```

Không áp quy tắc “bỏ hóa đơn đã đảo” làm mất L1/L3. Cả hai là các dòng posted thuộc kỳ trong mẫu. Bỏ cả cặp vẫn giữ revenue 200 nhưng mất hai dòng và lịch sử giải thích. Đây là lý do total không đủ làm oracle cho chi tiết.

Nguồn plan đã được chủ kế hoạch cung cấp riêng ở grain company–period–version–currency: A100=150, B200=50 triệu VND, version P0. Chỉ trong phần kiểm tỷ lệ của case, actual và plan được quy về đúng các ô này:

| Scope | Actual R0 | Plan P0 | Actual/Plan | Cách kiểm |
|---|---:|---:|---:|---|
| A100 | 120 | 150 | 80% | 120/150 |
| B200 | 80 | 50 | 160% | 80/50 |
| A100+B200 | 200 | 200 | 100% | (120+80)/(150+50) |

Trung bình hai tỷ lệ là 120%, không phải 100%. Nếu plan A bị nhân theo năm dòng actual và plan B theo ba dòng, mẫu số sai thành 900; tỷ lệ sai là 200/900≈22,22%. Không chọn query hoặc mô hình chỉ vì hai hàng công ty đều có vẻ đúng mà bỏ qua total.

### 6.3. Sàng lọc ba ứng viên giả lập

| Nhãn ứng viên | Bằng chứng trong bài tập | Quyết định cho posted revenue kỳ 011 |
|---|---|---|
| C-POST + Q-PERIOD | Provider giữ dòng REV posted; query có company/period/ledger/currency role và phép đổi dấu đã đọc | Ứng viên phù hợp để kiểm; chưa coi là nghiệm thu tenant thật |
| C-BILL + Q-SALES | Nguồn là dòng Billing net theo Billing Date; không chứng minh bao phủ L5 điều chỉnh FI | Không thay thế trực tiếp chỉ tiêu này; có thể đúng cho chỉ tiêu Billing riêng |
| C-BAL + Q-KEYDATE | Nguồn trả số dư cuối mốc, không có hợp đồng phát sinh kỳ theo yêu cầu | Loại cho câu hỏi phát sinh; không đổi tên cột balance thành revenue |

Với C-POST/Q-PERIOD, chưa có bằng chứng plan nằm trong cặp thì quyết định chỉ bao phủ actual. Phần tính tỷ lệ được chấp nhận ở mô hình tổng hợp có nguồn plan P0 riêng và kiểm grain; không ghi “query đã hỗ trợ planning” từ việc hiện hai cột actual/plan.

### 6.4. Hồ sơ lựa chọn hoàn chỉnh của case

```yaml
selection_record: AQ-REV-01
record_kind: learning_example_not_tenant_execution
question: Posted revenue by company and fiscal period
source_identity:
  system: S4-TRAIN
  client: "100"
  edition_and_release: Must be verified in the real target
provider_candidate_label: C-POST
query_candidate_label: Q-PERIOD
technical_ids: Not claimed by this fixture
consumer_path: Must be identified and verified before runtime acceptance
scope:
  companies: [A100, B200]
  fiscal_year: "2026"
  fiscal_period: "011"
  ledger: "0L"
  account_group: REV
  posting_status: posted
  currency_role: company_code_currency
  currency: VND
  dataset_version: R0
measure:
  source: FI_signed_amount
  revenue_rule: Negate signed REV once
  aggregation: Sum within the stated scope
expected:
  fact_rows_and_distinct_keys: [8, 8]
  revenue_million_vnd: {A100: 120, B200: 80, total: 200}
  source_signed_million_vnd: {A100: -120, B200: -80, total: -200}
plan_boundary:
  source: Separate approved fixture
  version: P0
  grain: Company_period_version_currency
  values_million_vnd: {A100: 150, B200: 50}
  total_attainment_percent: 100
acceptance:
  fixture_math: Independently calculated
  tenant_metadata: Not executed
  tenant_runtime: Not executed
  permissions_runtime: Not executed
  decision: Suitable candidate subject to evidence gates
owners:
  metric_definition: Finance metric owner
  posted_source_and_keys: Source accounting owner
  query_and_consumer: Analytics owner
  authorization_matrix: Access-control owner
```

Hồ sơ này có sản phẩm đầu ra, expected và ranh giới rõ. Nó không có thông tin cấu hình bịa đặt như tên catalog tự cấp, endpoint tự suy hoặc CDS chuẩn chưa được xác minh.

### 6.5. Ba quyết định thiết kế quan trọng

1. **Chọn theo posted flow, không theo tên invoice.** Cặp được chọn phải giữ điều chỉnh FI và kỳ hạch toán của chỉ tiêu. C-BILL có thể đúng cho câu hỏi khác nhưng không đủ bằng chứng cho L5 và Posting Date của case.
2. **Giữ trace dòng riêng với ô aggregate.** Q-PERIOD có thể hiển thị hai hàng công ty trong R0; không ép output đó thành tám dòng. Chủ nguồn xác minh tám khóa qua đường được cấp quyền, analytics xác minh các ô 120/80/200 và quy tắc dấu. Hai loại bằng chứng nối với nhau bằng cùng scope/cutoff.
3. **Tổng hợp actual và plan về grain chung trước tính tỷ lệ.** Plan không được nhân theo số dòng actual; total 100% phải tính từ tử 200 và mẫu 200. Bảo toàn danh tính P0 và R0 cho phép giải thích khi một phía thay đổi.

### 6.6. Ngoại lệ độc lập và expected để nghiệm thu

| Ca | Thay đổi so với R0 | Kết quả mong đợi hoặc lý do chặn |
|---|---|---|
| AQ-01 | Chạy đúng scope R0 | A 120/B 80/total 200; signed −200; reference 8 khóa |
| AQ-02 | Đích chỉ giữ L2/L4/L5/L6/L7/L8 | Total vẫn 200 nhưng chỉ 6 khóa; FAIL bằng chứng tập đóng góp |
| AQ-03 | Thêm text dimension làm mọi dòng có hai đối tác | 16 dòng tham chiếu/total 400; FAIL association/grain, không sửa bằng chia 2 |
| AQ-04 | Chọn cả ledger 2L với X2 | Số 207; khác scope R0, không phải sai số làm tròn |
| AQ-05 | Cộng parked X3 vào actual | Số 225; FAIL trạng thái nghiệp vụ |
| AQ-06 | Đưa X1 posting tháng 12 vào kỳ 011 chỉ vì Document Date tháng 11 | Số 212; FAIL quy tắc thời gian |
| AQ-07 | Bỏ company khỏi hàng trong phép tính attainment | Total phải 100%; không 120% và không 22,22% |
| AQ-08 | Sau cutoff có L9 của A100, revenue −5, Posting Date thuộc kỳ 011 | R1 có 9 khóa, A 115/B 80/total 195; actual/plan P0=97,5%; giữ nguyên R0 |
| AQ-09 | Nhận lại L4 cùng khóa/phiên bản/nội dung ở mô hình hiện hành | Không thêm sự kiện; vẫn 8 khóa và 200 ở R0; log giao nhận có thể tăng riêng |
| AQ-10 | Thiếu tỷ giá trong một kịch bản quy đổi được yêu cầu | Chưa đủ bằng chứng số quy đổi; không coi thiếu là 0 và không cộng USD với VND |

AQ-08 là bản mới, không cộng dồn với AQ-04–AQ-06. Khi nêu một lỗi, phải giữ mọi điều kiện khác cố định để biết điều gì thực sự làm đổi số.

## 7. Quyền và đường tiêu thụ có thể làm một cặp phù hợp trở thành không đạt

### 7.1. Chạy bằng danh tính đại diện

| Người thử giả định | Quyền được duyệt trong case | Expected trên dữ liệu R0 | Điều không được lộ |
|---|---|---|---|
| U-A | A100, được xem chi tiết qua đường thích hợp | Revenue 120; năm khóa A nếu được phép ở đường đó | B 80 và total 200 nếu không có quyền tổng |
| U-B | B200, được xem chi tiết | Revenue 80; ba khóa B | Các dòng A và total ngoài scope |
| U-AB | Cả A100+B200, chi tiết theo nhiệm vụ | 120/80/200; tám khóa | Dữ liệu ngoài selection được duyệt |
| U-TOTAL | Chỉ aggregate toàn phạm vi được duyệt | 200 ở đầu ra được phép | Không nhận raw list hoặc export chi tiết bằng đường vòng |
| U-0 | Không được truy cập tập được bảo vệ | Không có thông tin của tập này | Không hé 120/80/200 qua bảng, chart, total hoặc export |

U-0 không thấy dữ liệu không có nghĩa doanh thu doanh nghiệp bằng 0. U-TOTAL thấy 200 nhưng không có danh sách tám dòng cũng không tự là lỗi: hợp đồng quyền của tài khoản đó khác với người kiểm chứng chi tiết. Cần người có trách nhiệm kiểm tập dòng trong phạm vi được cấp.

SAP nhấn mạnh thiết kế custom analytical query là hoạt động có đặc quyền và cần quản trị chặt. Các dimensions hiển thị cùng dimensions cho runtime extensibility ảnh hưởng phạm vi dữ liệu có thể thấy; ẩn một cột ở layout ban đầu không phải một chính sách bảo vệ dữ liệu [7]. Không thử “khắc phục” lỗi quyền bằng cách chia sẻ query designer hoặc export admin cho người chỉ được phạm vi A.

### 7.2. Không dùng một đường truy cập thay cho mọi đường

Một preview hoặc raw read có thể có contract khác analytical runtime. Kết quả qua SAC còn phải giữ selection, phép tính, currency, dấu và danh tính phù hợp. Nếu quyền khác hoặc dữ liệu được nhập sang một mô hình riêng, phải có phép kiểm cho đích; không suy rằng quyền của nguồn tự áp dụng ở mọi nơi.

Tương tự, việc một query phân tích hoạt động không cấp bằng chứng extraction, delta hay quyền tạo dữ liệu kế hoạch. Ba câu hỏi “đọc báo cáo”, “đưa dữ liệu ra kho” và “nhập/công bố plan” phải có các cổng độc lập.

## 8. Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm sai | Hệ quả trong công việc | Cách sửa có thể kiểm chứng |
|---|---|---|
| Chọn cube theo tên Revenue | Dùng Billing thay posted FI hoặc balance thay flow | Đối chiếu hợp đồng nguồn, trạng thái, trường ngày và một dòng điều chỉnh đặc trưng |
| Coi query là bảng SQL | Không chạy được transient query hoặc bỏ sót engine formula | Xác định loại query/runtime, dùng consumer kiểm thử đúng và tham chiếu nguồn riêng |
| Xem supported capability là toàn bộ giấy phép dùng | Bỏ qua release/usage scope và quyền thực tế | Lưu capability, release và quyền thành ba bằng chứng riêng |
| Chỉ kiểm total 200 | Cặp L1/L3 bị bỏ mà vẫn PASS | Kiểm 8 khóa, count 5/3, subtotal 120/80 và các ca net-zero |
| Bỏ restriction của một measure khi so | Hai cột “cùng amount” nhưng khác tập dòng | Ghi điều kiện của từng restricted measure cùng global selection |
| Đổi dấu ở query rồi đổi thêm tại consumer | Doanh thu thành âm hoặc credit memo thành cộng | Trace ít nhất một dòng ghi nhận và một dòng giảm qua mọi lớp |
| Lấy trung bình tỷ lệ công ty | Case total thành 120% thay vì 100% | Đối chiếu tử 200, mẫu 200 và cách formula đánh giá ở total |
| Join plan vào từng dòng actual | Plan 200 thành 900 trong mẫu | Tổng hợp về grain chung rồi kiểm rowcount/tử/mẫu trước tỷ lệ |
| Thêm text hoặc association rồi sửa amount bằng DISTINCT | Có thể xóa giao dịch hợp lệ cùng số tiền hoặc che fanout | Profiling số đối tác theo khóa; chọn quan hệ đúng scope, không khử trùng mù |
| Dùng admin thấy đủ làm bằng chứng cho U-A | Lộ B hoặc tổng ngoài quyền qua drill/export | Thử danh tính đại diện, kiểm từng đầu ra và ca âm tính riêng |
| Tái chạy dữ liệu mới rồi ghi đè hồ sơ R0 | Không giải thích được 195 so với 200 | Giữ R0/cutoff; công bố R1 có nguồn chênh −5 và người chấp nhận |
| Gọi query có actual/plan là planning | Cam kết khả năng ghi/công bố dữ liệu chưa được chứng minh | Tách query phân tích với quy trình planning và xác minh đường nhập/quyền riêng |

## 9. Bài thực hành

### Bài 1. Chọn ứng viên bằng cổng nghiệp vụ

Cần “doanh thu đã posted của kỳ 011, company A và B, ledger 0L, VND”. Ứng viên P là provider dòng REV có Posting Date và điều chỉnh FI; query QP có company/period/currency và measure signed. Ứng viên B là Billing net theo Billing Date, không có bằng chứng điều chỉnh FI. Ứng viên S là số dư cuối key date. Metadata P/QP đúng loại nhưng release của consumer, danh tính query kỹ thuật và quyền runtime chưa được xác nhận.

Hãy lập bảng ba dòng gồm: ứng viên, phù hợp/chưa phù hợp cho chỉ tiêu, hai bằng chứng cần thêm và người phải xác nhận. Không tự ghi rằng P/QP đã nghiệm thu chỉ vì mô tả có vẻ khớp.

### Bài 2. Tổng đúng nhưng tập đóng góp sai

Dùng đúng tám dòng R0 trong sản phẩm mẫu. Target T1 bỏ L1/L3. Target T2 giữ tám khóa nhưng map company của L6 từ B200 sang A100. Target T3 có đủ tám khóa trong reference nhưng measure của L8 bị đổi từ −10 thành +10 ở query.

Tính số dòng, A/B/total cho từng target. Lập ít nhất một ca thử đủ phân biệt từng target sai với R0. Cho biết vì sao T1 không thể được chấp nhận chỉ vì total 200.

### Bài 3. Đánh giá tỷ lệ và grain

Actual P của company A=60, company B=40. Plan P0 của A=50, của B=100, mỗi company đúng một dòng plan. Actual ở nguồn chi tiết gồm hai dòng A: 20 và 40; ba dòng B: 10, 15 và 15. Một mô hình join plan vào từng dòng actual rồi cộng plan; mô hình khác lấy trung bình tỷ lệ từng company.

Tính tỷ lệ đúng của A/B/toàn scope, tỷ lệ total do hai cách sai và mẫu số sau join. Đề xuất output kiểm chứng để chốt query/mô hình dùng cho tỷ lệ, bao gồm ca plan=0 với quy tắc nghiệp vụ còn chưa được phê duyệt.

### Bài 4. Chấp nhận có giới hạn khi cutoff và quyền khác nhau

R0 đúng actual A 120/B 80/tổng 200, plan P0 A100=150/B200=50. Sau đó có L9 của A giảm 5 cùng kỳ, tạo R1. Query trên R1 cho A 115/B 80/tổng 195; kho mới có R0 nhưng story đang gắn nhãn R1. U-A chỉ được A nhưng nhìn thấy total 195 trong một tooltip; U-0 không có quyền chi tiết nhưng export nhận tám dòng R0. Chủ chỉ tiêu chưa phê duyệt thay bản công bố R0.

Lập biên bản quyết định: phần nào đã có bằng chứng, phần nào FAIL/chưa được chấp nhận, số kỳ vọng theo từng version, ai cần xử lý và ít nhất bốn ca thử sau sửa. Không sửa R0 thành 195 và không cấp thêm quyền chỉ để các ảnh màn hình bằng nhau.

## 10. Câu hỏi tự kiểm tra

1. Vì sao một cube phù hợp cho số dư không tự phù hợp cho phát sinh doanh thu kỳ?
2. Nếu query có company ở chiều không hiển thị ban đầu, có thể kết luận query không hỗ trợ kiểm theo company không? Cần kiểm thêm gì?
3. Tại sao total bằng nhau không chứng minh tập dữ liệu đủ khi có chứng từ đảo?
4. Vì sao `ANALYTICAL_PROVIDER`, release và quyền sử dụng phải có bằng chứng riêng?
5. Khi U-A thấy 120 còn U-AB thấy 200 ở R0, cần điều kiện nào để gọi đó là kết quả đúng thay vì lỗi đối chiếu?

## 11. Đáp án gợi ý

<details>
<summary>Mở đáp án Bài thực hành</summary>

**Bài 1.** Bảng quyết định có thể là:

| Ứng viên | Kết luận có giới hạn | Bằng chứng cần thêm | Người xác nhận |
|---|---|---|---|
| P/QP | Phù hợp về mô tả nguồn và chiều để tiếp tục kiểm; chưa nghiệm thu | Release/usage của đúng entity/query/consumer; quyền và kết quả R0 qua runtime | Chủ nguồn, analytics owner và access-control owner |
| B | Chưa phù hợp thay thế posted revenue | Mapping Billing–FI và phạm vi điều chỉnh; chứng minh trường ngày/trạng thái đáp ứng chỉ tiêu hoặc chốt chỉ tiêu Billing riêng | Chủ chỉ tiêu và accounting source owner |
| S | Sai loại số đo cho yêu cầu đang xét | Hợp đồng số dư và khả năng cung cấp phát sinh có chứng minh; không chỉ đổi nhãn | Chủ chỉ tiêu cùng người phụ trách nguồn |

Giữ danh tính kỹ thuật QP là trường phải xác minh. Không tự đặt một tên CDS rồi coi đó là tên đã tồn tại.

**Bài 2.** Các kết quả:

| Target | Số dòng/khóa | A | B | Total | Ca thử phân biệt |
|---|---:|---:|---:|---:|---|
| R0 | 8/8 | 120 | 80 | 200 | Tập L1–L8 và count A/B=5/3 |
| T1 | 6/6 | 120 | 80 | 200 | Anti-join phát hiện thiếu L1/L3; trace quan hệ đảo không đầy đủ |
| T2 | 8/8 | 180 | 20 | 200 | Giữ source-company theo khóa; so subtotal và mapping của L6 |
| T3 | 8/8 | 120 | 100 | 220 | Trace L8 raw FI+10→revenue −10; đối chiếu dấu từng dòng |

L1 và L3 cộng bằng 0 nên T1 giữ nguyên tiền nhưng không giữ tập đóng góp. Nếu consumer chỉ aggregate, kiểm tập này ở đường được cấp quyền rồi nối bằng selection/cutoff; không yêu cầu query hiển thị một dạng chi tiết mà nó không cung cấp.

**Bài 3.** Bảng kiểm chứng phải giữ actual và plan riêng, không chỉ một cột phần trăm:

| Scope/phương án | Actual | Plan dùng trong phép tính | Tỷ lệ | Kết luận |
|---|---:|---:|---:|---|
| A, đúng grain | 60 | 50 | 120% | Một khóa plan A trong kỳ/version/currency đã chốt |
| B, đúng grain | 40 | 100 | 40% | Một khóa plan B, không lặp theo ba dòng actual |
| Toàn scope, đúng | 100 | 150 | ≈66,67% | Tính lại từ tổng tử và tổng mẫu |
| Trung bình hai tỷ lệ | Không phải một cặp tử/mẫu mới | Không có mẫu số 150 trong phép lấy trung bình | 80% | FAIL: `(120% + 40%)/2` không phải tỷ lệ toàn scope |
| Join plan vào từng dòng actual rồi cộng | 100 | 400 | 25% | FAIL: A có plan `2×50=100`, B có plan `3×100=300` |

Mỗi hàng đúng còn phải gắn company/period/version/currency và đường truy vết nguồn. Bộ nghiệm thu thử cả layout có company lẫn layout chỉ total: actual/plan toàn scope vẫn là 100/150, không đổi thành 100/400. Đối chiếu hai khóa plan ở nguồn với số lần chúng xuất hiện sau phép ghép; năm dòng actual không cấp quyền cộng năm bản plan.

Ca plan=0 là ca độc lập: đặt actual=60, plan=0 cho cùng một ô đã định danh. Khi quy tắc nghiệp vụ chưa được phê duyệt, có thể chấp nhận riêng hai giá trị 60 và 0 nếu nguồn đã kiểm chứng, nhưng **chưa nghiệm thu tỷ lệ**; lưu owner xác nhận, trạng thái chờ và kết quả quan sát của consumer. Không dùng `NDIV0` trả 0 hoặc ẩn ô để coi quy tắc đã được duyệt. Sau khi owner chốt cách biểu diễn và ảnh hưởng tới total, thử lại cả ô đó lẫn total để không âm thầm bỏ công ty khỏi phạm vi.

**Bài 4.** Quyết định phù hợp:

| Hạng mục | Trạng thái | Expected/bằng chứng cần lưu | Trách nhiệm |
|---|---|---|---|
| Phép tính nguồn R0 | Đã có expected của bộ mẫu | 8 khóa, A 120/B 80/200, attainment 100% với P0 | Source owner và metric owner |
| Phép tính R1 | Có expected mới, chưa được công bố thay R0 | 9 khóa, A 115/B 80/195, attainment 97,5%; chênh −5 từ L9 | Metric owner phê duyệt version |
| Story nhãn R1 nhưng dữ liệu R0 | FAIL danh tính dữ liệu | Nhãn/run/cutoff phải phản ánh đúng dữ liệu thực | Analytics/data-product owner |
| Tooltip U-A | FAIL quyền | Trên R1 chỉ A 115 nếu đúng quyền; không hé total 195 | Access-control owner và analytics owner |
| Export U-0 | FAIL quyền | Không nhận tập bảo vệ hoặc total từ bất kỳ đường thử nào | Access-control owner và chủ ứng dụng đích |
| Thay bản công bố R0 | Chưa được chấp nhận | Giữ R0 và hồ sơ cũ, tạo đề nghị R1 với đối chiếu chênh | Metric owner |

Bộ hồi quy tối thiểu sau sửa:

1. R0 vẫn tái hiện bằng nguồn/bản chụp đã duyệt: 8 khóa và 120/80/200; không lấy dữ liệu hiện hành rồi ép bằng R0.
2. R1 qua query và kho/consumer đúng nhãn có 9 khóa và 115/80/195; log hoặc bằng chứng xác định nguồn L9 và cutoff.
3. U-A ở R1 nhận 115 và đúng phạm vi được duyệt, không có 80 hay 195 qua tooltip/drill/export; lưu kết quả thử theo danh tính.
4. U-0 thử truy cập và export không nhận dữ liệu được bảo vệ; số dòng rỗng không được dùng để tuyên bố doanh nghiệp có doanh thu 0.
5. Total attainment của U-AB ở R1 là 195/200=97,5% khi được phép xem cả actual và plan P0; không lấy trung bình các tỷ lệ công ty.

</details>

<details>
<summary>Mở đáp án Câu hỏi tự kiểm tra</summary>

1. Số dư là trạng thái tại mốc và có thể gồm đầu kỳ; phát sinh là biến động trong khoảng theo định nghĩa. Một cube có amount không chứng minh hai loại measure tương đương. Cần nguồn, kỳ, bộ lọc và cầu nối đúng loại số đo.
2. Chưa thể kết luận. Kiểm metadata và khả năng điều hướng/runtime của đúng query/consumer, các restrictions và quyền. Không nhầm layout ban đầu với toàn bộ dimension có thể sử dụng; đồng thời phải kiểm việc mở chiều không làm lộ dữ liệu ngoài quyền.
3. Các dòng đảo có thể triệt tiêu tiền nhưng vẫn là sự kiện và bằng chứng cần giữ. Thiếu cả cặp giữ total nhưng làm sai tập khóa, số dòng và đường giải thích; đối chiếu phải có oracle ngoài total.
4. Capability định hướng cách tiêu thụ; release/usage scope là điều kiện đối tượng được dùng trong ngữ cảnh cụ thể; quyền quyết định ai được thao tác/thấy dữ liệu qua đường đó. Bằng chứng của một trục không tự chứng minh hai trục còn lại.
5. Cần cùng định nghĩa/cutoff R0 nhưng các tập tham chiếu đúng phạm vi quyền: U-A chỉ A 120, U-AB cả A 120/B 80/200. Thử không rò B/total qua các đường khác và kiểm quyền chi tiết riêng; không lấy export admin làm expected của U-A.

</details>

## 12. Checklist nghiệm thu phiếu chọn cube và query

- [ ] Câu hỏi, loại số đo và chủ xác nhận chỉ tiêu đã được ghi; không trộn posted revenue, Billing và balance.
- [ ] Hệ/client, product/edition, release và technical identity của provider/query/consumer có bằng chứng; nhãn mẫu không bị coi là tên SAP thật.
- [ ] Grain và khóa đủ ngữ cảnh đã xác minh; có cách nối bằng chứng tập đóng góp với ô aggregate mà không hứa chi tiết không được hỗ trợ.
- [ ] Company, account, ledger, trạng thái, fiscal context và trường ngày hiệu lực được lưu; các default/biến được kiểm ở lần chạy.
- [ ] Currency role, mã tiền, dấu và scaling được theo vết; không cộng nhiều tiền tệ hoặc dùng ABS che chiều nghiệp vụ.
- [ ] Global filters và restrictions của từng measure đều có trong hợp đồng đối chiếu.
- [ ] Công thức total, tỷ lệ và exception aggregation đã có ca thử; không lấy trung bình phần trăm hoặc cộng stock qua thời gian theo thói quen.
- [ ] Bộ R0 chứng minh 8 khóa, A 120/B 80/200; ca thiếu cặp net-zero và sai company bù nhau bị phát hiện.
- [ ] Plan P0 và actual được đưa về grain chung, không nhân plan theo dòng; total attainment 100% được kiểm độc lập.
- [ ] Danh tính đại diện và các đường total/detail/drill/export đã có expected riêng; ẩn layout không được coi là bảo mật.
- [ ] Bản dữ liệu R0/R1 và cutoff không bị ghi đè; chênh −5 có chứng từ giải thích và quyết định công bố.
- [ ] Phiếu tách rõ đã kiểm, chưa kiểm và điều kiện còn thiếu; không nhận expected của bài tập là kết quả đã chạy trên tenant.

## 13. Ghi nhớ

Cube phù hợp bảo toàn đúng nền dữ liệu; query phù hợp giữ đúng cách tính và phạm vi câu trả lời; consumer phù hợp giữ các điều đó dưới quyền và lựa chọn thực tế. Chọn cặp bằng bằng chứng nghiệp vụ, metadata và bộ đối chiếu có sức phân biệt. Khi thiếu điều kiện, chốt một quyết định có giới hạn tốt hơn là đổi tên cột, đổi dấu hoặc bỏ dòng để total trùng.

## Tài liệu tham khảo

Các nguồn dưới đây là tài liệu SAP chính thức đã tra cứu theo tiêu đề và định danh trang. Phần Public Edition và phần ABAP Cloud có phạm vi khác nhau; khi triển khai phải chọn đúng release và công cụ đang có, không suy rằng tất cả ví dụ đều được hỗ trợ trên mọi hệ.

1. [SAP ABAP Cloud — Analytical Use Cases: Initial Considerations](https://help.sap.com/docs/abap-cloud/abap-cloud/analytical-programming-model-aspect): mô hình analytical provider, cube/query và vai trò Analytical Engine.
2. [SAP ABAP Keyword Documentation — CDS DDL: DEFINE TRANSIENT VIEW ENTITY AS PROJECTION ON, Analytical Query](https://help.sap.com/docs/abap-cloud/abap-keyword/cds-ddl-define-transient-view-entity-as-projection-on-analytical-query?locale=en-US&state=PRODUCTION&version=latest): analytical projection view, provider contract, nguồn project và quy tắc runtime/access control của loại query này.
3. [SAP S/4HANA Cloud Public Edition — Supported Capabilities for CDS Views](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c0c54048d35849128be8e872df5bea6d/6a6ff32b25dd473080e6aeddbefecfca.html?locale=en-US&q=CDS+view&state=PRODUCTION&version=2608.500): phân biệt mục đích analytical provider/query, modeling pattern và tính định hướng của supported capabilities.
4. [SAP ABAP Platform — Custom Analytical Queries and Services](https://help.sap.com/docs/ABAP_PLATFORM_2020/b5670aaaa2364a29935f40b16499972d/4ef099d254cd4f8a96df001496f53952.html): kịch bản tạo query từ nguồn SAP/custom và lựa chọn dimensions/measures trong phạm vi ABAP Platform của tài liệu; không suy rằng mọi edition/release có cùng app hay tính năng.
5. [SAP S/4HANA Cloud Public Edition — Configuring Fields of the Query](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0f69f8fb28ac4bf48d2b57b9637e81fa/cc4f03e7e20a4542bd8c19e9b70ae039.html?q=custom+cds+views): field properties, restricted/calculated measures và exception aggregation trong công cụ được mô tả; không dùng mô tả giao diện này thay mọi loại query DDL.
6. [SAP ABAP Keyword Documentation — AnalyticsDetails.exceptionAggregationSteps.exceptionAggregationBehavior](https://help.sap.com/docs/abap-cloud/abap-keyword/analyticsdetails-exceptionaggregationsteps-exceptionaggregationbehavior): tra trường hợp không thể dùng cùng một cách tổng hợp cho mọi dimension, ví dụ stock theo thời gian.
7. [SAP S/4HANA Cloud Public Edition Security — Custom Analytical Queries](https://help.sap.com/docs/SAP_S4HANA_CLOUD/55a7cb346519450cb9e6d21c1ecd6ec1/f2115a79946e46cfa5ce830de61fe641.html): quản trị đặc quyền thiết kế query và phạm vi dữ liệu có thể được thấy qua dimensions/runtime extensibility.
8. [SAP ABAP Platform 2023 — Finding a Primary Data Source](https://help.sap.com/docs/ABAP_PLATFORM_NEW/b5670aaaa2364a29935f40b16499972d/53f36e20dd444649a6a834e7d75302b2.html?version=202310.000): tra nguồn cho cube, tìm source cube của query qua Query Browser và đọc fields trong View Browser/preview; preview được mô tả không hiển thị dữ liệu đã tổng hợp. Phạm vi 2023 này không thay kiểm chứng quyền/công cụ của hệ đích.
