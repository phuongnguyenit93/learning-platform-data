# Đối chiếu kết quả xuất bảng với số đang hiển thị

> Tệp xuất không tự trở thành bằng chứng đúng chỉ vì tải xuống thành công hoặc có một ô tổng giống màn hình. Phải chứng minh tệp và màn hình cùng câu hỏi, phạm vi quyền, thời điểm dữ liệu và cách đo; sau đó so ở đúng cấp chi tiết, đơn vị và độ chính xác trước khi bàn giao.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Lập hợp đồng đối chiếu cho một lần chạy và một tệp xuất từ báo cáo nhúng S/4HANA.
- Phân biệt dòng dữ liệu, dòng tổng phụ và dòng tổng để không cộng lặp số tiền.
- Giải thích sai khác do làm tròn, thang hiển thị, tiền tệ, bộ lọc hoặc thời điểm xuất.
- Kiểm tra tính đầy đủ của tệp bằng khóa, số dòng và số kiểm soát theo công ty, không chỉ bằng tổng toàn bộ.
- Chốt kết luận đạt, chưa đủ bằng chứng hoặc không đạt, đồng thời bảo vệ phạm vi dữ liệu khi chia sẻ tệp.

## 1. Ba kết quả phải phân biệt trước khi so số

Trong một phiên phân tích nhúng, thường có ba đối tượng nhìn giống nhau nhưng không thay thế cho nhau:

| Đối tượng | Nó chứng minh điều gì? | Nó chưa tự chứng minh điều gì? |
|---|---|---|
| Ô số hoặc bảng đang hiển thị | Kết quả của lần chạy mà người dùng đang nhìn, theo bố cục và trạng thái hiện tại | Toàn bộ tập bản ghi đã được hiển thị, lần chạy mới đã thành công, hoặc tệp xuất dùng đúng cùng ngữ cảnh |
| Tệp tải xuống nguyên bản | Nội dung được chức năng xuất tạo ở một thời điểm, bằng các tùy chọn đã chọn | Tệp chứa đúng mọi dòng mong đợi, không có giới hạn, hoặc số trên tệp đúng nghiệp vụ |
| Bảng làm việc sau khi mở tệp | Cách công cụ bảng tính diễn giải, lọc và tính lại nội dung | Bản gốc không thay đổi; các hàng đang bị ẩn không tồn tại; mã hoặc số chưa bị diễn giải sai |

Vì vậy, một câu như “Excel ra 201, màn hình cũng 201, đã khớp” còn thiếu ít nhất hai lớp bằng chứng. Thứ nhất là nguồn tạo ra hai số có cùng phạm vi hay không. Thứ hai là 201 có nghĩa gì: VND, triệu VND, tổng phát sinh, số dư, số đã làm tròn hay giá trị nguyên gốc.

Trong bài này, **xuất bảng** là lấy dữ liệu bằng chức năng của đúng báo cáo đang kiểm tra. Đây không phải tác vụ trích xuất CDS hàng loạt, không chứng minh kết nối delta, cũng không đồng nghĩa đã xuất bản một data product trên SAP Business Data Cloud.

### 1.1. Không suy hành vi từ cùng một biểu tượng Export

SAP có nhiều loại ứng dụng và công nghệ bảng. Một hướng dẫn cho SAP GUI không mặc nhiên đúng với bảng SAPUI5, Customer Data Browser hay một báo cáo đa chiều. Ngay trong một công nghệ, phiên bản và loại xuất có thể khác nhau.

Các ví dụ chính thức giúp thấy vì sao phải xác minh phạm vi:

- Tài liệu **How to Export Data** mô tả các cách xuất của multidimensional data grid apps. Dùng tài liệu của đúng ứng dụng, edition và phiên bản để xác định lựa chọn thực tế.
- Tài liệu **Working wtih the App** mô tả **Customer Data Browser**, không phải View Browser: có thiết lập số hàng tối đa được hiển thị và xuất dữ liệu đang hiển thị. Không được dùng kết quả preview hạn chế để kết luận đã lấy toàn bộ dữ liệu nguồn, cũng không suy hành vi này sang View Browser hay báo cáo đa chiều.
- Tài liệu **Spreadsheet Export** của SmartTable có những tùy chọn bổ sung ở client export, như tách ô chứa nhiều thành phần và đưa bộ lọc vào sheet riêng. Chính tài liệu cũng giới hạn phạm vi những tùy chọn đó; không áp dụng cho mọi kiểu xuất.
- **SAP GUI Export to Spreadsheet** phân biệt Spreadsheet với Excel XXL. Đó là cảnh báo về khác biệt công nghệ/định dạng, không phải quy tắc để cấu hình một app Fiori bất kỳ.

Nếu chưa xác định được loại ứng dụng, hãy ghi trạng thái **chưa xác minh hành vi xuất**, không ghi “xuất tất cả” dựa vào tên nút.

## 2. Chốt hợp đồng so sánh cho đúng một lần chạy

Trước khi xuất, ghi ngữ cảnh thành một hồ sơ ngắn có thể chuyển cho người khác kiểm tra. Tên tệp có thể chứa mốc ngày nhưng không thay được hồ sơ này.

