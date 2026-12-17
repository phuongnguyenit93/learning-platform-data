# Lập ca kiểm thử đổi tỷ giá, đổi kỳ và số âm

> **Trọng tâm bài học:** thiết kế bộ kiểm thử chứng minh một chỉ tiêu SAP giữ đúng căn cứ tiền, lịch tài chính và dấu của từng dòng khi thay đổi ngữ cảnh. **Nguyên tắc cốt lõi:** thay một yếu tố ở ca độc lập, lưu tập khóa cùng số kỳ vọng, rồi dùng ca kết hợp để phát hiện tương tác; tổng khớp không thay thế bằng chứng rằng đủ và đúng chứng từ.

## Mục tiêu học tập

1. Viết hợp đồng kiểm thử tách tiền nguồn, chính sách quy đổi, kỳ tài chính, snapshot và quyền.
2. Tính số kỳ vọng từ chứng từ có số dương, số âm và cặp triệt tiêu.
3. Thiết kế ca biên ngày hiệu lực tỷ giá, biên kỳ và kỳ đặc biệt mà không đồng nhất tháng lịch với kỳ nguồn.
4. Phân biệt chênh lệch do tỷ giá, do tập chứng từ và do thay đổi kỳ; giải thích tương tác của chúng.
5. Đặt điều kiện chặn nghiệm thu khi thiếu tỷ giá, thiếu dấu, thiếu khóa hoặc dữ liệu chưa đầy đủ.

## 1. Vì sao ba nhóm ca phải được kiểm thử cùng nhau?

Một báo cáo có thể cộng đúng dữ liệu mà nó nhận được nhưng vẫn trả lời sai câu hỏi. Ví dụ, câu hỏi yêu cầu doanh thu quy đổi theo ngày ghi sổ của năm tài chính 2026, trong khi báo cáo dùng tỷ giá ngày chạy, lọc năm lịch 2026 và bỏ dòng âm. Ba sai khác này có thể cùng làm tổng tăng, cũng có thể bù nhau. Chỉ nhìn chênh lệch cuối không đủ xác định nguyên nhân.

Bài học áp dụng cho chuỗi dữ liệu từ chứng từ SAP, nguồn CDS hoặc cơ chế trích xuất phù hợp, tới lớp mô hình hóa trong Datasphere/BW/4HANA và lớp tiêu thụ SAC. Với dữ liệu qua SAP Business Data Cloud, vẫn phải biết sản phẩm dữ liệu cung cấp amount nào, lịch nào, độ mới nào và quyền nào. Không coi đổi nền tảng là lý do bỏ hợp đồng đối chiếu.

Bộ kiểm thử tốt kiểm tra ba điều riêng:

- **Đúng định nghĩa:** measure, vai trò ngày, chính sách tỷ giá và dấu có đúng câu hỏi không?
- **Đúng tập:** khóa chứng từ, quyền, kỳ và snapshot có đưa đúng các dòng vào phép tính không?
- **Đúng phép tính:** từng dòng, tổng nhóm và tổng cuối có đúng thứ tự quy đổi/làm tròn không?

Các mã dòng, lịch `EDU_CAL`/`EDU_APR`, loại tỷ giá thử và số liệu dưới đây là dữ liệu học tập tự thiết kế. Không phải mã cấu hình chuẩn có sẵn trên mọi hệ thống SAP. Không cần tạo chứng từ kế toán thật hoặc sửa tỷ giá production để làm các ca lỗi.

### 1.1. Không biến bài kiểm thử báo cáo thành thay đổi nghiệp vụ

Đổi chính sách báo cáo từ tỷ giá theo ngày ghi sổ sang ngày cố định là một biến thể measure, không tự sửa số đã ghi nhận trong chứng từ. Tương tự, một dòng được nhận vào kho ngày 04/01 vẫn có thể thuộc kỳ nguồn tháng 12; đổi thời điểm tải không tự đổi kỳ tài chính của nó.

Số âm trong bài là `SignedAmount` đã được hợp đồng nguồn xác nhận. Trong triển khai thực tế, cần xác định dấu từ chính measure/dịch vụ và quy ước của đối tượng nghiệp vụ. Không lấy quy tắc của một trường đã có dấu rồi nhân thêm debit/credit indicator, cũng không coi mọi số âm là lỗi cần sửa.

## 2. Khóa hợp đồng trước khi lập ca

Hợp đồng `TEST-CONTRACT-V1` cho baseline của bài:

| Thành phần | Giá trị đã chốt | Điều không được tự thay |
|---|---|---|
| Câu hỏi | Giá trị thuần của tám dòng học tập, quy đổi EUR | Không nhận đây là số dư tài khoản hay lợi nhuận hợp nhất |
| Measure đầu vào | `SignedAmount` theo tiền chứng từ, có dấu | Không thay bằng amount company/group chỉ vì tổng gần hơn |
| Cấp hạt | Một dòng chứng từ | Không join text hoặc tỷ giá làm nhân dòng |
| Khóa | SourceSystem + Ledger + CompanyCode + FiscalYear + AccountingDocument + LineItem | Không chỉ dùng nhãn D01 hoặc số chứng từ |
| Snapshot chứng từ | `DOC-S0`, chốt 2027-01-03T10:00:00Z, tám dòng | Không lẫn dòng chỉ có tại DOC-S1 |
| Phạm vi | VN01 và DE01; tất cả dòng trong fixture, gồm kỳ đặc biệt | Bộ lọc năm/kỳ trong từng ca phải ghi riêng |
| Tiền đích | EUR | Không cộng số USD chưa quy đổi vào EUR |
| Chính sách P | M, ngày tỷ giá = PostingDate từng dòng, bộ FX-V1 | Không đổi sang ngày tải hay ngày chạy |
| Ngày hiệu lực | Lấy bản hợp lệ tại ngày yêu cầu; không dùng tỷ giá tương lai | Không nối chỉ theo cặp tiền |
| Dấu | Bảo toàn dấu của SignedAmount | Không ABS hoặc đảo dấu lần hai |
| Làm tròn | Theo dòng, hai chữ số thập phân EUR, điểm giữa ra xa 0 | Không chỉ làm tròn tổng cuối rồi gọi cùng measure |
| Tổng hợp | SUM các dòng EUR hợp lệ sau làm tròn | Có dòng lỗi thì không chứng nhận tổng đầy đủ |
| Danh tính thử | U_ALL được phép đọc hai công ty | Không lấy tài khoản đặc quyền để che sai quyền runtime |
| Phát hành | Run lưu đủ DOC/FX/contract và kết quả cổng kiểm tra | Không ghi đè bằng chứng của run cũ |

Ngày chốt được ghi UTC để định danh snapshot. Đây không phải yêu cầu mọi lịch tài chính đều tính bằng UTC. `PostingDate` là ngày nghiệp vụ nguồn đã xác định; không đổi nó theo timezone trình duyệt như một timestamp.

### 2.1. Khóa, nhãn và hạt không giống nhau

D01–D08 là nhãn ngắn để học và tính tay. Khi thu bằng chứng, cần khóa đầy đủ. Ví dụ minh họa:

```text
D01 = (EDU_S4, 0L, VN01, 2026, 0000001001, 000001)
D03 = (EDU_S4, 0L, VN01, 2027, 0000001003, 000001)
D06 = (EDU_S4, 0L, DE01, 2026, 0000002002, 000001)
```

