# Chốt múi giờ cho thời điểm cập nhật và thời điểm chốt số

> **Trọng tâm bài học:** chốt vai trò ngày, múi giờ nghiệp vụ và phiên dữ liệu để số báo cáo SAP truy ngược được tới đúng chứng từ ở mốc công bố. **Nguyên tắc cốt lõi:** so sánh bằng thời điểm đã chuẩn hóa, tách ngày nghiệp vụ khỏi cách hiển thị và chỉ ký số cuối cùng khi có bằng chứng đầy đủ; một nhãn cập nhật mới không thay thế hợp đồng chốt số.

## Mục tiêu học tập

1. Phân biệt ngày nghiệp vụ, thời điểm sự kiện, thời điểm nhận, cutoff nhận và thời điểm công bố.
2. Tính biên UTC của một ngày địa phương và kiểm chứng dấu so sánh, độ chính xác ở hai biên.
3. Đối chiếu tập khóa, số dòng và số tiền giữa các snapshot, giải thích số đến muộn mà không cộng lặp phiên.
4. Thiết kế nhãn thời gian và phép đo độ mới không bị đổi nghĩa khi người xem thay múi giờ.
5. Xử lý timestamp thiếu zone, giờ lặp/mất, clock lệch và batch lỗi bằng cổng nghiệm thu có bằng chứng.

## 1. Một ngày báo cáo không tự nhiên trùng với một ngày UTC

Bảng điều khiển ghi “Doanh số ngày 31/01: 335 triệu VND, cập nhật lúc 00:12”. Người ở Việt Nam hiểu 00:12 ngày 01/02; người mở cùng báo cáo từ châu Âu thấy một ngày khác. Nhóm dữ liệu lại lọc các timestamp có phần ngày UTC bằng 31/01. Cả ba màn hình đều có vẻ hợp lý nhưng có thể không cùng tập chứng từ.

Vấn đề không chỉ nằm ở định dạng giờ. Có ít nhất ba quyết định độc lập:

1. Giao dịch thuộc **ngày nghiệp vụ nào**?
2. Bản báo cáo đã tiếp nhận và công bố **phiên dữ liệu nào**?
3. Một thời điểm được **hiển thị theo múi giờ nào** cho người xem?

Chỉ thay định dạng của nhãn “cập nhật” không sửa được bộ lọc ngày sai. Ngược lại, đổi bộ lọc theo múi giờ trình duyệt có thể làm hai người nhận hai tập giao dịch khác nhau dù họ cùng chọn ngày báo cáo 31/01.

Sau bài này, người học có thể lập hợp đồng thời gian từ nguồn SAP đến Datasphere/BW/4HANA và SAP Analytics Cloud; tính biên ngày theo UTC; phân biệt thời gian sự kiện, thời gian nhận dữ liệu, thời gian công bố và mốc chốt; kiểm chứng các ca sát nửa đêm, đến muộn, mất ngữ cảnh múi giờ và giờ mùa hè.

**Nguyên tắc làm việc:** dùng thời điểm chuẩn hóa để so sánh, giữ rõ vai trò ngày để phân loại nghiệp vụ và chỉ chuyển cách hiển thị ở nơi đã được quy định. Một nhãn thời gian mới không chứng minh dữ liệu đã đầy đủ hoặc số cuối ngày đã được chốt.

Bài dùng dữ liệu học tập tự thiết kế. Tên cột, mã phiên và trạng thái dưới đây là hợp đồng minh họa, không phải tên trường CDS/API hay bộ trạng thái chuẩn của mọi hệ thống SAP. Không cần tạo chứng từ hoặc thay múi giờ máy chủ thật để thực hiện bài.

## 2. Đặt tên đúng cho từng loại thời gian

### 2.1. Ngày, giờ địa phương và thời điểm là ba kiểu thông tin khác nhau

| Loại thông tin | Ví dụ | Có đủ để xác định một thời điểm duy nhất? | Cách dùng trong báo cáo |
|---|---|---|---|
| Ngày nghiệp vụ | `2027-01-31` | Không; chỉ là ngày theo vai trò nghiệp vụ | Ghi sổ, ngày chứng từ, ngày đến hạn, ngày báo cáo |
| Ngày và giờ không có zone/offset | `2027-01-31 23:59:59` | Chưa, nếu không có hợp đồng nguồn | Chỉ chuyển đổi sau khi xác minh ngữ nghĩa |
| Ngày và giờ kèm offset | `2027-01-31T23:59:59+07:00` | Có trong phạm vi độ chính xác đã ghi | Trao đổi một thời điểm xác định |
| Thời điểm UTC | `2027-01-31T16:59:59Z` | Có; cùng thời điểm với dòng trên | So sánh, ghi bằng chứng, xác định biên |
| Tên múi giờ | `Asia/Ho_Chi_Minh` | Không đứng riêng; cần cả ngày giờ và bộ quy tắc | Tính biên ngày và định dạng theo quy tắc vùng |
| Offset | `+07:00` | Không đứng riêng; không mô tả lịch thay đổi của một vùng | Giải thích cách biểu diễn tại một thời điểm |

Ký tự `Z` trong các chuỗi của bài chỉ UTC. Chuỗi không có `Z` hoặc offset không được tự coi là UTC chỉ vì cột mang kiểu timestamp.

Đặc biệt, một trường `PostingDate` có kiểu ngày và đã được nguồn xác định theo nghiệp vụ **không phải** timestamp lúc 00:00 UTC. Nếu tự gắn nửa đêm UTC rồi chuyển múi giờ, một số người dùng có thể nhìn thấy ngày trước đó. Đó là thay đổi nghĩa ngày ghi sổ, không phải làm đẹp định dạng.

### 2.2. Hợp đồng từ điển thời gian

| Trường logic | Câu hỏi nó trả lời | Điều phải ghi rõ | Không được suy ra chỉ từ trường này |
|---|---|---|---|
| `PostingDate` | Giao dịch được ghi vào ngày kế toán nào? | Vai trò ngày và nguồn có thẩm quyền | Thời điểm xảy ra hoặc lúc dữ liệu tới báo cáo |
| `EventAtUTC` | Sự kiện nghiệp vụ được đo đã xảy ra lúc nào? | Sự kiện nào, độ chính xác, nguồn UTC | Giao dịch đã có trong kho tại thời điểm đó |
| `SourceChangedAtUTC` | Nguồn ghi nhận lần thay đổi được trích xuất lúc nào? | Semantics của field, commit/change token nếu có | Mốc hoàn tất của toàn bộ dòng nguồn |
| `ReceivedAtUTC` | Lớp nhận đã tiếp nhận phiên bản dòng lúc nào? | Lớp nào đóng dấu, clock nào, retry xử lý ra sao | Dòng đã được kiểm tra và công bố cho người dùng |
| `PublishedAtUTC` | Phiên báo cáo nào đã sẵn sàng để đọc? | ID phiên, điều kiện commit và các cổng kiểm tra | Toàn bộ sự kiện trước đó đã tới đủ |
| `DataReceiptCutoffUTC` | Phiên này đóng băng các dòng đã nhận tới mốc nào? | Quy tắc bằng biên, phiên bất biến tương ứng | Ngày nghiệp vụ kết thúc tại cùng giờ đó |
| `EvaluatedAtUTC` | Kiểm tra độ mới được tính ở thời điểm nào? | Cùng tham chiếu cho các phép tính trong một lần kiểm tra | Một clock đang chạy riêng trong mỗi widget |
| `SourceCoverage` | Nguồn/luồng đã được chứng minh bao phủ đến đâu? | Nguồn bằng chứng, phạm vi và ý nghĩa watermark | Chỉ là giá trị lớn nhất của timestamp trong bảng |

Trong triển khai thực tế, không bắt buộc có tất cả các cột với đúng tên trên. Bắt buộc phải biết thông tin đang có trả lời được câu hỏi nào, thông tin còn thiếu là gì và giới hạn kết luận vì phần thiếu đó.

### 2.3. Không dùng một nhãn “Last updated” cho mọi thứ

Nếu SAC vừa vẽ lại màn hình lúc 00:30 nhưng vẫn đọc phiên công bố lúc 00:12, nhãn “dữ liệu cập nhật 00:30” gây hiểu sai. Nếu một bảng đã nạp xong nhưng bảng tỷ giá hoặc danh mục chưa xong, timestamp mới nhất trong một bảng cũng không đại diện cho sản phẩm dữ liệu hoàn chỉnh.

