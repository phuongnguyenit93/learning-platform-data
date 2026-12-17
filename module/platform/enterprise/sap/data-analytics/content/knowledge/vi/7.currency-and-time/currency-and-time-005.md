# Đối chiếu sai lệch do làm tròn ở dòng và ở tổng

> **Trọng tâm bài học:** đối chiếu chênh lệch giữa tổng dòng đã làm tròn và tổng tính lại từ giá trị trung gian bằng chứng từ SAP, hạt dữ liệu và cầu nối phần dư. **Nguyên tắc cốt lõi:** cùng một tập khóa chưa có nghĩa là cùng measure; chỉ nghiệm thu sau khi giữ đúng căn cứ tiền, thứ tự tính và giải thích hết delta có dấu, không dùng dung sai để che khác biệt định nghĩa.

## Mục tiêu học tập

1. Phân biệt số đã lưu, số trung gian, số làm tròn và chuỗi hiển thị trong đường dữ liệu SAP.
2. Tính A/B/C theo hạt dòng, chứng từ và tổng; giải thích delta bằng phần dư có dấu.
3. Thiết kế bộ thử cho số âm, điểm giữa, làm tròn kép và sai lệch triệt tiêu.
4. Kiểm chứng tập khóa, amount–currency, tỷ giá và precision/scale trước khi quy lỗi cho làm tròn.
5. Viết kết luận nghiệm thu và cách sửa báo cáo mà không sửa số nguồn hoặc tự đặt dung sai.

Một bảng chi tiết cộng được 250,06 USD trong khi KPI hiện 250,05 USD chưa đủ để kết luận báo cáo sai, cũng chưa đủ để gọi đó là “sai số chấp nhận được”. Cần xác định hai số được tính từ những dòng nào, dùng số đã ghi sổ hay quy đổi lại, làm tròn ở đâu và theo quy tắc nào. Chỉ khi tái tạo được đường tính và giải thích hết phần chênh lệch, người phân tích mới có bằng chứng để nghiệm thu.

Bài này thuộc phạm vi phân tích dữ liệu SAP: nối chứng từ nguồn, dòng dữ liệu trích xuất, mô hình tính toán và kết quả báo cáo. Bộ chứng từ, mã công ty, tỷ giá và kết quả dưới đây là dữ liệu học tập giả lập, không phải dữ liệu kế toán thực hoặc tỷ giá thị trường. Các công thức và truy vấn là công cụ đối chiếu; bài không tuyên bố đã chạy trên một hệ thống SAP đang hoạt động.

## 1. Phải phân biệt bốn con số khác nhau

### 1.1. Số đã lưu, số tính toán, số làm tròn và số hiển thị

| Lớp | Ví dụ | Câu hỏi cần trả lời |
|---|---|---|
| Số tiền nguồn đã ghi sổ | 125,01 USD trên một dòng chứng từ | Trường nào, loại tiền nào và khóa dòng nào là căn cứ? |
| Giá trị trung gian của phép quy đổi | 125,01250000 USD | Tỷ giá, ngày, hệ số và độ chính xác tính toán là gì? |
| Giá trị đã làm tròn theo quy tắc nghiệp vụ | 125,01 USD | Làm tròn theo dòng, chứng từ hay tổng; bao nhiêu chữ số; chế độ nào? |
| Chuỗi số trên màn hình | 125 USD, 0,13 nghìn USD hoặc 125,01 USD | Đây chỉ là định dạng hay công thức đã thay đổi giá trị? |

Không cộng chuỗi số đã được thu gọn trên màn hình rồi dùng kết quả đó thay số gốc. Cũng không giả định rằng một cột xuất Excel luôn chứa đúng độ chính xác của measure phía nguồn: cần kiểm tra cơ chế xuất, kiểu dữ liệu và giá trị thực trong ô.

Trong SAP Analytics Cloud, số chữ số thập phân và đơn vị hiển thị có thể được cấu hình trong story. SAP cũng lưu ý tác động của định dạng còn tùy nguồn và thiết lập mô hình. Vì vậy, việc tăng số chữ số trên giao diện là một bước quan sát, không phải bằng chứng rằng mô hình giữ đủ độ chính xác hoặc hai truy vấn đang dùng cùng công thức. Xem [hướng dẫn định dạng story của SAP](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/2d139bc66332405a862753694627221d.html).

### 1.2. Ba đường tính không tương đương

Gọi:

- `x_i`: số tiền đã có dấu ở dòng i, thuộc đúng cùng tập nguồn cần đối chiếu.
- `c_i`: giá trị quy đổi của dòng i trước bước làm tròn đang xét.
- `R_d(y)`: làm tròn y đến d chữ số sau dấu thập phân theo một chế độ đã chốt.
- `S`: tập dòng trong cùng phạm vi, phiên dữ liệu và quyền đọc.

Ba đường thường gặp:

```text
A — làm tròn từng dòng rồi cộng:
A = SUM(i thuộc S, R_d(c_i))

B — cộng giá trị trung gian rồi làm tròn một lần:
B = R_d(SUM(i thuộc S, c_i))

C — làm tròn theo từng chứng từ rồi cộng:
C = SUM(chứng từ j, R_d(SUM(dòng i thuộc chứng từ j, c_i)))

Chênh lệch có dấu trong bài:
Delta_A_B = A - B
Delta_A_C = A - C
```

Không có đẳng thức tổng quát `A = B = C`. Hạt làm tròn là một phần của định nghĩa measure. Hai phép tính đều hợp lý về số học vẫn có thể trả lời hai câu hỏi nghiệp vụ khác nhau.

Nếu tất cả dòng cùng một tỷ giá, phép nhân tỷ giá có thể phân phối qua phép cộng **trước khi làm tròn**, với điều kiện tính toán giữ đủ độ chính xác. Khi tỷ giá, ngày quy đổi hoặc hệ số khác nhau giữa dòng, không được chuyển thành một phép nhân chung chỉ để làm báo cáo chạy nhanh hơn.

### 1.3. Tổng cuối khớp chưa chứng minh đúng

Sai lệch âm của chứng từ này có thể triệt tiêu sai lệch dương của chứng từ khác. Dòng âm và dòng dương bị loại đồng thời cũng có thể làm tổng không đổi. Hồ sơ đối chiếu phải giữ tối thiểu:

- Tập khóa đầy đủ và số dòng.
- Tổng tiền cùng loại tiền, cùng measure.
- Tổng theo chứng từ hoặc nhóm có thể truy vết.
- Dấu và nguyên nhân chênh lệch, không chỉ giá trị tuyệt đối.
- Trạng thái thiếu dữ liệu, thiếu tỷ giá và phạm vi quyền.

## 2. Chốt quy tắc làm tròn trước khi tính chênh lệch

### 2.1. “Làm tròn thông thường” là mô tả chưa đủ

Với hai chữ số thập phân, bài dùng `HALF_UP`: chọn giá trị gần nhất; khi đúng điểm giữa thì đi ra xa số 0. Đây không phải quy tắc luôn làm số lớn hơn theo trục số. Đặc biệt, `-1.245` trở thành `-1.25`, không phải `-1.24`.

`HALF_EVEN` cũng chọn gần nhất, nhưng khi đúng giữa thì chọn chữ số cuối được giữ là số chẵn. Cắt phần dư về phía 0 lại là một quy tắc khác.