`FiscalYear` trong khóa là năm của chứng từ nguồn, không đổi vì người dùng chọn năm lịch trên story. Các số có 0 đầu là định danh dạng chuỗi. Không chuyển số chứng từ sang số nguyên trong bước làm sạch rồi so nhãn mất 0.

Để tái tạo đủ khóa của fixture, mọi dòng dùng `SourceSystem=EDU_S4`, `Ledger=0L`, `LineItem=000001`; CompanyCode và FiscalYear lấy đúng bảng chứng từ. AccountingDocument của D01/D02/D03/D04/D05/D06/D07/D08 lần lượt là `0000001001`/`0000001002`/`0000001003`/`0000001004`/`0000002001`/`0000002002`/`0000001007`/`0000001008`. X01 dùng `0000001011`; Z01 chỉ xuất hiện trong ca SG06, dùng VN01, năm 2026, kỳ 12 và số `0000001099`. Mỗi ca mới phải reset fixture, không nhập các dòng bổ sung độc lập vào baseline.

Một khóa duy nhất không chứng minh dữ liệu đủ. Phải giữ cả danh sách khóa kỳ vọng, count nguồn, count sau join, count quy đổi thành công và count ngoại lệ.

### 2.2. Tách tham số, bộ lọc và quyền

- **Tham số:** chọn tiền đích hoặc ngày tỷ giá cố định cho một biến thể đã định nghĩa.
- **Bộ lọc:** chọn CompanyCode, FiscalYear, FiscalPeriod hoặc PostingDate.
- **Quyền:** giới hạn những dòng danh tính runtime được phép đọc, kể cả truy cập trực tiếp hoặc export.

Xóa bộ lọc công ty không đồng nghĩa được đọc công ty ngoài quyền. Khi hai danh tính có phạm vi khác nhau, so tổng khác nhau là bình thường; nghiệm thu bằng tập chứng từ phù hợp từng quyền, không ép hai tổng bằng nhau.

## 3. Bộ dữ liệu tự chứa để tính số kỳ vọng

### 3.1. Tám dòng chứng từ của DOC-S0

Dấu chấm trong cột số của bảng là dấu thập phân. Trong diễn giải tiếng Việt, `1780.00 EUR` tương ứng 1.780,00 EUR. Không dùng một chuỗi đã định dạng ở giao diện làm đầu vào tính lại.

| ID | Công ty | PostingDate | Lịch nguồn | FiscalYear | FiscalPeriod | SignedAmount | Currency |
|---|---|---|---|---:|---:|---:|---|
| D01 | VN01 | 2026-12-31 | EDU_CAL | 2026 | 12 | 1000.00 | USD |
| D02 | VN01 | 2026-12-31 | EDU_CAL | 2026 | 12 | -200.00 | USD |
| D03 | VN01 | 2027-01-01 | EDU_CAL | 2027 | 01 | 500.00 | USD |
| D04 | VN01 | 2026-12-31 | EDU_CAL | 2026 | 13 | 300.00 | EUR |
| D05 | DE01 | 2026-12-31 | EDU_APR | 2026 | 09 | 400.00 | EUR |
| D06 | DE01 | 2027-01-01 | EDU_APR | 2026 | 10 | -100.00 | EUR |
| D07 | VN01 | 2026-12-31 | EDU_CAL | 2026 | 12 | 150.00 | USD |
| D08 | VN01 | 2026-12-31 | EDU_CAL | 2026 | 12 | -150.00 | USD |

Các dòng đều có trạng thái hợp lệ của fixture. D07/D08 là cặp có dấu trái nhau và cùng số tiền, phải giữ đủ hai dòng theo định nghĩa này. Không tự suy rằng được xóa cả hai vì tổng bằng 0. Quan hệ nghiệp vụ hủy/đảo thật cần nguồn xác nhận; tổng triệt tiêu một mình không chứng minh quan hệ đó.

D04 được nguồn gán kỳ đặc biệt 13 trong phạm vi cấu hình học tập. Không suy ra “tháng 13” từ ngày. Trong FI, việc dùng kỳ đặc biệt phụ thuộc fiscal year variant và quy tắc ghi nhận; nguồn SAP nêu posting date phải nằm trong kỳ thông thường cuối cùng khi ghi vào kỳ đặc biệt. Bài giữ thông tin kỳ nguồn để kiểm thử báo cáo, không hướng dẫn mở kỳ hay sửa chứng từ thật.

### 3.2. Lịch tài chính học tập

`EDU_CAL` có năm tài chính trùng năm lịch, 12 kỳ thông thường và cho phép kỳ đặc biệt 13 ở cuối năm. `EDU_APR` dùng nhãn năm bắt đầu: năm tài chính 2026 bắt đầu 01/04/2026 và kết thúc 31/03/2027.

Hai lịch cùng namespace `EDU_S4` và ledger `0L` ở đây chỉ là fixture hợp nhất để thử logic báo cáo, không khẳng định có thể cấu hình hai fiscal year variant khác nhau cho các công ty trong cùng leading ledger của mọi edition SAP. Khi thay bằng hệ thống thật, ghi rõ edition, release, ledger và ràng buộc variant của từng nguồn; nếu dữ liệu đến từ nhiều hệ thống, giữ SourceSystem thật trong khóa. Không đổi khóa giữa hai ca để che một cấu hình nguồn chưa được xác minh.

| Lịch | Ngày hoặc khoảng cần thử | Năm/kỳ thông thường kỳ vọng |
|---|---|---|
| EDU_CAL | 2026-12-31 | 2026/12, trừ dòng nguồn được ghi riêng vào kỳ đặc biệt |
| EDU_CAL | 2027-01-01 | 2027/01 |
| EDU_APR | 2026-12-01 đến 2026-12-31 | 2026/09 |
| EDU_APR | 2027-01-01 đến 2027-01-31 | 2026/10 |
| EDU_APR | 2027-03-31 | 2026/12 |
| EDU_APR | 2027-04-01 | 2027/01 |

Một phép `YEAR(PostingDate)` không trả năm tài chính đúng cho D06. Một phép `MONTH(PostingDate)` không trả kỳ tài chính đúng cho D05/D06. Tách rõ hai dimension nếu người dùng cần cả năm lịch lẫn năm tài chính.

Bảng ngày cuối tháng 3/đầu tháng 4 là ca ánh xạ lịch độc lập, chưa có thêm dòng tiền trong DOC-S0. Không tự cộng các ca ngày này vào tổng tám dòng.

### 3.3. Bộ tỷ giá FX-V1

Các tỷ giá dưới đây là **hệ số nhân đã chuẩn hóa cho bài học**, không phải giá trị raw TCURR để chép thẳng vào công thức. Các yếu tố như direct/indirect quotation, hệ số nguồn/đích và decimal handling phải được xử lý đúng nếu kiểm tra dữ liệu SAP thật.

| Loại | Tiền nguồn | Tiền đích | Có hiệu lực từ | Hệ số nhân |
|---|---|---|---|---:|
| M | USD | EUR | 2026-12-01 | 0.90 |
| M | USD | EUR | 2027-01-01 | 0.92 |
| B | USD | EUR | 2026-12-01 | 0.88 |
| B | USD | EUR | 2027-01-01 | 0.89 |

