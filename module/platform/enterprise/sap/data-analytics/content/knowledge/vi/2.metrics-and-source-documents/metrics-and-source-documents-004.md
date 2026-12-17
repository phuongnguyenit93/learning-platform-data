# Phân biệt ngày chứng từ, ngày hạch toán và kỳ báo cáo

> Ngày in trên chứng từ, ngày số tiền đi vào sổ và thời điểm dữ liệu được biết là ba câu hỏi khác nhau. Muốn đối chiếu một báo cáo SAP, phải chốt vai trò ngày, lịch tài chính và phiên bản dữ liệu trước khi so số tổng; đổi bộ lọc ngày không phải là cách sửa một chênh lệch chưa giải thích.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt ngày chứng từ, ngày hạch toán, thời điểm nhập và thời điểm hoàn tất nạp bằng câu hỏi nghiệp vụ cụ thể.
- Xác định khóa kỳ báo cáo gồm lịch tài chính, năm, kỳ và phạm vi sổ/công ty phù hợp.
- Tính độc lập số theo tháng hạch toán và tháng chứng từ từ cùng một tập dòng có dấu.
- Giải thích khác biệt giữa bản công bố gốc, bản điều chỉnh và dữ liệu đến muộn mà không xóa dấu vết.
- Lập hợp đồng trường ngày, ca thử ranh giới và bằng chứng đối soát để triển khai trong CDS, Datasphere, BW/4HANA hoặc SAC.

## 1. Một câu “báo cáo tháng 11” chưa đủ để viết bộ lọc

Người dùng có thể muốn ít nhất bốn sản phẩm khác nhau:

| Câu hỏi | Vai trò thời gian chính | Điều còn phải chốt |
|---|---|---|
| Tháng 11 đã ghi nhận bao nhiêu trên sổ? | Ngày hạch toán và kỳ tài chính | Ledger, công ty, tài khoản, kỳ đặc biệt có được tính không |
| Các chứng từ mang ngày trong tháng 11 có giá trị bao nhiêu? | Ngày chứng từ | Loại chứng từ, dấu và trạng thái hợp lệ |
| Sáng ngày 1/12 chúng ta đã công bố số nào cho tháng 11? | Kỳ nghiệp vụ cộng phiên bản công bố tại cutoff | Bản dữ liệu, phạm vi nạp, các ngoại lệ đã biết |
| Có bao nhiêu giao dịch được nhập muộn sau ngày chốt? | Thời điểm nhập/ghi nhận kỹ thuật so với mốc chốt | Múi giờ, định nghĩa muộn, cập nhật lại được xử lý thế nào |

Cùng một chứng từ có thể xuất hiện trong tháng 11 theo ngày chứng từ, tháng 12 theo ngày hạch toán và một lượt nạp ngày 2/12. Ba kết quả không nhất thiết mâu thuẫn. Sai sót xảy ra khi giao diện chỉ ghi “Tháng 11”, còn nguồn và đích đang chọn hai ý nghĩa khác nhau.

Sản phẩm cần bàn giao là **hợp đồng thời gian của chỉ tiêu**: chọn trường nào, vì sao, kỳ được xác định ra sao, bản công bố nào và lấy bằng chứng ở đâu. Không chỉ bàn giao một cột `Date` đã đổi tên.

## 2. Tách bốn lớp thời gian trên đường đi dữ liệu

### 2.1. Ngày chứng từ: chứng từ gốc ghi ngày nào?

Trong ngữ cảnh journal entry, `DocumentDate` thường mô tả ngày của chứng từ gốc. Trên một số giao diện SAP, nhãn có thể là Document Date hoặc Journal Entry Date; nhãn thân thiện phải được đối chiếu với định nghĩa trường của đối tượng/API/CDS thực tế.

Không suy luận rằng mọi trường có chữ “document” đều là ngày hóa đơn bán hàng. Một billing document, một journal entry và một yêu cầu điều chỉnh là các đối tượng khác nhau. Khi nối billing với FI, lưu riêng vai trò ngày của từng đối tượng nếu chúng phục vụ các câu hỏi khác nhau.

Ví dụ hóa đơn đề ngày 30/11 nhưng kế toán ghi sổ vào 1/12:

- Phân tích theo ngày hóa đơn có thể xếp giao dịch vào tháng 11.
- Báo cáo phát sinh FI theo ngày hạch toán có thể xếp vào kỳ tháng 12 của lịch đang xét.
- Một bên không tự động thay thế bên kia. Muốn đối chiếu phải lập cầu nối giải thích các dòng lệch ngày.

### 2.2. Ngày hạch toán: số tiền thuộc thời điểm nào trên sổ?

`PostingDate` là vai trò chính để xác định kỳ hạch toán thông thường theo cấu hình lịch tài chính của nguồn. Đây không phải lời khẳng định `MONTH(PostingDate)` luôn bằng số kỳ. Với lịch lệch năm, lịch tuần hoặc kỳ đặc biệt, cần dùng năm/kỳ và lịch đã được xác nhận cho đúng ngữ cảnh.

Quyền nhập ngày quá khứ, kỳ đang mở và các kiểm soát đóng sổ là trách nhiệm của hệ thống nghiệp vụ và người được phân quyền. Nhóm báo cáo không được sửa ngày hạch toán ở tầng đích để làm một chứng từ “rơi vào tháng mong muốn”. Nếu nghiệp vụ cần sửa sổ, xử lý qua quy trình kế toán được duyệt; báo cáo phải nhận kết quả và giữ liên hệ điều chỉnh.

