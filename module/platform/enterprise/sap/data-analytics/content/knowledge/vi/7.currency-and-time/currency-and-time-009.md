# Xử lý kỳ đặc biệt và chứng từ ghi nhận muộn

> **Trọng tâm bài học:** giữ đúng năm/kỳ tài chính của từng dòng SAP, đồng thời giải thích vì sao số đã công bố có thể thay đổi khi chứng từ được nhập hoặc được tải tới muộn. **Nguyên tắc cốt lõi:** kỳ kế toán trả lời giao dịch được ghi vào đâu; snapshot và phiên bản công bố trả lời người đọc đã thấy tập dữ liệu nào. Không thay một trục bằng trục còn lại để ép hai báo cáo khớp.

## Mục tiêu học tập

1. Phân biệt kỳ thường, kỳ đặc biệt, ngày chứng từ, ngày ghi sổ, ngày nhập hệ thống và thời điểm dữ liệu sẵn sàng cho báo cáo.
2. Đặc tả chính sách bao gồm kỳ điều chỉnh mà không biến kỳ 13 thành tháng 1 năm sau.
3. Tính lại báo cáo từ tập dòng nguồn theo năm/kỳ, phạm vi quyền và snapshot xác định.
4. Tách chênh lệch do ghi nhận muộn tại nguồn khỏi chênh lệch do đường tải dữ liệu.
5. Thiết kế cầu nối, kiểm thử và hồ sơ tái công bố giữ được số đã phát hành trước đó.

## 1. Một kỳ kế toán có thể có nhiều phiên bản số liệu

Ngày 4 tháng 1, nhóm quản trị công bố chi phí thuộc năm vừa kết thúc. Ngày 8 tháng 1, cùng báo cáo tăng thêm 30 triệu VND. Không thể kết luận ngay rằng bộ lọc sai, tỷ giá đổi hay người dùng sửa số.

Có ít nhất bốn khả năng cần tách:

- Một chứng từ mới được nhập trong tháng 1 nhưng ghi sổ về năm cũ, theo quy trình được phép.
- Một điều chỉnh cuối năm được ghi vào kỳ đặc biệt của năm cũ.
- Chứng từ đã có trong SAP trước lần công bố đầu nhưng sau đó mới tới mô hình báo cáo.
- Một báo cáo đổi từ chỉ kỳ thường sang gồm cả kỳ điều chỉnh mà không đổi nhãn.

Ba khả năng đầu có thể làm tập dữ liệu thay đổi. Khả năng cuối là thay đổi định nghĩa chỉ tiêu. Chúng cần bằng chứng và cách xử lý khác nhau.

Bài này tập trung vào phân tích dữ liệu kế toán phục vụ báo cáo SAP: giữ thuộc tính nguồn, phân loại kỳ, đối chiếu các lần chốt và quản lý công bố. Bài không hướng dẫn người làm báo cáo tự mở kỳ, sửa chứng từ, quyết định điều chỉnh báo cáo tài chính hay thay chính sách kế toán. Các quyết định đó thuộc người có thẩm quyền và quy trình của tổ chức.

Dữ liệu bên dưới là **fixture học tập tự thiết kế**, không phải giao dịch thực, không phải một mẫu tài khoản chuẩn của SAP và không phải bằng chứng đã chạy trên SAP. Tên trường mang tính logic; khi triển khai phải ánh xạ tới nguồn CDS/API/BW thực sự được phép sử dụng.

### 1.1. Những kết luận cần tránh

| Quan sát | Chưa thể kết luận | Bằng chứng cần tìm |
|---|---|---|
| PostingDate là 31/12 | Đây chắc chắn là kỳ 12 | FiscalYear, FiscalPeriod và fiscal year variant của nguồn |
| EntryDate là tháng 1 | Khoản tiền thuộc chi phí tháng 1 | Kỳ ghi sổ thực tế, không chỉ ngày nhập |
| Báo cáo tăng sau khóa sổ | SAP cho sửa trái phép chứng từ đã chốt | Khóa nguồn, lịch sử ghi nhận, kỳ và dữ liệu tới đích |
| Tổng điều chỉnh bằng 0 | Không có phát sinh điều chỉnh | Số dòng, tổng dương/âm và tập khóa |
| Flow đang Active | Snapshot đã có đủ mọi chứng từ cần đối chiếu | Trạng thái đối tượng, mốc xử lý, lỗi và đối chiếu nguồn–đích |
| Hai tổng bằng nhau | Hai phiên bản dùng cùng dữ liệu | Chênh tập khóa, số tiền theo khóa, chính sách kỳ và quyền |

## 2. Giữ riêng sáu trục thời gian và phân loại kỳ

### 2.1. Kỳ đặc biệt không phải tháng kéo dài sang năm sau

Trong mô hình General Ledger được mô tả ở tài liệu SAP, kỳ đặc biệt tách phần đóng sổ của kỳ thường cuối năm để nhận diện các đợt điều chỉnh. Với cấu hình 12 kỳ thường và 4 kỳ đặc biệt, các kỳ 13–16 vẫn thuộc **năm tài chính đang đóng**, không phải tháng 13–16. Tài liệu cho luồng nhập bút toán nêu điều kiện ngày ghi sổ nằm trong kỳ thường cuối và phải chỉ rõ kỳ đặc biệt; không thể suy kỳ đặc biệt chỉ từ ngày ghi sổ. Xem [SAP Help — Special Periods (Adjustment Periods)](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/e45f5a3a62cc4e3ebcc7d18fa7eeb3a3.html).