Trong fixture này, EUR → EUR là nhánh `IDENTITY`: giá trị và dấu giữ nguyên, hệ số 1; không cần tra rate USD/EUR. M và B chỉ là hai chính sách thử được xác định ở bảng, không áp nghĩa nghiệp vụ cố định của mã B cho mọi khách hàng.

Với ngày trước 01/12/2026, fixture không có tỷ giá USD/EUR hợp lệ. Ngày 31/12/2026 không được lấy trước bản 01/01/2027. Không tìm “gần ngày nhất” bất kể quá khứ hay tương lai.

### 3.4. Kết quả từng dòng theo chính sách P

```text
ConvertedEUR(line) = round_2_away_from_zero(
    SignedAmount(line) × normalized_rate(M, Currency, EUR, PostingDate, FX-V1)
)
```

| ID | Phép tính | ConvertedEUR |
|---|---|---:|
| D01 | 1000 × 0.90 | 900.00 |
| D02 | -200 × 0.90 | -180.00 |
| D03 | 500 × 0.92 | 460.00 |
| D04 | 300 × 1 | 300.00 |
| D05 | 400 × 1 | 400.00 |
| D06 | -100 × 1 | -100.00 |
| D07 | 150 × 0.90 | 135.00 |
| D08 | -150 × 0.90 | -135.00 |

Tổng chuẩn:

```text
Dương = 900 + 460 + 300 + 400 + 135 = 2195.00 EUR
Âm    = -180 - 100 - 135            = -415.00 EUR
Thuần = 2195 - 415                  = 1780.00 EUR
Count = 8; distinct full keys = 8; converted/identity = 8; errors = 0
VN01  = 1480.00 EUR; DE01 = 300.00 EUR
```

Những tổng phụ này không phải phép cộng thêm vào tổng cuối. Chúng là các góc đối chiếu trên cùng tám dòng. Khi report chỉ hiện thuần 1780, vẫn phải có bằng chứng count, tập khóa và hai phần dương/âm để phát hiện lỗi bù trừ.

## 4. Thiết kế ca độc lập theo từng trục thay đổi

Mỗi ca ở mục này bắt đầu lại từ DOC-S0/FX-V1/TEST-CONTRACT-V1, trừ khi dòng ca nói rõ dữ kiện bổ sung. Không dùng kết quả ca trước làm đầu vào ngầm của ca sau.

### 4.1. Đổi tỷ giá hoặc ngày quy đổi

| Mã | Thay đổi duy nhất | Kết quả kỳ vọng | Chứng cứ phải giữ |
|---|---|---:|---|
| FX01 | Không thay gì, chạy P | 1780.00 EUR | Tám khóa, số từng dòng, 8/8 thành công |
| FX02 | Giữ M/FX-V1, dùng ngày cố định 2027-01-01 cho mọi dòng | 1796.00 EUR | Dòng tháng 12 USD dùng 0.92; D03 vẫn 0.92 |
| FX03 | Giữ ngày từng dòng/FX-V1, đổi M sang B | 1749.00 EUR | Hai rate 0.88/0.89 và loại B được ghi rõ |
| FX04 | Giữ P, dùng FX-V2 có M tháng 12 = 0.91 và tháng 1 = 0.93 | 1793.00 EUR | DOC-S0 không đổi; bản tỷ giá đã đổi |
| FX05 | Chỉ kiểm lookup tại 2026-12-31 và 2027-01-01 | 0.90 rồi 0.92 | Đúng rate tại hai biên, không dùng ngày chạy |
| FX06 | Ca lookup USD/EUR ngày 2026-11-30 | Thiếu rate | Không dùng tương lai 01/12 hoặc tự gán 1 |

Tính tay FX02:

```text
USD ròng tháng 12 = 1000 - 200 + 150 - 150 = 800 USD
Ảnh hưởng đổi ngày tỷ giá = 800 × (0.92 - 0.90) = +16 EUR
FX02 = 1780 + 16 = 1796 EUR
```

FX03 có delta `800 × (0.88 - 0.90) + 500 × (0.89 - 0.92) = -31 EUR`; tổng là 1749 EUR. FX04 tăng 0.01 cho toàn bộ 1300 USD ròng nên tăng 13 EUR. Không cộng ba delta thành một “tác động tỷ giá” chung, vì đây là ba ca độc lập.

Với `FIXED_DATE` và `BY_POSTING_DATE`, giữ tên measure hoặc nhãn chính sách riêng. Chênh lệch 16 EUR không tự chứng minh lợi nhuận/lỗ tỷ giá đã hạch toán. Bài chỉ so hai căn cứ quy đổi quản trị trên cùng fixture.

### 4.2. Đổi kỳ và chiều thời gian

| Mã | Bộ lọc hoặc phép nhóm | Tập dòng kỳ vọng | Tổng EUR theo P |
|---|---|---|---:|
| PE01 | FiscalYear nguồn = 2026, gồm kỳ đặc biệt | D01,D02,D04,D05,D06,D07,D08 | 1320.00 |
| PE02 | FiscalYear nguồn = 2027 | D03 | 460.00 |
| PE03 | Năm lịch PostingDate = 2026 | D01,D02,D04,D05,D07,D08 | 1420.00 |
| PE04 | Năm lịch PostingDate = 2027 | D03,D06 | 360.00 |
| PE05 | FiscalYear = 2026, chỉ kỳ thông thường | D01,D02,D05,D06,D07,D08 | 1020.00 |
| PE06 | FiscalYear = 2026, chỉ kỳ đặc biệt 13 | D04 | 300.00 |
| PE07 | VN01, FiscalYear = 2026, kỳ 12 | D01,D02,D07,D08 | 720.00 |
| PE08 | DE01, FiscalYear = 2026, kỳ 10 | D06 | -100.00 |

Đối chiếu phân hoạch: `1320 + 460 = 1780`, `1420 + 360 = 1780`, `1020 + 300 = 1320`. Những đẳng thức này chứng minh cách chia đã cộng khớp, nhưng chưa đủ để kết luận dùng đúng dimension. Cần xem D06 có ở năm tài chính 2026 và năm lịch 2027 như hợp đồng không.

Ca biên lịch độc lập `PE09`: đầu vào DE01/EDU_APR, ngày 31/03/2027 phải ra 2026/12, ngày 01/04/2027 phải ra 2027/01. Không tạo ra một dòng tiền mới khi chỉ thử hàm ánh xạ ngày. Nếu hệ thống thật dùng nhãn năm kết thúc thay vì năm bắt đầu, phải sửa hợp đồng và oracle tương ứng; không áp nhãn của fixture cho mọi fiscal year variant.

Không tự suy kỳ đặc biệt từ PostingDate. Nếu bước ETL tái tạo kỳ bằng tháng, D04 sẽ rơi về kỳ 12, làm PE06 rỗng dù tổng toàn năm vẫn 1320. Đây là lỗi mất ngữ nghĩa, không phải một cách phân nhóm tương đương.

### 4.3. Số âm, số 0 và triệt tiêu