### 2.3. Ngày/thời điểm nhập: lúc nào hệ thống ghi nhận thao tác?

Ngày tạo hoặc ngày nhập phục vụ theo dõi và kiểm toán, không thay thế ngày hạch toán. Một bút toán nhập ngày 2/12 vẫn có thể mang ngày hạch toán 30/11 nếu quy trình và kỳ cho phép.

Không đồng nhất một trường ngày với timestamp chính xác. Chỉ có `EntryDate = 2026-12-02` thì chưa biết bút toán đã có trước hay sau cutoff 08:00 cùng ngày. Muốn kiểm chứng mốc giờ phải dùng thông tin thời gian phù hợp, cùng quy ước múi giờ hoặc bằng chứng nguồn đã lưu.

Ngày nhập cũng không đương nhiên là ngày thay đổi cuối. Một cơ chế delta có thể theo dõi cập nhật bằng trường hoặc cơ chế khác. Bài này không định nghĩa phương pháp delta SAP; cần kiểm tra hợp đồng của connector và đối tượng trích xuất đang dùng.

### 2.4. Thời điểm nạp/công bố: đích đã biết và chốt gì?

Các trường như `load_completed_at`, `batch_id`, `publication_id` trong bài là **metadata minh họa do thiết kế sản phẩm dữ liệu quy định**, không phải tên trường SAP chuẩn áp dụng cho mọi hệ thống.

- Một dòng đã tồn tại ở nguồn nhưng chưa nạp tới đích là vấn đề độ đầy đủ của bản dữ liệu.
- Một dòng mới nhập sau cutoff nhưng hạch toán vào kỳ cũ là thay đổi phát sinh sau bản chốt.
- Một lượt nạp chưa hoàn tất không được công bố như bản kỳ đã đầy đủ chỉ vì có vài dòng đầu tiên.
- Timestamp của lần refresh story không chứng minh toàn bộ chuỗi trích xuất và mô hình đã chứa dữ liệu mới.

Hai trường hợp đầu có thể cùng làm tăng số kỳ cũ nhưng có nguyên nhân và hành động khác nhau. Hợp đồng phải lưu cách phân loại, thay vì dùng chung nhãn “dữ liệu muộn”.

## 3. Kỳ báo cáo không chỉ là tháng trên lịch

### 3.1. Từ ngày sang kỳ cần một lịch đã xác nhận

Đối với hạch toán thông thường, SAP xác định kỳ dựa trên ngày hạch toán và cấu hình fiscal year variant. Phạm vi áp dụng khác nhau theo sản phẩm, edition và ledger scenario; phải kiểm tra cấu hình thực tế, không lấy ví dụ của hệ khác làm cấu hình mặc định.

Một khóa nghiệp vụ để đối chiếu kỳ có thể gồm:

```text
(source_system, client_if_applicable, company_code,
 ledger, fiscal_calendar_or_variant, fiscal_year, fiscal_period)
```

Đây là hợp đồng phân tích, không phải tuyên bố đây là khóa chính vật lý của mọi bảng. Nếu nguồn đã cung cấp fiscal year/period đáng tin cậy, bảo toàn và đối chiếu chúng trước khi tự tính lại ở đích. Nếu phải ánh xạ từ ngày, bảng lịch cần có phạm vi áp dụng, phiên bản, khoảng hiệu lực và kiểm tra không thiếu/không chồng lấn.

### 3.2. Ví dụ riêng: năm tài chính từ tháng 4 đến tháng 3

Giả định đã được bộ phận kế toán xác nhận cho ví dụ: năm tài chính được đặt tên theo năm kết thúc, có 12 kỳ tháng, bắt đầu 1/4. Không suy từ đó ra mã fiscal year variant cụ thể.

| Ngày hạch toán | Năm dương lịch | Năm tài chính giả định | Kỳ thông thường |
|---|---:|---:|---:|
| 31/03/2027 | 2027 | 2027 | 012 |
| 01/04/2027 | 2027 | 2028 | 001 |
| 30/04/2027 | 2027 | 2028 | 001 |

Nếu đích lấy `YEAR(date)=2027`, `MONTH(date)=4` rồi gắn nhãn “FY2027/P004”, kết quả đã sai hợp đồng dù giá trị ngày không hỏng. Khi so kế hoạch với actual, kiểm tra cả hai có cùng lịch và cách đặt tên năm hay chưa.

### 3.3. Kỳ đặc biệt không phải tháng thứ 13

Trong ngữ cảnh FI-GL được tài liệu SAP mô tả, kỳ đặc biệt phục vụ các bước điều chỉnh đóng năm trong kỳ thông thường cuối. Ngày hạch toán vẫn phải thuộc kỳ thông thường cuối phù hợp; số kỳ đặc biệt được chỉ định riêng, không thể suy ra chỉ từ ngày.

Ví dụ độc lập, không cộng vào case tháng 11 ở phần sau:

| Dòng | Ngày hạch toán | Năm/kỳ nguồn đã xác nhận | Giá trị signed (triệu VND) |
|---|---|---|---:|
| YE-01 | 31/03/2027 | FY2027/P012 | 200 |
| YE-ADJ | 31/03/2027 | FY2027/P013 | −10 |