| Nhóm thông tin | Nội dung cần chốt | Câu hỏi kiểm chứng |
|---|---|---|
| Danh tính báo cáo | Hệ thống, client nếu có, edition/release, app, query/provider đã xác minh | Có đang so cùng một báo cáo hay hai đối tượng gần giống tên? |
| Selection nghiệp vụ | Công ty, ledger, tài khoản, loại chứng từ/trạng thái, trường ngày, khoảng ngày hoặc kỳ | Mọi bộ lọc hữu hiệu, kể cả mặc định/suy dẫn và loại trừ, đã được ghi chưa? |
| Vai trò thời gian | Posting Date, Document Date, key date hoặc fiscal period theo hợp đồng | Hai bên có đang trả lời cùng câu hỏi thời gian? |
| Chỉ tiêu | Tên kỹ thuật/nghiệp vụ, công thức, dấu, loại số đo | Phát sinh, số dư, tỷ lệ hay giá trị hiện hành? |
| Tiền tệ và đơn vị | Currency role, mã tiền tệ, đơn vị và thang hiển thị | Có trộn VND với USD hoặc VND với triệu VND không? |
| Bố cục | Các chiều trên hàng/cột, hierarchy, mức mở rộng, subtotal/total | Một hàng đại diện một khóa nguồn hay một nhóm tổng hợp? |
| Quyền | Người chạy và phạm vi được duyệt | Người này được thấy cả tổng và chi tiết nào? |
| Bản dữ liệu | Thời điểm thực thi, refresh/cutoff đã xác minh, trạng thái thành công | Hai lần chạy có cùng bản dữ liệu, hay chỉ cùng selection? |
| Lần xuất | Phương thức, tùy chọn, thời điểm yêu cầu/hoàn thành, cảnh báo | Xuất một phạm vi, bảng hiện tại hay một tập khác theo tài liệu? |
| Tệp bằng chứng | Tên, định dạng, dấu kiểm toàn vẹn nếu quy trình có, người giữ bản gốc | Tệp đang so có phải bản tải xuống chưa sửa? |

### 2.1. Selection hiệu lực quan trọng hơn tên variant

Một variant tên `MONTH_END` không đủ. Cần ghi giá trị đã giải của ngày tương đối, bộ lọc page/widget nếu có, lựa chọn hierarchy, tài khoản bị loại, cũng như phạm vi quyền của tài khoản chạy.

Ví dụ, cùng tên variant có thể đưa một người vào công ty 1000 và người khác vào công ty 2000. Sự khác biệt này không tự là lỗi xuất. Nhưng tệp của người chỉ được 1000 mà chứa dòng 2000 là lỗi phạm vi cần chặn, ngay cả khi tổng của 1000 vẫn đúng.

### 2.2. Không tự gọi thời gian tải xong là thời gian chụp dữ liệu

Nếu xuất chạy nền, cần lưu danh tính job/lần xuất và các mốc mà hệ thống cung cấp. Thời điểm tệp có mặt chưa tự xác định thời điểm dữ liệu được đọc. Chỉ ghi “cùng snapshot” khi cơ chế đó đã được tài liệu hoặc bằng chứng hệ thống xác nhận.

Khi không thể cố định bản dữ liệu, có thể thiết kế hai lượt kiểm tra có mốc khác nhau và đối chiếu các chứng từ phát sinh ở giữa. Không sửa số trong Excel để ép hai lượt bằng nhau.

## 3. Xác định cấp chi tiết, dòng tổng và tính đầy đủ

Một tệp có mười hàng không nhất thiết có mười giao dịch. Các hàng có thể gồm:

- Dòng dữ liệu ở grain hiện tại, chẳng hạn công ty × tài khoản × kỳ.
- Dòng chi tiết chứng từ khi chính báo cáo có cấp đó.
- Tổng phụ công ty, node hierarchy hoặc một nhóm chiều.
- Tổng toàn phạm vi.
- Hàng tiêu đề, ghi chú, nhãn lặp hoặc thông tin xuất.

Phải lập ánh xạ các loại hàng trước khi tính lại. Nếu tệp không có cột `row_type`, chỉ được phân loại theo cấu trúc/mô tả đã kiểm chứng. Không suy tất cả dòng không có mã là subtotal; có thể đó là một nhóm dữ liệu chưa gán giá trị chiều.

### 3.1. Khóa kiểm tra phải phù hợp grain

| Grain của đầu ra | Dấu nhận diện đủ cho việc so sánh | Điều không được kết luận |
|---|---|---|
| Dòng chứng từ kế toán | Khóa dòng theo đúng nguồn, company, năm và các thành phần cần thiết như ledger theo đối tượng | Không dùng chỉ số chứng từ để khử trùng mọi dòng |
| Công ty × kỳ × tiền tệ | Toàn bộ bộ chiều và ngữ cảnh chỉ tiêu | Không đòi một dòng xuất phải mang đúng khóa của từng chứng từ |
| Hierarchy ở mức gộp | Node, hierarchy/version, hiệu lực và mức mở rộng | Không cộng node cha cùng toàn bộ con như các fact độc lập |
| Tỷ lệ theo công ty | Bộ chiều, tử số, mẫu số và quy tắc tổng | Không lấy tổng hay trung bình đơn giản của các tỷ lệ nếu không đúng công thức |

Nếu màn hình đang gộp theo công ty, tệp có thể cũng chỉ có hai dòng công ty. Khi đó không thể dùng tệp ấy để xác nhận đủ bảy dòng chứng từ. Phải dùng đường chi tiết được cho phép hoặc một tập tham chiếu có grain tương thích, rồi nối bằng chứng giữa hai lớp.

### 3.2. Tính đầy đủ không đồng nghĩa nhìn thấy đủ một trang

Kiểm tra các cảnh báo, giới hạn được công bố, trạng thái job và số bản ghi theo đúng loại xuất. Khi thử với dữ liệu lớn, không hardcode một giới hạn chung cho SAP. Chọn mẫu vượt ranh giới hiển thị/phân trang liên quan và ghi kết quả thực tế.

Nếu chức năng chỉ xuất phạm vi đang hiển thị theo tài liệu, tệp đúng chức năng vẫn có thể không đủ cho mục tiêu “toàn bộ công ty trong kỳ”. Khi đó kết luận là **không đáp ứng hợp đồng bàn giao**, không phải tự động kết luận lỗi SAP.

## 4. So giá trị đo trước, so hình thức sau