| Mã | Tình huống độc lập | Kết quả hoặc điều kiện kỳ vọng |
|---|---|---|
| SG01 | Giữ dấu gốc | Tổng 1780; phần âm -415; ba dòng âm |
| SG02 | Cố tình áp ABS cho tất cả dòng EUR | Tổng sai 2610; delta +830; phát hiện FAIL |
| SG03 | Cố tình loại D07 và D08 | Tổng vẫn 1780 nhưng 6 khóa thay vì 8; FAIL tính đầy đủ |
| SG04 | Cố tình loại riêng D08 | Tổng sai 1915; count 7; phần âm chỉ -280 |
| SG05 | Thử cặp D07/D08 riêng | 2 dòng, thuần 0, dương 135 và âm -135; không phải tập rỗng |
| SG06 | Fixture riêng thêm Z01 SignedAmount = 0 USD ngày 31/12, khóa mới hợp lệ | 9 dòng, tổng vẫn 1780, Z01 là 0 hợp lệ |
| SG07 | Fixture riêng D02 thiếu amount thay vì -200 | Một dòng lỗi; không công bố 1960 là tổng đầy đủ |
| SG08 | Giữ D02 = -200 nhưng đánh dấu điều chỉnh đã có dấu; mapper lại đảo dấu | Sai hợp đồng; phát hiện D02 trở thành +180 thay vì -180 |

SG02: tổng trị tuyệt đối bằng `2195 + 415 = 2610`. Delta so thuần là 830, gấp hai độ lớn phần âm. SG03 cho thấy một kiểm tra chỉ so tổng không phát hiện mất cặp triệt tiêu. Không dùng quy tắc “dòng có giá trị 0 không cần truy vết” để loại Z01 nếu hợp đồng nguồn yêu cầu đủ chứng từ.

Với chỉ tiêu tỷ lệ, phải xác định riêng ý nghĩa khi mẫu số âm hoặc bằng 0. Ví dụ so VN01 kỳ thông thường 12/2026 với 01/2027: mức trước 720, mức sau 460; thay đổi `(460 - 720) / 720 = -36.111111…%`. Không gọi -36,11% là số âm cần chuyển thành tăng trưởng dương.

Ca mẫu số 0 là fixture riêng, không tái dùng giá trị vừa tính: nếu kỳ trước có đúng D07/D08, thuần trước bằng 0 và kỳ sau là 460, không có tỷ lệ tăng trưởng hữu hạn theo công thức trên. Hiện “không xác định theo căn cứ này” cùng chênh tuyệt đối +460, không thay mẫu số bằng 1 hoặc hiển thị +460%.

### 4.4. Thiếu tỷ giá, nhân dòng và phạm vi quyền

**ER01 — thiếu một bản tỷ giá.** Giữ tám dòng, nhưng bỏ rate M/USD/EUR hiệu lực 01/01/2027 ở một bản tỷ giá thử riêng. D03 có ngày tháng 1 vẫn có rate tháng 12 nếu chính sách lookup cho phép kế thừa bản cũ! Vì vậy, chỉ xóa hàng tháng 1 chưa đủ thiết kế ca “không có rate”. Để tạo lỗi chắc chắn trong fixture này, bỏ toàn bộ rate M/USD/EUR khỏi bản thử, không đổi dữ liệu chứng từ.

Kết quả ER01: năm dòng USD D01/D02/D03/D07/D08 lỗi; ba dòng EUR identity thành công, tổng phần thành công `300 + 400 - 100 = 600 EUR`; count nguồn 8, thành công 3, lỗi 5. 600 không phải tổng đầy đủ. Nếu engine cấu hình fail-query thì kỳ vọng truy vấn báo lỗi; không giả nhận một subtotal mà engine không trả.

**ER02 — nhân bản rate.** Tạo hai hàng ứng viên cùng loại/cặp tiền/ngày hiệu lực trong bảng thử. Không cho phép join làm tăng count vượt tám dòng rồi SUM. Cổng uniqueness của bảng tỷ giá phải fail hoặc có cơ chế chọn bản được hợp đồng quy định, không tùy tiện `DISTINCT` để làm count trở về 8.

**AU01 — đúng phạm vi danh tính.** U_VN chỉ được VN01: D01/D02/D03/D04/D07/D08, sáu khóa, tổng 1480 EUR. U_DE chỉ được DE01: D05/D06, hai khóa, tổng 300 EUR. U_ALL có tám khóa, 1780 EUR. Kiểm tra cả query, drill-down và export. Không mặc định cho U_VN thấy tổng 1780 trong khi giấu chi tiết DE01; nếu có chính sách công bố tổng rộng hơn thì phải thiết kế/phê duyệt riêng, không thêm như một thủ thuật sửa chênh lệch.

## 5. Ca kết hợp và chứng từ ghi nhận muộn

Sau khi ca độc lập qua được, mới chạy ca kết hợp. Mục tiêu không phải giảm số ca bằng cách thay mọi thứ cùng lúc, mà kiểm tra hợp đồng có còn nhất quán khi nhiều chiều cùng thay đổi.

### 5.1. DOC-S1 bổ sung đúng một dòng

Tại nguồn kiểm thử được phép, X01 được ghi nhận ngày 04/01/2027 trước snapshot DOC-S1; PostingDate vẫn 31/12/2026, FiscalYear 2026, kỳ 12 của VN01. Đây là dữ liệu giả lập minh họa điều kiện một chứng từ đến sau mốc chốt, không phải khẳng định hệ thống production đang cho phép ghi vào kỳ đã đóng.

| ID | Công ty | PostingDate | FiscalYear/Period | SignedAmount | Currency | Có tại S0 | Có tại S1 |
|---|---|---|---|---:|---|---|---|
| X01 | VN01 | 2026-12-31 | 2026/12 | 80.00 | USD | Không | Có |

DOC-S1 chốt 2027-01-04T10:00:00Z, gồm tám dòng cũ và X01 với khóa mới. Tỷ giá P vẫn tra theo PostingDate, vì thế X01 đóng góp `80 × 0.90 = 72 EUR`, không phải 73.60 theo ngày ghi nhận 04/01.

```text
DOC-S0 + P = 1780.00 EUR, 8 khóa
DOC-S1 + P = 1852.00 EUR, 9 khóa
Cầu nối    =   72.00 EUR, khóa thêm duy nhất X01
```

Năm tài chính nguồn 2026 tại DOC-S1 tăng từ 1320 lên 1392 EUR. Năm 2027 vẫn 460. Không chuyển X01 sang năm/kỳ 2027/01 chỉ vì chạy tải tháng 1. Nếu nghiệp vụ thật cần một báo cáo “theo thời điểm ghi nhận”, đó là dimension/measure khác được đặt tên rõ.

Chạy lại DOC-S1 không được tạo lần thứ hai X01: vẫn 9 khóa và 1852. Một dòng đã tồn tại mà được cập nhật phải theo cơ chế cập nhật nguồn được hỗ trợ; không mặc định mọi record đến đều là phát sinh cộng thêm.

### 5.2. Tương tác khiến hai delta độc lập không cộng thẳng được

Ca `CB01` dùng cả DOC-S1 và tỷ giá cố định 01/01/2027. Kết quả là:

```text
Tám dòng cũ theo ngày cố định = 1796.00 EUR
X01 theo cùng ngày cố định    =   73.60 EUR
CB01                         = 1869.60 EUR, 9 khóa
```