Với lịch giả định tháng 4–tháng 3:

- Bản “kết quả trước điều chỉnh đóng năm, chỉ kỳ thường” là 200.
- Bản “kết quả năm gồm kỳ điều chỉnh P013” là 190.
- Cả hai dòng cùng `PostingDate`. Nhóm theo ngày rồi xóa thông tin kỳ sẽ làm mất khả năng giải thích 200 so với 190.
- Không gán `P013` thành tháng 1/2028 hoặc ngày giả 31/13. Cũng không coi ngày nhập tháng 4 là bằng chứng khoản điều chỉnh thuộc năm mới.

Khả năng có và cách sử dụng kỳ đặc biệt phải xác minh trên nguồn/edition. Không mặc định chỉ bật Fiscal Year trong SAC là mọi kỳ đặc biệt ở nguồn được mô hình hóa đúng.

## 4. Chốt hợp đồng ngày trước khi triển khai

### 4.1. Mỗi vai trò ngày cần giữ tên và nguồn rõ ràng

| Thành phần | Nội dung phải ghi | Ví dụ cần tránh |
|---|---|---|
| Đối tượng nguồn | Journal entry item, billing item hoặc đối tượng khác | Gọi mọi dòng là “hóa đơn” |
| Trường ngày chính | Vai trò và tên kỹ thuật đã xác minh | Đổi tên hai cột thành cùng `Date` |
| Lịch/kỳ | Cấu hình áp dụng, năm/kỳ nguồn hoặc quy tắc ánh xạ | `MONTH()` dùng thay fiscal period |
| Dấu và giá trị | Tiền tệ, dấu, tài khoản/loại dòng được cộng | Cộng cả nhật ký cân bằng rồi gọi là doanh thu |
| Bộ lọc | Ledger, công ty, trạng thái, khoảng ngày/kỳ | Nguồn chỉ 0L nhưng đích lấy nhiều ledger |
| Mốc dữ liệu | Cutoff, múi giờ, batch hoàn tất, bản công bố | Dùng giờ mở màn hình thay mốc dữ liệu |
| Chỉnh sửa sau chốt | Tạo bản mới, cách giải thích và người duyệt | Ghi đè bản công bố gốc |
| Bằng chứng | Dòng nguồn, tổng theo kỳ/công ty, ca thử biên | Chỉ chụp một số tổng |

### 4.2. Khoảng lọc và múi giờ

Đối với trường ngày thuần, lọc tháng 11 có thể diễn đạt bằng khoảng nửa mở `[2026-11-01, 2026-12-01)`. Không cần tạo thời điểm 23:59:59.999 của ngày cuối tháng.

Đối với timestamp, cần thống nhất múi giờ trước khi so cutoff. Ví dụ `2026-12-01T08:00:00+07:00` là cùng thời điểm với `2026-12-01T01:00:00Z`. Không chuyển một ngày hạch toán thuần thành UTC rồi để nó lùi sang ngày hôm trước.

Ba phép kiểm khác nhau phải tách rõ:

1. Dòng thuộc kỳ nghiệp vụ nào?
2. Trạng thái dòng nào đã được biết tại mốc dữ liệu của bản công bố?
3. Phạm vi nạp của bản đó có được xác nhận hoàn tất không?

Đối với dữ liệu có thể sửa, chỉ thêm điều kiện `created_at <= cutoff` không tái tạo được lịch sử giá trị. Cần snapshot đã lưu hoặc cơ chế lưu thay đổi phù hợp. Trong thực hành dưới đây, các dòng kế toán giả định bất biến và có bằng chứng bản công bố riêng; đó là giả định của bộ dữ kiện, không phải cam kết mọi nguồn SAP bất biến theo cùng cách.

```mermaid
flowchart TD
    A["Chốt câu hỏi và chỉ tiêu"] --> B["Xác minh đối tượng và vai trò ngày"]
    B --> C["Chọn ngày chứng từ hoặc ngày hạch toán"]
    C --> D["Xác nhận lịch, năm, kỳ và ledger"]
    D --> E["Kiểm tra kỳ đặc biệt và ranh giới"]
    E --> F["Chọn bản dữ liệu và cutoff có múi giờ"]
    F --> G["Xác nhận phạm vi nạp hoàn tất"]
    G --> H["Đối soát khóa, dấu và tổng theo công ty"]
    H --> I["Thử dữ liệu đến muộn và chứng từ đảo"]
    I --> J["Công bố kèm phiên bản và bằng chứng"]
```

## 5. Sản phẩm mẫu: giải thích bản tháng 11 từ 100 lên 120

### 5.1. Bối cảnh và dữ kiện đầu vào

Doanh nghiệp giả định cần báo cáo **phát sinh doanh thu FI theo tháng hạch toán**, chỉ ledger `0L`, hai công ty `A` và `B`, tiền tệ VND. Lịch của case là năm dương lịch, 12 kỳ tháng; không có kỳ đặc biệt trong phạm vi này. Các giá trị đã được chuẩn hóa thành dấu doanh thu, chỉ bao gồm dòng tài khoản doanh thu được chọn, không có thuế và dòng phải thu.

Khóa thực tế phải gồm đủ ngữ cảnh nguồn và dòng. Các nhãn `J1/1` dưới đây chỉ rút gọn để tính bài. Tất cả thời điểm kỹ thuật dùng UTC+07:00; toàn bộ giá trị là **triệu VND**.