Một thiết kế rõ ràng tách:

- **Kỳ nghiệp vụ:** ngày 31/01/2027 theo múi giờ báo cáo đã chốt.
- **Phiên đang xem:** `R1`, dữ liệu nhận tới một mốc cụ thể.
- **Công bố thành công:** timestamp của phiên qua các cổng kiểm tra.
- **Màn hình tải lúc:** thông tin giao diện, nếu cần chẩn đoán.
- **Tình trạng đầy đủ:** chưa xác nhận, đã đối chiếu, hoặc lỗi theo chính sách riêng.

Không cần nhét mọi thông tin vào một ô KPI. Tuy nhiên, người dùng phải mở được phần giải thích mà không đoán múi giờ hoặc lẫn thời điểm refresh giao diện với thời điểm dữ liệu.

## 3. Chốt hợp đồng ngày báo cáo và chuyển thành biên UTC

### 3.1. Quyết định vai trò ngày trước khi quyết định múi giờ

Hai yêu cầu sau không tương đương:

- “Phát sinh có **ngày ghi sổ** là 31/01.”
- “Sự kiện bán hàng xảy ra trong **ngày địa phương** 31/01.”

Yêu cầu thứ nhất lọc trường ngày ghi sổ theo định nghĩa nguồn. Yêu cầu thứ hai thường cần suy ra khoảng thời điểm từ ngày và múi giờ nghiệp vụ. Ngày chứng từ, ngày ghi sổ và ngày nhận dữ liệu có thể khác nhau một cách hợp lệ.

Khi người dùng nói “chốt số ngày 31”, cần làm rõ chốt **measure nào**, theo **trục ngày nào**, ở **phiên dữ liệu nào**, và trạng thái **chưa đầy đủ/cuối cùng** được hiểu thế nào. Không chọn cột thời gian thuận tiện nhất rồi đặt tiêu đề theo yêu cầu kinh doanh.

### 3.2. Dùng khoảng nửa mở cho một ngày có timestamp

Với báo cáo sự kiện theo ngày địa phương D tại zone Z:

```text
LocalStart = đầu ngày D tại Z
LocalEnd   = đầu ngày D+1 tại Z
StartUTC   = chuyển LocalStart thành thời điểm UTC
EndUTC     = chuyển LocalEnd thành thời điểm UTC

Điều kiện:
EventAtUTC >= StartUTC
AND EventAtUTC < EndUTC
```

Khoảng `[StartUTC, EndUTC)` nhận đúng đầu ngày và loại đúng đầu ngày kế tiếp. Không phải đoán độ chính xác lớn nhất của “23:59:59.999…”, cũng không đếm cùng một thời điểm cho cả hai ngày.

Không lấy `EndUTC = StartUTC + 24 giờ` như quy tắc chung cho mọi zone. Nếu múi giờ có chuyển đổi giờ mùa hè hoặc thay đổi quy tắc, khoảng giữa hai đầu ngày địa phương có thể không dài đúng 24 giờ. Hai biên phải được giải theo bộ quy tắc áp dụng cho từng ngày. Trong fixture Việt Nam của bài, offset được cố định rõ là +07:00 nên độ dài ngày mẫu đúng 24 giờ.

### 3.3. Ví dụ tính biên

Hợp đồng mẫu:

```text
Measure: giá trị sự kiện bán hàng có dấu, VND
ReportingDate: 2027-01-31
DateRole: ngày địa phương của EventAtUTC
BusinessZone: Asia/Ho_Chi_Minh
Offset trong fixture: +07:00
Quy tắc biên sự kiện: [đầu ngày, đầu ngày kế tiếp)
```

Suy ra:

```text
2027-01-31 00:00:00 +07:00 = 2027-01-30 17:00:00Z
2027-02-01 00:00:00 +07:00 = 2027-01-31 17:00:00Z

Khoảng UTC của ngày 31/01:
[2027-01-30T17:00:00Z, 2027-01-31T17:00:00Z)
```

Nếu dùng phần ngày của UTC bằng `2027-01-31`, người triển khai đang chọn một cửa sổ khác. Sai lệch này tập trung gần nửa đêm địa phương, nên báo cáo kiểm thử lúc giữa trưa với ít dòng thường không phát hiện được.

### 3.4. Ngày “hôm nay” cũng cần một tham chiếu

Giả sử cùng một thời điểm là `2027-01-31T18:00:00Z`. Theo offset +07:00 của fixture, ngày nghiệp vụ đã là 01/02. Chọn “hôm nay” theo ngày UTC sẽ chọn 31/01; chọn theo máy trình duyệt có thể cho một ngày khác nữa.

Đối với một báo cáo phải giống nhau giữa các người dùng, nên giải một lần `ReferenceInstantUTC + BusinessZone` thành ngày tham chiếu của lần chạy, rồi ghi ngày và biên đã giải vào bằng chứng. Với báo cáo thực sự cá nhân hóa theo zone người xem, chính sách đó phải hiện rõ và không được quảng bá như một số chốt chung toàn doanh nghiệp.

## 4. Ví dụ hoàn chỉnh: ngày 31/01, phiên nhận dữ liệu và số đến muộn

### 4.1. Bộ dữ liệu học tập

Tất cả dòng thuộc cùng công ty 1000, cùng measure VND có dấu và cùng phạm vi quyền của người thử. Mỗi Rxx là bí danh của một khóa chứng từ/dòng duy nhất; không có cập nhật hoặc xóa trong fixture này. Bản triển khai phải dùng khóa thật đầy đủ theo nguồn, không dùng bí danh Rxx làm thiết kế khóa SAP.

Bảng số tiền trình bày bằng **triệu VND** để dễ kiểm. Khi lưu có thể dùng số VND thập phân với scale phù hợp; `100` trong bảng tương ứng `100000000 VND`, không phải 100 VND. Timestamp trong hai cột UTC đều có `Z`.

| Dòng | PostingDate | EventAtUTC | ReceivedAtUTC | Số tiền, triệu VND |
|---|---|---|---|---:|
| R01 | 2027-01-31 | 2027-01-30T16:59:59Z | 2027-01-30T17:02:00Z | 90 |
| R02 | 2027-01-31 | 2027-01-30T17:00:00Z | 2027-01-30T17:01:00Z | 100 |
| R03 | 2027-01-31 | 2027-01-31T00:30:00Z | 2027-01-31T00:31:00Z | 200 |
| R04 | 2027-01-31 | 2027-01-31T12:00:00Z | 2027-01-31T12:02:00Z | -30 |
| R05 | 2027-01-31 | 2027-01-31T16:59:59.900Z | 2027-01-31T17:03:00Z | 50 |
| R06 | 2027-02-01 | 2027-01-31T17:00:00Z | 2027-01-31T17:01:00Z | 70 |
| R07 | 2027-01-31 | 2027-01-31T16:55:00Z | 2027-01-31T17:11:00Z | 40 |
| R08 | 2027-01-31 | 2027-01-31T16:40:00Z | 2027-01-31T16:42:00Z | -10 |
| R09 | 2027-02-01 | 2027-01-31T14:00:00Z | 2027-01-31T14:02:00Z | 25 |
| R10 | 2027-01-31 | 2027-02-01T01:00:00Z | 2027-02-01T01:01:00Z | 60 |

Hai trường ngày của R01 và R09 khác nhau có chủ đích. Không “sửa cho khớp” bằng cách ghi đè PostingDate từ EventAtUTC. Chúng đang trả lời hai câu hỏi khác nhau.

### 4.2. Manifest phiên công bố

Fixture có hai snapshot bất biến. Snapshot giữ **các dòng đã nhận tới cutoff, tính cả đúng cutoff**, rồi được công bố sau khi ghi xong và kiểm tra. Trong thực tế, timestamp nhận đơn thuần không tự tạo ra snapshot lịch sử; phải có cơ chế đóng băng/phiên bản hóa phù hợp.