Để đối chiếu một số tiền, lần theo bốn lớp:

```mermaid
flowchart TD
    A["Chốt app, selection và người chạy"] --> B["Xác minh grain và phạm vi xuất"]
    B --> C["Ghi bản chạy và tùy chọn xuất"]
    C --> D["Giữ tệp gốc cùng bằng chứng màn hình"]
    D --> E["Phân loại detail, subtotal và grand total"]
    E --> F["Chuẩn hóa kiểu số, dấu và tiền tệ"]
    F --> G["So khóa hoặc bộ chiều và số dòng"]
    G --> H["Tính lại theo công ty ở độ chính xác gốc"]
    H --> I["Áp dụng thang hiển thị và làm tròn"]
    I --> J["Kiểm thay đổi dữ liệu và phạm vi quyền"]
    J --> K["Chốt đạt, không đạt hoặc thiếu bằng chứng"]
```

### 4.1. Số gốc, số quy đổi và số hiển thị khác vai trò

Với một chỉ tiêu tiền:

1. **Giá trị đo ở mức chi tiết** phải có currency role/mã tiền tệ và quy tắc dấu.
2. **Tổng nghiệp vụ** được tính ở grain phù hợp, sau chuyển đổi nếu hợp đồng yêu cầu và đủ thông tin.
3. **Thang hiển thị** có thể đổi VND thành triệu VND.
4. **Làm tròn hiển thị** áp dụng theo cấu hình được chấp thuận.

Trong một mẫu VND được giả định, `200.970.000 VND / 1.000.000 = 200,97 triệu VND`. Nếu màn hình hiển thị không có số lẻ và làm tròn gần nhất như đã chốt, nó hiện `201`. So trực tiếp `200.970.000` với `201` là so hai đơn vị khác nhau.

Ngược lại, không được lấy chênh lệch bất kỳ rồi giải thích chung là “do làm tròn”. Cần tính ra đúng phần chênh lệch từ quy tắc cụ thể. Nếu sai lệch theo công ty không thể giải thích từ các giá trị gốc, phải tiếp tục điều tra.

### 4.2. Tổng tỷ lệ không nhất thiết là tổng các dòng tỷ lệ

Giả sử công ty A có actual 100 và plan 200, công ty B có actual 90 và plan 100. Tỷ lệ hoàn thành là 50% và 90%. Tỷ lệ toàn phạm vi theo công thức `SUM(actual) / SUM(plan)` là `190/300 = 63,333…%`, không phải 140% hoặc trung bình 70%.

Nếu báo cáo có exception aggregation hoặc một phép tính đặc thù, lưu quy tắc đó trong hợp đồng. Xuất các dòng tỷ lệ mà không có thông tin đủ để tính lại có thể chỉ đủ kiểm tra trình bày, chưa đủ kiểm chứng toàn bộ công thức.

### 4.3. Công cụ bảng tính có thêm trạng thái riêng

Khi mở tệp:

- Tách mã khỏi số tiền. Giữ nguyên mã có số 0 đầu và khóa dài bằng kiểu dữ liệu phù hợp; không tự biến thành số để “dễ tính”.
- Kiểm tra ô tiền là số hay chuỗi. Dấu phân cách thập phân và phân cách hàng nghìn phải được diễn giải đúng locale của tệp.
- Ghi rõ có bộ lọc/hàng ẩn trên workbook hay không. Một phép tính trên mọi dòng và một phép tính chỉ trên các dòng đang thấy trả lời hai phạm vi khác nhau.
- Không cộng đồng thời detail và total. Không cộng các nhóm tiền tệ khác nhau vào một số không có đơn vị hợp lệ.
- Làm việc trên bản sao; giữ nguyên bản gốc để phân biệt lỗi hệ thống với thay đổi sau tải xuống.

Không cần ép mọi chức năng xuất giữ nguyên màu, nhãn và vị trí như màn hình. Bằng chứng số liệu tập trung vào ngữ nghĩa và các giá trị; yêu cầu định dạng nếu có được nghiệm thu riêng.

## 5. Sản phẩm mẫu: tệp có tổng đúng nhưng vẫn có thể sai

### 5.1. Bối cảnh và hợp đồng

Toàn bộ dữ liệu và kết quả trong case là giả định học tập, không phải đo từ tenant thật.

Nhóm kiểm thử cần đối chiếu doanh thu đã ghi nhận theo Posting Date trong tháng 11/2026 của công ty A và B. Nguồn đã chuẩn hóa quy tắc dấu doanh thu: tăng dương, giảm âm. Tiền tệ báo cáo là VND, không quy đổi trong case. Trường `SourceKey` dưới đây là ký hiệu ngắn; bộ bằng chứng thực phải lưu khóa nguồn đầy đủ đã xác minh.

Hợp đồng R1 yêu cầu:

- Chỉ dữ liệu posted được chọn theo Posting Date `01/11/2026` đến `30/11/2026` trong ledger đã chốt.
- Người `U-AB` được xem cả hai công ty và đường chi tiết của bảy dòng mẫu.
- Màn hình tổng hợp theo công ty, thang triệu VND, không số lẻ, làm tròn gần nhất theo giả định case.
- Đường xuất chi tiết đang thử đã được xác minh bằng test fixture là trả bảy dòng dữ liệu, hai subtotal và một grand total, cùng kỳ và ngữ cảnh R1. Đây là cấu trúc đã xác minh của đường thử, **không phải lời hứa cho mọi app SAP**.
- Cột số gốc trong tệp là VND dạng số; có mã tiền tệ và cách nhận biết loại hàng. Tập khóa R1 đã được lưu để kiểm chứng tính đầy đủ.

### 5.2. Bảy dòng nguyên gốc