| Dòng | Công ty | Ngày chứng từ | Ngày hạch toán | Nhập nguồn lúc | Nạp đích hoàn tất | Giá trị |
|---|---|---|---|---|---|---:|
| J1/1 | A | 29/11/2026 | 30/11/2026 | 30/11 10:00 | 30/11 10:10 | +60 |
| J2/1 | B | 30/11/2026 | 30/11/2026 | 30/11 11:00 | 30/11 11:10 | +40 |
| J3/1 | A | 02/12/2026 | 30/11/2026 | 02/12 09:00 | 02/12 09:10 | +20 |
| J4/1 | A | 03/12/2026 | 03/12/2026 | 03/12 10:00 | 03/12 10:10 | −60 |
| J5/1 | B | 30/11/2026 | 01/12/2026 | 01/12 07:00 | 01/12 07:10 | +30 |

J3 là điều chỉnh nhập sau cutoff, được nghiệp vụ cho phép hạch toán về tháng 11. J4 là chứng từ đảo J1 với ngày hạch toán tháng 12. Giả định này không cấp quyền thực hiện bút toán trên hệ thống thật. J5 mang ngày chứng từ tháng 11 nhưng được hạch toán tháng 12.

Hai bản công bố:

- `PUB-NOV-01`: phạm vi đã hoàn tất tại `2026-12-01T08:00:00+07:00`; lưu bằng chứng nguồn và đích gồm J1, J2, J5. Khi lọc tháng hạch toán 11, chỉ J1 và J2 được tính.
- `PUB-NOV-02`: bản điều chỉnh, phạm vi đã hoàn tất tại `2026-12-04T08:00:00+07:00`; có đủ năm dòng, giữ liên kết với bản gốc và lý do điều chỉnh J3.

Trong bộ dữ liệu nhỏ này, không có lỗi thiếu nạp tại cutoff. Vì J3 chưa được nhập ở nguồn vào lúc chốt bản gốc, chênh lệch do J3 không được gọi nhầm là “luồng nạp bỏ sót dòng đã tồn tại”.

### 5.2. Kết quả đúng theo tháng hạch toán

| Bản/phạm vi | Công ty A | Công ty B | Tổng | Tập dòng |
|---|---:|---:|---:|---|
| Tháng 11, PUB-NOV-01 | 60 | 40 | **100** | J1, J2 |
| Tháng 11, PUB-NOV-02 | 80 | 40 | **120** | J1, J2, J3 |
| Tháng 12, dữ liệu tại 04/12 | −60 | 30 | **−30** | J4, J5 |
| Hai tháng, dữ liệu tại 04/12 | 20 | 70 | **90** | Cả năm dòng |

Giải thích bản điều chỉnh:

```text
Tháng 11 bản gốc                 100
Điều chỉnh J3 hạch toán tháng 11  +20
Tháng 11 bản điều chỉnh          120

Tháng 12 = J4 + J5 = -60 + 30 = -30
Hai tháng = 120 + (-30) = 90
```

Không loại J1 khỏi tháng 11 chỉ vì nó đã bị đảo trong tháng 12. Báo cáo theo phát sinh hạch toán giữ +60 ở kỳ 11 và −60 ở kỳ 12. Một sản phẩm khác muốn nhìn “giá trị cuối cùng sau đảo của giao dịch gốc” phải có tên, logic chuỗi và tiêu chí riêng; không thay âm thầm ngữ nghĩa của báo cáo này.

### 5.3. Đổi sang tháng chứng từ sẽ ra sản phẩm khác

Tại bản dữ liệu 04/12, nếu thực sự được yêu cầu phân tích theo `DocumentDate`:

| Tháng chứng từ | Công ty A | Công ty B | Tổng | Giải thích |
|---|---:|---:|---:|---|
| 11/2026 | 60 | 70 | **130** | J1 + J2 + J5 |
| 12/2026 | −40 | 0 | **−40** | J3 + J4 |
| Hai tháng | 20 | 70 | **90** | Không mất dòng, chỉ đổi cách nhóm |

Cầu nối từ tháng hạch toán 11 sang tháng chứng từ 11 là `120 − J3(20) + J5(30) = 130`. Tổng hai tháng cùng 90 **không chứng minh** mỗi tháng đúng. Đây là ca thử cần thiết vì kiểm tra một số tổng toàn phạm vi có thể bỏ lọt sai vai trò ngày.

### 5.4. Hồ sơ bàn giao mẫu đã điền

```yaml
report_id: FI_REVENUE_BY_POSTING_PERIOD
rule_version: "1.0"
measure: signed_revenue_million_vnd
source_scope:
  ledger: "0L"
  company_codes: ["A", "B"]
  status: posted
  account_scope: revenue_lines_only
business_time:
  primary_role: PostingDate
  fiscal_calendar: calendar_year_12_regular_periods
  reporting_period: "2026/011"
  special_period_policy: not_in_this_case
publication:
  id: PUB-NOV-02
  cutoff: "2026-12-04T08:00:00+07:00"
  prior_publication: PUB-NOV-01
  source_and_target_scope_complete: true
expected:
  unique_lines: 3
  company_A: 80
  company_B: 40
  total: 120
change_reason: J3_entered_after_prior_cutoff_and_posted_to_November
approval_roles: [finance_metric_owner, source_accountant, data_owner]
```