Bài dùng K4, năm tài chính trùng năm dương lịch, 12 kỳ thường và 4 kỳ đặc biệt. Đó là **giả định của bài**, không phải quy tắc cho mọi triển khai. Với fiscal year variant khác, phải dùng định nghĩa và ánh xạ đã được xác nhận. Không viết công thức `FiscalPeriod = MONTH(PostingDate)` rồi dùng cho mọi công ty/ledger. SAP cũng lưu số giao dịch theo từng kỳ thường và đặc biệt; xem [Fiscal Year and Fiscal Year Variant](https://help.sap.com/docs/SAP_S4HANA_CLOUD/dadf2b025941436d9b47ace8afca6281/7353d7531a4d424de10000000a174cb4.html).

Một dòng có:

```text
PostingDate  = 2026-12-31
FiscalYear   = 2026
FiscalPeriod = 013
```

không được sửa thành `2027/001`. Nó cũng không được lặng lẽ gộp vào `2026/012` trong lớp dữ liệu gốc. Nếu báo cáo quản trị muốn hiển thị “tháng 12 sau điều chỉnh”, đó là một **nhóm trình bày bổ sung**, vẫn phải truy được kỳ gốc 012/013/014/015/016.

### 2.2. Sáu trường không thay thế cho nhau

| Trục | Câu hỏi trả lời | Ví dụ trong bài | Không dùng để làm gì |
|---|---|---|---|
| DocumentDate | Ngày trên chứng từ nguồn là ngày nào? | Hóa đơn mang ngày 31/12 | Không tự gán kỳ ghi sổ |
| PostingDate | Ngày hiệu lực ghi sổ được chọn là ngày nào? | 31/12 hoặc 02/01 | Không suy được riêng kỳ 13 hay 14 |
| FiscalYear + FiscalPeriod | Dòng đã được ghi vào năm/kỳ nào? | 2026/013 | Không chứng minh dòng đã tới báo cáo lúc nào |
| SourceEntryAt | Dòng được tạo/ghi nhận ở nguồn lúc nào? | 05/01 lúc 08:00Z | Không chuyển nó sang năm báo cáo theo năm của timestamp |
| TargetCommittedAt | Dòng đã sẵn sàng trong tập dữ liệu đích khi nào? | 07/01 lúc 01:00Z | Không sửa năm/kỳ kế toán gốc |
| SnapshotId / PublishedVersion | Người nhận đã dùng tập dữ liệu/phiên bản nào? | S1 / CLOSE-2026-V2 | Không coi là trường có sẵn trên mọi bảng SAP |

Tài liệu SAP phân biệt document date, entry date và posting date; trường ngày nhập phục vụ dấu vết kỹ thuật, không phải căn cứ tự gán kỳ tài chính. Khi nguồn chỉ cung cấp ngày nhập, không tự nâng nó thành timestamp chính xác đến giây. Cần kiểm tra trường thời gian, múi giờ và ý nghĩa thực của metadata. Tham khảo [Date Fields Included in the Journal Entry](https://help.sap.com/docs/SAP_S4HANA_CLOUD/6b39bd1d0e5e4099a5b65d835c29c696/cef14d34e111430d815c72e8757e3345.html).

`SourceEntryAt` và `TargetCommittedAt` trong fixture là timestamp quan sát có đủ múi giờ do bài cung cấp. Ở hệ thống thật, không mặc định chúng tồn tại, cùng độ chính xác hoặc cùng nghĩa với một trường kỹ thuật có tên gần giống.

### 2.3. Mở kỳ ghi sổ khác với cho phép đọc dữ liệu

Trạng thái mở/đóng kỳ và nhóm người có quyền điều chỉnh kiểm soát việc **ghi sổ**. Quyền xem báo cáo kiểm soát **đọc dữ liệu**. Một người có thể được đọc kỳ 13 nhưng không được tạo bút toán kỳ 13. Ngược lại, tài khoản kỹ thuật tải dữ liệu không nên được coi là danh tính đối chiếu cho mọi người dùng cuối.

Trong bối cảnh tài liệu SAP Learning được dẫn, posting period variant có thể phân biệt khoảng kỳ và loại tài khoản; khoảng điều chỉnh có thể gắn hạn chế người dùng. Xem [Using Posting Period Variants to Control the Opening and Closing of Posting Periods](https://learning.sap.com/courses/local-close-for-the-general-ledger/using-posting-period-variants-to-control-the-opening-and-closing-of-posting-periods_e7818699-66ac-451f-8687-981376d9b6aa). Bài này chỉ yêu cầu ghi nhận bằng chứng từ nhóm tài chính, không thực hiện thay đổi cấu hình.

### 2.4. Lưu khóa kỳ đủ ngữ cảnh

Không dùng riêng chuỗi `013` làm khóa thời gian. Tối thiểu, cần biết fiscal year variant, năm tài chính và kỳ. Phạm vi nguồn còn phải giữ company code và ledger để tránh gộp các lịch hoặc chuẩn báo cáo khác nhau.

Một mô hình logic có thể chứa:

```text
FiscalPeriodKey = FiscalYearVariant + '/' + FiscalYear + '/' + FiscalPeriod
PeriodClass     = REGULAR | SPECIAL | OTHER_REQUIRES_MAPPING
PeriodSequence  = số thứ tự theo cấu hình đã kiểm chứng
```

`PeriodClass` là thuộc tính do mô hình báo cáo quản lý trên cơ sở cấu hình, không phải đề xuất tạo một field chuẩn SAP. Với K4 trong bài, 001–012 là thường, 013–016 là đặc biệt. Không đem quy tắc số học này áp cho một lịch chưa xác nhận.

Kỳ mở đầu hoặc số dư chuyển kỳ, nếu nguồn có cung cấp, cần một hợp đồng khác. Bài chỉ tính **phát sinh chi phí có dấu**, không cộng thêm bản ghi số dư đầu kỳ vào cùng measure.

## 3. Viết hợp đồng trước khi chọn “năm cũ” trên bộ lọc

### 3.1. Hợp đồng chỉ tiêu mẫu

| Thuộc tính | Quyết định cho bài này |
|---|---|
| Tên | Chi phí vận hành có dấu, năm tài chính 2026 |
| Phạm vi | Hệ thống học tập S4A, ledger 0L, company VN01, FYV K4 |
| Đơn vị | Triệu VND; mọi dòng đã cùng căn cứ tiền công ty |
| Tập tài khoản | Nhóm chi phí vận hành đã chọn; không phải toàn bộ dòng cân đối của mọi bút toán |
| Hạt | Một dòng ledger được chọn từ mỗi chứng từ mẫu |
| Dấu | Tăng chi phí là dương; giảm/đảo chi phí là âm |
| Trạng thái | Chỉ chứng từ đã ghi sổ, có khóa đầy đủ và hợp lệ |
| Kỳ thường | Giữ riêng 001–012; fixture có phát sinh năm cũ ở 012 |
| Điều chỉnh | Giữ riêng 013–016; fixture có 013 và 014 |
| So sánh lần chốt | Cùng định nghĩa, công ty, ledger, tiền tệ và người dùng; chỉ đổi snapshot có tên |
| Nguồn chốt | Tập dòng đã commit được đóng thành snapshot S0/S1/S2 |
| Phát hành | V1 cố định ở S0; V2 đề nghị dùng S1 sau đối chiếu và phê duyệt |
| Độ chính xác | Số liệu bài là số nguyên triệu VND, không có chênh lệch làm tròn |

Mỗi chứng từ SAP thực có các dòng đối ứng phù hợp. Fixture chỉ trình bày **dòng chi phí được chọn** của mỗi chứng từ; vì vậy tổng 200 hay 238 không phải tổng nợ trừ có của toàn bộ chứng từ. Không dùng kiểm tra “tổng mọi dòng phải bằng 0” để phủ nhận một measure chi phí đã có phạm vi rõ.

Khóa dòng triển khai trong bài là:

```text
SourceSystem + Ledger + CompanyCode + FiscalYear + DocumentNumber + LedgerLineItem
```

Mã A01–A12 là bí danh dễ đọc cho các khóa khác nhau, không thay cho khóa nguồn. Tất cả dòng có `LedgerLineItem=000001`; số chứng từ khác nhau. A09 liên kết tới chứng từ A02 bằng khóa tham chiếu đảo, không xóa khóa của A02.

### 3.2. Ba cách nhìn được đặt tên riêng

1. **Hoạt động kỳ thường:** chỉ các kỳ thường của năm đã chọn. Hữu ích khi cần so hoạt động tháng với tháng, chưa gộp các đợt đóng sổ.
2. **Điều chỉnh cuối năm:** chỉ các kỳ đặc biệt. Hữu ích khi giải thích phần bổ sung sau hoạt động thường.
3. **Tổng năm gồm điều chỉnh:** các kỳ thường cộng kỳ đặc biệt thuộc đúng năm tài chính và cùng snapshot.

Các cách nhìn không phải ba tập dòng đem nối `UNION ALL` rồi cộng lại. Cách thứ ba đã gồm hai cách đầu. Trên màn hình, có thể đặt chúng cạnh nhau để đối chiếu; không tạo grand total bằng cách cộng cả ba cột.

Nhãn đúng: “FY2026 — gồm kỳ điều chỉnh — snapshot S1”. Nhãn thiếu: “Tháng 12”, trong khi dữ liệu đã chứa 013 và 014. Nếu buộc hiển thị tháng 12 sau điều chỉnh, cần ghi rõ thành phần 012 + 013–016 và giữ drill-down tới kỳ gốc.

### 3.3. Hai khái niệm “muộn” phải có mốc đối chiếu

- **Ghi nhận muộn tại nguồn:** dòng mới xuất hiện ở nguồn sau mốc công bố, nhưng có năm/kỳ thuộc phạm vi đã công bố.
- **Tới đích muộn:** dòng đã tồn tại ở nguồn trước mốc công bố nhưng chưa nằm trong snapshot đích khi đó.

Định nghĩa này là quy ước phân tích của bài, tương đối với mốc S0, không phải một trạng thái chuẩn của SAP. Một hóa đơn ngày tháng 12 được ghi sổ tháng 1 có thể là nghiệp vụ xử lý trễ, nhưng **không** vì thế trở thành phát sinh FY2026 trong chỉ tiêu này.

Nếu không có bằng chứng thời điểm nguồn, phân loại là `UNCLASSIFIED_NEEDS_EVIDENCE`. Không lấy thời điểm đến đích thay cho thời điểm tạo nguồn để kết luận bên nào chậm.

## 4. Ví dụ hoàn chỉnh: ba lần chốt, một năm đóng sổ

### 4.1. Quy ước đọc fixture

- Mọi thời điểm có hậu tố Z là UTC; ngày ghi sổ là ngày nghiệp vụ, không tự trừ/cộng giờ để đổi năm/kỳ.
- S0 là tập đích đã chốt lúc **2027-01-04T02:00Z**.
- S1 là tập đích đã chốt lúc **2027-01-08T02:00Z**.
- S2 là tập đích đã chốt lúc **2027-01-12T02:00Z**.
- Mỗi S giữ một tập dòng nguyên vẹn, bất biến; fixture không có sửa/xóa phiên bản dòng.
- Quy ước biên của fixture: nhận một dòng vào S khi `TargetCommittedAt <= thời điểm chốt S`; dòng đúng mốc chốt được nhận. So sánh trên cùng chuẩn UTC và độ chính xác thực tế, không so chuỗi hiển thị đã làm tròn.
- Khi phân loại so với S0, `SourceEntryAt <= mốc S0` là đã có nguồn tại mốc đó; sau mốc mới là ghi nhận nguồn muộn. Nếu không đủ độ chính xác để quyết định đúng biên, giữ trạng thái chưa phân loại và xin bằng chứng, không tự gán nguyên nhân.
- Tất cả số tiền trong bảng là **triệu VND**, cùng phạm vi đã nêu.
- Timestamp commit biểu thị thời điểm dòng sẵn sàng để đưa vào snapshot, không phải timestamp ngân hàng hay ngày hạch toán.

### 4.2. Tập chứng từ gốc

| ID | DocumentDate | PostingDate | FY/kỳ | Tiền có dấu | SourceEntryAt | TargetCommittedAt | Ghi chú |
|---|---|---|---|---:|---|---|---|
| A01 | 2026-12-20 | 2026-12-20 | 2026/012 | 100 | 2026-12-20T03:00Z | 2026-12-20T03:30Z | Chi phí kỳ thường |
| A02 | 2026-12-28 | 2026-12-28 | 2026/012 | 60 | 2026-12-28T03:00Z | 2026-12-28T03:30Z | Được đảo ở năm sau bởi A09 |
| A03 | 2026-12-29 | 2026-12-31 | 2026/012 | 40 | 2027-01-03T08:00Z | 2027-01-03T09:00Z | Nhập tháng 1, ghi sổ về kỳ 12 |
| A04 | 2026-12-31 | 2026-12-31 | 2026/013 | 15 | 2027-01-05T08:00Z | 2027-01-05T09:00Z | Điều chỉnh đợt 1 |
| A05 | 2026-12-31 | 2026-12-31 | 2026/013 | -5 | 2027-01-06T08:00Z | 2027-01-06T09:00Z | Giảm chi phí ở kỳ 13 |
| A06 | 2026-12-30 | 2026-12-31 | 2026/012 | 20 | 2027-01-02T08:00Z | 2027-01-07T01:00Z | Có ở nguồn trước S0, tải tới muộn |
| A07 | 2026-12-31 | 2026-12-31 | 2026/014 | 8 | 2027-01-10T08:00Z | 2027-01-10T09:00Z | Điều chỉnh đợt 2 |
| A08 | 2026-12-31 | 2027-01-02 | 2027/001 | 12 | 2027-01-02T09:00Z | 2027-01-02T10:00Z | Chứng từ cũ, ghi sổ năm mới |
| A09 | 2027-01-02 | 2027-01-03 | 2027/001 | -60 | 2027-01-03T10:00Z | 2027-01-03T11:00Z | Đảo A02 theo ngày ghi sổ năm mới |
| A10 | 2026-12-31 | 2026-12-31 | 2026/013 | 7 | 2027-01-07T08:00Z | 2027-01-07T09:00Z | Một phía cặp điều chỉnh |
| A11 | 2026-12-31 | 2026-12-31 | 2026/013 | -7 | 2027-01-07T08:05Z | 2027-01-07T09:05Z | Phía giảm, tổng cặp bằng 0 |
| A12 | 2026-12-31 | 2027-01-08 | 2027/001 | 5 | 2027-01-08T08:00Z | 2027-01-08T09:00Z | Sau mốc S1, vẫn thuộc năm mới |

A04 và A07 có cùng PostingDate nhưng khác kỳ 013/014. A03 và A06 cùng kỳ 012 nhưng khác nguyên nhân xuất hiện so với S0. A08 và A12 có DocumentDate năm cũ nhưng FiscalYear năm mới. Đó là ba bẫy khác nhau, không thể sửa bằng một bộ lọc ngày duy nhất.

### 4.3. Tập khóa và tổng cho từng lần chốt

| Snapshot | FY2026 kỳ 012 | FY2026 kỳ 013 | FY2026 kỳ 014 | FY2026 tổng gồm điều chỉnh | FY2027 kỳ 001 |
|---|---:|---:|---:|---:|---:|
| S0 | 200, 3 dòng | 0, 0 dòng | 0, 0 dòng | **200, 3 dòng** | -48, 2 dòng |
| S1 | 220, 4 dòng | 10, 4 dòng | 0, 0 dòng | **230, 8 dòng** | -48, 2 dòng |
| S2 | 220, 4 dòng | 10, 4 dòng | 8, 1 dòng | **238, 9 dòng** | -43, 3 dòng |

Tập khóa FY2026 tại S0 là `{A01,A02,A03}`. Tại S1, thêm `{A04,A05,A06,A10,A11}`. Tại S2, thêm `{A07}`. Không có khóa FY2026 bị xóa giữa các snapshot trong fixture.

Tính độc lập:

```text
S0, FY2026/012 = 100 + 60 + 40 = 200
S1, FY2026/012 = 100 + 60 + 40 + 20 = 220
S1, FY2026/013 = 15 - 5 + 7 - 7 = 10
S1, FY2026 tổng = 220 + 10 = 230
S2, FY2026 tổng = 220 + 10 + 8 = 238

S0 và S1, FY2027/001 = 12 - 60 = -48
S2, FY2027/001 = 12 - 60 + 5 = -43
```

S0 không có kỳ 013 trong tập dữ liệu đích, nên phép tính mẫu trả 0 trên tập dòng đã biết. **Không được suy từ đó rằng việc đóng sổ đã hoàn tất hoặc nguồn không còn điều chỉnh.** Nếu hệ thống thiếu bằng chứng đầy đủ, nhãn chất lượng phải nói chưa đủ cơ sở xác nhận, thay vì trình bày 0 như cam kết cuối cùng.

### 4.4. Cầu nối S0 → S1 của FY2026

| Nhóm nguyên nhân | Dòng mới | Đóng góp | Kỳ gốc | Bằng chứng |
|---|---|---:|---|---|
| Đã có nguồn trước S0, tới đích sau S0 | A06 | +20 | 012 | SourceEntryAt trước S0, commit sau S0 |
| Nhập nguồn sau S0, thuộc phạm vi năm cũ | A04, A05 | +10 | 013 | 15 - 5, cả hai sau S0 |
| Nhập nguồn sau S0, cặp triệt tiêu | A10, A11 | 0 | 013 | Hai khóa mới, tổng dương 7 và âm -7 |
| Đổi định nghĩa hoặc phạm vi | Không | 0 | Không | Contract không đổi |
| **Tổng cầu nối** | **5 khóa mới** | **+30** | **012 + 013** | **200 + 30 = 230** |

Câu giải thích tốt: “Tăng 30 triệu, gồm 20 triệu kỳ 12 đã có ở nguồn nhưng tải muộn và 10 triệu điều chỉnh ròng kỳ 13; đồng thời có cặp điều chỉnh thêm hai dòng với ròng bằng 0.”

Câu giải thích không đủ: “Tăng 30 do kỳ 13.” Nó bỏ sót A06 và đánh đồng chất lượng đường tải với hoạt động đóng sổ.

Cầu nối S1 → S2 của FY2026 là **+8 từ A07/014**. A12 +5 không nằm trong cầu nối năm cũ vì nó thuộc FY2027. Nếu đối chiếu tất cả hai năm, tăng là +13, nhưng đó là một phạm vi khác cần nhãn khác.

### 4.5. Tại sao không bù A09 vào năm cũ?

A09 đảo 60 của A02 nhưng được ghi sổ vào FY2027/001 trong fixture. Vì vậy:

- A02 vẫn đóng góp +60 vào FY2026 ở cả S0, S1 và S2.
- A09 đóng góp -60 vào FY2027/001 từ S0.
- Quan hệ đảo được giữ để truy vết, không phải lệnh tự chuyển kỳ.

Một báo cáo phân tích vòng đời chứng từ có thể ghép A02–A09 để giải thích, nhưng không được dùng phép ghép ấy để sửa measure phát sinh theo kỳ mà người dùng đang nghiệm thu. Nếu nhóm tài chính yêu cầu một cách nhìn hồi tố khác, cần định nghĩa và phê duyệt riêng; không thực hiện như một “sửa lỗi dashboard”.

### 4.6. Sản phẩm bàn giao và lý do thiết kế

Bộ bàn giao cho `CLOSE-2026-V2` gồm contract, snapshot S1, danh sách tám khóa FY2026, bảng kỳ, cầu nối từ V1 và quyết định chất lượng dữ liệu. Đây là ví dụ hồ sơ đã điền bằng fixture, **không phải** một xác nhận SAP runtime.

Bốn quyết định được giữ trong hồ sơ:

1. **Giữ kỳ gốc 012/013/014.** Nếu chỉ tạo tháng từ PostingDate, mất khả năng giải thích đợt điều chỉnh.
2. **Giữ V1 bất biến, tạo V2 riêng.** Người nhận cần tái hiện con số 200 đã được xem, không chỉ con số mới 230.
3. **Đối chiếu cả số dòng và tập khóa.** A10/A11 chứng minh tổng không đổi vẫn có chứng từ mới.
4. **Tách bằng chứng nguồn và đích.** A06 cần hành động ở đường tải; A04/A05 là phát sinh mới tại nguồn, không cùng một nguyên nhân.

Các quan sát trong cột cuối là **giả lập trên fixture**, không phải log từ một tenant SAP. Chúng minh họa cổng nào đã đạt và cổng nào còn chờ; không suy quyền phát hành từ kết quả số học.

| Cổng | Given — điều kiện | When — thao tác | Then — kết quả bắt buộc | Quan sát giả lập và quyết định |
|---|---|---|---|---|
| G1 | S1 cố định, cùng quyền VN01 | Lấy FY2026, kỳ thường | 220, 4 khóa A01/A02/A03/A06 | 100 + 60 + 40 + 20 = 220; đúng 4 khóa: PASS fixture |
| G2 | Cùng S1 | Lấy riêng kỳ đặc biệt | 10, 4 khóa A04/A05/A10/A11 | 15 - 5 + 7 - 7 = 10; giữ đủ cặp triệt tiêu: PASS fixture |
| G3 | Cùng contract S0/S1 | Lập cầu nối năm cũ | 5 khóa thêm, +30; phân loại 20 tải muộn và 10 ghi nhận nguồn | Tập thêm và từng đóng góp khớp mục 4.4, không có khóa mất: PASS fixture |
| G4 | Mở lại V1 | Tải/export V1 | Vẫn 200 và 3 khóa, không bị S1 ghi đè | Tập S0 bất biến trả A01/A02/A03 với 100/60/40: PASS fixture; runtime phải thử lại |
| G5 | Có đề nghị phát hành V2 | Người có thẩm quyền duyệt | Bản phát hành ghi 230, S1, thành phần kỳ và lý do thay đổi | Chưa có phê duyệt runtime trong bài: giữ V2-CANDIDATE, không nhận đã phát hành |
| G6 | Chưa xác minh nguồn có đủ kỳ 13 | Yêu cầu ký tổng “cuối cùng” | Chặn kết luận đầy đủ; ghi rõ việc còn chờ, không tự mở kỳ | Không ký số cuối cùng: PASS hành vi chặn; tính đầy đủ vẫn chưa được chứng nhận |

**Nhánh ngoại lệ:** nếu A06 có mặt trong nguồn nhưng đường tải vẫn chưa xử lý xong, không thêm tay +20 vào bảng chính để làm khớp. Giữ bản đã công bố, ghi bản ứng viên chưa đủ điều kiện, sửa đường tải theo quy trình rồi tạo snapshot mới. Phần giải thích có thể ghi số nguồn đã quan sát và số đích hiện có, nhưng phải đặt hai giá trị khác nhãn và không giả làm một tổng đã được chứng nhận.

## 5. Đi từ SAP tới Datasphere, BW/4HANA và SAC mà không mất kỳ

### 5.1. Một luồng logic có cổng kiểm tra

```mermaid
flowchart TD
    A["Chứng từ SAP đã ghi sổ"] --> B["Giữ khóa và năm kỳ nguồn"]
    B --> C["Tiếp nhận thay đổi theo cơ chế nguồn hỗ trợ"]
    C --> D["Kiểm tra trùng khóa và tính đầy đủ"]
    D --> E["Chốt snapshot có định danh"]
    E --> F["Phân kỳ thường và kỳ đặc biệt"]
    F --> G["Đối chiếu khóa tổng và quyền"]
    G --> H{"Đủ điều kiện phát hành"}
    H -->|Có phê duyệt| I["Phiên bản báo cáo mới"]
    H -->|Chưa đủ| J["Giữ bản đã phát hành và ghi ngoại lệ"]
    I --> K["SAC hoặc báo cáo tiêu thụ"]
```

Đây là thiết kế logic của bài, không phải sơ đồ hạ tầng bắt buộc cho mọi sản phẩm SAP. Một giải pháp live và một giải pháp import có cách giữ bằng chứng khác nhau; phải nói rõ ở hồ sơ.

### 5.2. Kiểm tra nguồn, không đoán tên cột

Ở CDS/API nguồn, cần xác nhận:

- Hạt dữ liệu là dòng ledger nào, có lọc ledger/tài khoản ngầm hay không.
- Có FiscalYear/FiscalPeriod gốc hay chỉ một ngày.
- FYV hoặc ánh xạ ngữ cảnh ledger/company lấy từ đâu.
- Trường kỳ đặc biệt được giữ nguyên ở dịch vụ trích xuất hay đã được tổng hợp.
- Bản ghi có dấu, loại tiền và currency reference nào.
- Cơ chế thay đổi hỗ trợ thêm, sửa, xóa hoặc ảnh trước/sau tới mức nào.
- Các trường kỹ thuật thời gian thực sự diễn giải được ra sao.

Nếu chỉ lấy một nguồn tổng hợp theo tháng dương lịch và không còn kỳ gốc, không thể chứng minh lại phần 012/013/014 bằng cách thêm ba cột ở dashboard. Cần nguồn phù hợp hoặc chấp nhận giới hạn được ghi rõ.

Không tự trộn một bảng tài chính chi tiết chưa được phép truy cập vào mô hình chỉ để có thêm một timestamp. Tính được chênh lệch không thay thế điều kiện sử dụng nguồn và quyền.

### 5.3. Vì sao lọc “PostingDate sau lần chạy trước” làm mất chứng từ?

A06 có PostingDate 31/12, nhưng tới đích ngày 07/01. Nếu lần tải ngày 08/01 chỉ lấy `PostingDate >= 2027-01-04`, nó sẽ không được đọc dù đích chưa từng có dòng này.

Tương tự, A04/A05/A10/A11 được tạo sau S0 nhưng PostingDate vẫn là 31/12. Một cửa sổ lọc theo ngày ghi sổ mới nhất bỏ sót đúng các điều chỉnh người dùng cần giải thích.

SAP Datasphere mô tả các loại tải Initial Only, Initial and Delta và Delta Only, với hỗ trợ phụ thuộc nguồn/đích. Cơ chế delta tiếp nhận thay đổi không đồng nghĩa với việc lọc ngày ghi sổ. Cần chọn nguồn và kiểu tải được hỗ trợ, không tự thay bằng `MAX(PostingDate)`. Xem [Select Source and Target Connections for Replication Flows](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/10891192186c4920b08939a7b46adc79.html).

Nếu giải pháp dùng tải lại cửa sổ kỳ thay vì delta, contract phải quy định các kỳ được đọc lại, cách thay thế tập dữ liệu nhất quán và cách phát hiện dòng tới ngoài cửa sổ. Bài không khẳng định một cửa sổ 7 hay 30 ngày luôn đủ cho đóng sổ năm. Điều chỉnh có thể xuất hiện sau cửa sổ tùy quy trình.

### 5.4. Đọc lại không có nghĩa là cộng thêm lần nữa

Tại S1, FY2026 có tám khóa, tổng 230. Nếu chạy lại cùng nguồn mà đích nối thêm cả tám dòng thì tổng thành 460 và số dòng 16: lỗi tải lặp, không phải một đợt điều chỉnh mới.

Chính sách đích phải phân biệt:

- Dòng mới có khóa chưa tồn tại.
- Thay đổi của khóa đã tồn tại, nếu nguồn và thiết kế cho phép.
- Bản ghi kỹ thuật bị gửi lại, không phải nghiệp vụ mới.
- Dòng đảo có khóa khác và số âm, là một nghiệp vụ hợp lệ cần giữ.

Không loại mọi số tiền đối nhau vì cho rằng trùng. A10 và A11 là hai khóa hợp lệ. Cũng không coi `DocumentNumber` trùng ở năm khác là một dòng duy nhất.

### 5.5. Snapshot cần thật sự tái hiện được

Một bảng hiện tại có thêm cột `TargetCommittedAt` **chưa đủ** tái hiện mọi snapshot lịch sử. Nếu một dòng bị cập nhật hoặc xóa mà phiên bản cũ không được giữ, lọc `TargetCommittedAt <= S0` trên bảng hiện tại có thể mất hoặc sai giá trị từng được công bố.

Fixture không có cập nhật/xóa nên có thể suy tập S theo các mốc commit đã cho. Triển khai thật phải chọn cách giữ bằng chứng: tập snapshot bất biến, lịch sử phiên bản đủ tái lập, hoặc tập xuất được quản lý với quyền và tính toàn vẹn phù hợp. Không tự nhận có time travel chỉ vì có một timestamp tải.

Định danh snapshot nên gắn với đối tượng nguồn, run/batch, kiểm tra chất lượng, contract và phạm vi quyền. Chụp ảnh một ô tổng không đủ giữ tập khóa tạo ra tổng đó.

### 5.6. Lớp ngữ nghĩa và lớp tiêu thụ

**Datasphere hoặc lớp dữ liệu tương đương:** giữ các thuộc tính kỳ gốc và metadata vận hành; công bố measure có phạm vi. Kỳ thuộc dimension thời gian tài chính, không bị đổi thành date giả 2027-01-01 cho kỳ 13.

**BW/4HANA nếu có trong kiến trúc:** kiểm tra cách đặc tính năm/kỳ và FYV được ánh xạ trong nguồn, transformation và query thực tế. Không mặc định một query đã cộng kỳ đặc biệt sẽ trùng một query chỉ 001–012. Kiểm tra selection, restricted key figures, biến nhập và cách hiển thị, thay vì suy từ tên báo cáo.

**SAC hoặc báo cáo tiêu thụ:** hiện nhãn gồm năm/kỳ, chính sách điều chỉnh và phiên dữ liệu. Với dữ liệu import, cần biết lần cập nhật mô hình, không chỉ lần người dùng bấm refresh trình duyệt. Với live, không hứa mở lại V1 sẽ tự tái hiện số cũ nếu backend chỉ phục vụ trạng thái hiện tại.

Các điểm trên là yêu cầu thiết kế và kiểm chứng, không khẳng định mọi tính năng snapshot, version hay period picker đều có sẵn ở mọi kiểu mô hình. Chọn cách hiện thực theo khả năng sản phẩm và release đã xác nhận.

## 6. Đối chiếu và tái công bố có kiểm soát

### 6.1. Trình tự ít gây nhầm nhất

1. **Giữ lại bản đang so.** Ghi mã báo cáo, contract, snapshot, phiên bản phát hành, bộ lọc và danh tính người đọc.
2. **Khóa phạm vi so sánh.** Cùng company, ledger, tài khoản, tiền tệ, chính sách dấu và FYV.
3. **So năm/kỳ nguồn.** Tách 012 khỏi 013/014; không bắt đầu bằng ngày trên giao diện.
4. **So tập khóa.** Phân loại thêm, mất và thay đổi theo khóa đầy đủ.
5. **So giá trị từng khóa.** Tách biến động nghiệp vụ khỏi thay đổi mapping/công thức.
6. **Dùng thời gian nguồn–đích để phân loại muộn.** Không có bằng chứng thì để chưa xác định.
7. **Đối chiếu cầu nối và chất lượng.** Số cầu nối phải bằng tổng mới trừ tổng cũ trong cùng phạm vi.
8. **Xin quyết định công bố theo quy trình.** Không tự ghi đè V1 vì đã tính được V2.

### 6.2. Các phiên bản báo cáo trong fixture

| Bản | Tập dữ liệu | Số FY2026 | Trạng thái giả lập | Người đọc cần biết |
|---|---|---:|---|---|
| CLOSE-2026-V1 | S0 | 200 | Đã phát hành sơ bộ | Gồm điều chỉnh đã có ở S0; chưa cam kết đóng sổ cuối cùng |
| CLOSE-2026-V2-CANDIDATE | S1 | 230 | Chờ đối chiếu/phê duyệt | 220 thường + 10 điều chỉnh; cầu nối +30 |
| CLOSE-2026-V2 | S1 | 230 | Chỉ phát hành sau duyệt | Thay V1 cho mục đích mới, vẫn tra được V1 |
| CLOSE-2026-V3-CANDIDATE | S2 | 238 | Ứng viên sau đợt 2 | +8 kỳ 014; không đổi V2 âm thầm |

Đây là quy trình mô hình hóa của tình huống. Việc có phải tái lập/tái công bố báo cáo pháp định hay không, mức trọng yếu và ai được phê duyệt phải do tổ chức quyết định. Bài không đưa ra ngưỡng kế toán chung.

Một bản đã phát hành có thể được đánh dấu không còn là mới nhất, nhưng không nên bị thay nội dung mà vẫn giữ cùng mã/hash. Nhật ký nên trả lời ai duyệt, phiên nào thay phiên nào, phạm vi và nguyên nhân, không cần sao chép dữ liệu nhạy cảm vào nơi nhiều người cùng xem.

### 6.3. Mẫu bằng chứng có thể kiểm tra lại

```text
Report: CLOSE-2026
Contract: EXPENSE-FY-01
OldVersion: V1 / Snapshot S0 / 2027-01-04T02:00Z
NewCandidate: V2 / Snapshot S1 / 2027-01-08T02:00Z
Scope: S4A, 0L, VN01, K4, FY2026, selected expense lines
Currency: VND, values expressed in million VND
Old: 200, 3 distinct keys
New: 230, 8 distinct keys
AddedKeys: A04,A05,A06,A10,A11
RemovedKeys: none
ChangedValuesForCommonKeys: none
Bridge: +20 target-late, +10 source-new, 0 net paired adjustment
PeriodComposition: 012=220; 013=10; 014=0 in S1
DataQuality: fixture checks passed; runtime completeness still requires evidence
PublicationDecision: pending authorized approval
PriorVersionRetention: V1 remains reproducible
```

Không điền “đủ dữ liệu nguồn” chỉ vì bảng này đã có tổng. Ở hệ thống thật, phải gắn bằng chứng đối chiếu với nguồn, tình trạng hàng đợi hoặc cơ chế xác nhận tương ứng. Tài liệu run settings cho Datasphere mô tả nhịp kiểm tra delta và trạng thái chạy dài; trạng thái flow không thay một bằng chứng rằng toàn bộ đối tượng đã bắt kịp mốc mong muốn. Xem [Configure the Run Settings of a Replication Flow](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/3f5ba0c5ae3944c1b7279bb989a2a5b5.html).

### 6.4. Ma trận kiểm thử độc lập

Mỗi ca bắt đầu lại từ snapshot và phạm vi được ghi. Không cộng chênh lệch của các ca khác nhau thành một “tổng lỗi”.

| Ca | Điều kiện và thao tác | Kết quả mong đợi | Lỗi phát hiện |
|---|---|---|---|
| T01 | S0, FY2026, gồm điều chỉnh | 200; 3 khóa | Nhầm mốc dữ liệu |
| T02 | S1, FY2026, chỉ thường | 220; 4 khóa | Lẫn kỳ 013 vào kỳ thường |
| T03 | S1, FY2026, chỉ đặc biệt | 10; 4 khóa | Mất điều chỉnh hoặc mất cặp triệt tiêu |
| T04 | S1, FY2026, tất cả kỳ | 230; 8 khóa | Tổng hai thành phần không khớp |
| T05 | S2, FY2026, tất cả kỳ | 238; 9 khóa | Thiếu kỳ 014 |
| T06 | S2, FY2027/001 | -43; A08/A09/A12 | Gán kỳ bằng DocumentDate |
| T07 | S2, chọn PostingDate trong tháng 12/2026 | 238; gồm 012/013/014 | Dùng ngày để giả lập “chỉ kỳ 12” |
| T08 | S2, chọn FY2026/012 | 220 | Phân biệt T07 với kỳ thường |
| T09 | So FY2026 S0→S1 | +30; 5 khóa thêm | Đánh đồng tất cả với kỳ 13 |
| T10 | So FY2026 S1→S2 | +8; A07 | Gộp nhầm +5 của năm mới |
| T11 | S1, bỏ riêng A10/A11 trong bản sao kiểm thử | Vẫn 230 nhưng chỉ 6 khóa: FAIL | Chỉ kiểm tổng |
| T12 | S1, tải lại đúng dữ liệu | Vẫn 230 và 8 khóa | Cộng đôi thành 460/16 |
| T13 | S2, drill-down A04 và A07 | Cùng PostingDate, kỳ 013/014 khác nhau | Ghi đè kỳ từ ngày |
| T14 | Mở lại V1 sau khi có S2 | Vẫn 200 và 3 khóa | Snapshot giả hoặc bản cũ bị ghi đè |
| T15 | Người dùng không có quyền VN01 đọc trực tiếp/export | Không trả khóa/số tiền trái phép | Chỉ ẩn bộ lọc giao diện |
| T16 | Nguồn còn pending/không đủ bằng chứng | Không ký tổng cuối cùng; nêu trạng thái | Dùng Active hoặc số 0 thay tính đầy đủ |

T11 là biến thể lỗi dùng để kiểm thử, không phải một snapshot hợp lệ thay S1. T15 không được chấm PASS chỉ vì dịch vụ hỏng không trả dữ liệu; cần chứng minh hệ thống hoạt động và từ chối đúng quyền. T16 có thể đạt hành vi xử lý ngoại lệ nhưng bộ số vẫn chưa đủ điều kiện công bố cuối cùng.

### 6.5. Quan sát sai lệch và hướng điều tra

- **SAC 200, nguồn cùng năm/kỳ đang 230:** trước tiên kiểm tra SAC đang dùng V1/S0 hay snapshot mới. Nếu báo cáo cố ý giữ bản phát hành, không gọi đó là lỗi refresh.
- **SAC 230, yêu cầu chỉ kỳ thường ở S1:** sai chính sách kỳ; kỳ thường là 220. Chênh 10 khớp kỳ đặc biệt nhưng vẫn cần đối chiếu khóa.
- **SAC 238 nhưng yêu cầu V2/S1:** số thuộc S2 đang tràn vào V2. Khôi phục tính bất biến của phiên bản, không sửa số thủ công.
- **Đích 210 ở S1:** có thể đã thêm ròng kỳ 13 là 10 nhưng thiếu A06 20. Chỉ là giả thuyết; kiểm chứng tập khóa trước khi sửa.
- **Đích 230 nhưng thiếu A10/A11:** tổng đúng, độ đầy đủ sai. Hai dòng không còn truy vết được.
- **Cùng mốc mà nguồn/đích khác quyền:** không so hai tổng rồi mở rộng quyền người dùng để làm khớp; dùng vai trò đối chiếu được phép hoặc so trong cùng phạm vi.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả hoặc nguyên nhân bị che | Cách sửa cụ thể |
|---|---|---|
| Kỳ 13 đổi thành tháng 1 năm sau | Chuyển chi phí khỏi năm đóng sổ | Giữ FY/kỳ nguồn; tạo nhóm hiển thị riêng nếu cần |
| Lấy tháng PostingDate làm mọi FiscalPeriod | A04 và A07 bị gộp vào 012 | Dùng trường năm/kỳ có thẩm quyền và FYV tương ứng |
| Dùng DocumentDate để lọc báo cáo kỳ ghi sổ | A08/A12 bị đẩy về năm cũ | Tách báo cáo theo ngày chứng từ với báo cáo theo kỳ |
| Lấy năm SourceEntryAt làm FiscalYear | A03/A06 và các điều chỉnh lệch năm | Giữ hai trục; dùng entry time chỉ cho phân tích ghi nhận |
| Chỉ tải PostingDate sau lần chạy trước | Mất chứng từ mới nhưng ghi sổ ngày cũ | Dùng cơ chế thay đổi hoặc tải lại kỳ có hợp đồng phù hợp |
| Thấy kỳ đóng thì không cập nhật kho nữa | Bỏ cả điều chỉnh hợp lệ lẫn dữ liệu đã có nhưng tải chậm | Tách trạng thái ghi sổ khỏi tiếp nhận/đối chiếu dữ liệu |
| Tổng ròng bằng 0 nên bỏ dòng | Mất A10/A11, sai audit trail | Giữ khóa, tổng dương/âm và kiểm đếm dòng |
| Đảo năm sau rồi trừ lại năm cũ trong ETL | Thay đổi ngầm nghĩa phát sinh theo kỳ | Giữ kỳ của mỗi bút toán, chỉ liên kết để giải thích |
| Ghi đè bản đã phát hành khi refresh | Không tái hiện được số người nhận đã dùng | Tạo phiên mới, giữ snapshot và nhật ký thay thế |
| Lọc timestamp trên bảng hiện tại để hứa tái tạo lịch sử | Cập nhật/xóa làm sai snapshot quá khứ | Giữ lịch sử hoặc snapshot thực sự bất biến |
| Bù tay số thiếu vào tổng để kịp đóng | Không còn truy được chứng từ và có thể cộng hai lần khi dữ liệu tới | Ghi ngoại lệ, sửa tải, chốt tập mới và đối chiếu lại |
| Mở kỳ/cấp quyền rộng để báo cáo “đạt” | Vượt quyền của nhóm báo cáo và tăng rủi ro dữ liệu | Chuyển đúng người phụ trách; nghiệm thu lại trong phạm vi đã duyệt |

## Bài thực hành

Các bài độc lập, dùng contract và fixture mục 3–4. Mọi giá trị là triệu VND. Không cộng kết quả các bài thành một phiên bản báo cáo mới.

### Bài 1 — Cùng ngày ghi sổ nhưng khác kỳ

Tại S2, một lập trình viên dùng tháng của PostingDate và gán tất cả dòng FY2026 vào kỳ 012.

1. Tổng “kỳ 012” sai là bao nhiêu, tổng đúng là bao nhiêu?
2. Những dòng nào bị phân loại sai? Tổng và số dòng của chúng?
3. Đề xuất ca kiểm thử vừa phát hiện sai tổng vừa chứng minh kỳ 013 khác 014.

### Bài 2 — Giải thích thay đổi sau lần công bố

Một người quản lý thấy FY2026 từ 200 ở V1 tăng lên 230 ở bản ứng viên V2.

1. Lập cầu nối theo nguyên nhân nguồn/đích, ghi rõ từng ID.
2. Có bao nhiêu khóa mới nhưng đóng góp ròng bằng 0?
3. Vì sao không thể viết “30 triệu điều chỉnh kỳ 13”?
4. Nêu một điều kiện chưa đủ để phát hành V2 dù các phép cộng đúng.

### Bài 3 — Ba bộ lọc không cùng nghĩa

Tại S2, trong toàn fixture:

- X chọn FY2026/012.
- Y chọn PostingDate từ 01/12/2026 đến trước 01/01/2027.
- Z chọn DocumentDate từ 01/12/2026 đến trước 01/01/2027.

Tính tổng và số dòng từng lựa chọn. Z có đưa A09 vào không? Giải thích vì sao không thể coi cả ba là “chi phí tháng 12”.

### Bài 4 — Thiết kế kiểm thử tải lại

Tại S1, FY2026 có tám dòng, tổng 230. Một lần chạy lặp nối thêm nguyên tập đó vào đích. Một kiểm thử khác làm mất A10 và A11 nhưng giữ mọi dòng còn lại.

1. Mỗi biến thể trả tổng/số dòng nào?
2. Bộ kiểm tra tối thiểu gồm những chỉ số nào để phát hiện cả hai?
3. Vì sao không xóa mọi dòng số âm để tránh lỗi?

### Bài 5 — Năm sau đảo chứng từ năm trước

A02 +60 thuộc FY2026/012, A09 -60 thuộc FY2027/001. Người dùng đề nghị loại A02 khỏi báo cáo FY2026 vì nó đã bị đảo.

1. Theo contract hiện tại, FY2026 tại S2 có đổi từ 238 không?
2. Tổng FY2027/001 tại S2 là bao nhiêu?
3. Viết câu trả lời ngắn cho người dùng và nêu cách giữ liên kết đảo.

### Bài 6 — Snapshot và bản phát hành

Giả sử hệ thống chỉ giữ một bảng hiện tại. Sau S1, một giá trị của khóa cũ bị sửa theo cơ chế nguồn được hỗ trợ, nhưng đích không lưu ảnh trước. Nhóm phát triển nói vẫn tái tạo V1 bằng cách lọc timestamp tải.

1. Có đủ cơ sở chứng nhận tái hiện V1 không? Vì sao?
2. Cần bổ sung sản phẩm/bằng chứng nào?
3. Viết một tiêu chí nghiệm thu cho việc mở lại V1 sau khi đã có S2, và một tiêu chí xử lý khi chưa đủ dữ liệu nguồn.

## Gợi ý đáp án và cách tự đối chiếu

<details>
<summary>Mở đáp án bài thực hành</summary>

**Bài 1.** “Kỳ 012” sai là 238 với 9 dòng; đúng là 220 với 4 dòng. Sai phân loại A04/A05/A10/A11 của 013 và A07 của 014: tổng 18, 5 dòng. Kiểm thử cần kỳ 012=220/4 khóa, 013=10/4 khóa, 014=8/1 khóa, đồng thời A04 và A07 cùng PostingDate nhưng không cùng kỳ.

**Bài 2.** A06 là +20 tới đích muộn; A04/A05 là +10 ghi nhận ở nguồn sau S0; A10/A11 là hai khóa mới +7/-7, ròng 0. Có 5 khóa mới tổng +30, trong đó 2 khóa triệt tiêu. Không thể gán tất cả vào kỳ 13 vì A06 thuộc 012. Chưa có bằng chứng nguồn đầy đủ, phạm vi quyền không khớp hoặc chưa được phê duyệt đều có thể chặn phát hành dù số học fixture đúng.

**Bài 3.** X=220, 4 dòng. Y=238, 9 dòng FY2026 gồm các kỳ 012/013/014. Z=255, 11 dòng: 238 của FY2026 cộng A08 12 và A12 5. Z không có A09 vì DocumentDate của nó là 02/01/2027. X theo kỳ thường, Y theo ngày ghi sổ, Z theo ngày trên chứng từ; không thay tên bộ lọc để coi chúng cùng nghĩa.

**Bài 4.** Nối lặp nguyên tập trả 460, 16 dòng vật lý nhưng chỉ 8 khóa phân biệt. Mất A10/A11 trả 230, 6 dòng/6 khóa. Cần tổng có dấu, số dòng vật lý, số khóa phân biệt, tập khóa kỳ vọng và số tiền theo khóa; bổ sung tổng dương/âm giúp chẩn đoán. Xóa số âm làm mất điều chỉnh hợp lệ A05/A11 và đổi định nghĩa measure, không sửa nguyên nhân trùng hay mất dữ liệu.

**Bài 5.** FY2026 tại S2 vẫn 238; FY2027/001 là 12-60+5=-43. Có thể trả lời: “Báo cáo này giữ phát sinh theo kỳ ghi sổ, nên A02 vẫn ở FY2026 và A09 ở FY2027. Tôi sẽ giữ liên kết chứng từ gốc–đảo để giải thích; nếu cần góc nhìn vòng đời ròng, phải đặt tên và duyệt định nghĩa riêng.” Không xóa A02 hoặc chuyển A09 về năm cũ trong measure hiện tại.

**Bài 6.** Không đủ. Timestamp hiện tại không khôi phục giá trị cũ đã mất; ngay cả khóa còn tồn tại cũng có thể mang số khác. Cần snapshot bất biến hoặc lịch sử đủ tái tạo cùng contract/quyền, cộng bằng chứng kiểm tra lại. Tiêu chí: Given V1 đã phát hành từ S0 và hệ thống hiện có S2, When mở/export V1 bằng danh tính được phép, Then vẫn 200, đúng 3 khóa A01/A02/A03 và cùng giá trị từng khóa. Tiêu chí ngoại lệ: Given nguồn còn pending, When yêu cầu phát hành bản cuối, Then chặn chứng nhận đầy đủ, hiện lý do và giữ nguyên bản phát hành trước; không điền 0 hoặc bù tay.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao PostingDate 31/12 không đủ phân biệt kỳ 012, 013 và 014?
2. Ngày nhập hệ thống tháng 1 có tự làm khoản tiền thuộc FY2027 không?
3. Chứng từ mới ở nguồn và chứng từ tới đích muộn khác nhau ở bằng chứng nào?
4. Vì sao một cặp điều chỉnh ròng bằng 0 vẫn quan trọng với nghiệm thu?
5. Flow Active và phép cộng khớp có đủ để ký báo cáo cuối cùng không?
6. Phạm vi quyền khác nhau giữa nguồn và báo cáo ảnh hưởng đối chiếu ra sao?
7. Giữ snapshot khác gì chỉ lưu ngày giờ refresh trên màn hình?

<details>
<summary>Mở gợi ý tự kiểm tra</summary>

1. Kỳ đặc biệt cần thuộc tính kỳ đã ghi ở nguồn; cùng ngày trong kỳ cuối có thể mang kỳ thường hoặc đợt điều chỉnh khác nhau. Không suy lại chỉ từ tháng.
2. Không. Trong contract này, FiscalYear/FiscalPeriod gốc quyết định phạm vi phát sinh; ngày nhập chỉ giải thích thời điểm ghi nhận. A03 là ví dụ.
3. Cần thời điểm hoặc bằng chứng tồn tại ở nguồn trước/sau mốc công bố và thời điểm sẵn sàng ở đích. Chỉ có thời điểm đích thì chưa phân loại chắc chắn.
4. Tổng không đổi nhưng số dòng, tập khóa, lịch sử và quyền có thể sai. A10/A11 không được biến mất chỉ vì +7-7=0.
5. Không. Còn cần bằng chứng đúng tập nguồn, mốc xử lý, chất lượng, phạm vi quyền và quyết định phát hành phù hợp. Flow đang chạy không phải cam kết đã bắt kịp mọi thay đổi.
6. Hai tổng có thể khác hợp lệ; phải so trong cùng phạm vi hoặc dùng vai trò đối chiếu được phép. Không tự mở rộng quyền người dùng để ép khớp.
7. Snapshot phải tái hiện tập dòng và giá trị tương ứng. Nhãn refresh chỉ nói một hành động/thời điểm giao diện, không giữ được dữ liệu cũ sau cập nhật/xóa.

</details>

## Checklist nghiệm thu

- [ ] Tên chỉ tiêu xác định rõ phát sinh, không trộn với số dư đầu kỳ hoặc tổng mọi dòng kế toán.
- [ ] Ledger, công ty, FYV, năm/kỳ và phạm vi tài khoản có trong contract.
- [ ] Kỳ đặc biệt giữ nguyên năm/kỳ nguồn, không đổi thành tháng năm sau.
- [ ] Bộ lọc “chỉ kỳ thường” và “gồm điều chỉnh” có nhãn và tập kỳ khác nhau.
- [ ] DocumentDate, PostingDate, thời gian nguồn và thời gian đích không bị dùng thay thế.
- [ ] Timestamp có múi giờ và ngữ nghĩa đã xác nhận; không tự bịa độ chính xác.
- [ ] So snapshot dùng cùng định nghĩa, tiền tệ, dấu và phạm vi quyền.
- [ ] Cầu nối có thêm/mất/thay đổi theo khóa và cộng đúng tổng mới trừ tổng cũ.
- [ ] Cặp triệt tiêu, số âm và chứng từ đảo vẫn truy được.
- [ ] Cơ chế tải không bỏ dòng ngày ghi sổ cũ nhưng tới muộn; chạy lại không cộng đôi.
- [ ] Snapshot hoặc lịch sử đủ tái hiện bản đã phát hành, không chỉ lưu timestamp hiện tại.
- [ ] Thiếu bằng chứng đầy đủ được trình bày thành ngoại lệ, không giả làm 0 cuối cùng.
- [ ] Phát hành lại có quyết định được phép, mã phiên mới và giữ được bản trước.
- [ ] Drill-down và export không làm lộ dòng ngoài quyền.
- [ ] Hồ sơ tách quan sát fixture khỏi bằng chứng runtime SAP thật.

## Tài liệu tham khảo

Các liên kết chính thức dưới đây hỗ trợ phân biệt ngữ nghĩa và khả năng sản phẩm; phải chọn edition/release tương ứng triển khai. Fixture A01–A12, snapshot S0–S2, contract, cầu nối và quy trình phiên bản trong bài là thiết kế học tập riêng, không sao chép số liệu SAP và không chứng nhận hệ thống đã chạy.

1. [SAP Help — Special Periods (Adjustment Periods)](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/e45f5a3a62cc4e3ebcc7d18fa7eeb3a3.html): mục đích kỳ đặc biệt, quan hệ với kỳ thường cuối và điều kiện nhập kỳ.
2. [SAP Help — Fiscal Year and Fiscal Year Variant](https://help.sap.com/docs/SAP_S4HANA_CLOUD/dadf2b025941436d9b47ace8afca6281/7353d7531a4d424de10000000a174cb4.html): năm/kỳ, lịch không trùng năm dương lịch và lưu giao dịch theo kỳ.
3. [SAP Help — Date Fields Included in the Journal Entry](https://help.sap.com/docs/SAP_S4HANA_CLOUD/6b39bd1d0e5e4099a5b65d835c29c696/cef14d34e111430d815c72e8757e3345.html): bảng phân biệt document date, entry date và posting date; kiểm tra mapping thực tế của nguồn.
4. [SAP Learning — Using Posting Period Variants to Control the Opening and Closing of Posting Periods](https://learning.sap.com/courses/local-close-for-the-general-ledger/using-posting-period-variants-to-control-the-opening-and-closing-of-posting-periods_e7818699-66ac-451f-8687-981376d9b6aa): kiểm soát mở/đóng kỳ và phạm vi điều chỉnh trong bối cảnh bài học SAP.
5. [SAP Help — Select Source and Target Connections for Replication Flows](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/10891192186c4920b08939a7b46adc79.html): loại tải và điều kiện hỗ trợ theo kết nối.
6. [SAP Help — Configure the Run Settings of a Replication Flow](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/3f5ba0c5ae3944c1b7279bb989a2a5b5.html): nhịp xử lý delta và trạng thái vận hành, không thay bằng chứng đối chiếu dữ liệu.