| Giá trị thập phân chính xác | HALF_UP, 2 chữ số | HALF_EVEN, 2 chữ số | Cắt về phía 0, 2 chữ số |
|---|---:|---:|---:|
| 1.2449 | 1.24 | 1.24 | 1.24 |
| 1.2450 | 1.25 | 1.24 | 1.24 |
| 1.2550 | 1.26 | 1.26 | 1.25 |
| -1.2449 | -1.24 | -1.24 | -1.24 |
| -1.2450 | -1.25 | -1.24 | -1.24 |
| -1.2550 | -1.26 | -1.26 | -1.25 |

Bảng này là bộ kỳ vọng toán học của bài, không phải tuyên bố mọi thành phần SAP đều có cùng mặc định. Tài liệu [ROUND của SAP HANA Cloud](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-sql-reference-guide/round-function-numeric?locale=ja-JP) mô tả các chế độ như `ROUND_HALF_UP`, `ROUND_HALF_EVEN`, `ROUND_DOWN`, `ROUND_CEILING` và `ROUND_FLOOR`. Khi triển khai phải kiểm tra đúng engine và phiên bản, không chuyển nguyên tên chế độ giữa các ngôn ngữ mà chưa đối chiếu.

### 2.2. Làm tròn hai lần có thể đổi kết quả

Ví dụ độc lập, không cộng vào bộ chứng từ ở mục 4:

```text
Giá trị trung gian chính xác: 1.2449

Làm tròn trực tiếp đến 2 chữ số, HALF_UP:
1.2449 -> 1.24

Làm tròn đến 3 chữ số rồi đến 2 chữ số, HALF_UP:
1.2449 -> 1.245 -> 1.25

Chênh lệch: 1.25 - 1.24 = +0.01
```

Một bước ép kiểu xuống scale thấp có thể đã làm mất phần dư trước khi hàm làm tròn cuối chạy. Cần đọc biểu thức và kiểu dữ liệu ở từng lớp, không chỉ tìm từ khóa `ROUND`.

Không khẳng định mọi phép ép kiểu đều dùng cùng chế độ làm tròn: hành vi phải được kiểm tra trong đúng công cụ. Trong hồ sơ, ghi riêng “độ chính xác giảm ở bước nào” và “quy tắc làm tròn được áp dụng ở bước nào”.

### 2.3. Ba loại độ chính xác không được đánh đồng

1. **Độ chính xác đầu vào:** số tiền nguồn và tỷ giá thực sự còn bao nhiêu chữ số.
2. **Độ chính xác tính toán/lưu trữ:** kiểu dữ liệu, precision và scale của phép nhân, phép cộng, cột trung gian và cột đích.
3. **Độ chính xác hiển thị:** số chữ số và hệ số thu gọn trên bảng hoặc biểu đồ.

Tăng độ chính xác ở lớp 3 không phục hồi được chữ số đã mất ở lớp 1 hoặc 2. Giữ rất nhiều chữ số trung gian cũng không cho phép bỏ qua quy tắc nghiệp vụ đã yêu cầu làm tròn theo dòng.

Với dữ liệu tiền, ưu tiên thiết kế tính toán thập phân có độ chính xác phù hợp và kiểm tra tràn số trên khối lượng dự kiến. Không dùng phép so sánh hai số dấu phẩy động bằng chuỗi hiển thị làm tiêu chí nghiệm thu. Nếu engine có giới hạn biểu diễn, phải tách sai số biểu diễn khỏi chênh lệch do chủ động làm tròn ở hạt khác nhau.

## 3. Hợp đồng đối chiếu cho một measure tiền

Trước khi quy chênh lệch cho làm tròn, điền được bảng sau.

| Nhóm thông tin | Nội dung phải chốt | Rủi ro nếu bỏ qua |
|---|---|---|
| Danh tính nguồn | Hệ thống, client/tenant nếu liên quan, nguồn CDS/query, phiên bản | Đối chiếu hai nguồn khác nhau |
| Hạt và khóa | Một dòng là khoản mục nào; khóa có công ty/năm/dòng thích hợp | Join nhân dòng hoặc khóa đè nhau |
| Measure | Số tiền đã ghi sổ hay quy đổi báo cáo; dấu; trạng thái chứng từ | Gọi khác biệt định nghĩa là sai số |
| Loại tiền | Vai trò tiền, mã tiền nguồn/đích, liên kết amount–currency | Cùng nhãn USD nhưng khác cột hoặc khác đường quy đổi |
| Quy đổi | Loại tỷ giá, ngày, hệ số, đường quy đổi, phiên bảng tỷ giá | Lệch do tỷ giá bị gán cho ROUND |
| Làm tròn | Hạt dòng/chứng từ/tổng; d; chế độ; thứ tự các bước | Tạo hai công thức không tương đương |
| Kiểu số | Kiểu/scale đầu vào, trung gian, đích và điểm ép kiểu | Mất phần dư trước bước dự kiến |
| Tập dòng | Bộ lọc hiệu lực, quyền, trạng thái, mốc dữ liệu | Mất dòng bị che bởi một tổng nhỏ |
| Đối chiếu | Chuẩn tham chiếu, quy ước dấu delta, phân rã theo nhóm | Không biết bên nào đang cao hơn |
| Chấp nhận | Điều kiện kỹ thuật và nghiệp vụ, ngoại lệ, người phê duyệt | Tự đặt dung sai để bỏ qua lỗi |

Đây là hợp đồng học tập. Dự án thực tế phải chọn nguồn và trường được hỗ trợ trong edition/release của mình; không suy từ tên gần giống hoặc tên bảng nội bộ mà cho rằng đã có giao diện sử dụng hợp lệ.

### 3.1. Giữ số đã ghi sổ khi câu hỏi là số đã ghi sổ

Nếu yêu cầu là “tổng số tiền USD đã ghi sổ”, chuẩn là trường USD đã được ghi nhận và đúng tập chứng từ. Không lấy EUR nhân tỷ giá mới để thay thế trường USD rồi yêu cầu hai tổng luôn bằng nhau.

Nếu yêu cầu là “giá trị báo cáo USD được quy đổi lại theo chính sách X”, cần một measure khác, có ngày và loại tỷ giá rõ ràng. Hai measure có thể được đặt cạnh nhau và có cầu nối giải thích, nhưng không dùng chung nhãn mơ hồ “Amount USD”.

Không sửa chứng từ nguồn, tạo bút toán hay đổi số tiền đã lưu chỉ để ép KPI khớp một phép tính tái quy đổi. Bài chỉ thiết kế kiểm chứng dữ liệu và báo cáo.

### 3.2. Đơn vị nhỏ nhất phải theo đúng ngữ nghĩa tiền

Không mặc định mọi mã tiền đều dùng hai chữ số thập phân trong mọi ngữ cảnh. Đồng thời, số chữ số của trường kỹ thuật và cách biểu diễn tiền SAP không nhất thiết đồng nhất.