Mẫu này là hồ sơ minh họa, không phải cấu hình có thể chạy nguyên trạng trong SAP. Trên dự án thật phải thay danh tính nguồn, tên trường kỹ thuật và bằng chứng kiểm chứng; không ghi `true` nếu mới lập kế hoạch thử.

Ba quyết định thiết kế quan trọng:

1. **Giữ vai trò ngày riêng.** Truy vấn tháng hạch toán và tháng chứng từ dùng hai điều kiện tường minh, không ghi đè trường này bằng trường kia.
2. **Tách phiên bản quy tắc và phiên bản công bố.** J3 làm số thay đổi vì thêm dữ liệu sau chốt; quy tắc “theo PostingDate” không đổi. Nếu đổi sang DocumentDate thì phải đổi định nghĩa và quản lý tác động riêng.
3. **Đối chiếu theo kỳ và công ty.** Chỉ kiểm tra tổng 90 của hai tháng không bắt được lỗi 120/−30 bị biến thành 130/−40. Danh sách khóa và tổng A/B là bằng chứng bổ sung bắt buộc.

### 5.5. Ngoại lệ phải có kết quả mong đợi

| Ca thử | Cách gây tình huống trong bộ dữ liệu thử | Kết quả chấp nhận |
|---|---|---|
| Dòng nhập sau chốt | J3 chưa có ở PUB-NOV-01 | Bản gốc vẫn 100; bản mới 120 và có cầu nối +20 |
| Đích thiếu một dòng | Bỏ J2 trong bản mới nhưng nguồn có đủ | Đích 80 so nguồn 120; chênh lệch B=40; không công bố là hoàn tất |
| Đổi nhầm vai trò ngày | Lọc DocumentDate cho bản FI tháng 11 | Thấy 130; ca thử phải FAIL hợp đồng FI, không sửa nguồn |
| Loại chứng từ gốc đã đảo | Xóa J1 khỏi kỳ tháng 11 | Tháng 11 còn 60 thay vì 120; FAIL phát sinh theo kỳ |
| Nhận lại cùng phạm vi | Nạp lại năm dòng với cùng khóa nguồn | Vẫn năm khóa, tổng hai tháng 90; không cộng chồng |
| Cùng cutoff khác múi giờ hiển thị | 08:00+07 và 01:00Z | Cùng tập dữ liệu, không phát sinh bản khác chỉ do định dạng giờ |

## 6. Mang hợp đồng qua CDS, Datasphere, BW/4HANA và SAC

Không có một tên trường duy nhất cho mọi landscape. Hãy xác minh trên tài liệu đối tượng và dữ liệu nguồn được phép dùng.

- **CDS/nguồn SAP:** tìm đúng view và trường đáp ứng câu hỏi, kiểm tra khả năng sử dụng và phạm vi được hỗ trợ. Một view có trường ngày không tự chứng minh nó hỗ trợ extraction/delta cần thiết.
- **SAP Datasphere:** giữ các trường ngày với vai trò rõ ràng; ánh xạ lịch tài chính đúng phạm vi trước khi tạo tiêu thụ theo kỳ. Kiểm tra join lịch không nhân dòng và không làm mất ngày biên. Tính năng fiscal time dimension là phương tiện mô hình hóa, không tự xác nhận lịch của doanh nghiệp.
- **BW/4HANA:** bảo toàn phân biệt năm/kỳ tài chính với năm/tháng dương lịch khi ánh xạ vào đối tượng đích. Đối chiếu metadata lịch và biến truy vấn với nguồn; không suy đúng chỉ từ cùng nhãn “November”.
- **SAC:** kiểm tra date dimension, hierarchy và filter đang gắn với vai trò nào. Trong loại model có hỗ trợ cài đặt fiscal time, tháng bắt đầu và cách đặt tên năm cần thống nhất với hợp đồng. Với kết nối live, còn phải xác minh những gì mô hình nguồn/connector thực sự cung cấp.

Ví dụ SQL dưới đây chỉ minh họa kiểm chứng trên **bảng thử đã chuẩn hóa**, không phải lệnh đọc trực tiếp bảng SAP và không phải hướng dẫn xây delta:

```sql
-- PreparedPublicationLines đã chứa đúng bản công bố, khóa và trạng thái.
SELECT company_code,
       COUNT(*) AS line_count,
       SUM(signed_revenue_million_vnd) AS revenue
FROM PreparedPublicationLines
WHERE publication_id = 'PUB-NOV-02'
  AND ledger = '0L'
  AND posting_date >= DATE '2026-11-01'
  AND posting_date <  DATE '2026-12-01'
GROUP BY company_code;
```

Kỳ vọng là A: hai dòng/80, B: một dòng/40. Với lịch tài chính không theo tháng dương lịch hoặc cần tách kỳ đặc biệt, dùng khóa kỳ đã xác minh thay cho bộ lọc tháng trong ví dụ. Muốn tái tạo PUB-NOV-01 phải có đúng bản dữ liệu đã lưu, không thay ID vào một bảng “current” không lưu lịch sử rồi coi là đã tái hiện.