Nếu lấy delta độc lập FX02 = +16 và delta dữ liệu = +72 rồi cộng vào 1780, chỉ được 1868. Còn thiếu 1.60 EUR do X01 mới cũng chịu thay đổi tỷ giá: `80 × (0.92 - 0.90) = 1.60`.

Hai cầu nối đúng, nhưng có thứ tự khác nhau:

| Đường giải thích | Bước 1 | Bước 2 | Kết quả |
|---|---:|---:|---:|
| Đổi chính sách trước, thêm dòng sau | 1780 + 16 = 1796 | 1796 + 73.60 | 1869.60 |
| Thêm dòng trước, đổi chính sách sau | 1780 + 72 = 1852 | 1852 + 17.60 | 1869.60 |

Không gọi 1.60 là lỗi làm tròn hoặc tự bù một dòng chênh lệch. Đây là tương tác có căn cứ trên cùng X01. Khi trình bày bridge cho người dùng, ghi rõ thứ tự, dữ liệu và rate của từng bước để tránh vừa tính tương tác hai lần vừa gắn nhãn sai nguyên nhân.

### 5.3. Ghép kỳ với dấu

Ca `CB02` chọn DE01/FiscalYear 2026/kỳ 10 theo DOC-S0: chỉ D06, kết quả -100 EUR. Nếu dùng `MONTH(PostingDate)=10`, sẽ không có dòng; nếu đổi ABS sẽ thành +100. Một ca kiểm tra cả tập `{D06}` và giá trị -100 phân biệt được hai lỗi này.

Ca `CB03` chọn VN01/FiscalYear 2026/period 12 tại DOC-S1: tập D01,D02,D07,D08,X01, tổng 792 EUR. Bỏ cặp D07/D08 vẫn cho 792 nhưng chỉ ba khóa. Hệ thống phải fail cổng tập khóa dù vượt qua cổng tổng.

Các ca CB01–CB03 bắt đầu theo dữ kiện nêu riêng. Không đem kết quả CB01 dùng tỷ giá cố định vào CB03 vốn yêu cầu chính sách P theo ngày từng dòng.

## 6. Quy trình thực hiện trong chuỗi dữ liệu SAP

```mermaid
flowchart TD
    A["Chốt câu hỏi và contract"] --> B["Đóng băng DOC và FX"]
    B --> C["Tính oracle theo từng khóa"]
    C --> D["Kiểm nguồn và count"]
    D --> E["Thử tỷ giá độc lập"]
    E --> F["Thử lịch và kỳ đặc biệt"]
    F --> G["Thử dấu và tập triệt tiêu"]
    G --> H["Thử ca kết hợp"]
    H --> I["Kiểm runtime quyền và export"]
    I --> J{"Đủ bằng chứng và không lỗi chặn?"}
    J -->|Có| K["Lưu kết luận có phạm vi"]
    J -->|Không| L["Giữ run lỗi và sửa nguyên nhân"]
    L --> C
```

### 6.1. Xây oracle độc lập với đường đang thử

Oracle là bảng kết quả mong đợi, được tính từ fixture và hợp đồng. Không xuất chính tổng trên dashboard rồi dùng làm expected của dashboard đó. Với dữ liệu nhỏ ở bài này, tính tay hoặc một bảng tính kiểm soát được đủ để lập oracle. Khi tự động hóa, dùng số thập phân có precision/scale được xác định; không để binary floating point gây nhiễu ca sát cent.

Một thuật toán mô tả logic, không phải chương trình gọi API hay truy vấn SAP có thể chạy nguyên trạng:

```text
for case in selected_cases:
    reset DOC_version, FX_version, contract, identity, filters
    expected_keys = oracle_keys(case)
    rows = read_fixture_for_case(case)
    check unique(full_business_key)
    for row in rows:
        check required_amount_currency_date_and_period(row)
        rate = resolve_rate_or_identity(row, case)
        if rate is invalid:
            append allowed_error_evidence(row.key)
        else:
            converted[row.key] = round_at_contract_grain(row.amount * rate)
    compare actual_keys with expected_keys
    compare actual_per_key_values with oracle_values
    compare counts, positive_sum, negative_sum, subtotals
    certify_complete_total only if all required gates pass
```

Trường hợp rate bị thiếu không nhất thiết runtime trả một bảng cùng cột lỗi như pseudocode. Phải khớp với error-handling thực tế đã chọn: dừng truy vấn hoặc đưa NULL/lỗi để kiểm soát. Điều không thay đổi là không công bố một tổng đầy đủ bằng cách âm thầm bỏ dòng lỗi.

### 6.2. Gắn ca vào đúng tầng

| Tầng | Cần kiểm chứng | Ví dụ bằng chứng |
|---|---|---|
| Chứng từ/nguồn được phép dùng | Amount nào đã có dấu; currency reference; khóa; fiscal year/period; snapshot | Các dòng D01–D08 đã được xác minh quyền |
| CDS hoặc dịch vụ analytical | Tham số ngày/loại tỷ giá, ngữ nghĩa amount–currency, phép tổng hợp | Request/tham số và kết quả dòng/tổng tương đương |
| Trích xuất/mô hình dữ liệu | Không nhân/mất khóa; giữ ngày và kỳ; cập nhật DOC-S1 đúng | Count, distinct keys, lỗi join, run/phiên dữ liệu |
| Datasphere/BW/4HANA | Tầng chịu trách nhiệm quy đổi, ngữ nghĩa lịch và tổng hợp | Measure gốc và measure quy đổi có căn cứ riêng |
| SAC | Bộ lọc hiệu lực, tiền đích, ngày quy đổi, nhãn và export | Số gốc trước định dạng, model/story đúng phiên |

SAP CDS có các tham số tỷ giá/ngày và lựa chọn xử lý lỗi; phải đọc tài liệu đúng release và loại CDS. Không mặc định ví dụ `CURRENCY_CONVERSION` nào cũng có hành vi decimal handling giống mọi nguồn.

Trong SAC, conversion table có các chiều liên quan như tiền nguồn/đích, ngày và rate type; rate type phải phù hợp với measure/account đang sử dụng. Nếu dùng live Datasphere model, khả năng chuyển đổi phụ thuộc mô hình và tuyến tiêu thụ. Tài liệu về chuyển đổi với ngày cố định/hiện tại không có nghĩa mọi story đều hỗ trợ cùng bộ lựa chọn.

Chọn một tầng chịu trách nhiệm cho measure báo cáo. Nếu upstream đã tính EUR theo P, không để downstream lấy nhãn tiền gốc USD rồi quy đổi thêm lần nữa. Thử FX01 ở từng điểm bàn giao để tìm tầng đầu tiên khác oracle, thay vì sửa giao diện cho giống tổng chuẩn.

### 6.3. Ghi kết quả quan sát, không chép PASS dự kiến

Mỗi lần chạy lưu tối thiểu:

```text
CaseId; ContractVersion; DOCVersion; FXVersion; RunId
User/authorized scope; Source/Model/Query identity
Effective filters; conversion policy; target currency
Expected keys/count/positive/negative/net/subtotals
Observed keys/count/positive/negative/net/subtotals
Errors; evidence reference; decision; owner; retest linkage
```