| SourceKey | Công ty | Posting Date | Giá trị doanh thu VND | Ý nghĩa trong case |
|---|---|---|---:|---|
| A-J1/1 | A | 05/11/2026 | 100.490.000 | Doanh thu gốc |
| A-J2/1 | A | 12/11/2026 | 50.490.000 | Doanh thu khác |
| A-J3/1 | A | 18/11/2026 | −20.010.000 | Điều chỉnh giảm |
| A-J4/1 | A | 20/11/2026 | 40.000.000 | Chứng từ gốc của cặp đảo |
| A-J5/1 | A | 21/11/2026 | −40.000.000 | Chứng từ đảo trong cùng kỳ |
| B-J6/1 | B | 15/11/2026 | 80.490.000 | Doanh thu gốc |
| B-J7/1 | B | 25/11/2026 | −10.490.000 | Điều chỉnh giảm |

Tính độc lập trước khi dùng tệp xuất:

```text
A = 100.490.000 + 50.490.000 - 20.010.000 + 40.000.000 - 40.000.000
  = 130.970.000 VND
B = 80.490.000 - 10.490.000
  = 70.000.000 VND
A+B = 200.970.000 VND
Số dòng/khóa: A=5/5, B=2/2, toàn phạm vi=7/7
```

Bảng tổng hợp trên màn hình R1 được kỳ vọng là:

| Hàng màn hình | Giá trị gốc dùng đối chiếu | Triệu VND trước làm tròn | Giá trị hiển thị |
|---|---:|---:|---:|
| A | 130.970.000 | 130,97 | 131 |
| B | 70.000.000 | 70,00 | 70 |
| Tổng | 200.970.000 | 200,97 | 201 |

Đây là đối chiếu số liệu của mẫu. Chỉ ghi kết quả “đã đo đạt” sau khi thực sự chạy app và lưu bằng chứng tương ứng.

### 5.3. Bảng kiểm soát tệp và kết luận mẫu

Tệp R1 giả định có cấu trúc `SourceKey`, `Company`, `RowType`, `Currency`, `RawAmountVND`. Các nhãn `DETAIL`, `SUBTOTAL`, `GRAND_TOTAL` do bảng kiểm chứng chuẩn hóa từ loại hàng đã xác minh, không khẳng định hệ thống nào cũng xuất đúng cột này.

| Lớp trong tệp | Số hàng | Tổng số tiền nếu chỉ chọn lớp này | Cách sử dụng |
|---|---:|---:|---|
| DETAIL | 7 | 200.970.000 | Dùng để tính lại và so tập khóa |
| SUBTOTAL | 2 | 200.970.000 | So A=130.970.000, B=70.000.000 với tổng detail tương ứng |
| GRAND_TOTAL | 1 | 200.970.000 | So tổng toàn phạm vi, không cộng vào detail |
| Cộng nhầm cả ba lớp | 10 | 602.910.000 | Sai do cộng lặp, không phải ba lần doanh thu |

Một công thức minh họa trên **bản làm việc đã chuẩn hóa đúng các cột** là:

```text
=SUMIFS(E2:E11,C2:C11,"DETAIL",D2:D11,"VND")
=SUMIFS(E2:E11,C2:C11,"DETAIL",B2:B11,"A",D2:D11,"VND")
```

Công thức đầu kỳ vọng 200.970.000, công thức thứ hai 130.970.000. Tùy locale, ứng dụng bảng tính có thể dùng dấu phân cách đối số khác. Phải xác nhận E là cột số gốc; không áp dụng mù công thức vào một file có bố cục khác.

**Hồ sơ kết luận mẫu của R1:**

| Mục | Điều kiện và bằng chứng kỳ vọng |
|---|---|
| Danh tính | App/query/release và hệ thống ghi trong RUN-R1, đối chiếu tài liệu đúng phiên bản |
| Selection | Posting Date tháng 11, posted, ledger và currency role đã chốt; cùng người U-AB |
| Lần xuất | EXP-R1 liên kết RUN-R1; có trạng thái thành công, tùy chọn và mốc được ghi đúng ý nghĩa |
| Grain | Màn hình công ty; tệp DETAIL là dòng nguồn theo fixture, subtotal/grand total đã phân loại |
| Đầy đủ | Tập bảy khóa trùng R1, không trùng khóa, A = 5/B = 2; không có cảnh báo chưa xử lý |
| Số gốc | A = 130.970.000/B = 70.000.000/toàn phạm vi 200.970.000 VND; delta gốc bằng 0 |
| Trình bày | Sau chia 1.000.000 và làm tròn đã chốt, màn hình 131/70/201 |
| Quyền | U-AB đúng phạm vi; các ca U-A/U-B/U-0 kiểm tra riêng bằng chính tài khoản tương ứng |
| Bàn giao | Giữ tệp gốc, bản làm việc, bảng kiểm soát và bằng chứng; chỉ chia sẻ cho người được duyệt |
| Kết luận | Đạt nếu các điều kiện trên thực sự có bằng chứng; thiếu một lớp quan trọng thì chưa đủ bằng chứng |

### 5.4. Ba quyết định thiết kế không được bỏ qua

1. **Tách ba loại hàng trước tính tiền.** Cách này giải thích được số 602.910.000 và ngăn “sửa” sai bằng cách xóa vài dòng theo cảm tính. Nếu cấu trúc xuất đổi sau nâng cấp, quy tắc phân loại phải kiểm lại.
2. **Giữ số gốc và áp dụng trình bày ở bước cuối.** Với bảy detail, cộng các số đã làm tròn tới triệu cho `100+50−20+40−40+80−10=200`. Trong khi đó, làm tròn tổng gốc 200,97 ra 201. Chênh một triệu ở đây được giải thích bằng thứ tự làm tròn, không phải mất doanh thu.
3. **So tập khóa và từng công ty trước chốt total.** Nếu tệp thiếu cả A-J4/1 và A-J5/1, tổng vẫn 200.970.000. Nhưng số detail còn 5, công ty A còn 3 khóa: tệp không đạt hợp đồng chi tiết R1. Nếu chỉ nhận đầu ra tổng hợp, phải dùng bằng chứng chi tiết khác để chứng minh yêu cầu đầy đủ tương ứng.