## 7. Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả hoặc dấu hiệu | Cách sửa cụ thể |
|---|---|---|
| Dùng DocumentDate cho báo cáo phát sinh FI mà không ghi rõ | Tháng 11 thành 130 thay vì 120 trong case | Chốt primary role, thử J3/J5 lệch ngày và lập cầu nối theo khóa |
| Dùng ngày nhập để phân kỳ tài chính | Điều chỉnh J3 bị đẩy sang kỳ 12 | Bảo toàn PostingDate và năm/kỳ nguồn; dùng ngày nhập để phân tích muộn |
| Tính `MONTH()` làm fiscal period | Sai khi năm bắt đầu tháng 4 hoặc lịch có cấu trúc khác | Dùng lịch/năm/kỳ đã xác nhận và thử 31/3–1/4 |
| Coi cutoff là ngày refresh màn hình | Story mới nhưng dữ liệu nạp chưa đủ | Gắn batch hoàn tất, phạm vi và publication ID với bằng chứng nguồn–đích |
| Ghi đè bản công bố cũ khi có điều chỉnh | Không giải thích được tại sao số từng gửi là 100 | Giữ PUB-NOV-01, tạo PUB-NOV-02 và cầu nối +20 có người xác nhận |
| Xóa chứng từ gốc vì hiện tại đã đảo | Làm sai phát sinh kỳ trước và che lịch sử | Theo dấu cặp gốc/đảo, giữ đúng ngày hạch toán mỗi dòng |
| Trộn timestamp UTC với giờ địa phương | Dòng tại biên cutoff lọt hoặc bị loại khác nhau | Chuẩn hóa so thời điểm, ghi offset; không timezone-shift trường ngày thuần |
| Nhóm ngày rồi bỏ số kỳ đặc biệt | Không phân biệt trước/sau điều chỉnh đóng năm | Giữ fiscal period và policy gồm/loại kỳ điều chỉnh trên từng báo cáo |

## 8. Bài thực hành

Tất cả dữ kiện trong phần này là giả định để tự tính, không phải kết quả đã đo trên tenant SAP thật. Đơn vị tiền là triệu VND.

### Bài 1. Viết hợp đồng cho hai yêu cầu

Người dùng yêu cầu (a) doanh thu đã hạch toán tháng 11 cho ledger 0L, công ty A/B; (b) theo dõi chứng từ mang ngày tháng 11 nhưng chưa chắc hạch toán cùng tháng. Lịch năm dương lịch, 12 kỳ, chưa xét kỳ đặc biệt. Bản chốt là 08:00+07 ngày 4/12.

Lập bảng hai dòng gồm tên đầu ra, vai trò ngày chính, bộ lọc kỳ/ngày, trạng thái được tính, cutoff và người xác nhận. Nêu ít nhất một dữ kiện còn thiếu trước khi cam kết kết quả của yêu cầu (b).

### Bài 2. Tính và giải thích hai tháng

Bốn dòng doanh thu đã hạch toán cùng ledger và tiền tệ:

| Dòng | Công ty | Ngày chứng từ | Ngày hạch toán | Giá trị |
|---|---|---|---|---:|
| X1 | A | 30/11 | 30/11 | +70 |
| X2 | A | 01/12 | 30/11 | +10 |
| X3 | B | 30/11 | 01/12 | +25 |
| X4 | A | 02/12 | 02/12 | −70 |

X4 là dòng đảo X1 theo liên kết chứng từ đã được xác nhận trong bộ đề; không suy quan hệ đảo chỉ từ việc hai số tiền đối nhau. Tất cả đã có trong bản dữ liệu. Tính tháng 11 và tháng 12 theo hai vai trò ngày; đối chiếu theo công ty và tổng hai tháng. Viết cầu nối để giải thích chênh lệch tháng 11, không gọi một bên sai nếu hai báo cáo có hợp đồng khác nhau.

### Bài 3. Phân biệt nhập muộn và nạp thiếu

Bản R1 cho kỳ tháng 11 được chốt lúc 08:00 ngày 1/12; biên bản ban đầu ghi nguồn và đích đều 90. Dòng L1 +15 được nhập nguồn ngày 2/12, hạch toán 30/11. Dòng L2 +5 đã có ở nguồn từ 30/11 nhưng do lỗi mapping không có ở đích; khi rà soát lại bằng chứng mới phát hiện bản R1 nguồn thực tế phải là 95, còn đích đã công bố vẫn là 90. Như vậy, chính tuyên bố đối soát trong biên bản ban đầu cần được kiểm tra lại.

Phân loại hai nguyên nhân, tính số đúng bản điều chỉnh sau khi nhận đủ hai dòng, và nêu phải sửa tuyên bố nào về R1. Đề yêu cầu giữ bản đã gửi và dấu vết thay đổi, không âm thầm xóa lịch sử sai lệch.

### Bài 4. Lịch tài chính và kỳ đặc biệt

Lịch giả định bắt đầu 1/4, đặt tên theo năm kết thúc, 12 kỳ thường và có P013. Dữ liệu nguồn đã xác nhận:

| Dòng | Ngày hạch toán | Năm/kỳ nguồn | Giá trị |
|---|---|---|---:|
| Y1 | 31/03/2027 | FY2027/P012 | +200 |
| Y2 | 31/03/2027 | FY2027/P013 | −10 |
| Y3 | 01/04/2027 | FY2028/P001 | +30 |