Không đưa mật khẩu, token hoặc dữ liệu ngoài quyền vào evidence. Tập khóa chứng từ cũng có thể là dữ liệu hạn chế. Lưu ở nơi nhóm nghiệm thu được phép đọc và dùng dữ liệu giả lập khi chia sẻ rộng.

Quyết định có ba dạng dễ hiểu:

- **PASS:** điều kiện, tập dòng, phép tính và hành vi ngoại lệ đều đúng phạm vi ca.
- **FAIL:** đã chạy và có quan sát trái kỳ vọng, nêu được khóa hoặc tham số sai.
- **BLOCKED:** thiếu hệ thống, quyền thử, fixture hoặc khả năng chụp snapshot nên chưa quan sát được. Không tính lỗi kết nối là ca từ chối quyền đạt.

## 7. Ví dụ hoàn chỉnh: hồ sơ nghiệm thu một thay đổi báo cáo

### 7.1. Yêu cầu và sản phẩm bàn giao

Nhóm báo cáo cần cho người dùng chọn giữa “EUR theo ngày ghi sổ” và “EUR theo ngày cố định 01/01/2027”, vẫn phân tích bằng năm/kỳ tài chính nguồn. Báo cáo phải giải thích chênh lệch khi bổ sung chứng từ sau mốc DOC-S0, không mất dòng âm hoặc kỳ đặc biệt.

Sản phẩm bàn giao `ACCEPTANCE-PACK-V1` gồm: hợp đồng mục 2, tám dòng DOC-S0, X01/DOC-S1, bảng FX-V1 và FX-V2, oracle từng dòng, ma trận ca, kết quả runtime đúng quyền và kết luận phạm vi. Nhãn ID của gói là ví dụ tài liệu, không phải tuyên bố đã tạo artifact ngoài bài.

Bốn quyết định thiết kế và lý do:

1. **Tách measure P và FIXED_DATE:** hai câu hỏi có hai kết quả hợp lệ, tránh ghi đè số quy đổi cũ rồi coi chênh là lỗi.
2. **Giữ fiscal year/period nguồn cùng PostingDate:** D04 và D06 sẽ mất nghĩa nếu chỉ giữ tháng lịch; hỗ trợ kiểm tra chéo mà không xóa thông tin gốc.
3. **Đối chiếu per-key và phần dương/âm:** D07/D08 triệt tiêu nên tổng không phát hiện mất dòng; kiểm dấu ngăn ABS làm đẹp số.
4. **Version hóa DOC và FX cùng bridge có thứ tự:** thêm X01 và đổi ngày tỷ giá có tương tác 1.60; giữ phiên bản giúp giải thích thay vì điều chỉnh tùy ý.

### 7.2. Cổng nghiệm thu đầu-cuối

Quan sát trong bảng dưới là **giả lập minh họa cách kết luận**. Người triển khai phải thay bằng quan sát thực tế, không dùng bảng như bằng chứng đã chạy SAP.

| Cổng | Given — điều kiện | When — thao tác | Then — kết quả bắt buộc | Quan sát giả lập và kết luận |
|---|---|---|---|---|
| G1 | U_ALL, S0/V1, P | Mở query và chi tiết | 8 khóa; 2195/-415/1780 EUR | Trả đúng, PASS cổng baseline |
| G2 | Cùng dữ liệu và quyền | Chọn FIXED_DATE 01/01/2027 | 1796 EUR, vẫn 8 khóa | Đúng dòng USD tháng 12 dùng 0.92, PASS |
| G3 | Cùng S0/V1/P | Lọc FiscalYear nguồn 2026 | 7 khóa, 1320 EUR, gồm D06/D04 | Report cũ trả 1420 và thiếu D06: FAIL, sửa dimension rồi thử lại |
| G4 | S0/V1/P | Kiểm cặp triệt tiêu và dòng âm | D07/D08 đều còn, D06 = -100 | Tổng khớp nhưng mất D07/D08: FAIL cổng đầy đủ |
| G5 | S1/V1, FIXED_DATE | Làm mới và xem bridge | 9 khóa, 1869.60; cầu nối 16 rồi 73.60 | Đúng, PASS phần dữ liệu mới/chính sách |
| G6 | Bản rate lỗi ER01, cấu hình fail-query | Đọc phản hồi và kiểm việc chặn công bố | Oracle xác định 5 dòng USD không quy đổi được; runtime phải báo lỗi, không công bố 600 như tổng đầy đủ | Query báo lỗi và không xuất bản số mới: PASS hành vi ngoại lệ; count 3/5 và subtotal 600 là oracle, không nhận đã đọc chúng từ query bị dừng |
| G7 | U_VN chỉ có VN01 | Mở trực tiếp và export | Chỉ 6 khóa của S0, 1480 EUR | Không có DE01 qua cả hai đường, PASS |

G3/G4 phải giữ bằng chứng FAIL ban đầu và run retest mới. Không sửa trực tiếp expected thành 1420 hoặc 6 khóa để làm bộ test xanh. Phiếu retest minh họa đã điền:

| Retest | Thay đổi cần kiểm lại | Expected không đổi | Quan sát giả lập sau sửa và quyết định |
|---|---|---|---|
| G3-R, nối về G3 | Đổi dimension lọc về FiscalYear nguồn, giữ S0/V1/P/U_ALL | 7 khóa D01,D02,D04,D05,D06,D07,D08; 1320 EUR | Trả đủ 7 khóa, D06 = -100 và D04 vẫn kỳ 13; 1320 EUR: PASS đúng phạm vi G3 |
| G4-R, nối về G4 | Bỏ bước lọc loại cặp triệt tiêu, giữ S0/V1/P/U_ALL | 8 khóa; dương 2195, âm -415, thuần 1780 EUR | D07 = +135 và D08 = -135 đều tồn tại, D06 = -100; 8 khóa và đủ ba tổng: PASS cổng tập/dấu |

Một ca ngoại lệ PASS có nghĩa hệ thống xử lý đúng điều kiện lỗi, không nghĩa dữ liệu lỗi đã đủ chuẩn công bố KPI chính thức. Nếu ER01 dùng chế độ trả NULL theo dòng thay vì fail-query, lập ca có cấu hình riêng và quan sát 8 nguồn/3 thành công/5 lỗi; không chép các count ấy thành kết quả runtime của truy vấn đã dừng.

### 7.3. Kết luận bàn giao có phạm vi

Sau khi các cổng còn lại đạt và hai retest G3-R/G4-R xác nhận sửa đúng, mẫu kết luận là: bộ fixture và phiên bản query được nêu đã bảo toàn căn cứ quy đổi, năm/kỳ nguồn, dấu và quyền trong phạm vi các ca đã quan sát. Chưa thể từ đó kết luận mọi lịch tài chính, mọi currency hoặc mọi model SAC đều được chứng nhận.