| Thuộc tính | R1 | R2 |
|---|---|---|
| Ngày nghiệp vụ | 2027-01-31 | 2027-01-31 |
| BusinessZone | Asia/Ho_Chi_Minh | Asia/Ho_Chi_Minh |
| Biên sự kiện UTC | `[30/01 17:00, 31/01 17:00)` | Giữ nguyên |
| DataReceiptCutoffUTC | 2027-01-31T17:10:00Z | 2027-01-31T17:20:00Z |
| PublishedAtUTC | 2027-01-31T17:12:00Z | 2027-01-31T17:22:00Z |
| Dòng đã nhận trong snapshot, trước lọc ngày | R01–R06, R08, R09: 8 dòng | Thêm R07: 9 dòng |
| Chứng nhận toàn bộ sự kiện của ngày đã tới đủ | Chưa có bằng chứng | Chưa có bằng chứng |
| Trạng thái nội dung | Số nhận được theo phiên, chưa ký số cuối cùng | Bản cập nhật có cầu nối, chưa ký số cuối cùng |

Không có mâu thuẫn giữa việc R1 công bố lúc 17:12 và không chứa R07 nhận lúc 17:11: cutoff nhận của R1 đã đóng tại 17:10. Việc công bố diễn ra sau đó. Nếu một truy vấn dùng trực tiếp bảng hiện tại lúc 17:12 và không cố định phiên, nó có thể vô tình đọc R07, không còn là R1.

Cũng không thể lấy `MAX(EventAtUTC)` hoặc `MAX(ReceivedAtUTC)` làm bằng chứng tất cả dòng trước đó đã tới đủ. Một luồng có thể đã nhận R06 nhưng vẫn còn R07 chậm hơn. Chứng nhận đầy đủ cần tiêu chí của nguồn/luồng và đối chiếu đã được thống nhất, không chỉ một timestamp lớn.

### 4.3. Đối chiếu từng dòng với ngày địa phương

| Dòng | EventAt theo +07:00 | Thuộc ngày sự kiện 31/01? | Đã có trong R1? | Đóng góp R1, triệu VND |
|---|---|---|---|---:|
| R01 | 30/01 23:59:59 | Không | Có | 0 |
| R02 | 31/01 00:00:00 | Có, đúng biên dưới | Có | 100 |
| R03 | 31/01 07:30:00 | Có | Có | 200 |
| R04 | 31/01 19:00:00 | Có | Có | -30 |
| R05 | 31/01 23:59:59.900 | Có | Có | 50 |
| R06 | 01/02 00:00:00 | Không, đúng biên trên | Có | 0 |
| R07 | 31/01 23:55:00 | Có | Không, sau cutoff nhận | 0 |
| R08 | 31/01 23:40:00 | Có | Có | -10 |
| R09 | 31/01 21:00:00 | Có | Có | 25 |
| R10 | 01/02 08:00:00 | Không | Không | 0 |

Kết quả R1:

```text
Tập khóa: R02, R03, R04, R05, R08, R09
Số dòng: 6
Tổng dương: 100 + 200 + 50 + 25 = 375 triệu VND
Tổng âm: -30 - 10 = -40 triệu VND
Tổng có dấu: 375 - 40 = 335 triệu VND
```

R2 chỉ thêm R07 vào cùng ngày nghiệp vụ:

```text
Tập khóa R2 = tập khóa R1 + R07
Số dòng R2 = 7
Tổng R2 = 335 + 40 = 375 triệu VND
Cầu nối R2 - R1 = +40 triệu VND, do R07 đến sau cutoff R1
```

Đây là cập nhật phiên dữ liệu, không phải ngày địa phương của R07 bị thay đổi. Khi xem lại R1, số vẫn phải là 335. Khi xem R2, số là 375 và có bằng chứng giải thích. Không cộng R1 và R2 thành doanh số 710; hai snapshot là hai cách nhìn cùng tập nghiệp vụ tại hai mốc nhận.

### 4.4. Hai phép lọc khác cho ra hai số khác

**Biến thể A: lấy ngày UTC thay ngày địa phương, vẫn giữ R1.**

Tập được chọn là R03, R04, R05, R06, R08, R09:

```text
200 - 30 + 50 + 70 - 10 + 25 = 305 triệu VND
305 - 335 = -30 triệu VND
Cầu nối: bỏ sai R02 (-100), thêm sai R06 (+70)
```

Số dòng vẫn là 6. Chỉ đối chiếu count không chứng minh đúng cửa sổ. Chênh lệch tổng là -30 nhưng lỗi nằm ở hai dòng biên, không phải một dòng -30 bị thất lạc.

**Biến thể B: dùng PostingDate 31/01, vẫn giữ R1.**

Tập là R01, R02, R03, R04, R05, R08:

```text
90 + 100 + 200 - 30 + 50 - 10 = 400 triệu VND
400 - 335 = +65 triệu VND
Cầu nối: thêm R01 (+90), bỏ R09 (-25)
```

400 có thể đúng cho báo cáo ngày ghi sổ của fixture, nhưng không đúng cho chỉ tiêu sự kiện địa phương đang được giao. Không dùng tolerance hoặc sửa giờ R01 để ép hai chỉ tiêu thành một.

**Biến thể C: chỉ thay ngôn ngữ/zone hiển thị của người xem.**

Nếu người dùng vẫn xem R1 và cùng BusinessZone của hợp đồng, tập khóa và 335 phải giữ nguyên. Một timestamp hiển thị khác ngày không phải lý do đổi ReportingDate ngầm.

### 4.5. Bốn quyết định thiết kế và lý do

1. **Tính biên từ ngày nghiệp vụ và zone, rồi lọc timestamp chuẩn hóa.** Điều này giữ ý nghĩa ngày 31/01 và cho phép thử chính xác hai biên R02/R06; không phụ thuộc vị trí người mở trình duyệt.
2. **Tách cutoff nhận khỏi PublishedAt.** Khoảng thời gian ghi/kiểm tra từ 17:10 đến 17:12 không được biến thành lời hứa rằng mọi thứ nhận trước 17:12 đã vào phiên.
3. **Giữ snapshot cùng manifest bất biến.** Nhờ vậy có thể giải thích R1/R2 và chạy lại đúng bằng chứng; một trường UpdatedAt trên bảng hiện tại không đủ để khôi phục dữ liệu cũ đã bị sửa/xóa.
4. **Tách “mới công bố” khỏi “đã đầy đủ”.** R2 mới hơn R1 nhưng vẫn chưa có bằng chứng mọi sự kiện của ngày đã tới đủ. Trạng thái phải nói đúng điều đó, không đổi xanh chỉ vì batch vừa thành công.

Sản phẩm bàn giao của ví dụ gồm hợp đồng ngày, manifest R1/R2, bảng khóa đóng góp, cầu nối +40 và ca biên. Nếu R05 thiếu zone nguồn và chưa chứng minh được UTC, cổng chuẩn hóa phải chặn hoặc cách ly dòng theo chính sách, đồng thời đánh dấu tập kết quả chưa đủ cơ sở. Không loại lặng R05 rồi công bố 285 triệu như tổng hợp lệ của ngày.

### 4.6. Cổng nghiệm thu từ nguồn tới màn hình và quyết định bàn giao

Phiếu ở mục 8.3 là bản bàn giao đã điền cho R1. Bảng dưới nối phiếu ấy với thao tác, bằng chứng và kết luận; cột quan sát là **mô phỏng tính từ fixture**, không phải log chạy SAP. Nhóm triển khai phải thay bằng quan sát runtime thật, kèm query/model, đường đọc và danh tính thử trước khi ký phần triển khai.