### 5.5. Các nhánh ngoại lệ độc lập

Các tình huống dưới đây là các phép thử riêng trên R1, không cộng dồn thành một bộ dữ liệu mới.

| Ca | Thay đổi | Kết quả và cách xử lý |
|---|---|---|
| EX-ROUND | Người dùng cộng giá trị từng dòng đã làm tròn | Ra 200 triệu thay vì 201 hiển thị tổng; đối chiếu số gốc, không chỉnh dữ liệu nguồn |
| EX-ZERO | Xuất thiếu cặp +40/−40 | Tổng vẫn 200.970.000 nhưng thiếu 2 khóa; chặn nghiệm thu chi tiết |
| EX-TIME | Sau R1 có thêm B-J8/1 posted tháng 11, +5.000.000, và R2 nhận đủ dòng này | B = 75.000.000, toàn phạm vi 205.970.000, 8 khóa; lưu R2 và delta 5.000.000, không ghi đè R1 |
| EX-SCOPE | U-A xuất bằng chính tài khoản chỉ được A | 5 khóa A, tổng 130.970.000; không có dòng B hoặc tổng 201 nếu chưa được cấp phạm vi đó |
| EX-LOCAL | Người nhận tự lọc workbook chỉ còn B | Tổng các dòng đang thấy có thể 70.000.000; ghi filter của bản làm việc, không kết luận app bỏ A |
| EX-STATUS | Xuất yêu cầu chạy nền chưa hoàn thành | Chưa có file cuối hợp lệ để chốt; không lấy một bản cũ cùng tên làm kết quả mới |

Nếu EX-TIME xảy ra trong khi job xuất đang chạy, cần biết nội dung job thực sự thuộc bản nào. Hai mốc yêu cầu/hoàn thành không đủ để suy snapshot. Nếu bằng chứng chưa xác định được tập dữ liệu, kết luận **chưa đủ bằng chứng để so R1**, không đoán rằng tệp phải có hoặc phải không có B-J8/1.

## 6. Quy trình thực hiện và khoanh vùng sai lệch

### 6.1. Trước khi xuất

1. Xác nhận đúng app, query và phiên bản; ghi người dùng và phạm vi quyền đã được duyệt.
2. Chạy lại với selection đã chốt và kiểm tra trạng thái thực thi thành công. Nếu còn kết quả cũ sau lỗi, dừng so.
3. Lưu bằng chứng ngữ cảnh hiệu lực: kỳ/trường ngày, ledger, company, currency role, đơn vị, hierarchy và bộ lọc.
4. Ghi grain, các số kiểm soát và tùy chọn xuất được hỗ trợ; kiểm xem phạm vi có phù hợp mục tiêu bàn giao không.
5. Chọn đường xuất đúng chính sách dữ liệu. Không chuyển sang một dịch vụ chia sẻ chỉ vì đó là lựa chọn thuận tiện trong hộp thoại.

### 6.2. Sau khi xuất

1. Xác nhận job/file đúng lần xuất, trạng thái hoàn thành và cảnh báo liên quan.
2. Giữ bản gốc nguyên trạng. Mở bản làm việc và ghi cách diễn giải số, ngày, mã.
3. Phân loại hàng; xác định tiền tệ/đơn vị; so schema và grain.
4. So tập khóa hoặc bộ chiều, số dòng, dòng bị lặp/thiếu và số kiểm soát theo công ty.
5. Tính lại số gốc; đối chiếu subtotal/total; sau đó chuyển sang thang hiển thị và làm tròn.
6. Đối chiếu mốc dữ liệu và phạm vi quyền; ghi sai lệch theo nguyên nhân có bằng chứng.
7. Chốt kết luận và lưu gói bằng chứng. Không đổi số trong bản gốc để làm mất dấu sai lệch.

### 6.3. Đi từ biểu hiện đến lớp kiểm tra

| Biểu hiện | Kiểm đầu tiên | Bằng chứng cần thêm trước kết luận |
|---|---|---|
| Tệp ra đúng gấp ba số trên app | Có detail, subtotal và grand total đang bị cộng chung không? | Loại hàng và phép tính tách lớp |
| Total bằng nhau nhưng A/B khác | Bộ lọc, mapping chiều, khóa, hierarchy và quyền | Bảng đối chiếu theo công ty, tập khóa và mapping hiệu lực |
| Tệp đủ total nhưng ít dòng | Grain, cặp bù trừ bị thiếu, phạm vi hiển thị/xuất và cảnh báo | Danh sách khóa thiếu; không chỉ tổng ròng |
| Chênh nhỏ khi hiện số nguyên triệu | Đơn vị, số lẻ gốc và thứ tự làm tròn | Tính ra delta từ cùng số gốc; ngưỡng nghiệp vụ đã duyệt |
| Tệp có số gần giống một lần chạy cũ | Danh tính file/job, refresh và thời điểm dữ liệu | RUN/EXP liên kết, bằng chứng thực thi và chứng từ đến muộn |
| Tệp của người hạn chế có tổng toàn doanh nghiệp | Quyền đọc/xuất và đường tiêu thụ dữ liệu | Ca thử chính tài khoản, phạm vi được duyệt; chặn chia sẻ tiếp |
| Chỉ mở trên máy khác mới sai số | Kiểu số/text và locale trong workbook | So bản gốc với cách diễn giải, không tự sửa hàng loạt rồi mất bằng chứng |

## 7. Bàn giao tệp là một bước kiểm soát quyền riêng