Tính kết quả FY2027 chỉ kỳ thường, FY2027 gồm điều chỉnh, FY2028/P001 và tổng ba dòng. Thiết kế ba ca nghiệm thu bắt lỗi `YEAR/MONTH`, mất P013 và nhầm năm tài chính; ghi rõ dữ kiện và kết quả mong đợi.

## 9. Câu hỏi tự kiểm tra

1. Vì sao biết ngày chứng từ là 30/11 chưa đủ kết luận phát sinh thuộc kỳ FI tháng 11?
2. Có thể tái tạo bản chốt 08:00 bằng một trường EntryDate không có giờ hay không? Cần bổ sung bằng chứng gì?
3. Vì sao số hai tháng cùng bằng 90 vẫn chưa chứng minh bộ lọc ngày đúng trong case chính?
4. Hai dòng cùng PostingDate có luôn cùng số kỳ hạch toán hay không, đặc biệt ở cuối năm?
5. Khi báo cáo gốc 100 được điều chỉnh thành 120 mà công thức không đổi, nên coi là thay đổi quy tắc hay thay đổi bản dữ liệu? Nếu đổi từ PostingDate sang DocumentDate thì sao?

## 10. Đáp án gợi ý

<details>
<summary>Đối chiếu bài thực hành</summary>

**Bài 1.** Một hợp đồng mẫu:

| Đầu ra | Vai trò ngày và lọc | Trạng thái/phạm vi | Mốc dữ liệu | Xác nhận |
|---|---|---|---|---|
| Phát sinh doanh thu FI kỳ 11 | PostingDate từ 01/11 đến trước 01/12; đối chiếu FY2026/P011 | Posted, ledger 0L, A/B, đúng dòng doanh thu | Bản hoàn tất tại 04/12 08:00+07 | Chủ chỉ tiêu tài chính và kế toán nguồn; data owner xác nhận nạp |
| Chứng từ mang ngày tháng 11 | DocumentDate từ 01/11 đến trước 01/12 | Phải chốt đối tượng và trạng thái: billing hay journal, gồm chưa ghi sổ không | Cùng cutoff nhưng có bằng chứng đầy đủ cho đối tượng đã chọn | Chủ quy trình chứng từ và chủ chỉ tiêu |

Thiếu định nghĩa đối tượng, cách xử lý chứng từ hủy/đang chờ hoặc có thuế hay không là lý do chưa cam kết số cho (b). Không tự lấy cấu hình FI của (a) áp sang mọi “chứng từ”.

**Bài 2.** Theo PostingDate: tháng 11 A=80/B=0/tổng 80; tháng 12 A=−70/B=25/tổng −45. Theo DocumentDate: tháng 11 A=70/B=25/tổng 95; tháng 12 A=−60/B=0/tổng −60. Hai cách đều có A=10/B=25/tổng 35 cho cả hai tháng. Cầu nối tháng 11: `80 − X2(10) + X3(25) = 95`. X4 giữ dấu âm; không xóa X1 khỏi tháng 11 chỉ vì có dòng đảo tháng 12.

**Bài 3.** L1 là phát sinh được biết sau cutoff, L2 là lỗi thiếu nạp của dòng đã có trước cutoff. Nguồn tại R1 đúng phải là 95 chứ không phải 90; bản đã gửi 90 có sai lệch thiếu 5 cần biên bản và dấu hiệu chất lượng, không được tiếp tục ghi là “đối soát nguồn–đích đầy đủ”. Bản điều chỉnh mới là `90 + 5 + 15 = 110`. Cầu nối ghi riêng +5 sửa thiếu nạp và +15 phát sinh sau chốt, cùng bằng chứng/duyệt; giữ bản R1 và trạng thái đã sửa giải thích.

**Bài 4.** FY2027 kỳ thường=200; FY2027 gồm P013=190; FY2028/P001=30; tổng=220. Ba ca thử:

| Ca thử | Dữ kiện | Kết quả cần đạt |
|---|---|---|
| Qua năm tài chính | Y1 ngày 31/3, Y3 ngày 1/4 | Y1 ở FY2027/P012; Y3 ở FY2028/P001, không FY2027/P004 |
| Cùng ngày khác kỳ | Y1 và Y2 cùng ngày 31/3 | Giữ hai khóa kỳ; báo cáo có thể cho 200 hoặc 190 theo policy tường minh |
| Đối chiếu tổng và phạm vi | Ba dòng, hai năm tài chính | Tổng 220, FY2027=190/FY2028=30 khi gồm điều chỉnh; không bỏ Y2 hoặc đưa Y3 vào năm cũ |

</details>

<details>
<summary>Đối chiếu câu hỏi tự kiểm tra</summary>

1. Ngày chứng từ mô tả ngày của đối tượng nguồn, còn phân kỳ FI thường theo PostingDate và lịch đã cấu hình. Cần kiểm tra cả ledger/năm/kỳ và các ngoại lệ kỳ đặc biệt.
2. Không đủ. Ngày không phân biệt trước/sau 08:00; cần timestamp có múi giờ hoặc snapshot/bằng chứng cutoff phù hợp. Dữ liệu có thể sửa còn cần lưu lịch sử trạng thái, không chỉ ngày tạo.
3. Đổi vai trò ngày chỉ chuyển J3 và J5 giữa hai tháng, không nhất thiết mất tổng. Phải so tháng 11/12 và A/B cùng danh sách khóa; tháng 11 là 120 theo hạch toán nhưng 130 theo chứng từ.
4. Không luôn. Kỳ đặc biệt được lưu riêng có thể dùng cùng ngày hạch toán thuộc kỳ thường cuối. Phải giữ fiscal period và policy gồm/loại điều chỉnh; đừng suy P013 từ tháng của ngày.
5. J3 thêm sau cutoff tạo bản dữ liệu/công bố mới trong khi quy tắc theo PostingDate vẫn 1.0. Đổi sang DocumentDate là đổi định nghĩa chỉ tiêu cần phiên bản quy tắc, xác nhận tác động và không thay ngầm báo cáo cũ.