| Cổng | Given — đầu vào | When — thao tác | Then — tiêu chí và quan sát mô phỏng |
|---|---|---|---|
| G1 — đúng ngày và phiên | R1, công ty 1000, EventAtUTC, ngày 31/01 theo +07:00 | Giải hai biên rồi lọc đúng snapshot | Nhận đúng R02/R03/R04/R05/R08/R09, 6 dòng và 335 triệu VND; R02 có, R06 không. Fixture đạt cả khóa và số, không chỉ tổng. |
| G2 — truy vết cập nhật | R2 thêm R07 sau cutoff R1, không sửa R1 | Mở R2, tính cầu nối, rồi chọn lại R1 | R2 trả 7 dòng/375; cầu nối chỉ R07/+40. Mở lại R1 vẫn 6 dòng/335 và manifest 17:10/17:12Z; không nhận 710 làm doanh số. |
| G3 — giữ nghĩa khi đổi hiển thị | Cùng request R1 và PublishedAt 17:12Z | Hiển thị lần lượt +07:00 và +01:00 | Nhãn lần lượt 01/02 00:12 và 31/01 18:12, nhưng ReportingDate vẫn 31/01, khóa và số vẫn 6/335. Fixture đạt; runtime cần kiểm cả request/response và widget. |
| G4 — không đánh tráo đầy đủ | EvaluatedAt 17:15Z, R1, chưa có SourceCoverage chứng nhận hết ngày | Đánh giá độ mới và quyền ký số cuối ngày riêng | Tuổi công bố 180 giây, khoảng tới cutoff 300 giây; được mô tả số đã nhận theo phiên, chưa ký tổng cuối cùng. Không biến trạng thái thành đầy đủ vì vừa refresh. |
| G5 — chặn phiên ứng viên lỗi | Ca độc lập: bản sao đầu vào R05 mất dấu Z và không còn mapping zone đáng tin cậy | Chuẩn hóa để tạo phiên ứng viên theo cùng hợp đồng | Không tự gắn UTC hay bỏ R05 rồi công bố 285 như tổng đầy đủ. Chặn phiên ứng viên, giữ phiên tốt đã công bố và ghi khóa lỗi trong phạm vi quyền; chỉ tạo phiên mới sau sửa và kiểm lại. |

**Kết luận có phạm vi:** fixture chứng minh được biên ngày, phép cộng, cầu nối phiên và cách trình bày dự kiến. Nó chưa chứng minh mọi sự kiện của ngày đã tới đủ hoặc cấu hình thực tế HANA/Datasphere/SAC đã đúng. Bàn giao giữ manifest và tập khóa của từng phiên cùng các nhánh độc lập; không sửa baseline R1 để làm ca G5 đi qua.

## 5. Đưa hợp đồng vào luồng SAP

### 5.1. Phân công giữa nguồn và các lớp báo cáo

```mermaid
flowchart LR
    A["Nguồn SAP: chứng từ và thời gian có nghĩa"] --> B["Mapping: nhận diện ngày và timestamp"]
    B --> C["Chuẩn hóa UTC và kiểm tra zone"]
    C --> D["Nhận dữ liệu và ghi mốc kỹ thuật"]
    D --> E["Đóng băng snapshot và manifest"]
    E --> F["Tính biên ngày theo BusinessZone"]
    F --> G["Query: đúng phiên và tập khóa"]
    G --> H["SAC: số liệu và nhãn thời gian"]
    H --> I["Đối chiếu chứng từ và bằng chứng"]
    C --> X["Dữ liệu thời gian mơ hồ: chặn/cách ly"]
    E --> Y["Phiên lỗi: giữ phiên tốt trước"]
```

Tại nguồn SAP, xác minh định nghĩa thực của từng field và đường truy cập được hỗ trợ. Không mặc định ngày/giờ trên một màn hình Fiori chính là UTC của field dịch vụ. Nếu nguồn cung cấp ngày và giờ tách rời, cần xác định chúng thuộc zone nào, có đủ độ chính xác và có thể phân biệt giờ lặp hay không.

Tại Datasphere hoặc BW/4HANA, giữ mapping xuyên các bước trích xuất, chuyển đổi và mô hình hóa. Nếu một bước chuyển timestamp thành date, ghi rõ chuyển theo UTC hay theo BusinessZone trước khi cắt ngày. Sau khi bỏ giờ và zone, không thể tái dựng chính xác các dòng sát biên chỉ từ date đã cắt.

Tại sản phẩm dữ liệu trong SAP Business Data Cloud, không giả định người tiêu thụ có đầy đủ các mốc kỹ thuật nội bộ của nguồn. Nếu cần công bố mốc dữ liệu, thiết kế metadata/hợp đồng tiêu thụ bằng các khả năng được hỗ trợ và kiểm tra người nhận thực sự thấy gì.

### 5.2. HANA: phân biệt clock UTC với clock địa phương

SAP HANA có `CURRENT_UTCTIMESTAMP` cho timestamp UTC; `CURRENT_TIMESTAMP` biểu diễn thời gian hệ thống địa phương. Hai hàm không được coi là đồng nghĩa chỉ vì chúng tình cờ cho cùng số trên một hệ thống. SAP cũng phân biệt `CURRENT_DATE` với ngày UTC. Các phép lấy “hiện tại” phải đúng phạm vi và được cố định khi cần tái hiện một lần kiểm tra. [CURRENT_UTCTIMESTAMP](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-sql-reference-guide/current-utctimestamp-function-datetime?locale=en-us), [CURRENT_TIMESTAMP](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-sql-reference-guide/current-timestamp-function-datetime), [CURRENT_DATE](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-sql-reference-guide/current-date-function-datetime?locale=en-us).

Ví dụ đọc clock để chẩn đoán trên HANA phù hợp:

```sql
SELECT
    CURRENT_UTCTIMESTAMP AS "ClockUTC",
    CURRENT_TIMESTAMP AS "ClockLocalSystem",
    CURRENT_DATE AS "DateLocalSystem",
    CURRENT_UTCDATE AS "DateUTC"
FROM DUMMY;
```

Không lấy chênh hai timestamp trong truy vấn này làm cấu hình zone lâu dài. Một độ lệch tại một thời điểm không mô tả đầy đủ quy tắc lịch sử/tương lai của một vùng. Không đổi cấu hình máy chủ để làm truy vấn mẫu “khớp giờ Việt Nam”.