Quyền trong SAP không tự tiếp tục được thực thi với một tệp tĩnh đã tải xuống. Người giữ tệp có thể đọc và sao chép nội dung theo khả năng của nơi lưu. Bởi vậy, trước khi gửi phải kiểm cả **người nhận** lẫn **nội dung tệp**.

- Tệp EXP-R1 của U-AB chứa A và B không được gửi cho người chỉ được A chỉ vì người ấy có cùng tên vai trò báo cáo.
- Ẩn một sheet hoặc lọc chỉ còn A không loại dữ liệu B khỏi workbook. Kiểm toàn bộ sheet, cột, hàng và phần thông tin bổ sung trước khi phát hành một bản đã giảm phạm vi.
- Việc một chức năng có xuất comment hoặc metadata hay không tùy ứng dụng/phiên bản/tùy chọn. Nếu những thành phần đó được đưa vào tệp, chúng cũng thuộc nội dung phải kiểm quyền.
- Một tệp tổng hợp vẫn có thể chứa số không được phép tiết lộ. “Không có tên khách hàng” không đồng nghĩa an toàn để chia sẻ tổng doanh nghiệp.
- Nếu cần tạo bản cho người chỉ có A, dùng một đầu ra được duyệt đúng phạm vi, nghiệm thu lại và ghi danh tính bản riêng. Không thay bản gốc R1 bằng bản đã cắt dữ liệu mà không lưu quan hệ phiên bản.

Mục tiêu bài là xác minh bằng chứng, không yêu cầu phát tán dữ liệu thật hay gửi email tự động. Mọi tệp thực tế phải tuân theo chính sách chia sẻ của tổ chức và sự cho phép tương ứng.

## 8. Lỗi thường gặp và cách sửa

| Cách làm sai hoặc biểu hiện | Hệ quả | Cách sửa có thể kiểm chứng |
|---|---|---|
| Cộng toàn cột có cả total | R1 thành 602.910.000 | Phân loại hàng, chỉ cộng DETAIL rồi so riêng từng subtotal và grand total |
| Chỉ so ô tổng đã làm tròn | Thiếu cặp +40/−40 vẫn được nhận | So số gốc, số dòng, tập khóa và từng công ty |
| Dùng tên variant để khẳng định cùng filter | Hai bên khác kỳ, company hoặc ngày đã giải | Lưu selection hiệu lực của chính lần chạy và lần xuất |
| Bảo đảm “Export lấy tất cả” mà chưa kiểm đúng app | Bàn giao một tập preview/hạn chế như dữ liệu toàn bộ | Xác minh hành vi xuất theo edition/release và test phạm vi; ghi rõ giới hạn |
| Cộng tiền tệ hoặc thang đo khác nhau | Số tổng không có nghĩa | So theo mã/currency role/đơn vị, chỉ quy đổi khi hợp đồng và dữ kiện cho phép |
| Giải thích mọi delta là rounding | Bỏ lọt lỗi grain hoặc thiếu dòng | Tính delta dự kiến từ số gốc và đúng thứ tự làm tròn |
| Lấy file cùng tên sau job lỗi | Đối chiếu nhầm bản cũ | Liên kết RUN/EXP/file và kiểm trạng thái hoàn thành, không dựa chỉ tên |
| Ẩn B trong workbook rồi gửi cho người chỉ được A | B vẫn có thể bị đọc | Tạo đầu ra giảm phạm vi được duyệt và kiểm toàn bộ tệp, không chỉ vùng đang nhìn |
| Sửa số trong tệp gốc cho bằng app | Mất dấu nguyên nhân và bằng chứng | Giữ bản gốc, tính trên bản làm việc và ghi biên bản sai lệch |

## 9. Bài thực hành

Các bài độc lập với nhau và với case R1. Các số tiền tính bằng triệu VND trừ khi đề nói khác; dùng cùng quy tắc làm tròn gần nhất khi có yêu cầu.

### Bài 1. Phân loại hàng và lập bảng đối chiếu

Một tệp có bốn dòng DETAIL: A/+100,4; A/−20,1; B/+50,6; B/−5,2. Ngoài ra có hai SUBTOTAL được tính đúng theo công ty và một GRAND_TOTAL. App hiển thị số gốc của tổng công ty, chưa làm tròn.

Lập bảng công ty/toàn phạm vi gồm số dòng DETAIL, tổng DETAIL, subtotal/grand total kỳ vọng và delta. Tính số sai nếu cộng cả bảy hàng tiền. Nêu hai kiểm tra bổ sung để tránh nhận một tệp chỉ có total đúng.

### Bài 2. Giải thích đúng chênh lệch làm tròn

Ba dòng gốc là +10.490.000, +10.490.000 và −10.000 VND. Màn hình hiện tổng theo triệu VND, không số lẻ, làm tròn gần nhất. Người nhận làm tròn từng dòng theo cùng thang rồi cộng.

Tính tổng gốc, số màn hình và tổng người nhận. Giải thích chênh lệch bằng con số cụ thể. Nêu cách ghi kết luận mà không sửa dữ liệu gốc và không đặt một ngưỡng sai lệch chung cho mọi báo cáo.

### Bài 3. Tổng đúng nhưng tệp không đầy đủ

Hợp đồng yêu cầu bốn dòng đã posted: A1/A/+100, A2/A/−100, A3/A/+90, B1/B/+80. Tất cả cùng kỳ và VND. Tệp chỉ còn A3 và B1, không có cảnh báo; app vẫn hiển thị A=90, B=80, tổng 170.

Lập bảng so khóa và số dòng theo công ty, chỉ ra vì sao total không phát hiện được lỗi. Chốt nghiệm thu chi tiết và nêu bằng chứng cần lấy để phân biệt lỗi xuất, khác grain hay lựa chọn phạm vi sai.

### Bài 4. Cùng selection nhưng khác bản dữ liệu và người nhận