Nếu release phải chờ quyền thử U_VN hoặc snapshot thật, ghi phần đó BLOCKED. Không nhận kết quả tính tay là runtime SAP. Dữ liệu mẫu chứng minh oracle; phép thử trên hệ thống thật chứng minh triển khai tuân oracle.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả hoặc nguyên nhân bị che | Cách sửa có thể kiểm chứng |
|---|---|---|
| Thay tỷ giá, kỳ và dấu trong cùng ca đầu tiên | Không cô lập được nguyên nhân | Chạy FX/PE/SG độc lập trước, sau đó CB với contract rõ |
| Expected lấy từ chính dashboard đang thử | Cả expected và actual cùng sai | Tính oracle từ fixture nguồn, giữ per-key và hợp đồng |
| So chỉ tổng thuần | Mất cặp D07/D08 vẫn qua | Kiểm khóa, count, tổng dương và tổng âm |
| Dùng ngày tải làm ngày tỷ giá | X01 sai thành 73.60 ở chính sách P | Dùng PostingDate theo hợp đồng; lưu rate resolved |
| Lọc YEAR(PostingDate) để giả lập FiscalYear | D06 rơi sai năm | Dùng dimension fiscal nguồn/lịch đã xác minh; thử biên riêng |
| Suy kỳ 13 thành tháng lịch 13 | D04 bị mất hoặc ép về kỳ 12 | Giữ kỳ nguồn và chính sách include/exclude special period |
| Lấy ABS hoặc đảo dấu thêm lần nữa | Thuần 1780 thành 2610 hoặc sai D02 | Xác nhận sign contract, kiểm ba dòng âm trước tổng hợp |
| Xóa rate tháng 1 rồi mặc định phải lỗi | Lookup hợp lệ vẫn dùng rate tháng 12 | Thiết kế fixture thiếu rate thật, ghi quy tắc hiệu lực |
| Cộng delta của ca độc lập vào ca ghép | Bỏ sót tương tác 1.60 | Viết bridge có thứ tự hoặc thêm interaction term rõ ràng |
| Gộp NULL vào 0, SUM bỏ qua lỗi | 600 được giả làm tổng đầy đủ | Đối chiếu source/success/error count; chặn chứng nhận |
| Dùng tài khoản rộng quyền để xác nhận mọi người dùng | Bỏ lọt lộ dữ liệu qua export | Thử danh tính runtime thực với expected riêng |
| Tăng tolerance để hết chênh | Che sai định nghĩa, ngày hoặc tập khóa | Giải thích từng delta; chỉ dùng dung sai được phê duyệt đúng mục đích |

## Bài thực hành

Mỗi bài độc lập, dùng dữ kiện đã nêu, trừ thay đổi ghi riêng. Không cộng kết quả bài trước vào bài sau.

### Bài 1 — Phát hiện mất dòng dù tổng vẫn khớp

DOC-S0 theo P trả tổng 1780 EUR nhưng chi tiết chỉ có D01–D06. Người thử kết luận PASS vì số trên tile giống oracle.

1. Kết luận đúng là gì? Nêu count và những khóa thiếu.
2. Vì sao tổng dương/tổng âm cũng hữu ích?
3. Viết một tiêu chí nghiệm thu có cả khóa và giá trị.

### Bài 2 — Đổi ngày tỷ giá, giữ dữ liệu

Dùng DOC-S0/FX-V1 và danh tính U_ALL. Đổi P sang ngày cố định 01/01/2027, không đổi bộ lọc.

1. Tính tổng EUR và delta so P.
2. Dòng nào tạo delta ròng? D07/D08 có được xóa khỏi bằng chứng không?
3. Chênh lệch này có đủ chứng minh một khoản lãi tỷ giá đã ghi sổ không?

### Bài 3 — Lịch tài chính và kỳ đặc biệt

Dùng DOC-S0/FX-V1/P. Một báo cáo chọn năm “2026” nhưng không ghi rõ dùng năm nào.

1. Tính tổng khi hiểu là FiscalYear nguồn 2026 và khi hiểu là năm lịch PostingDate 2026.
2. Giải thích chênh lệch bằng ID.
3. Nếu nghiệp vụ muốn loại kỳ đặc biệt khỏi FiscalYear 2026, tổng còn bao nhiêu? Có nên sửa D04 sang kỳ 12 không?

### Bài 4 — Ca ghép có tương tác

DOC-S1 thêm X01 = 80 USD, ngày ghi sổ 31/12/2026. Vẫn FX-V1. Báo cáo đổi sang ngày cố định 01/01/2027.

1. Tính tổng và count.
2. Chỉ ra lỗi của phép tính `1780 + 16 + 72`.
3. Viết hai bridge có thứ tự để đi từ baseline tới kết quả đúng.

### Bài 5 — Số âm, thiếu rate và quyền

Ba nhánh độc lập:

- A: DOC-S0/P bị áp ABS toàn bộ các dòng EUR.
- B: DOC-S0 ở bản rate thử bỏ toàn bộ M/USD/EUR, engine được cấu hình trả NULL cho dòng lỗi và cho xem phần thành công kèm trạng thái.
- C: DOC-S0/P, U_VN chỉ có công ty VN01.

Tính kết quả chẩn đoán A, B, C; nêu trường hợp nào được chứng nhận là tổng đầy đủ theo phạm vi và trường hợp nào phải FAIL hoặc chưa chứng nhận. Với B, nêu count nguồn/thành công/lỗi.

### Bài 6 — Tỷ lệ qua biên 0

Ca A: mức trước 720 EUR, mức sau 460 EUR. Ca B độc lập: mức trước chỉ là D07/D08 có thuần 0 EUR, mức sau 460 EUR.

Tính thay đổi tuyệt đối, tỷ lệ nếu có nghĩa theo công thức `(sau - trước)/trước`, và nhãn trình bày. Giải thích vì sao hai dòng tổng 0 khác tập không có dữ liệu.

## Gợi ý đáp án và cách tự đối chiếu

<details>
<summary>Mở đáp án các bài thực hành</summary>

**Bài 1.** FAIL cổng đầy đủ: actual có 6 khóa, thiếu D07/D08; expected 8. Mất +135 và -135 nên tổng không đổi, nhưng phần dương chỉ còn 2060 thay vì 2195, phần âm -280 thay vì -415. Tiêu chí mẫu: Given DOC-S0/V1/P/U_ALL, When đọc query và chi tiết, Then tập khóa đúng D01–D08, distinct count 8, mỗi giá trị dòng đúng bảng 3.4 và tổng 1780 EUR.

**Bài 2.** Tổng 1796 EUR, delta +16. Các dòng USD tháng 12 có đóng góp thay đổi: D01 +20, D02 -4, D07 +3, D08 -3; cộng +16. D03 không đổi vì vốn dùng 0.92. Hai dòng triệt tiêu vẫn phải giữ. Đây chỉ là khác căn cứ quy đổi; không chứng minh đã có bút toán lãi/lỗ tỷ giá.

**Bài 3.** FiscalYear 2026 = 1320 EUR; năm lịch 2026 = 1420. FiscalYear có thêm D06 = -100 dù ngày 01/01/2027, nên thấp hơn 100. Loại kỳ đặc biệt D04 khỏi FiscalYear 2026 còn 1020. Không đổi kỳ nguồn của D04; dùng bộ lọc và nhãn phạm vi đúng định nghĩa.

**Bài 4.** Chín khóa, 1869.60 EUR. Cộng hai marginal delta bỏ tương tác +1.60 của X01 khi nó cũng đổi rate. Bridge thứ nhất: 1780 → 1796 (+16 do đổi chính sách trên S0) → 1869.60 (+73.60 do thêm X01 ở rate 0.92). Bridge thứ hai: 1780 → 1852 (+72 do thêm X01 theo P) → 1869.60 (+17.60 do đổi chính sách trên S1).