Tài liệu [CDS Unit and Currency Conversion Functions](https://help.sap.com/docs/abap-cloud/abap-keywords-standard-abap/cds-ddl-cds-view-entity-unit-and-currency-conversion-functions) phân biệt tham số `round`, `decimal_shift` và `decimal_shift_back`. Chúng không phải ba tên khác nhau cho việc định dạng màn hình. Tài liệu cũng lưu ý việc tính tại cơ sở dữ liệu có thể dùng quy tắc làm tròn khác ABAP. Khi đọc nguồn cần ghi giá trị hiệu lực, không dựa vào mặc định đoán được.

Tương tự, [Associate Measures with Currency của SAP HANA](https://help.sap.com/docs/SAP_HANA_PLATFORM/57a523b496cc4531a3676f5d94644899/3da1c6b9d735423ba248e30a9bcfeee4.html) mô tả các tùy chọn dịch chuyển thập phân và làm tròn trong calculation view. Trước khi thay tùy chọn, xác định đầu vào đã được giải mã theo currency semantics chưa và đầu ra được thành phần nào diễn giải. Lỗi hệ số 100 hoặc 1.000 không được tự gọi là chênh lệch một đơn vị làm tròn.

## 4. Ví dụ hoàn chỉnh: từ tám dòng chứng từ đến hai tổng USD

### 4.1. Dữ kiện cố định của bộ thử

Bộ thử `ROUND_FIXTURE_01` có các giả định tự đủ sau:

- Một hệ thống giả lập `S4A`, công ty `1000`, năm tài chính `2026`, cùng ledger `0L`.
- Snapshot `S0` lúc 09:00 ngày 15/12/2026 theo UTC+07:00. Không có thay đổi giữa các phép đọc.
- Tất cả tám dòng đã ghi sổ, thuộc phạm vi người kiểm thử, không có dòng ẩn hoặc dòng chưa tải.
- Tiền giao dịch EUR; tiền USD ở bảng là tiền đích của **đường quy đổi học tập**, không ngầm gán USD là loại tiền công ty hay tập đoàn của một hệ thống thật.
- Tỷ giá học tập cố định: `1 EUR = 1.250000 USD`, hệ số 1:1, cùng loại tỷ giá thử `ZLAB`, cùng ngày 15/12/2026. Đây là giả định bài tập, không yêu cầu tạo loại tỷ giá trong SAP.
- Số tiền EUR có dấu; D03 là chứng từ điều chỉnh âm. Không đảo dấu lần thứ hai từ cờ nợ/có.
- Dữ liệu nguồn giả lập đã lưu `BookedUSD` bằng cách làm tròn từng dòng đến 2 chữ số, HALF_UP.
- Measure báo cáo tái quy đổi `ReconvertedUSD_TotalRounded` giữ đủ phần dư của từng phép nhân rồi chỉ làm tròn tổng đến 2 chữ số.

Khóa dòng đầy đủ là `(SourceSystem, Ledger, CompanyCode, FiscalYear, Document, Item)`. Trong bảng chỉ rút gọn hai thành phần cuối vì bốn thành phần đầu cố định và đã nêu trên. Dấu chấm trong bảng và mã biểu thức là dấu thập phân; không có dấu phân tách hàng nghìn.

| Document | Item | SignedEUR | RawUSD = SignedEUR × 1.25 | BookedUSD = HALF_UP(RawUSD, 2) |
|---|---|---:|---:|---:|
| D01 | 001 | 100.01 | 125.01250000 | 125.01 |
| D01 | 002 | 100.01 | 125.01250000 | 125.01 |
| D01 | 003 | 100.01 | 125.01250000 | 125.01 |
| D02 | 001 | 100.02 | 125.02500000 | 125.03 |
| D02 | 002 | 100.02 | 125.02500000 | 125.03 |
| D03 | 001 | -100.01 | -125.01250000 | -125.01 |
| D03 | 002 | -100.01 | -125.01250000 | -125.01 |
| D03 | 003 | -100.01 | -125.01250000 | -125.01 |

`RawUSD` là giá trị trung gian dựng lại cho kiểm chứng, không phải số đã ghi sổ và không tự thay thế `BookedUSD`.

### 4.2. Tính độc lập theo từng chứng từ

| Phạm vi | Số dòng | Tổng EUR | Tổng RawUSD | A: tổng BookedUSD | B: làm tròn tổng RawUSD | Delta_A_B |
|---|---:|---:|---:|---:|---:|---:|
| D01 | 3 | 300.03 | 375.03750000 | 375.03 | 375.04 | -0.01 |
| D02 | 2 | 200.04 | 250.05000000 | 250.06 | 250.05 | +0.01 |
| D03 | 3 | -300.03 | -375.03750000 | -375.03 | -375.04 | +0.01 |
| Cả ba chứng từ | 8 | 200.04 | 250.05000000 | 250.06 | 250.05 | +0.01 |

D01 có ba phần dư dương 0,0025 bị bỏ khi làm tròn từng dòng. Tổng phần dư là 0,0075; làm tròn tổng đưa 375,0375 lên 375,04, trong khi ba dòng đã lưu chỉ cộng được 375,03.

D02 có hai giá trị đúng giữa là 125,025. Theo HALF_UP, mỗi dòng trở thành 125,03, nên tổng dòng là 250,06 dù tổng trước làm tròn đã đúng 250,05.

D03 đối xứng dấu với D01. Ba dòng -125,01 cộng thành -375,03; tổng -375,0375 làm tròn thành -375,04. Khi báo `Delta_A_B = +0,01`, nghĩa là A lớn hơn B theo trục số, tức A ít âm hơn. Không diễn giải thành doanh thu tăng nếu đây là số điều chỉnh.

Với đường C, làm tròn từng tổng chứng từ rồi cộng:

```text
C = 375.04 + 250.05 - 375.04 = 250.05 USD
A = 375.03 + 250.06 - 375.03 = 250.06 USD
B = ROUND(250.05000000, 2)     = 250.05 USD

Delta_A_B = +0.01 USD
Delta_A_C = +0.01 USD
```

Trong bộ thử này B bằng C, nhưng đó là kết quả của dữ liệu cụ thể, không phải đẳng thức có thể dùng cho mọi tập chứng từ.

### 4.3. Bẫy tổng khớp ở một phạm vi

Chỉ xét D01 và D02, không có D03:

```text
A = 375.03 + 250.06 = 625.09 USD
B = ROUND(375.0375 + 250.0500, 2) = 625.09 USD
```

Tổng A và B bằng nhau nhưng ở cấp chứng từ vẫn lệch -0,01 và +0,01. Nếu kiểm thử chỉ chụp một KPI toàn phạm vi, sự khác biệt công thức bị che hoàn toàn. Vì vậy cần chạy cả tập tổng, nhóm con và ca số âm.

### 4.4. Chọn chuẩn theo câu hỏi, không chọn bên “đẹp số”

| Yêu cầu | Kết quả chuẩn của fixture | Kết luận |
|---|---:|---|
| Tổng tiền USD đã lưu theo dòng nguồn | 250.06 USD | Cộng đúng BookedUSD; không quy đổi lại EUR |
| Tổng quy đổi mới, chỉ làm tròn ở cấp tổng | 250.05 USD | Đúng định nghĩa B, ghi nhãn khác số đã lưu |
| Tổng của các số USD làm tròn theo chứng từ | 250.05 USD | Đúng định nghĩa C trong fixture này |
| Bảng chi tiết của measure đã lưu nhưng KPI lấy B | Chi tiết 250.06, KPI 250.05 | Không đạt nếu cùng nhãn và cùng hợp đồng đã lưu; phải sửa đường tính/nhãn phù hợp |
| Hai measure khác định nghĩa được trình bày rõ | A 250.06, B 250.05, cầu nối +0.01 | Có thể giải thích hợp lệ, không ép hai số bằng nhau |

Quyết định nghiệm thu không chỉ là “chênh lệch nhỏ”. Nó phải trả lời: sản phẩm đang cam kết measure nào và người dùng có nhận ra khác biệt đó không?

### 4.5. Cầu nối có thể tái tạo

Đặt `e_i = R_2(c_i) - c_i`. Khi đó:

```text
A - B = SUM(e_i) - [R_2(SUM(c_i)) - SUM(c_i)]
```

Với toàn bộ tám dòng:

```text
SUM(e_i) = (-0.0075) + (+0.0100) + (+0.0075) = +0.0100 USD
Sai lệch do làm tròn tổng = 250.05 - 250.0500 = 0.0000 USD
A - B = +0.0100 - 0.0000 = +0.0100 USD
```

Đây là bằng chứng mạnh hơn câu “có thể do làm tròn”: từng nhóm đóng góp được, công thức giải thích hết phần chênh lệch, không còn số dư chưa có nguyên nhân.

### 4.6. Phiếu nghiệm thu đầu-cuối và quyết định thiết kế

Nhóm dữ liệu nhận yêu cầu xuất bản KPI **“Tổng USD đã ghi sổ”** và bảng chi tiết từ cùng snapshot S0. Đầu vào là tám khóa và các cột ở mục 4.1; chuẩn tham chiếu là BookedUSD đã lưu. Kết quả hoàn chỉnh cần bàn giao gồm mapping measure, bảng đối chiếu theo chứng từ ở mục 4.2, cầu nối ở mục 4.5 và các cổng dưới đây. Quan sát trong bảng là **giả lập từ fixture**, không phải kết quả chạy runtime SAP.

Bốn quyết định thiết kế có lý do:

1. **Giữ hai measure độc lập.** KPI đã ghi sổ dùng SUM(BookedUSD); phép tái quy đổi giữ tên ReconvertedUSD_TotalRounded và kết quả B. Lý do: nếu ghi đè cột nguồn bằng phép nhân lại, người dùng không còn biết 250,05 là số tính mới hay số đã ghi nhận.
2. **Giữ khóa và tổng con cùng với tổng tiền.** Hồ sơ chứa tám khóa đầy đủ, ba chứng từ và delta của từng chứng từ. Lý do: D01+D02 có tổng khớp 625,09 dù hai delta trái dấu, nên một ảnh KPI không phát hiện được khác hạt ROUND.
3. **Giữ phần dư tới đúng cổng làm tròn.** RawUSD được tính thập phân đủ chính xác cho fixture và không đi qua cột scale 2 trước khi tính B. Lý do: tăng số chữ số story không khôi phục được phần dư đã mất trong staging.
4. **Tách cổng dữ liệu khỏi cổng giải thích delta.** Trước hết kiểm khóa, rate, dấu và amount–currency; sau đó mới so A/B và trình bày cầu nối. Lý do: một tổng thiếu dòng vẫn có thể chênh rất nhỏ hoặc bằng tổng chuẩn, nhưng không đủ căn cứ chứng nhận.

| Cổng | Given — đầu vào đã chốt | When — thao tác | Then — kết quả bắt buộc và quyết định |
|---|---|---|---|
| G1 — đầy đủ | S0, tám dòng và khóa đầy đủ ở mục 4.1 | Đối chiếu nguồn với tập đọc cho KPI/chi tiết | 8 dòng, 8 khóa duy nhất, không thiếu/thừa; tổng có dấu 200.04 EUR. Lệch khóa thì FAIL cổng dữ liệu trước khi xét một cent. |
| G2 — đúng measure | Tên KPI cam kết tổng USD đã ghi sổ | Đọc SUM(BookedUSD) ở KPI và bảng chi tiết | Cả hai là 250.06 USD; nếu KPI lấy B và trả 250.05 thì FAIL hợp đồng hiện tại, dù delta đã giải thích được. |
| G3 — giải thích số tính lại | ReconvertedUSD_TotalRounded được công bố riêng | Tính B trên cùng S0, so với A | B = 250.05 USD; Delta_A_B = +0.01 USD; phân rã D01 −0.01, D02 +0.01, D03 +0.01 và cầu nối phần dư khớp. PASS giải thích hai measure, không tuyên bố A bằng B. |
| G4 — hồi quy theo nhóm | Cùng hợp đồng và quyền, lần lượt chọn D01/D02/D03 rồi D01+D02 | Chạy lại phép đọc | A/B lần lượt 375.03/375.04; 250.06/250.05; −375.03/−375.04; 625.09/625.09 USD. Bộ thử không bỏ qua delta nhóm khi tổng chung bằng nhau. |
| G5 — ngoại lệ đầu vào | Bản thử độc lập S1 giữ tám dòng và BookedUSD, nhưng request tái quy đổi thiếu ngày tỷ giá bắt buộc của riêng D02/002 | Tính lại B và kiểm count lỗi | A vẫn là 250.06 USD nếu đọc đủ số đã lưu; B có 7 dòng tính được, 1 dòng chưa quy đổi. Phần B đã tính làm tròn là 125.03 USD, không được công bố là B đầy đủ hoặc dùng để ký đối chiếu S0; chặn nhánh B và sửa đầu vào ngày tỷ giá trước khi chạy lại. |

**Kết luận bàn giao của ca chuẩn:** sửa KPI mang nhãn đã ghi sổ về SUM(BookedUSD), giữ B riêng nếu nghiệp vụ cần, rồi lưu bằng chứng G1–G4 và kết quả ca ngoại lệ G5 độc lập. Không đổi tỷ giá, tăng dung sai hoặc tạo dòng điều chỉnh nguồn để khiến hai định nghĩa khác nhau bằng nhau. Chỉ ký phần kiểm chứng fixture khi các cổng đạt; phần triển khai SAP còn phải thu bằng chứng nguồn/engine, quyền, query và story thật tương ứng.

## 5. Luồng đối chiếu từ chứng từ đến báo cáo

```mermaid
flowchart TD
    A["Chốt measure và phạm vi"] --> B["Cố định snapshot và quyền đọc"]
    B --> C["Đối chiếu khóa và số dòng"]
    C --> D["Kiểm tra amount–currency và đường tỷ giá"]
    D --> E["Lấy giá trị trước và sau làm tròn"]
    E --> F["Tính A, B, C theo hợp đồng"]
    F --> G["Phân rã delta theo chứng từ và dấu"]
    G --> H{"Giải thích hết chênh lệch?"}
    H -->|Có| I["Nghiệm thu theo định nghĩa đã duyệt"]
    H -->|Không| J["Giữ FAIL hoặc BLOCKED và điều tra"]
```

### 5.1. Bước 1: cố định hai phép đọc

Ghi tên measure, phiên bản, bộ lọc công ty/kỳ/trạng thái, định danh snapshot hoặc watermark, người dùng/phạm vi quyền, phiên bảng tỷ giá và thời điểm đọc. Nếu dữ liệu thay đổi giữa hai lần đọc, phải có cầu nối chứng từ mới/đổi trước khi phân tích phần làm tròn.

Không kéo toàn bộ dữ liệu ngoài quyền chỉ để đối chiếu. Hai vai trò có phạm vi khác nhau cần bộ kỳ vọng khác nhau; không nới quyền để ép tổng giống nhau.

### 5.2. Bước 2: kiểm tra tính đầy đủ trước số tiền

Đối chiếu số dòng, số khóa duy nhất, khóa thiếu/thừa và join enrichment. Kiểm tra phân trang, Top N, dòng tổng xuất kèm chi tiết và bộ lọc chưa được truyền.

Ví dụ độc lập: nếu mất D02/002 trong báo cáo BookedUSD, chênh lệch là -125,03 USD, không phải “một cent do ROUND”. Với các tập dữ liệu khác, hai dòng mất có thể triệt tiêu số tiền; vì vậy tổng đúng cũng không thay được kiểm tra khóa.

### 5.3. Bước 3: tách biến số, không thay nhiều cấu hình cùng lúc

Giữ cùng tập dòng rồi kiểm tra lần lượt:

1. Cùng cặp amount–currency và cùng ý nghĩa đã ghi sổ/tái quy đổi.
2. Cùng số có dấu và cách xử lý hủy/đảo.
3. Cùng tỷ giá, ngày hiệu lực, hệ số và đường quy đổi.
4. Cùng giá trị trung gian trước ROUND.
5. Cùng chế độ, số chữ số và hạt làm tròn.
6. Cùng precision/scale sau mỗi bước lưu hoặc ép kiểu.
7. Cuối cùng mới so phần định dạng hiển thị.

Nếu `c_i` đã khác trước bước ROUND, chưa được kết luận nguyên nhân là làm tròn dòng so với tổng. Phải giải thích phần trước đó rồi mới phân tích phần còn lại.

### 5.4. Bước 4: phân loại phần chênh lệch

| Phân loại | Dấu hiệu | Bằng chứng cần có | Hướng xử lý |
|---|---|---|---|
| Khác hạt làm tròn | Cùng c_i nhưng A khác B/C | Tái tạo đủ A/B/C và delta theo nhóm | Chọn công thức đúng hợp đồng hoặc công bố hai measure riêng |
| Khác chế độ | Sai tại giá trị đúng giữa hoặc số âm | Bộ thử sát biên có dấu | Đồng bộ chế độ theo yêu cầu, không chỉ đổi số chữ số |
| Làm tròn/ép kiểu quá sớm | Phần dư biến mất trước bước cuối | Kiểu dữ liệu và giá trị trước/sau từng lớp | Giữ độ chính xác phù hợp tới đúng cổng nghiệp vụ |
| Khác tỷ giá/ngày | c_i đã khác có hệ thống | Dòng tỷ giá hiệu lực và tham số quy đổi | Sửa hợp đồng hoặc cấu hình tỷ giá |
| Khác tập dòng | Thiếu/thừa khóa hoặc count | Danh sách khóa lệch | Sửa lọc, quyền, join, tải dữ liệu; chưa dùng dung sai |
| Chỉ khác trình bày | Giá trị gốc khớp, chuỗi số khác | Response/measure gốc và thiết lập định dạng | Làm rõ nhãn, scale, chữ số; giữ số gốc |
| Độ chính xác hữu hạn | Chênh rất nhỏ sau chuỗi phép tính | Đường tính và kiểu số của engine | Giảm quy đổi lặp; giữ số gốc và kiểm tra khả năng biểu diễn |

SAP công khai một tình huống SAC chuyển tiền qua lại nhiều lần có thể phát sinh chênh lệch vì độ chính xác hữu hạn. [KBA 3376012](https://userapps.support.sap.com/sap/support/knowledge/en/3376012) là cảnh báo về đường xử lý đó, không phải giấy phép bỏ qua mọi chênh lệch nhỏ. Với báo cáo, nên giữ song song số gốc và số quy đổi thay vì ghi đè qua nhiều vòng nếu thiết kế cho phép.

## 6. Truy vấn kiểm chứng toán học bằng dữ liệu thập phân

Ví dụ dưới đây dùng cú pháp SAP HANA SQL cho bộ dữ liệu giả lập, không tạo bảng và không sửa dữ liệu. Cần kiểm tra hỗ trợ cú pháp trên phiên bản thực hành. Các giá trị được khai báo là DECIMAL; truy vấn không được dùng như bằng chứng rằng nguồn SAP thật đã được ánh xạ đúng.

```sql
WITH fixture AS (
    SELECT 'D01' AS doc, '001' AS item,
           CAST('100.01' AS DECIMAL(15,2)) AS signed_eur FROM DUMMY
    UNION ALL
    SELECT 'D01', '002', CAST('100.01' AS DECIMAL(15,2)) FROM DUMMY
    UNION ALL
    SELECT 'D01', '003', CAST('100.01' AS DECIMAL(15,2)) FROM DUMMY
    UNION ALL
    SELECT 'D02', '001', CAST('100.02' AS DECIMAL(15,2)) FROM DUMMY
    UNION ALL
    SELECT 'D02', '002', CAST('100.02' AS DECIMAL(15,2)) FROM DUMMY
    UNION ALL
    SELECT 'D03', '001', CAST('-100.01' AS DECIMAL(15,2)) FROM DUMMY
    UNION ALL
    SELECT 'D03', '002', CAST('-100.01' AS DECIMAL(15,2)) FROM DUMMY
    UNION ALL
    SELECT 'D03', '003', CAST('-100.01' AS DECIMAL(15,2)) FROM DUMMY
), converted AS (
    SELECT doc, item, signed_eur,
           CAST(
               signed_eur * CAST('1.250000' AS DECIMAL(10,6))
               AS DECIMAL(24,8)
           ) AS raw_usd
    FROM fixture
), compared AS (
    SELECT doc, COUNT(*) AS row_count,
           SUM(signed_eur) AS sum_eur,
           SUM(raw_usd) AS sum_raw_usd,
           SUM(ROUND(raw_usd, 2, ROUND_HALF_UP)) AS a_row_rounded,
           ROUND(SUM(raw_usd), 2, ROUND_HALF_UP) AS b_total_rounded
    FROM converted
    GROUP BY doc
    UNION ALL
    SELECT 'ALL', COUNT(*),
           SUM(signed_eur), SUM(raw_usd),
           SUM(ROUND(raw_usd, 2, ROUND_HALF_UP)),
           ROUND(SUM(raw_usd), 2, ROUND_HALF_UP)
    FROM converted
)
SELECT doc, row_count, sum_eur, sum_raw_usd,
       a_row_rounded, b_total_rounded,
       a_row_rounded - b_total_rounded AS delta_a_b
FROM compared
ORDER BY doc;
```

Đầu ra kỳ vọng chính là bảng ở mục 4.2, trong đó `ALL` là dòng cả ba chứng từ. Truy vấn cố ý dùng cùng chế độ ở cả hai nhánh để cô lập biến số **hạt làm tròn**. Nếu thay luôn chế độ hoặc tỷ giá ở một nhánh, kết quả không còn là phép thử cô lập.

Khi áp dụng lên nguồn thực:

- Thay fixture bằng nguồn được phép sử dụng, có đúng khóa và phạm vi; không bỏ kiểm tra trùng khóa.
- Giữ trường số đã lưu riêng với trường tái tính. Không đặt alias `BookedUSD` cho số mới được nhân tỷ giá.
- Nếu lấy `raw_usd` từ một hàm quy đổi đã làm tròn, không coi nó là giá trị chưa làm tròn. Muốn phân tích bước đó cần đường tính/bằng chứng thích hợp.
- Không thay `NULL` do lỗi quy đổi bằng 0 rồi cộng. Giữ count lỗi và chặn kết luận khi dữ liệu cần thiết chưa đủ.
- Kiểm tra precision/scale theo số tiền lớn nhất và số dòng dự kiến. DECIMAL trong ví dụ được chọn cho fixture nhỏ, không phải khuyến nghị cố định cho mọi mô hình.
- Nếu truy vấn và báo cáo dùng engine khác nhau, phải ghi điểm khác biệt. Một truy vấn SQL trên bảng nền không tự tái hiện toàn bộ semantics của analytical query.

Trong SAP Datasphere, BW/4HANA hoặc SAC, nguyên tắc nghiệm thu vẫn là giữ được đường tính và hạt dữ liệu. Không giả định thứ tự công thức, tổng hợp và quy đổi giống nhau chỉ vì cùng thấy một measure tên “USD”. Với SAC, [tài liệu bảng tỷ giá](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/9348d55977e94994ab27bf031389d8f2.html) mô tả quan hệ quy đổi nguồn–đích; còn hạt làm tròn trong sản phẩm phải được kiểm tra theo mô hình và luồng cụ thể.

## 7. Dung sai, phần dư và cách trình bày không đánh lừa người dùng

### 7.1. Chặn việc dùng dung sai thay điều tra

Với làm tròn gần nhất đến d chữ số và bước lượng tử `q = 10^(-d)`, mỗi lần làm tròn một giá trị chính xác có sai lệch tuyệt đối không quá `q/2`. Nếu có n dòng và chỉ có hai đường A/B như đã định nghĩa, không có sai số khác, một cận thô suy ra là:

```text
|A - B| <= (n + 1) * q / 2
```

Đây là cận toán học suy ra từ tổng sai lệch của n lần làm tròn dòng và một lần làm tròn tổng, **không phải dung sai nghiệp vụ mặc định của SAP**. Nó giả định cùng tập c_i, không có tràn số, không có thiếu dữ liệu và không có các bước giảm độ chính xác khác.

Với tám dòng và d = 2, cận thô là `9 × 0.005 = 0.045 USD`; delta thực tế 0,01 nằm trong cận. Điều đó chỉ nói delta chưa trái cận, không chứng minh đúng nguyên nhân. Vẫn phải dựng được cầu nối ở mục 4.5.

Một chênh lệch lớn hơn cận gợi ý giả định không đúng hoặc còn nguyên nhân khác. Một chênh lệch nhỏ hơn cận cũng có thể do mất dòng nhỏ, khác quyền hoặc sai tỷ giá. Không tự đặt “dưới 1 USD là PASS”.

Nếu hai bên đều cam kết cùng measure BookedUSD và cùng tập dòng, yêu cầu fixture là **khớp đúng 250,06 USD**, không cho phép lệch 0,01 chỉ vì con số nhỏ. Dung sai kỹ thuật do giới hạn biểu diễn, nếu cần, phải có cơ sở riêng, đơn vị, phạm vi và được phê duyệt; không nhập chung với khác biệt định nghĩa.

### 7.2. Khi người dùng muốn tổng nhìn thấy bằng tổng các dòng

Có ba lựa chọn phải phân biệt:

1. **Dùng measure có tính cộng phù hợp:** nếu nghiệp vụ yêu cầu tổng số đã lưu theo dòng, tổng đúng là tổng BookedUSD.
2. **Giữ tổng đúng hợp đồng và giải thích phần dư:** với tổng làm tròn theo chứng từ, có thể hiển thị dòng giải thích “chênh lệch làm tròn hiển thị” riêng.
3. **Phân bổ phần dư ở lớp trình bày được phê duyệt:** chỉ khi có yêu cầu rõ, phải có thuật toán ổn định, nhãn riêng và truy vết trước/sau. Không ghi đè số nguồn.

Ví dụ D01: ba dòng BookedUSD cộng 375,03; tổng làm tròn chứng từ là 375,04. Nếu chọn cách 2, thể hiện:

```text
Tổng ba dòng nguồn:                 375.03 USD
Chênh lệch làm tròn của phép báo cáo: +0.01 USD
Tổng theo hợp đồng chứng từ:        375.04 USD
```

Không giả mạo một dòng chứng từ SAP trị giá 0,01 USD nếu dòng đó không tồn tại. Nếu chọn phân bổ hiển thị, giữ hai cột “số nguồn” và “số trình bày sau phân bổ”, xác định phạm vi và khóa tie-break ổn định, đồng thời thử lại khi lọc, phân trang hoặc đổi thứ tự. Bảng không được âm thầm thay số theo việc người dùng sắp xếp.

Phân bổ hiển thị không phải quyền tạo điều chỉnh kế toán. Bất kỳ thay đổi dữ liệu đã ghi sổ nào đều nằm ngoài phạm vi bài này.

### 7.3. Khi đổi mức tổng hợp

Phải thử ít nhất cấp dòng, chứng từ, công ty/kỳ và toàn phạm vi. Với công thức B, tổng của các ô đã làm tròn ở cấp con có thể không bằng ô tổng được tính lại từ giá trị chưa làm tròn. Không tự sửa tổng bằng cách cộng số đang thấy trên trang nếu định nghĩa yêu cầu tính lại từ toàn bộ tập nguồn.

Tương tự, Top N và phân trang chỉ là một phần tập kết quả. Không dùng tổng trang để đối chiếu KPI toàn phạm vi mà thiếu dòng “phần còn lại” hoặc một truy vấn tổng đầy đủ.

## 8. Bộ ca nghiệm thu và hồ sơ kết luận

Mỗi ca dưới đây dùng lại giả định gốc trừ thay đổi ghi rõ. Các ca biến thể độc lập, không cộng dồn thành một ca nhiều lỗi.

| Ca | Điều kiện/thao tác | Kết quả kỳ vọng | Quyết định |
|---|---|---|---|
| R01 | Tám dòng S0, tổng BookedUSD | 8 khóa, 250.06 USD | PASS nếu đúng tập dòng và đúng measure |
| R02 | Tám dòng S0, quy đổi lại và làm tròn tổng | Raw 250.05000000; kết quả 250.05 USD | PASS cho measure B, không thay R01 |
| R03 | Chỉ D01 | A 375.03; B 375.04; delta -0.01 | Có cầu nối phần dư rõ |
| R04 | Chỉ D02 | A 250.06; B 250.05; delta +0.01 | Phát hiện ảnh hưởng ca đúng giữa |
| R05 | Chỉ D03 | A -375.03; B -375.04; delta +0.01 | Xử lý dấu đúng |
| R06 | Chỉ D01+D02 | A = B = 625.09, nhưng delta theo chứng từ khác 0 | Không dùng tổng khớp để kết luận cùng công thức |
| R07 | Mất D02/002 khi đọc BookedUSD | Thiếu một khóa; tổng còn 125.03 USD | FAIL tính đầy đủ, không gán cho làm tròn |
| R08 | D01 nhưng cột RawUSD đã bị lưu xuống 2 chữ số theo dòng | Không còn đủ phần dư để tái tạo B từ cột đó | BLOCKED việc kiểm chứng B; cần dữ liệu thích hợp |
| R09 | Giá trị 1.2449, làm tròn trực tiếp và qua 3 chữ số | 1.24 so với 1.25 | Phát hiện làm tròn kép |
| R10 | -1.2450, HALF_UP và HALF_EVEN | -1.25 so với -1.24 | Không coi hai chế độ tương đương |
| R11 | Cùng số gốc nhưng story đổi sang không có chữ số thập phân | Measure gốc không được tự đổi; ghi lại định dạng | Kiểm chứng giá trị trước định dạng |
| R12 | Một dòng cần quy đổi nhưng thiếu tỷ giá | Báo lỗi/không đầy đủ; không thay bằng 0 rồi PASS tổng | BLOCKED hoặc FAIL theo hợp đồng xử lý lỗi |
| R13 | Tập rỗng do bộ lọc | Phân biệt không có dòng với lỗi tải; hiển thị theo hợp đồng | Không lấy NULL/lỗi làm số 0 đã chứng minh |
| R14 | Hai người có phạm vi quyền khác nhau | So từng người với tập khóa được phép tương ứng | Không nới quyền để ép tổng |

Hồ sơ đầu-cuối của fixture có thể ghi ngắn gọn:

```text
Run: ROUND_FIXTURE_01 / S0
Measure chuẩn 1: SUM(BookedUSD), dòng đã lưu, USD
Measure chuẩn 2: HALF_UP(SUM(RawUSD), 2), tái quy đổi, USD
Tập nguồn: 8 khóa đầy đủ, không trùng/thiếu/thừa
Tổng nguồn có dấu: 200.04 EUR
A: 250.06 USD
B: 250.05 USD
Delta_A_B: +0.01 USD
Phân rã delta theo chứng từ: D01 -0.01; D02 +0.01; D03 +0.01
Phân rã theo phần dư: +0.0100 - 0.0000 = +0.0100 USD
Kết luận: hai measure khác hạt làm tròn, giải thích hết delta
Điều kiện hiển thị: nhãn khác nhau; không gọi B là tổng USD đã ghi sổ
Giới hạn: fixture học tập, chưa xác minh runtime SAP của dự án
```

Nếu có bất kỳ khóa lệch, tỷ giá chưa xác minh hoặc cột trung gian đã mất độ chính xác, hồ sơ phải nói chưa đủ bằng chứng. Không điền PASS chỉ vì phép trừ hai số cuối cho ra 0,01.

## Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách sửa |
|---|---|---|
| Cộng các con số đã thu gọn trên màn hình | Tự tạo chênh lệch do hiển thị | Lấy giá trị gốc, currency, scale và công thức |
| So số đã ghi sổ với số tái quy đổi dưới cùng nhãn | Người dùng hiểu hai measure là một | Tách tên, nguồn và hợp đồng; lập cầu nối |
| Giả định ROUND và SUM giao hoán | Tổng chi tiết và tổng KPI lệch dù cùng nguồn | Tính riêng A/B/C và chọn hạt đúng |
| Chỉ thử số dương hoặc không có điểm giữa | Bỏ sót lỗi chế độ trên credit memo | Có ca âm và sát biên chính xác |
| Dùng tỷ giá đã rút gọn từ màn hình | RawUSD sai trước bước làm tròn | Dùng tỷ giá hiệu lực đủ độ chính xác và hệ số |
| Ép kiểu 2 chữ số ở tầng staging | Không thể khôi phục phần dư để tính B | Giữ độ chính xác ở đúng tầng, bảo toàn cột nguồn |
| Bật/tắt decimal shift để “chữa một cent” | Có thể đổi sai bậc độ lớn | Kiểm chứng representation và consumer trước sửa |
| Chỉ kiểm tổng toàn phạm vi | Sai lệch các nhóm triệt tiêu nhau | Kiểm chứng từ, count và tập khóa |
| Gán NULL hoặc lỗi quy đổi bằng 0 | Tổng có vẻ khớp nhưng thiếu dữ liệu | Giữ trạng thái lỗi, count lỗi và cổng chặn |
| Đặt dung sai 1 USD cho mọi báo cáo | Che mất lỗi nhỏ nhưng có thật | Định nghĩa chuẩn và phân loại sai lệch trước dung sai |
| Quy đổi đi lại và ghi đè cùng cột | Mất dấu vết và tích lũy giới hạn độ chính xác | Giữ số gốc riêng, giảm chuỗi biến đổi không cần thiết |
| Sửa số nguồn hoặc phân bổ ẩn để ép tổng | Mất tính trung thực và khả năng truy vết | Giữ nguồn bất biến; công bố phần dư/measure riêng |

## Bài thực hành

Các bài độc lập với nhau. Dùng số thập phân chính xác, HALF_UP trừ khi đề chỉ rõ chế độ khác. Trong đáp án, ghi đơn vị và quy ước dấu, không chỉ ghi một số.

### Bài 1. Tái tạo cầu nối của bộ chứng từ

Dữ liệu độc lập để tự tính: D01 có ba dòng +100.01 EUR, D02 có hai dòng +100.02 EUR, D03 có ba dòng −100.01 EUR; các dòng cùng tỷ giá 1.25 USD/EUR, hệ số 1:1, không làm tròn trước phép nhân. BookedUSD được tạo bằng HALF_UP từng dòng đến 2 chữ số; B chỉ làm tròn tổng RawUSD, C làm tròn tổng mỗi chứng từ rồi cộng, cùng chế độ và 2 chữ số. Đây là đúng tám dòng ở mục 4, nêu lại đầy đủ để không cần suy dữ kiện từ đáp án. Tính A, B, C, delta A−B và delta của từng chứng từ. Sau đó chỉ lấy D01+D02: hai tổng khớp có đủ để nghiệm thu cùng công thức không? Nêu bằng chứng còn phải kiểm tra.

### Bài 2. Tự dựng một ca số âm

Có ba dòng cùng chứng từ, mỗi dòng `-10.01 EUR`. Tỷ giá học tập `1 EUR = 1.25 USD`, hệ số 1:1. Không có làm tròn trước phép nhân. Tính RawUSD từng dòng, A, B và delta A−B. Nếu một người đọc delta dương là “giá trị điều chỉnh tăng”, bạn sẽ sửa cách diễn đạt thế nào?

### Bài 3. Chế độ làm tròn

Có hai giá trị trung gian chính xác đều là `2.345 USD`. Tính tổng sau làm tròn từng dòng và kết quả làm tròn tổng trong hai trường hợp HALF_UP, HALF_EVEN, cùng 2 chữ số. Tính delta mỗi trường hợp và giải thích vì sao đổi chế độ không chỉ là đổi hình thức hiển thị.

### Bài 4. Làm tròn kép và mất phần dư

Giá trị trung gian là `2.3449 USD`.

1. Tính kết quả HALF_UP trực tiếp đến 2 chữ số.
2. Tính kết quả khi làm tròn đến 3 rồi đến 2 chữ số.
3. Nếu tầng staging chỉ lưu kết quả ở bước 2, việc đổi story sang 4 chữ số có phục hồi được giá trị ban đầu không?
4. Nêu hai thông tin kỹ thuật cần giữ để tránh lặp lỗi.

### Bài 5. Viết kết luận nghiệm thu có điều kiện

Một báo cáo tên “Tổng USD đã ghi sổ” dùng cả tám dòng ở mục 4. Bảng chi tiết lấy BookedUSD và cộng được 250,06; KPI lấy B và hiện 250,05. Nhóm đề xuất dung sai 0,10 USD để đánh PASS.

Viết kết luận có: chuẩn tham chiếu, nguyên nhân chênh lệch, quyết định PASS/FAIL, một cách sửa báo cáo và bằng chứng kiểm tra lại. Không đề xuất sửa chứng từ nguồn.

### Gợi ý đáp án

<details>
<summary>Mở đáp án và cách tự đối chiếu bài thực hành</summary>

**Bài 1.** A = 250,06 USD; B = 250,05 USD; C = 250,05 USD; delta A−B = +0,01 USD. Theo chứng từ, delta D01 là -0,01; D02 là +0,01; D03 là +0,01 USD. Khi chỉ lấy D01+D02, A và B đều 625,09 USD nhưng delta từng chứng từ vẫn khác 0. Chưa đủ nghiệm thu cùng công thức: phải kiểm hạt ROUND, tập khóa, count, nguồn/định nghĩa measure và giá trị trung gian; tổng bằng nhau có thể do triệt tiêu.

**Bài 2.** RawUSD mỗi dòng = -12,5125. Mỗi dòng làm tròn thành -12,51 USD, A = -37,53 USD. Tổng thô = -37,5375, B = -37,54 USD; delta = +0,01 USD. Nói “A ít âm hơn B 0,01 USD do khác hạt làm tròn”; không diễn giải delta dương thành thay đổi bản chất nghiệp vụ của chứng từ.

**Bài 3.** Tổng thô hai dòng = 4,690 USD, làm tròn tổng thành 4,69 ở cả hai chế độ. HALF_UP cho mỗi dòng 2,35, tổng A = 4,70, delta +0,01 USD. HALF_EVEN cho mỗi dòng 2,34, tổng A = 4,68, delta -0,01 USD. Quy tắc đã làm thay đổi giá trị được đem cộng, không chỉ chuỗi số được trình bày.

**Bài 4.** Trực tiếp: 2,3449 → 2,34 USD. Hai bước: 2,3449 → 2,345 → 2,35 USD, chênh +0,01 USD. Story hiển thị 4 chữ số chỉ có thể hiện phần số còn giữ, không khôi phục 2,3449. Cần giữ kiểu/precision/scale ở từng tầng và thứ tự/hạt/chế độ làm tròn; đồng thời giữ dữ liệu gốc hoặc một cột trung gian đủ chính xác để kiểm chứng.

**Bài 5.** FAIL với tên và hợp đồng hiện tại: chuẩn là SUM(BookedUSD) = 250,06 USD. KPI đang dùng measure tái quy đổi, chỉ làm tròn tổng nên trả 250,05; khác định nghĩa, không được dung sai 0,10 hợp thức hóa. Có thể sửa KPI về đúng tổng BookedUSD. Kiểm tra lại tám khóa và tổng 250,06, rồi chạy riêng D01/D02/D03 và ca thiếu dòng. Nếu vẫn cần B, tạo measure tên riêng, trình bày 250,05 và cầu nối +0,01; không gọi nó là tổng USD đã ghi sổ. Không sửa số tiền nguồn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không thể mặc định `SUM(ROUND(x,2)) = ROUND(SUM(x),2)`?
2. Khi nào số tiền đã lưu và số tái quy đổi đều đúng nhưng không bằng nhau?
3. Vì sao delta nhỏ hơn cận toán học vẫn chưa chứng minh là do làm tròn?
4. Tăng số chữ số hiển thị có sửa được việc staging đã giảm scale không?
5. Vì sao bộ kiểm thử cần số âm, điểm giữa và nhóm có delta triệt tiêu?
6. Nếu thiếu tỷ giá cho một dòng, vì sao không thay NULL bằng 0 để tiếp tục nghiệm thu tổng?

<details>
<summary>Mở gợi ý trả lời câu hỏi tự kiểm tra</summary>

1. ROUND không phải phép biến đổi tuyến tính; phần dư từng dòng bị mất hoặc tăng trước khi cộng, còn làm tròn tổng xử lý phần dư kết hợp.
2. Khi chúng dùng hạt làm tròn, đường/tỷ giá hoặc ngày quy đổi khác nhau theo các hợp đồng được công bố. Muốn so phải giữ hai measure riêng và giải thích khác biệt, không đổi nhãn tùy tiện.
3. Cận chỉ giới hạn một mô hình toán học có giả định. Mất một dòng nhỏ, khác tỷ giá hoặc sai quyền vẫn có thể tạo delta nhỏ. Phải có tập khóa khớp và cầu nối giải thích hết.
4. Không. Định dạng không tái tạo chữ số đã mất; cần dữ liệu gốc đủ chính xác và sửa đường tính nếu không đúng yêu cầu.
5. Số âm phát hiện hiểu sai chiều làm tròn/delta; điểm giữa phân biệt chế độ; delta triệt tiêu phát hiện việc chỉ kiểm một tổng cuối là chưa đủ.
6. Dòng đó chưa có giá trị quy đổi hợp lệ. Gán 0 vừa thay đổi ý nghĩa vừa che mất tính không đầy đủ; cần trạng thái lỗi và cổng chặn theo hợp đồng.

</details>

## Checklist nghiệm thu kết quả đối chiếu

- [ ] Đã chốt measure là số đã lưu hay số tái quy đổi.
- [ ] Có cùng snapshot, bộ lọc, trạng thái và phạm vi quyền.
- [ ] Tập khóa đầy đủ, số dòng và số khóa duy nhất đã khớp.
- [ ] Amount gắn đúng currency và đúng vai trò tiền.
- [ ] Tỷ giá, ngày, hệ số và đường quy đổi có bằng chứng.
- [ ] Hạt ROUND, số chữ số, chế độ và thứ tự các bước được ghi rõ.
- [ ] Kiểu số và scale từng tầng không làm mất phần dư ngoài dự kiến.
- [ ] Có kết quả A/B/C thích hợp và delta có dấu theo nhóm.
- [ ] Có ca số âm, điểm giữa, làm tròn kép và delta triệt tiêu.
- [ ] Không gán thiếu tỷ giá, thiếu dữ liệu hoặc lỗi tải thành 0 để PASS.
- [ ] Cầu nối giải thích hết chênh lệch; phần chưa giải thích được để FAIL/BLOCKED.
- [ ] Dung sai nếu có được tách khỏi khác biệt định nghĩa và có cơ sở phê duyệt.
- [ ] Không sửa số nguồn hoặc phân bổ ẩn để ép tổng hiển thị.
- [ ] Hồ sơ nêu rõ giới hạn fixture và bằng chứng runtime còn phải thu thập.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây phục vụ khái niệm và khả năng sản phẩm; chọn đúng edition, release, kiểu mô hình và engine trước khi triển khai. Các công thức, chứng từ, tỷ giá thử, cận sai lệch và bộ kỳ vọng trong bài là phần xây dựng độc lập cho học tập.

1. [SAP HANA Cloud SQL Reference — ROUND Function (Numeric)](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-sql-reference-guide/round-function-numeric?locale=ja-JP): tài liệu chính thức về cú pháp/chế độ; liên kết dùng bản ngôn ngữ truy cập được, cần đối chiếu tài liệu của phiên bản đích.
2. [ABAP CDS — Unit and Currency Conversion Functions](https://help.sap.com/docs/abap-cloud/abap-keywords-standard-abap/cds-ddl-cds-view-entity-unit-and-currency-conversion-functions): phân biệt `round`, `decimal_shift`, `decimal_shift_back` và lưu ý làm tròn tại cơ sở dữ liệu.
3. [SAP HANA Modeling Guide — Associate Measures with Currency](https://help.sap.com/docs/SAP_HANA_PLATFORM/57a523b496cc4531a3676f5d94644899/3da1c6b9d735423ba248e30a9bcfeee4.html): currency semantics, dịch chuyển thập phân và tùy chọn làm tròn trong phạm vi calculation view.
4. [SAP Analytics Cloud — Format and Style Elements on Story Pages](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/2d139bc66332405a862753694627221d.html): số chữ số, scaling và khác biệt phụ thuộc nguồn/mô hình.
5. [SAP KBA 3376012 — Data inconsistency when running currency conversion back and forth multiple times](https://userapps.support.sap.com/sap/support/knowledge/en/3376012): giới hạn độ chính xác trong tình huống SAC quy đổi nhiều vòng; không suy rộng thành dung sai cho mọi báo cáo.
6. [SAP Analytics Cloud — Learn About Currency Conversion Tables](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/9348d55977e94994ab27bf031389d8f2.html): bảng tỷ giá và quan hệ tiền nguồn–đích, cần đối chiếu cấu hình luồng thực tế.