RUN-R1 của case có A=130.970.000, B=70.000.000, bảy khóa. Sau đó nguồn nhận B-J8/1 +5.000.000 VND posted trong tháng 11; EXP-R2 có tám khóa, A không đổi, B=75.000.000. Có bằng chứng EXP-R2 thực sự đọc trạng thái sau khi thêm B-J8/1. Người nhận chỉ được công ty A.

Viết biên bản quyết định gồm: delta theo công ty/toàn phạm vi, cách liên kết R1/R2, điều kiện nghiệm thu R2, quyết định chia sẻ tệp hiện tại và hai ca thử quyền âm tính. Không đưa B vào một sheet ẩn rồi coi là đã giảm phạm vi.

## 10. Câu hỏi tự kiểm tra

1. Vì sao biểu tượng Export và một tệp tải xuống thành công chưa xác nhận phạm vi đầy đủ?
2. Khi nào tệp tổng hợp hai dòng công ty không thể chứng minh đủ bảy dòng chứng từ?
3. Tại sao có thể vừa có tổng 201 trên màn hình vừa có tổng 200 khi cộng các dòng đã làm tròn trong case R1?
4. Một job hoàn thành lúc 10:00 có tự chứng minh dữ liệu được chụp lúc 10:00 không?
5. Tệp của U-AB được lọc chỉ còn A trên màn hình bảng tính có đủ điều kiện gửi cho người chỉ được A không? Vì sao?

## 11. Đáp án gợi ý

<details>
<summary>Đáp án bài thực hành</summary>

**Bài 1.** Kết quả kiểm soát là:

| Phạm vi | Số DETAIL | Tổng DETAIL | Số tổng tương ứng kỳ vọng | Delta |
|---|---:|---:|---:|---:|
| A | 2 | 80,3 | SUBTOTAL 80,3 | 0 |
| B | 2 | 45,4 | SUBTOTAL 45,4 | 0 |
| A+B | 4 | 125,7 | GRAND_TOTAL 125,7 | 0 |

Cộng cả bảy hàng cho `125,7 + 125,7 + 125,7 = 377,1`, sai do đếm lại detail qua các tổng. Hai kiểm tra bổ sung phù hợp là so bốn khóa DETAIL với tập kỳ vọng và kiểm company/tiền tệ/phạm vi của từng dòng. Có thể bổ sung kiểm trạng thái lần xuất và giữ bản gốc; total đúng không thay cho chúng.

**Bài 2.** Tổng gốc là `10.490.000 + 10.490.000 − 10.000 = 20.970.000 VND`, tức 20,97 triệu; màn hình hiện 21. Làm tròn từng dòng cho 10, 10, 0 triệu, cộng thành 20. Chênh 1 triệu giữa hai cách trình bày được giải thích bằng thứ tự làm tròn; số gốc không lệch. Kết luận nên ghi đã so giá trị gốc 20.970.000 và tái tạo đúng hiển thị 21, đồng thời nêu cách cộng từng dòng tròn không phải công thức nghiệm thu tổng. Không tự cho phép mọi delta 1 triệu ở báo cáo khác.

**Bài 3.** Bảng tối thiểu:

| Phạm vi | Khóa/số dòng nguồn kỳ vọng | Khóa/số dòng tệp | Khóa thiếu / khóa dư | Tổng hai bên | Kết luận chi tiết |
|---|---|---|---|---:|---|
| A | A1, A2, A3; 3 | A3; 1 | Thiếu A1, A2; không có khóa dư | 90 | Không đạt dù net của cặp thiếu bằng 0 |
| B | B1; 1 | B1; 1 | Không thiếu hoặc dư | 80 | Đúng phần B đã cho |
| A+B | 4 khóa/4 dòng | 2 khóa/2 dòng | Thiếu A1, A2; không có khóa dư | 170 | Không đạt hợp đồng bốn dòng |

Không kết luận nguyên nhân chỉ từ bảng này. Cần xem grain/tùy chọn xuất của đúng app, ngữ cảnh selection/quyền và tập chi tiết ngay trước xuất; kiểm cấu trúc tệp gốc, cảnh báo, giới hạn và danh tính job. Nếu thực chất chỉ đang xuất bảng tổng hợp, phải chọn đường chi tiết phù hợp thay vì coi hai dòng công ty là bốn chứng từ.

**Bài 4.** Biên bản có thể ghi:

| Mục | Quyết định và bằng chứng |
|---|---|
| Delta | A = 0; B = +5.000.000; toàn phạm vi = +5.000.000; số khóa 7→8 |
| Liên kết phiên bản | Giữ RUN-R1/EXP-R1; lập RUN/EXP-R2 với bản dữ liệu sau B-J8/1; lưu khóa, mốc và bằng chứng nhận dòng mới |
| Số R2 | A = 130.970.000/B = 75.000.000/tổng 205.970.000 VND; kiểm thêm từng dòng/khóa và selection không đổi |
| Nghiệm thu | R2 chỉ được ghi đạt cho hợp đồng R2 đã kiểm chứng, không sửa R1 thành 205.970.000 hay gọi hai bản cùng snapshot |
| Chia sẻ | Không gửi tệp A+B hiện tại cho người chỉ A. Tạo đầu ra A được duyệt, nghiệm thu riêng, kiểm mọi sheet/hàng/cột/metadata liên quan |
| Ca quyền âm tính 1 | Người chỉ A chạy/xuất bằng tài khoản mình: không có B hoặc tổng 205.970.000 ngoài quyền |
| Ca quyền âm tính 2 | Tài khoản không có quyền với tập bảo vệ: không có chi tiết hoặc tổng suy ra A/B ở đường báo cáo/xuất đã thử |

Việc R2 khác R1 đã được giải thích không tự cấp quyền chia sẻ R2. Đây là hai cổng chấp nhận riêng.