</details>

## 11. Checklist nghiệm thu hợp đồng thời gian

- [ ] Tên chỉ tiêu nêu rõ theo ngày chứng từ, ngày hạch toán hay kỳ tài chính.
- [ ] Đối tượng và trường kỹ thuật nguồn đã được xác minh, không suy từ nhãn giao diện.
- [ ] Ledger, công ty, tiền tệ, dấu và trạng thái được tính đã có phạm vi rõ ràng.
- [ ] Năm/kỳ tài chính và lịch áp dụng không bị thay bằng năm/tháng dương lịch mặc định.
- [ ] Có ca thử ngày cuối kỳ và ngày đầu kỳ, gồm năm tài chính lệch năm nếu thuộc phạm vi.
- [ ] Chính sách kỳ đặc biệt được ghi rõ và kiểm tra bằng dòng cùng ngày khác kỳ.
- [ ] Trường ngày thuần không bị dịch múi giờ; timestamp cutoff có offset hoặc quy tắc chuẩn hóa.
- [ ] Bản công bố gắn với bằng chứng phạm vi nạp hoàn tất, không chỉ giờ refresh màn hình.
- [ ] Nguồn và đích được so theo cùng bản dữ liệu, kỳ và quyền xem.
- [ ] Đã tính tổng theo công ty/kỳ và kiểm tra khóa, không chỉ tổng toàn bộ thời gian.
- [ ] Phân biệt lỗi thiếu nạp trước cutoff với phát sinh mới sau cutoff và lưu cầu nối riêng.
- [ ] Bản gốc được giữ; bản điều chỉnh có lý do, người xác nhận và liên hệ với bản trước.

## 12. Ghi nhớ

Một số tiền chỉ có nghĩa khi gắn với đúng đối tượng, đúng ngày, đúng lịch và đúng bản dữ liệu. Khi hai báo cáo khác nhau, hãy hỏi “đang cùng hợp đồng thời gian chưa?” trước khi sửa công thức. Bộ bàn giao đáng tin phải cho phép người khác tái tính từ dòng nguồn và giải thích được cả bản công bố gốc lẫn bản điều chỉnh.

## 13. Tài liệu tham khảo

Các nguồn dưới đây đã được kiểm tra theo tên và nội dung trên SAP Help Portal. Chọn đúng release/edition và loại model của hệ thống triển khai; ví dụ số liệu, publication ID và bảng chuẩn hóa trong bài là thiết kế giả định để học, không phải tính năng mặc định đã được kiểm thử trên tenant.

1. [SAP S/4HANA — JournalEntry](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3ab6e6fc510f4840a5508e126ef01e22/f86c6ac195894569a9647e0ccc367a21.html). Tra định nghĩa trường DocumentDate, PostingDate và thông tin kỳ trong ngữ cảnh đối tượng API, tránh suy ngữ nghĩa chỉ từ tên hiển thị.
2. [SAP Documentation — Determining Posting Periods When Posting](https://help.sap.com/doc/8353d7531a4d424de10000000a174cb4/700_SFIN3E%20006/en-US/1352d7531a4d424de10000000a174cb4.html). Tra nguyên tắc xác định kỳ theo ngày hạch toán và điều kiện lịch/kỳ đã mở; đây là tài liệu nền, cần đối chiếu phiên bản triển khai.
3. [SAP S/4HANA Cloud — Fiscal Year and Fiscal Year Variant](https://help.sap.com/docs/SAP_S4HANA_CLOUD/2121275fa0824198b65bf1f4d71e5347/7353d7531a4d424de10000000a174cb4.html). Tra phân biệt năm dương lịch với năm tài chính và vai trò fiscal year variant; không áp quy tắc cấu hình Public Edition sang mọi landscape.
4. [SAP S/4HANA Cloud — Special Periods (Adjustment Periods)](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/e45f5a3a62cc4e3ebcc7d18fa7eeb3a3.html). Tra điều kiện ngày nằm trong kỳ thông thường cuối và số kỳ đặc biệt được chỉ định riêng; đối chiếu lại phạm vi edition và quy trình hạch toán thực tế.
5. [SAP Datasphere — Add a Fiscal Time Dimension](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/6d1ff7426b6342d7892697407bded26f.html). Tra vai trò chiều thời gian tài chính trong mô hình, tách khỏi việc tự suy tháng dương lịch.
6. [SAP Analytics Cloud — Create a Model from Scratch](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/18850a0e13944f53aa8a8b7c094ea29e/3ee0b7055e7d400bb08c7fda6f0f643a.html). Tra phần Date Settings về tháng bắt đầu năm tài chính, cách đặt tên theo năm bắt đầu/kết thúc và cách hiển thị thời gian đối với loại model được hỗ trợ.