`UTCTOLOCAL` và `LOCALTOUTC` là hai hướng chuyển đổi cần phân biệt. SAP HANA Cloud sử dụng dataset `platform` theo mặc định; dataset `sap` cần điều kiện thiết lập tương ứng, không được sao chép mặc định từ một hướng dẫn HANA Platform cũ. Tên zone và bộ quy tắc phải được xác minh trên môi trường triển khai trước khi dùng. [SAP HANA Cloud Migration Guide](https://help.sap.com/docs/hana-cloud/sap-hana-cloud-migration-guide/localtoutc-and-utctolocal?locale=en-US&state=PRODUCTION&version=hanacloud).

Đối với bài này, biên UTC đã được giải rõ bằng hợp đồng +07:00 của fixture. Mẫu truy vấn dưới đây minh họa **lọc phiên đã công bố**, không tự trích xuất nguồn và không tự tạo snapshot. `EDU_PUBLISHED_EVENTS` là bảng minh họa tự thiết kế; mỗi `SnapshotID + khóa dòng` là duy nhất. Số tiền trong bảng vật lý là VND, không phải đơn vị triệu của bảng học tập.

```sql
SELECT
    "SnapshotID",
    COUNT(*) AS "RowCount",
    SUM("AmountVND") AS "SignedAmountVND"
FROM "EDU_PUBLISHED_EVENTS"
WHERE "SnapshotID" = 'R1'
  AND "CompanyCode" = '1000'
  AND "Currency" = 'VND'
  AND "EventAtUTC" >= TIMESTAMP'2027-01-30 17:00:00'
  AND "EventAtUTC" <  TIMESTAMP'2027-01-31 17:00:00'
GROUP BY "SnapshotID";
```

Kỳ vọng từ fixture là `RowCount = 6`, `SignedAmountVND = 335000000`. Cột timestamp được hợp đồng bảng quy định là UTC dù literal SQL không chứa `Z`. Khi đổi sang chương trình/driver/connector khác, phải kiểm tra lại việc parse, bind và serialize; không giả định chuỗi có offset được mọi engine hiểu giống nhau.

Không thêm `ReceivedAtUTC <= cutoff` vào một bảng hiện tại rồi nhận đã tái lập snapshot R1 nếu những dòng trong đó có thể bị sửa hoặc xóa sau cutoff. Trong fixture bất biến phép lọc đó giúp giải thích sự hiện diện của dòng; trong hệ thống thật, cần bằng chứng phiên dữ liệu thực sự tương ứng.

### 5.3. Datasphere: không nhầm Change Date với thời điểm sự kiện nguồn

Trong local table có delta capture, SAP mô tả `Change Date` là timestamp UTC của thay đổi bản ghi tại bảng đó. Nó không mặc nhiên là lúc sự kiện bán hàng xảy ra hoặc một chứng nhận toàn bộ nguồn đã cập nhật xong. Bảng/cột delta capture còn có giới hạn sử dụng; không trực tiếp kéo đối tượng nội bộ ra làm giao diện tích hợp ngoài các khả năng được hỗ trợ. [Capturing Delta Changes in Your Local Table](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/154bdffb35814d5481d1f6de143a6b9e.html).

Hệ quả thiết kế cho bài học:

- Giữ riêng thời gian nghiệp vụ cần tính ngày và metadata nạp cần đo độ mới.
- Nếu một bảng được nạp lại, giá trị kỹ thuật mới không có nghĩa các sự kiện đã xảy ra lại trong ngày nạp.
- Nếu một consumer không nhận được metadata cần thiết, trạng thái độ mới phải ghi chưa xác định hoặc dùng manifest được thiết kế đúng, không tự đoán từ một cột bất kỳ.
- Đối với live/federated query, cần công bố giới hạn nhất quán của đường đọc; không nhận có snapshot đóng băng nếu kiến trúc chưa cung cấp nó.

### 5.4. SAC: hiển thị timestamp không phải định nghĩa ngày nghiệp vụ

SAP Analytics Cloud có tùy chọn `Timestamp Shift` trong user settings cho optimized stories: có thể giữ nguyên giá trị timestamp hoặc coi giá trị là UTC để chuyển trước khi định dạng theo zone trình duyệt. Phải kiểm tra loại story và đường dữ liệu đang dùng, không suy tất cả màn hình SAC có hành vi giống nhau. [Edit Your User Settings](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/def92d3c86d441b1910fe78f56513d42.html).

Nếu backend đã chuyển 17:12 UTC thành chuỗi giờ Việt Nam 00:12 rồi frontend lại coi 00:12 là UTC để dịch thêm, nhãn sẽ lệch thêm một lần. Cách sửa không phải trừ 7 giờ ở một widget, mà là kiểm tra hợp đồng dữ liệu tại ranh giới backend–frontend.

Ba dạng trường nên được phân biệt rõ:

1. **Thời điểm gốc:** `2027-01-31T17:12:00Z`, phù hợp truyền như instant nếu đường dữ liệu hỗ trợ đúng semantics.
2. **Ngày nghiệp vụ:** `2027-01-31`, giữ vai trò date, không coi là instant.
3. **Nhãn đã định dạng:** `01/02/2027 00:12 +07:00`, chỉ dùng hiển thị, không parse lại tùy tiện để lọc hoặc đo độ trễ.

Một phép thử đổi zone trình duyệt phải quan sát cả nhãn, giá trị gốc nhận được, ReportingDate, tham số query và tập khóa. Chỉ chụp ảnh nhãn mới chưa đủ kết luận hệ thống đúng hay sai.

## 6. Đo độ mới mà không nhầm với tính đầy đủ

### 6.1. Đặt tên từng khoảng trễ

Tại một thời điểm đánh giá cố định, có thể tính những khoảng khác nhau:

```text
PublicationAge = EvaluatedAtUTC - PublishedAtUTC
ReceiptHorizonAge = EvaluatedAtUTC - DataReceiptCutoffUTC
TimeSinceBusinessWindowEnd = EvaluatedAtUTC - EndUTC
RowTransportDelay = ReceivedAtUTC - EventAtUTC
```

Mỗi công thức cần phù hợp nghiệp vụ và nguồn clock. `RowTransportDelay` không nhất thiết là độ trễ kỹ thuật thuần túy: sự kiện có thể được ghi nhận vào nguồn sau khi xảy ra. Muốn tách thời gian trước commit nguồn khỏi vận chuyển, cần thêm mốc nguồn có semantics đáng tin cậy. Không có thì nói rõ chưa tách được.

Với R1, cố định `EvaluatedAtUTC = 2027-01-31T17:15:00Z`:

| Đại lượng | Phép tính | Kết quả | Điều nó không chứng minh |
|---|---|---|---|
| Tuổi phiên công bố | 17:15 − 17:12 | 3 phút = 180 giây | Mọi sự kiện trước 17:12 đã tới đủ |
| Khoảng tới cutoff nhận | 17:15 − 17:10 | 5 phút = 300 giây | Dòng xảy ra trước cutoff chắc chắn đã nhận |
| Đã qua cuối ngày nghiệp vụ | 17:15 − 17:00 | 15 phút = 900 giây | Được phép ký số cuối ngày |
| Chênh nhận–sự kiện R07 | 17:11 − 16:55 | 16 phút = 960 giây | Toàn bộ 960 giây đều thuộc lỗi mạng |
| Chênh nhận–sự kiện R05 | 17:03:00 − 16:59:59.900 | 180,1 giây | Mọi dòng khác có cùng độ trễ |

Nếu chính sách học tập quy định “phiên công bố không quá 5 phút”, R1 ở 17:15 đạt điều kiện đó. Nếu chính sách đồng thời yêu cầu nguồn đã được xác nhận bao phủ hết ngày, trạng thái đầy đủ vẫn **chưa xác nhận**. Không gộp hai điều kiện thành một màu xanh duy nhất.

### 6.2. Batch lỗi và batch rỗng

Giả sử sau R2 có lần chạy R3 bắt đầu 17:30, lỗi lúc 17:31 và chưa công bố. Màn hình phải tiếp tục gắn số với R2 và `PublishedAtUTC=17:22`, đồng thời báo lần nạp mới nhất lỗi theo quyền của người xem. Không chuyển nhãn công bố sang 17:31 để tạo cảm giác mới.

Một batch thành công không có thay đổi có thể cập nhật bằng chứng **đã kiểm tra nguồn tới mốc nào** nếu luồng thực sự chứng minh được điều đó. Nhưng nó không làm `MAX(EventAtUTC)` tự tăng. Ngược lại, không có sự kiện mới không đồng nghĩa luồng bị treo. Phải đọc trạng thái vận hành và hợp đồng coverage, không dùng một công thức chung cho hai nghĩa.

### 6.3. Clock lệch và giá trị âm

Nếu `ReceivedAtUTC < EventAtUTC`, không tự lấy trị tuyệt đối rồi báo thời gian vận chuyển. Có thể sai zone, sai parse, clock lệch, sự kiện dự kiến trong tương lai hoặc mapping nhầm field. Phải phân loại theo nguồn.

Tương tự, `PublishedAtUTC > EvaluatedAtUTC` có thể do các máy không cùng tham chiếu clock hoặc giá trị đã chuyển zone sai. Trạng thái nên là cần điều tra/không xác định theo chính sách. Không cắt số âm thành 0 chỉ để qua SLA.

## 7. Các tình huống khó cần quyết định trước

### 7.1. Timestamp không có zone

Chuỗi `2027-01-31 23:55:00` có thể là giờ Việt Nam hoặc UTC. Nếu là +07:00, nó tương ứng `16:55Z`, thuộc ngày sự kiện 31/01 trong fixture. Nếu tự coi là UTC, nó là `06:55 +07:00` ngày 01/02, thuộc ngày khác.

Không được chọn cách diễn giải đem lại tổng “dễ nhìn” hơn. Cần metadata hoặc xác nhận hợp đồng từ nguồn được phép. Có thể giữ nguyên raw value và trạng thái chưa chuẩn hóa trong vùng chẩn đoán được kiểm soát, nhưng không công bố như một instant chắc chắn.

### 7.2. Giờ lặp và giờ không tồn tại

Ở những zone có chuyển đổi giờ mùa hè, một giờ địa phương có thể bị bỏ qua hoặc xuất hiện hai lần. SAP có tài liệu mô tả hiện tượng này trong phạm vi Streaming Analytics; không được từ đó suy mặc định cách engine khác xử lý chuỗi mơ hồ. [SAP HANA Streaming Analytics — Time Zones](https://help.sap.com/docs/HANA_STREAMING/608c361a786e4ec485224c890cbf1617/e7909a656f0f10149307d22dd40d9d03.html).

Dùng fixture kiểm thử trừu tượng sau, **không phải lịch pháp lý của một quốc gia cụ thể**:

```text
Quy tắc thử FALL_TEST:
Một ngày chuyển giờ, đồng hồ vùng Z_TEST lặp lại 02:00–02:59.
02:30:00 lần thứ nhất có offset +02:00 -> 00:30:00Z.
02:30:00 lần thứ hai có offset +01:00 -> 01:30:00Z.

Chỉ có chuỗi 02:30:00 và tên vùng, nhưng thiếu dấu phân biệt:
không đủ chọn duy nhất một trong hai instant.
```

Hai instant khác nhau một giờ. Nếu nguồn chỉ truyền chuỗi local mơ hồ, dữ liệu cần cơ chế phân biệt được hỗ trợ hoặc phải bị chặn/cách ly theo hợp đồng. Tự lấy lần đầu hoặc lần cuối là một quyết định dữ liệu, không phải mặc định vô hại.

Fixture `SPRING_TEST` giả định đồng hồ nhảy từ 01:59:59 lên 03:00:00. Chuỗi local 02:30 không tồn tại theo chính quy tắc thử. Không tự đẩy sang 03:30 mà không có chính sách đã được duyệt. Bộ kiểm thử nên xác nhận cả phản ứng của hàm nền tảng lẫn cổng dữ liệu của ứng dụng, thay vì mặc định mọi phiên bản sản phẩm đều báo lỗi giống nhau.

### 7.3. Lịch chạy không đồng nghĩa mốc chốt

“Chạy mỗi 24 giờ” khác “chạy lúc 00:10 theo zone nghiệp vụ”. Tại ngày đổi giờ, hai ý định có thể không cùng thời điểm. Cần kiểm tra múi giờ scheduler, hành vi giờ bị lặp/mất, retry và cách gắn ngày nghiệp vụ cho lần chạy lại. Không lấy lịch trình thành công làm bằng chứng số liệu đã bao phủ đủ nguồn.

Trong fixture, muốn tạo R1 lúc 00:12 +07:00 thì ghi rõ nó công bố cho ngày nghiệp vụ 31/01, không dùng ngày máy chạy hiện tại 01/02 để đổi nhãn dữ liệu.

### 7.4. Nhiều công ty, nhiều zone nghiệp vụ

Có ba chỉ tiêu khác nhau thường cùng được gọi “doanh số hôm qua”:

- Mọi công ty trong cùng một cửa sổ UTC.
- Mỗi công ty trong ngày địa phương riêng rồi tổng lại.
- Mọi công ty theo một zone báo cáo chung của tập đoàn.

Không chọn một trong ba mà không đặt tên. Nếu tổng theo ngày địa phương từng công ty, cửa sổ UTC của từng phần có thể khác nhau. Khi drill-down về chứng từ hoặc export, phải giữ zone/biên của từng phần; không áp một cặp biên chung làm mất nghĩa của tổng đã công bố.

### 7.5. Độ chính xác và cắt ngày quá sớm

R05 ở `16:59:59.900Z` phải nằm trước EndUTC `17:00:00Z`. Nếu một bước làm tròn lên giây trước khi lọc, nó có thể thành đúng 17:00 và bị loại sai. Giữ độ chính xác cần thiết xuyên pipeline; chỉ làm tròn hiển thị sau khi đã xác định tập dòng.

Đối với thời điểm bằng biên, quyết định so sánh phải có trong hợp đồng. Bài chọn sự kiện `< EndUTC` và dòng nhận `<= DataReceiptCutoffUTC` của snapshot minh họa. Đây là hai vai trò khác nhau. Không đổi tất cả dấu so sánh cho “đồng nhất” rồi làm mất ý nghĩa.

## 8. Quy trình triển khai và nghiệm thu

### 8.1. Từ yêu cầu tới bằng chứng

1. **Chốt câu hỏi nghiệp vụ:** measure, ngày được đo, phạm vi tổ chức, tiền/đơn vị và quyền.
2. **Lập mapping thời gian:** xác định từng field nguồn, kiểu dữ liệu, zone hoặc offset, độ chính xác và semantics khi thiếu giá trị.
3. **Chọn BusinessZone:** ghi chủ thể quyết định, quy tắc cập nhật zone và cách giải ngày tương đối.
4. **Giải biên:** lưu ReportingDate, StartUTC, EndUTC và phiên quy tắc cần thiết để có thể tái hiện.
5. **Chốt phiên dữ liệu:** manifest, cutoff nhận, trạng thái thành công, PublishedAt, giới hạn coverage.
6. **Tính tập chứng từ:** đúng khóa, đúng phiên, đúng biên, không chỉ so một tổng.
7. **Kiểm tra frontend:** dữ liệu gốc, Timestamp Shift/định dạng áp dụng, nhãn và export.
8. **Thử biến thể độc lập:** mỗi ca trở về baseline; chỉ thay một điều kiện để phân biệt nguyên nhân.
9. **Ghi kết luận có phạm vi:** được công bố theo phiên hay đã chứng nhận số cuối cùng; chưa có runtime SAP thì không ghi đã kiểm thử runtime.

### 8.2. Ma trận ca kiểm thử

Mỗi ca bắt đầu lại từ fixture R1 trừ khi ghi rõ. Không cộng chênh lệch của các ca độc lập.

| Ca | Thao tác/điều kiện | Kết quả mong đợi | Bằng chứng chính |
|---|---|---|---|
| T01 | Chạy hợp đồng ngày địa phương 31/01 trên R1 | 6 dòng, 335 triệu VND | Tập R02/R03/R04/R05/R08/R09 |
| T02 | Kiểm tra R02 đúng StartUTC | Có R02, đóng góp +100 | Timestamp gốc và dấu `>=` |
| T03 | Kiểm tra R06 đúng EndUTC | Không có R06 trong ngày 31/01 | Dấu `<`, R06 thuộc ngày 01/02 |
| T04 | Giữ R1 nhưng dùng phần ngày UTC | Phát hiện kết quả sai 305, cầu nối -100+70 | So tập khóa, không chỉ count 6 |
| T05 | Giữ R1 nhưng dùng PostingDate | 400 là chỉ tiêu khác, không nghiệm thu thay 335 | R01 thêm, R09 mất |
| T06 | Chuyển xem R2 | 7 dòng, 375; cầu nối +40 do R07 | SnapshotID và cutoff mới |
| T07 | Mở lại R1 sau khi R2 có | Vẫn 335, không đọc lẫn R07 | Phiên bất biến |
| T08 | Đổi zone hiển thị người xem, giữ hợp đồng query | Số/tập khóa vẫn 335/6; nhãn có zone rõ | Request/response, không chỉ ảnh |
| T09 | Biến thể riêng: R07 nhận đúng 17:10:00Z | Có R07 theo quy tắc `<=`, tổng 375 của biến thể | Không ghi đè baseline R1 |
| T10 | Biến thể riêng: R05 bị làm tròn lên 17:00 trước lọc | Phát hiện mất sai 50; kết quả lỗi 285 | Độ chính xác trước/sau từng bước |
| T11 | R3 lỗi, chưa công bố | Giữ R2 và PublishedAt 17:22; báo lỗi cập nhật | Manifest lần thành công/lần thử |
| T12 | Thiếu ngữ nghĩa zone của một timestamp | Không tự gắn UTC; trạng thái thiếu cơ sở | Raw value, mapping và log cổng |
| T13 | FALL_TEST chỉ có local 02:30 | Chặn mơ hồ hoặc yêu cầu dữ kiện phân biệt | Hai ứng viên UTC cách nhau 1 giờ |
| T14 | SPRING_TEST có local 02:30 không tồn tại | Không tự sửa im lặng thành giờ khác | Chính sách lỗi và quan sát thực |
| T15 | 17:15Z đánh giá R1 | PublicationAge 180s; ReceiptHorizonAge 300s | Cùng EvaluatedAtUTC |
| T16 | Clock làm tuổi phiên âm | Báo bất thường, không cắt thành 0 để PASS | Timestamp raw và nguồn clock |
| T17 | Tải lại giao diện nhưng dữ liệu không đổi | Không sửa PublishedAt của R1/R2 thành giờ tải | Phân biệt refresh UI và công bố |
| T18 | Batch rỗng thành công | Đánh giá coverage theo bằng chứng; không đòi MAX(event) tăng | Trạng thái nguồn và manifest |

### 8.3. Phiếu nghiệm thu mẫu đã điền

```text
CASE_ID: EDU_TIME_R1_20270131
Measure: giá trị sự kiện bán hàng có dấu, VND
CompanyCode / quyền thử: 1000 / chỉ phạm vi 1000
DateRole: local date từ EventAtUTC
ReportingDate / BusinessZone: 2027-01-31 / Asia/Ho_Chi_Minh
Fixture offset: +07:00
StartUTC: 2027-01-30T17:00:00Z, inclusive
EndUTC: 2027-01-31T17:00:00Z, exclusive
SnapshotID: R1
DataReceiptCutoffUTC: 2027-01-31T17:10:00Z, inclusive trong fixture
PublishedAtUTC: 2027-01-31T17:12:00Z
EvaluatedAtUTC: 2027-01-31T17:15:00Z
Expected keys: R02,R03,R04,R05,R08,R09
Expected count / signed amount: 6 / 335000000 VND
Expected publication age: 180 giây
Completeness: chưa có bằng chứng chứng nhận toàn bộ sự kiện ngày
Kết luận fixture: khớp phép lọc/ngày/phiên; chưa ký tổng cuối cùng
Runtime SAP: chưa chạy trong ví dụ học tập này
```

Khi thực hiện trên hệ thống thật, bổ sung định danh query/model/version, tham số, người thử, đường dữ liệu live/import, bằng chứng raw phù hợp quyền, kết quả thực tế và người xử lý ngoại lệ. Không sao chép sẵn kết luận “khớp” của fixture làm kết quả thực tế.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả hoặc dấu hiệu | Cách sửa có thể kiểm chứng |
|---|---|---|
| Cắt `DATE(timestamp UTC)` rồi gọi là ngày Việt Nam | Mất R02, thêm R06 trong mẫu | Giải hai biên theo BusinessZone; so lại khóa biên và tổng 335 |
| Gắn 00:00 UTC cho PostingDate | Một số người xem thấy ngày trước/sau | Giữ đúng kiểu/ngữ nghĩa date; chỉ dùng instant khi nguồn thực sự cung cấp |
| Coi chuỗi không offset là UTC | Dòng đi sang ngày khác mà không có thay đổi nguồn | Đối chiếu hợp đồng nguồn; chặn dữ liệu chưa xác định zone |
| Chuyển giờ ở backend rồi frontend dịch lần nữa | Nhãn lệch thêm nhiều giờ | Theo dõi raw value tới widget; chỉ một hợp đồng instant/format rõ |
| Dùng PublishedAt làm cutoff dữ liệu nhận | R07 lọt vào R1 hoặc người dùng hiểu nhầm phạm vi | Tách cutoff và thời gian công bố; truy vấn theo snapshot |
| Lấy `MAX(EventAt)` làm trạng thái luồng | Luồng thiếu dòng vẫn hiện mới, hoặc ngày không giao dịch bị báo cũ | Dùng trạng thái/coverage được hỗ trợ và bằng chứng đối chiếu |
| Đổi PublishedAt khi batch thất bại | Số cũ mang nhãn mới | Chỉ cập nhật phiên công bố sau thành công; giữ last attempt riêng |
| Dùng ngày hiện tại của scheduler làm ReportingDate | Chạy sau nửa đêm gán số hôm trước sang hôm nay | Truyền ngày nghiệp vụ rõ ràng; kiểm tra rerun bằng cùng tham số |
| Dùng end inclusive hoặc 23:59:59 cố định | Trùng biên hoặc mất phần giây | Dùng đầu ngày kế tiếp exclusive, giữ precision |
| Cho rằng đổi zone trình duyệt phải đổi tổng chốt chung | Hai người cùng báo cáo nhưng khác tập dòng | Tách BusinessZone của measure khỏi DisplayZone của người xem |
| Lấy trị tuyệt đối thời gian trễ âm | Che mapping sai/clock lệch | Gắn trạng thái bất thường và truy nguồn clock; không tạo SLA giả |
| Coi timestamp nhận đủ để tái dựng lịch sử | Bảng hiện tại bị sửa/xóa nên số R1 thay đổi | Dùng phiên dữ liệu/ảnh chụp thực sự và kiểm tra mở lại R1 |
| Cộng các snapshot R1 và R2 | Đếm lặp cùng nghiệp vụ thành 710 | Chọn một phiên hoặc tính cầu nối theo khóa, không cộng tổng phiên |
| Thấy hai tổng khác rồi sửa múi giờ ngay | Có thể đang so PostingDate với EventAt | Chốt vai trò ngày, phiên, quyền, measure trước khi điều chỉnh chuyển giờ |

## Bài thực hành

Các bài độc lập, dùng fixture và đơn vị triệu VND đã cho. Không sửa dữ liệu production, zone máy chủ hoặc quyền của người khác.

### Bài 1 — Tính lại hai biên

Với ngày sự kiện 31/01/2027 và offset fixture +07:00:

1. Viết StartUTC và EndUTC.
2. Giải thích R01, R02, R05 và R06 được nhận/loại thế nào.
3. Nêu vì sao một điều kiện tới `23:59:59` có thể làm mất dòng hợp lệ.

### Bài 2 — Đối chiếu bản R1

1. Liệt kê các khóa đóng góp cho R1.
2. Tính tổng dương, tổng âm và tổng có dấu.
3. Một nhóm đưa ra 305 với 6 dòng. Xác định biến thể sai có trong bài và viết cầu nối theo từng khóa.
4. Với cùng R1, số 400 theo PostingDate có đủ chứng minh timestamp nguồn sai không?

### Bài 3 — Phiên mới và số đến muộn

1. Tính số R2, số dòng và cầu nối R2−R1.
2. R2 đã công bố; người dùng mở R1 mà thấy 375. Cần kiểm tra điều gì?
3. Nếu lần R3 lỗi lúc 17:31Z, bản nào và PublishedAt nào nên còn gắn với số đang dùng?
4. Viết một câu nhãn cho R1 nói đúng ngày nghiệp vụ, cutoff và trạng thái chưa chứng nhận đầy đủ.

### Bài 4 — Độ mới và chuyển cách hiển thị

Với R1 và EvaluatedAtUTC 17:15Z ngày 31/01:

1. Tính tuổi phiên công bố, khoảng tới cutoff nhận và thời gian đã qua cuối ngày.
2. Đổi `PublishedAtUTC=17:12Z` sang cách hiển thị +07:00 và +01:00; ghi đủ ngày.
3. Người xem đổi display zone từ +07:00 sang +01:00. Với hợp đồng báo cáo chung của bài, số và ReportingDate có được tự đổi không?
4. Nếu màn hình tải lại lúc 17:16Z, có được đổi PublishedAt của R1 thành 17:16 không?

### Bài 5 — Thiết kế ca dữ liệu mơ hồ

1. Nguồn chỉ gửi `2027-01-31 23:55:00`, không zone/offset, chưa có mapping được xác nhận. Vì sao không được tự nhận là UTC?
2. Với FALL_TEST, viết hai UTC có thể tương ứng local 02:30 và khoảng cách giữa chúng.
3. Viết điều kiện Given–When–Then cho cổng dữ liệu khi không thể phân biệt giờ lặp.
4. Viết một điều kiện nghiệm thu mở lại snapshot cũ sau khi có snapshot mới.

## Gợi ý đáp án và cách tự đối chiếu

<details>
<summary>Mở đáp án bài thực hành</summary>

**Bài 1.** StartUTC là `2027-01-30T17:00:00Z`; EndUTC là `2027-01-31T17:00:00Z`. R01 trước biên dưới nên loại; R02 đúng biên dưới nên nhận; R05 trước biên trên 0,1 giây nên nhận; R06 đúng biên trên nên loại khỏi ngày 31/01. Điều kiện tới 23:59:59 không bao gồm mọi phần giây cuối ngày và phụ thuộc precision; dùng đầu ngày kế tiếp với `<` rõ ràng hơn.

**Bài 2.** R02/R03/R04/R05/R08/R09; tổng dương 375, tổng âm -40, tổng có dấu 335. 305 đến từ chọn ngày UTC: bỏ R02 -100, thêm R06 +70; chênh -30 và count vẫn bằng 6. 400 có thể đúng cho trục PostingDate; khác số chưa đủ kết luận timestamp sai. Phải so cùng vai trò ngày và cùng snapshot.

**Bài 3.** R2 là 375 với 7 dòng, tăng 40 do R07. Nếu R1 đổi thành 375, kiểm tra query có gắn SnapshotID thật không, view/cache/manifest có bị trỏ sang dữ liệu hiện tại không và lịch sử có bị ghi đè không. Sau R3 lỗi, giữ số R2 cùng PublishedAt `2027-01-31T17:22:00Z`, tách trạng thái lần thử lỗi. Nhãn mẫu: “Ngày sự kiện 31/01/2027, Asia/Ho_Chi_Minh; phiên R1, nhận tới 01/02/2027 00:10 +07:00. Chưa xác nhận đầy đủ toàn ngày.” Có thể hiển thị PublishedAt riêng 00:12 +07:00; không gọi cutoff đó là công bố cuối cùng.

**Bài 4.** Tuổi công bố 180 giây, tới cutoff nhận 300 giây, sau cuối ngày 900 giây. `17:12Z` là `01/02/2027 00:12 +07:00` và `31/01/2027 18:12 +01:00`; đây là hai cách biểu diễn cùng instant. Giữ ReportingDate 31/01 và tổng 335 khi chỉ thay display zone. Tải lại 17:16 chỉ là thao tác giao diện; PublishedAt R1 vẫn 17:12 nếu không có phiên công bố mới.

**Bài 5.** Chuỗi không có zone có thể là local +07:00 hoặc UTC; hai cách diễn giải đi vào hai ngày sự kiện khác nhau trong hợp đồng. FALL_TEST cho `00:30Z` với +02:00 và `01:30Z` với +01:00, cách nhau 3600 giây. GWT mẫu: Given local 02:30 thuộc giờ lặp và thiếu dữ kiện phân biệt, When chuẩn hóa timestamp, Then không phát ra một instant chắc chắn, ghi lỗi/đưa vào nhánh xử lý theo hợp đồng và không chứng nhận tổng đầy đủ. Ca snapshot: Given R1 đã đóng băng 6 khóa và 335, When R2 thêm R07 rồi người dùng chọn lại R1, Then vẫn trả đúng 6 khóa/335 và manifest R1; không thêm R07 hoặc đổi PublishedAt.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao ngày ghi sổ không nên được tự biến thành nửa đêm UTC?
2. `BusinessZone` và `DisplayZone` khác nhau thế nào trong một báo cáo chốt chung?
3. R07 thuộc ngày sự kiện 31/01 nhưng không ở R1 có phải mâu thuẫn không?
4. Vì sao phiên vừa công bố ba phút vẫn chưa được coi là đầy đủ?
5. Có thể tái lập snapshot cũ chỉ bằng bộ lọc timestamp trên bảng hiện tại không?
6. Nếu không có giao dịch mới, `MAX(EventAtUTC)` đứng yên có đủ kết luận pipeline hỏng không?
7. Tại sao cần giữ cả tập khóa, count và tổng khi kiểm tra biên ngày?

<details>
<summary>Mở gợi ý trả lời câu hỏi tự kiểm tra</summary>

1. Date nghiệp vụ không phải instant; tự gắn UTC và đổi zone có thể làm lệch ngày mà nguồn không hề thay đổi.
2. BusinessZone quyết định ngày/cửa sổ của measure; DisplayZone quyết định cách trình bày một instant cho người xem. Thay cái sau không tự đổi cái trước.
3. Không. Ngày sự kiện và cutoff nhận là hai trục khác nhau; R07 đến sau cutoff R1 nên chỉ được thêm ở phiên sau.
4. Tuổi công bố đo thời gian từ lúc một phiên sẵn sàng. Tính đầy đủ cần bằng chứng bao phủ nguồn và đối chiếu, không được suy từ PublishedAt.
5. Không nói chung. Dữ liệu hiện tại có thể đã sửa/xóa/ghi đè; cần phiên lịch sử thực sự hoặc cơ chế tái hiện có đủ bằng chứng.
6. Không. Có thể không có nghiệp vụ mới; phải kiểm tra lần nhận thành công, tình trạng nguồn và coverage phù hợp.
7. Biến thể UTC trong mẫu giữ count 6 nhưng chọn sai hai khóa. Một tổng cũng có thể che những dòng bù trừ; đối chiếu nhiều loại bằng chứng mới phân biệt được lỗi.

</details>

## Checklist nghiệm thu hợp đồng thời gian

- [ ] Measure, vai trò ngày, phạm vi tổ chức, đơn vị và quyền được ghi rõ.
- [ ] Mỗi timestamp nguồn có semantics, zone/offset hoặc quy tắc xác định đủ tin cậy.
- [ ] Ngày nghiệp vụ kiểu date không bị coi thành instant để dịch zone tùy tiện.
- [ ] ReportingDate, BusinessZone, StartUTC và EndUTC được lưu trong bằng chứng.
- [ ] Biên dưới nhận, biên trên loại; precision không bị làm tròn trước phân loại.
- [ ] Cutoff nhận, PublishedAt, lần thử nạp và giờ tải giao diện không dùng lẫn.
- [ ] Phiên lịch sử mở lại được với cùng khóa, tổng và manifest.
- [ ] Nhãn có ngày và zone/offset đủ để người xem hiểu đúng thời điểm.
- [ ] Đã thử display zone khác mà không làm đổi ngầm ngày/cửa sổ báo cáo chung.
- [ ] Đã kiểm tra UTC/local conversion đúng engine, release và timezone dataset.
- [ ] Thiếu zone, giờ lặp/mất và tuổi phiên âm có trạng thái xử lý cụ thể.
- [ ] Số đến muộn có cầu nối theo khóa; các snapshot không bị cộng lặp.
- [ ] Độ mới và tính đầy đủ được đánh giá riêng bằng bằng chứng phù hợp.
- [ ] Batch lỗi không làm nhãn phiên dữ liệu cũ thành mới.
- [ ] Bằng chứng công bố không lộ dữ liệu hoặc khóa ngoài phạm vi quyền.
- [ ] Kết quả tính fixture và quan sát runtime SAP được ghi tách bạch.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để kiểm tra khả năng/ngữ nghĩa sản phẩm. Số liệu R01–R10, phiên R1/R2, manifest, quy tắc FALL_TEST/SPRING_TEST và tiêu chí nghiệm thu là thiết kế học tập độc lập. Đối chiếu đúng engine, edition, release, kiểu storage và loại story trước khi áp dụng; không suy hành vi của HANA database từ tài liệu Data Lake hay Streaming Analytics.

1. [SAP HANA Cloud SQL Reference — CURRENT_UTCTIMESTAMP](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-sql-reference-guide/current-utctimestamp-function-datetime?locale=en-us): timestamp UTC của hệ thống và precision theo cú pháp được hỗ trợ.
2. [SAP HANA Cloud SQL Reference — CURRENT_TIMESTAMP](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-sql-reference-guide/current-timestamp-function-datetime): timestamp hệ thống địa phương, khác vai trò UTC.
3. [SAP HANA Cloud SQL Reference — CURRENT_DATE](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-sql-reference-guide/current-date-function-datetime?locale=en-us): ngày hệ thống địa phương; cần phân biệt với ngày UTC và ngày nghiệp vụ đã chọn.
4. [SAP HANA Cloud Migration Guide — LOCALTOUTC and UTCTOLOCAL](https://help.sap.com/docs/hana-cloud/sap-hana-cloud-migration-guide/localtoutc-and-utctolocal?locale=en-US&state=PRODUCTION&version=hanacloud): khác biệt timezone dataset khi chuyển sang HANA Cloud.
5. [SAP Datasphere — Capturing Delta Changes in Your Local Table](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/154bdffb35814d5481d1f6de143a6b9e.html): nghĩa Change Date và giới hạn tiêu thụ đối tượng/cột delta nội bộ.
6. [SAP Analytics Cloud — Edit Your User Settings](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/def92d3c86d441b1910fe78f56513d42.html): Timestamp Shift trong phạm vi optimized stories.
7. [SAP HANA Streaming Analytics — Time Zones](https://help.sap.com/docs/HANA_STREAMING/608c361a786e4ec485224c890cbf1617/e7909a656f0f10149307d22dd40d9d03.html): hiện tượng giờ địa phương bị lặp/bỏ qua khi chuyển giờ; hành vi cụ thể chỉ thuộc sản phẩm được mô tả.