</details>

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. Chức năng xuất có phạm vi, chế độ và giới hạn tùy đúng ứng dụng/phiên bản. Cần kiểm selection, grain, cảnh báo, trạng thái và tính đầy đủ thực tế; thành công kỹ thuật chỉ chứng minh tệp được tạo theo cơ chế đó.
2. Hai dòng chỉ mang grain công ty, không chứa nhận diện của từng chứng từ. Phải có đường/bằng chứng chi tiết được phép và liên kết nó với tổng công ty; không suy chi tiết từ một số tổng.
3. Tổng gốc 200,97 triệu được làm tròn một lần thành 201, còn tổng các dòng tròn là 200. Hai phép toán khác thứ tự; so số gốc trước mới xác định có lỗi dữ liệu hay không.
4. Không. Đó là mốc hoàn thành; cần tài liệu hoặc bằng chứng về thời điểm đọc dữ liệu và ngữ nghĩa snapshot. Không đủ bằng chứng thì không gắn nhãn snapshot 10:00.
5. Chưa đủ. Lọc/ẩn chỉ thay vùng đang nhìn, dữ liệu B có thể còn trong tệp. Phải kiểm toàn bộ nội dung và tạo bản giảm phạm vi được duyệt, không gửi bản A+B gốc cho sai người nhận.

</details>

## 12. Checklist nghiệm thu kết quả xuất

- [ ] Ghi đúng hệ thống, edition/release, app/query và người chạy của lần kiểm tra.
- [ ] Có selection hiệu lực, trường ngày/kỳ, ledger, currency role, tiền tệ và thang hiển thị.
- [ ] Lần chạy thành công, không dùng kết quả cũ còn trên màn hình sau lỗi.
- [ ] Hành vi/phạm vi xuất được xác minh ở đúng ứng dụng, không suy từ một công nghệ khác.
- [ ] Có danh tính lần xuất và ý nghĩa các mốc thời gian; job/file cuối cùng đã hoàn thành.
- [ ] Grain và loại hàng được phân biệt; không cộng detail, subtotal và grand total chung.
- [ ] Tập khóa hoặc bộ chiều, số dòng và các trường hợp thiếu/trùng đã được đối chiếu phù hợp grain.
- [ ] Số gốc khớp theo từng công ty và toàn phạm vi, không chỉ khớp ô total đã làm tròn.
- [ ] Dấu, kiểu số, tiền tệ, đơn vị và thứ tự làm tròn tái tạo được kết quả hiển thị.
- [ ] Điều chỉnh sau bản chốt được liên kết bằng khóa/mốc dữ liệu, không sửa tay để xóa delta.
- [ ] Tệp gốc được giữ; bản làm việc có bộ lọc/công thức và thay đổi được nhận diện riêng.
- [ ] Nội dung toàn bộ tệp và người nhận phù hợp quyền được duyệt, kể cả sheet/hàng/cột/metadata liên quan.

## 13. Ghi nhớ

Đối chiếu xuất bảng không phải thao tác `SUM` một cột. Đó là chuỗi chứng minh **cùng ngữ cảnh → đúng phạm vi → đúng grain → đủ khóa → đúng số gốc → đúng trình bày → đúng người nhận**. Mỗi chênh lệch cần một nguyên nhân có bằng chứng; tổng đúng không bù được thiếu dòng hoặc sai quyền.

## Tài liệu tham khảo

Các nguồn dưới đây được kiểm tra trên tài liệu SAP chính thức. Chọn edition/release và loại ứng dụng thực tế khi áp dụng. Những mô tả về SAPUI5/SmartTable, Customer Data Browser hoặc SAP GUI chỉ có tác dụng trong đúng phạm vi tài liệu; không biến chúng thành cam kết chung cho mọi báo cáo nhúng S/4HANA.

1. [SAP S/4HANA Cloud — How to Export Data](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/61677f42df9845b6a403b96d1ca2ae6c.html): tra các đường xuất của multidimensional data grid apps và đối chiếu lựa chọn thực tế của báo cáo.
2. [SAP S/4HANA Cloud — Data Analysis Tab](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/d3a359d3085e4112ba3d56f76080029c.html): tra bố cục chiều, hierarchy, định dạng số và cách hiển thị total để mô tả đúng ngữ cảnh đối chiếu.
3. [SAPUI5 — Spreadsheet Export Type Features](https://help.sap.com/docs/SAPUI5/b2f662dd9d7a4ec680056733050b4d34/e7f52f49994347cbadde95620238f3f8.html): đối chiếu khác biệt giữa các loại xuất về biểu diễn cột, locale và thông tin bổ sung; không mặc định mọi app có cùng tính năng.
4. [SAPUI5 trong ABAP Platform 2022 — Spreadsheet Export](https://help.sap.com/docs/ABAP_PLATFORM_NEW/468a97775123488ab3345a0c48cadd8f/2691788a08fc43f7bf269ea7c6336caf.html?version=202210.000): tra tùy chọn export của SmartTable/client export và giới hạn áp dụng của sheet bộ lọc, tách các thành phần trong ô.
5. [SAP S/4HANA Cloud — Working wtih the App, Customer Data Browser](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/4c4b2ddeb0b54e92ad2b31f21a264251.html): kiểm tra số hàng preview và phạm vi dữ liệu hiển thị được xuất của Customer Data Browser. Nguồn này không mô tả View Browser; không dùng preview như bằng chứng lấy hết nguồn.
6. [SAP GUI — Export to Spreadsheet](https://help.sap.com/docs/ABAP_PLATFORM_NEW/b1c834a22d05483b8a75710743b5ff26/e18dd05de0b24f46a701edc9607431bc.html): ví dụ chính thức về khác biệt Spreadsheet và Excel XXL để nhận diện rủi ro áp dụng nhầm quy tắc xuất giữa các công nghệ.