**Bài 5.** A = 2610 EUR, sai hợp đồng dấu, FAIL; delta +830. B có 8 nguồn, 3 identity thành công, 5 USD lỗi; phần thành công 600 EUR, không chứng nhận tổng đầy đủ. Nếu UI chỉ hiện 600 như tổng chính thức thì FAIL; ca kiểm thử ngoại lệ có thể PASS khi chặn/ghi trạng thái và bằng chứng đúng. C = 1480 EUR, sáu khóa VN01, có thể chứng nhận trong đúng phạm vi U_VN nếu các cổng khác đạt; không cần cấp thêm DE01 để làm bằng tổng U_ALL.

**Bài 6.** A chênh -260 EUR, tỷ lệ -36.111111…%, hiển thị giảm 36,11% nếu quy tắc làm tròn phần trăm cho phép. B chênh +460 EUR nhưng tỷ lệ theo công thức không xác định vì mẫu số 0; không hiển thị +460% hoặc thay mẫu số bằng 1. D07/D08 là hai khóa hợp lệ triệt tiêu, còn tập rỗng không chứng minh được mức 0 hợp lệ nếu chưa có quy tắc đầy đủ dữ liệu.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai ca cùng trả 1780 EUR vẫn có thể khác kết luận nghiệm thu?
2. Tại sao chỉ xóa rate có hiệu lực 01/01 chưa chắc tạo được ca thiếu rate ngày 01/01?
3. D04 và D06 phát hiện hai lỗi thời gian khác nhau nào?
4. Khi nào một tổng phần thành công được dùng để chẩn đoán nhưng không được công bố như KPI đầy đủ?
5. Một ca thiếu quyền hoặc lỗi dữ liệu PASS có nghĩa gì và không có nghĩa gì?
6. Tại sao cần lưu DOCVersion, FXVersion và thứ tự bridge cùng kết quả?

<details>
<summary>Mở gợi ý tự kiểm tra</summary>

1. Tổng không xác nhận đúng tập khóa, dấu, quyền hay contract; mất cặp triệt tiêu vẫn giữ tổng. Nghiệm thu cả per-key và count.
2. Nếu quy tắc hiệu lực lấy bản hợp lệ gần nhất không sau ngày yêu cầu, rate tháng 12 vẫn được dùng. Thiết kế ca phải phù hợp lookup thực tế.
3. D04 kiểm tra bảo toàn kỳ đặc biệt thay vì suy tháng; D06 kiểm tra năm/kỳ tài chính không trùng năm/tháng lịch trong EDU_APR.
4. Khi tồn tại dòng nguồn bắt buộc nhưng chưa quy đổi được hoặc thiếu dữ kiện. Kèm count/lỗi và nhãn không đầy đủ; không dùng subtotal làm tổng chính thức.
5. Nghĩa là hệ thống từ chối hoặc chặn công bố đúng hành vi kỳ vọng và không lộ dữ liệu. Không nghĩa người dùng được quyền mới, mọi chặng mở được, hoặc dataset lỗi đã đủ điều kiện phát hành.
6. Cùng chứng từ có thể cho số khác khi đổi FX; cùng FX có thể cho số khác khi thêm chứng từ. Thứ tự bridge quyết định phân bổ tương tác, cần để tái lập và không đếm hai lần.

</details>

## Checklist nghiệm thu bộ ca

- [ ] Mỗi ca nêu contract, snapshot DOC/FX, danh tính và bộ lọc hiệu lực.
- [ ] Amount nguồn có vai trò, mã tiền và quy ước dấu được xác minh.
- [ ] Khóa đầy đủ, count và tập ID kỳ vọng được lưu, không chỉ tổng.
- [ ] Ca tỷ giá có đúng loại, ngày hiệu lực, hệ số và tiền đích.
- [ ] Ca trước/sau ngày hiệu lực không tự dùng tỷ giá tương lai.
- [ ] FiscalYear/FiscalPeriod nguồn không bị thay bằng YEAR/MONTH tùy ý.
- [ ] Kỳ đặc biệt có ca riêng và chính sách include/exclude rõ ràng.
- [ ] Số âm, cặp triệt tiêu, 0 hợp lệ và mẫu số 0 được phân biệt.
- [ ] Kiểm thử thiếu rate phù hợp lookup và error handling thực tế.
- [ ] Đối chiếu source/success/error count trước chứng nhận tổng đầy đủ.
- [ ] Ca độc lập reset dữ kiện; ca ghép giải thích tương tác và thứ tự bridge.
- [ ] Dữ liệu mới/replay không làm nhân khóa hoặc đổi kỳ nghiệp vụ ngầm.
- [ ] Query, drill-down và export được kiểm với danh tính đúng quyền.
- [ ] Kết luận phân biệt oracle/quan sát giả lập với runtime SAP và lưu retest riêng.

## Tài liệu tham khảo

Tài liệu dùng để kiểm chứng khái niệm và khả năng sản phẩm. Fixture, hợp đồng, số liệu và bộ ca trong bài do bài học thiết kế độc lập. Chọn đúng edition, release, loại model và tuyến kết nối khi triển khai; các thuật ngữ trường trong fixture không hứa có sẵn nguyên tên trên nguồn SAP.

1. [SAP Help — CDS View Entity, Unit and Currency Conversion Functions](https://help.sap.com/docs/abap-cloud/abap-keywords-standard-abap/cds-ddl-cds-view-entity-unit-and-currency-conversion-functions): tham số ngày/loại tỷ giá, xử lý lỗi và lưu ý biểu diễn số của hàm quy đổi.
2. [SAP Help — Fiscal Year and Fiscal Year Variant, SAP S/4HANA Cloud](https://help.sap.com/docs/SAP_S4HANA_CLOUD/2121275fa0824198b65bf1f4d71e5347/7353d7531a4d424de10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=2608.500): quan hệ năm tài chính, fiscal year variant, company code và posting period.
3. [SAP Help — Special Periods (Adjustment Periods)](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/e45f5a3a62cc4e3ebcc7d18fa7eeb3a3.html): kỳ điều chỉnh và điều kiện posting date trong kỳ thông thường cuối.
4. [SAP Help — Learn About Currency Conversion Tables, SAP Analytics Cloud](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/9348d55977e94994ab27bf031389d8f2.html): cấu trúc tỷ giá, ngày và rate type phù hợp account/measure.
5. [SAP Help — Use Currency Conversion, Business Builder của SAP Datasphere](https://help.sap.com/docs/PRODUCT_ID/c8a54ee704e94e15926551293243fd1d/1ba4554f0aaf40f7b5c0e430eb2da510.html?locale=en-US&state=PRODUCTION&version=cloud): converted measure, reference date và xử lý lỗi của Business Builder; không đồng nhất màn hình này với mọi analytic model hoặc Data Builder.
6. [SAP Help — Perform Currency Conversion for a Datasphere Model (Optimized)](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/18850a0e13944f53aa8a8b7c094ea29e/4a586e4c721542769cc209f31e374e50.html): trường hợp story live Datasphere hỗ trợ quy đổi với ngày cố định/hiện tại và loại tỷ giá được chỉ định.
