# Đi từ số tổng hợp đến danh sách chứng từ liên quan

> Đi từ một ô số đến chứng từ là quá trình chứng minh **những dòng nào đã góp vào đúng ô đó**, không phải chỉ mở được một ứng dụng có tên gần giống. Nguyên tắc cốt lõi là bảo toàn ngữ nghĩa chỉ tiêu, phạm vi lọc, thời điểm, quyền và danh tính dòng qua từng bước; chỉ so sánh tiền sau khi những điều kiện này đã khớp.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt mở rộng chiều trong báo cáo, chuyển đến danh sách dòng và mở một chứng từ gốc.
2. Lập hợp đồng ngữ cảnh cho đường đi từ ô tổng hợp đến các dòng đóng góp, gồm chỉ tiêu, khóa, bộ lọc, tiền tệ và người dùng.
3. Đối chiếu tổng tiền cùng tập khóa, số dòng và phân bổ theo công ty, thay vì kết luận từ một tổng bằng nhau.
4. Chẩn đoán trường hợp lệch do mất ngữ cảnh, phân trang, khác thời điểm, đổi grain hoặc giới hạn của ứng dụng đích.
5. Thiết kế ca nghiệm thu truy nguồn và quyền âm tính mà không sửa chứng từ, mở rộng quyền hay đổi bộ lọc chỉ để ép khớp số.

## 1. Ba bước điều tra khác nhau

Một giám đốc nhìn thấy doanh thu 225 triệu VND và hỏi “gồm những chứng từ nào?”. Có ít nhất ba yêu cầu khác nhau đằng sau câu hỏi đó:

| Bước | Câu hỏi cần trả lời | Sản phẩm cần có | Điều chưa được chứng minh |
|---|---|---|---|
| Mở rộng chiều trong báo cáo — drilldown | 225 được phân bổ theo công ty, tài khoản, kỳ hay chiều nào? | Các ô con cùng ngữ nghĩa đo | Chưa có danh sách từng dòng nguồn |
| Chuyển đến danh sách đóng góp — drillthrough/navigation | Những dòng kế toán nào tạo nên ô đang chọn? | Tập dòng có khóa, tiền và bộ lọc tương ứng | Chưa chắc mọi dòng đều mở được chứng từ chi tiết |
| Mở chứng từ — document navigation | Một dòng cụ thể thuộc chứng từ nào, nội dung và quan hệ ra sao? | Đúng header/item/view được phép của một chứng từ | Không phải toàn bộ số tiền trên chứng từ đều góp vào ô tổng ban đầu |

Không dùng “drilldown” như một nhãn chung che mất đầu ra. Một báo cáo thêm Company Code vào hàng có thể giải thích 225 thành 125 và 100, nhưng vẫn chưa bàn giao danh sách tám dòng doanh thu. Ngược lại, mở một chứng từ cân bằng tổng bằng 0 không bác bỏ việc dòng doanh thu của nó góp +45 vào chỉ tiêu.

Theo tài liệu SAP của **Journal Entry Analyzer (New Version)** trong SAP S/4HANA Cloud Public Edition, ứng dụng cho phép phân tích tổng hợp và đi vào từng journal entry; bản tài liệu tra cứu trong bài ghi App ID F0956B. Đây là ví dụ một khả năng được mô tả cho sản phẩm/phiên bản đó, không phải cam kết rằng mọi báo cáo S/4HANA đều có cùng menu hoặc cùng đường đích. Khi triển khai, đối chiếu app, edition, release và cấu hình thực tế bằng [tài liệu ứng dụng SAP](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/0abca34515924eb7b01ead137d066bf3.html).

## 2. Ô tổng hợp phải có một hồ sơ ngữ cảnh

### 2.1. Định nghĩa ô trước khi chọn chứng từ

Hồ sơ không chỉ chứa số tiền và tên tài khoản. Nó phải đủ để một người được phép chạy lại phép chọn tương đương.

| Nhóm | Nội dung cần ghi | Sai sót bị ngăn |
|---|---|---|
| Danh tính đầu ra | App/query/provider, edition/release; phiên bản báo cáo hay lần chạy nếu có | Nhầm báo cáo mới với báo cáo cũ có tên giống |
| Chỉ tiêu | Phát sinh hay số dư; công thức; tài khoản/đối tượng đóng góp; quy tắc dấu | Cộng tiền phải thu hoặc số dư đầu kỳ vào doanh thu phát sinh |
| Ngữ cảnh tổ chức | Hệ nguồn/client, ledger, company code, phạm vi tổ chức và hierarchy | Lấy dòng cùng số chứng từ ở công ty khác |
| Thời gian | Vai trò ngày, kỳ/năm tài chính, key date nếu có, mốc đọc dữ liệu | Dùng open on key date thay cho tất cả phát sinh trong kỳ |
| Tiền tệ | Trường amount, loại tiền tệ, currency code, đơn vị/scaling và làm tròn | So 125 triệu với 125 VND hoặc trộn các đồng tiền |
| Bộ lọc hữu hiệu | Biến bắt buộc/default, bộ lọc app/query/page/cell, điều kiện ẩn và trạng thái | App đích chỉ nhận được company nhưng mất điều kiện tài khoản |
| Người xem | Tài khoản thử, quyền tổng hợp, quyền dòng và quyền mở nguồn | Dùng kết quả admin để chứng minh kết quả người dùng thường |
| Kết quả kiểm soát | Số tiền, số dòng đóng góp, khóa duy nhất, phân bổ con cần so | Tổng đúng do mất một cặp đảo có net bằng 0 |

Không phải ứng dụng nào cũng xuất toàn bộ ngữ cảnh thành một tệp. Hồ sơ có thể là biên bản thao tác, ảnh bộ lọc cùng bảng mapping và kết quả đối chiếu. Trường chưa xác minh phải được ghi **chưa xác minh**, không điền bằng phỏng đoán từ tên màn hình.

### 2.2. Điều kiện của một danh sách “liên quan”

Có hai loại danh sách cần đặt tên khác nhau:

- **Danh sách dòng đóng góp:** từng dòng tham gia trực tiếp phép tính ô tổng. Nếu chỉ tiêu cộng được, có thể kiểm tổng sau chuẩn hóa về cùng hợp đồng amount/dấu.
- **Danh sách chứng từ liên quan:** tập header, chứng từ trước/sau, chứng từ đảo hoặc chứng từ logistics giúp giải thích nghiệp vụ. Một quan hệ liên quan không làm toàn bộ giá trị chứng từ đó trở thành đóng góp mới.

Ví dụ: hóa đơn bán hàng liên quan một journal entry; journal entry có dòng doanh thu và dòng phải thu. Từ dòng doanh thu đi đến header rồi xem cả hai dòng là đúng để giải thích chứng từ. Cộng lại toàn bộ header để đối chiếu ô doanh thu là sai phạm vi đo.

Với tỷ lệ, số dư cuối kỳ, số lượng chứng từ distinct hoặc chỉ tiêu tính toán, không áp dụng máy móc `SUM(amount)`:

| Loại ô | Bằng chứng phân rã phù hợp |
|---|---|
| Doanh thu thuần phát sinh | Tập dòng đúng tài khoản và kỳ; tổng có dấu theo công thức |
| Số chứng từ | Tập khóa header duy nhất, không đếm số dòng kế toán |
| Tỷ suất lợi nhuận | Dòng tạo tử số và mẫu số; tính lại tỷ lệ tổng, không cộng các tỷ lệ dòng |
| Số dư cuối kỳ | Số dư đầu kỳ cùng phát sinh và phạm vi cần thiết, hoặc nguồn số dư tương đương đã xác minh |
| Tổng hierarchy hay chỉ tiêu có điều kiện | Thành viên/điều kiện thực tế, kể cả phần chưa gán hoặc ngoại lệ đã được định nghĩa |

## 3. Bảo toàn ngữ cảnh qua các ranh giới ứng dụng

### 3.1. Không coi điều hướng thành công là ngữ cảnh đã đủ

Sau khi mở ứng dụng đích, xác minh hai phần:

1. **Đã truyền gì:** tham số, giá trị bộ lọc, khóa đã nhận ở đích.
2. **Đích thực sự dùng gì:** bộ lọc hữu hiệu, mặc định, variant đang tải, lựa chọn trạng thái và khoảng ngày sau khi truy vấn.

Một giá trị hiện trong URL hoặc menu ngữ cảnh chưa đủ chứng minh nó đã được áp dụng. Cũng không giả định mọi giá trị không hiện trên filter bar đều bị mất; có điều kiện nằm trong query hay cấu hình. Cần mapping và kết quả thử cho đúng cặp app.

SAP có tài liệu điều hướng cho những framework và ứng dụng cụ thể. Chẳng hạn, tài liệu **Group Financial Statements – Review Booklet** trên nhánh on-premise mô tả chuyển ngữ cảnh sang app group reporting, đồng thời nêu trường hợp kết quả có thể lệch khi điều kiện chọn phức tạp không được truyền đầy đủ. Đây là **cảnh báo có phạm vi group reporting**, dùng để nhắc phải kiểm ngữ cảnh; không suy ra rằng mọi Fiori navigation đều có cùng hạn chế. Xem [Navigate to Other Apps](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/6b356c79dea443c4bbeeaf0865e04207/a13b9b4161e34633b4af09fea37c8980.html).

### 3.2. Chốt đường đi cho đúng đối tượng

Một đường đi khả thi cần được chứng minh theo ba lớp:

| Lớp | Cần kiểm chứng | Bằng chứng đầu ra |
|---|---|---|
| Ô → các chiều con | Các subtotal có cùng định nghĩa/currency, không đổi loại chỉ tiêu | Company 1000=125; company 2000=100; tổng 225 trong case bài |
| Chiều/ô → dòng | Tập khóa đóng góp, bộ lọc, ledger/view, toàn bộ trang và quyền | Tám dòng doanh thu đúng scope, không phải tám header bất kỳ |
| Dòng → chứng từ | Đúng đối tượng, đầy đủ khóa header/item và quyền nguồn | Dòng REV −45 mở đúng JE105 của company 1000/năm 2026 |

Theo tài liệu **Display Line Items in General Ledger (F2217)** cho Public Edition, người dùng có thể chọn các loại dòng theo trạng thái và điều kiện, gồm all items theo khoảng posting date hoặc cách chọn open/cleared theo key date. Vì vậy, không dùng cùng một nhãn “tháng 11” để coi hai lựa chọn trạng thái là tương đương. Chỉ chọn F2217 làm đích khi phạm vi và khả năng của app phù hợp câu hỏi; xem [Display Line Items in General Ledger](https://help.sap.com/docs/r/0fa84c9d9c634132b7c4abb9ffdd8f06/latest/en-US/bd874158706b9144e10000000a4450e5.html).

### 3.3. Chọn khóa phù hợp cấp đang mở

Không gửi duy nhất số chứng từ nếu nó không duy nhất trong nguồn đang dùng. Hồ sơ mapping phải chỉ rõ:

- Nguồn và client hoặc định danh tương đương khi có nhiều hệ nguồn.
- Company code, fiscal year và số accounting document cho header FI phù hợp.
- Ledger và định danh dòng ở nguồn/phép nhìn đang đối chiếu nếu grain phụ thuộc ledger.
- Khóa khác của billing/logistics hay đối tượng nghiệp vụ khi chuyển qua quan hệ, thay vì gán khóa FI cho mọi loại chứng từ.

Tên trường, định dạng item và ý nghĩa key cụ thể phải lấy từ app/CDS/API thực tế. Bài dùng nhãn rút gọn trong bảng để học cách kiểm chứng, **không cung cấp một cấu hình navigation có thể áp dụng nguyên xi vào tenant**. Đặc biệt, số dòng trong Entry View và Ledger View không mặc nhiên là cùng một mã hay cùng cardinality.

## 4. Quy trình kiểm chứng một đường truy nguồn

```mermaid
flowchart TD
    A["Chọn ô và ghi số đo cùng ngữ cảnh"] --> B["Chốt tập dòng đóng góp kỳ vọng"]
    B --> C["Kiểm quyền tổng hợp và quyền chi tiết"]
    C --> D{"Được phép xem chi tiết?"}
    D -->|"Không"| E["Ghi giới hạn và kiểm không lộ dữ liệu"]
    D -->|"Có"| F["Mở chiều con hoặc app danh sách đúng scope"]
    F --> G["So bộ lọc hữu hiệu và thời điểm ở đích"]
    G --> H["Lấy đủ dòng và khóa qua toàn bộ trang"]
    H --> I{"Khóa và số đo có khớp?"}
    I -->|"Không"| J["Khoanh lớp lọc, grain, tiền tệ hoặc dữ liệu mới"]
    I -->|"Có"| K["Mở một dòng bằng khóa chứng từ đầy đủ"]
    K --> L["Xác minh item, header và quan hệ được phép"]
    J --> M["Giữ bằng chứng và chặn kết luận chưa đủ"]
    L --> N["Lưu hồ sơ nghiệm thu và ca hồi quy"]
```

Các bước thực hiện:

1. Lưu ô gốc, tên measure, đơn vị, phạm vi query, người dùng và mốc đọc; ghi rõ kết quả là đo thật hay dữ liệu mẫu.
2. Chọn một ô hẹp có thể kiểm độc lập; tách company/ledger/currency trước khi xử lý một ô quá rộng.
3. Dự kiến grain của danh sách đích: header, accounting line, billing item hay quan hệ. Nếu không có tập dòng giải thích trực tiếp, ghi khoảng trống thay vì gọi một tập gần giống là đầy đủ.
4. Dùng đường điều hướng được cấu hình hoặc chạy app đích với bộ lọc tương đương đã phê duyệt. Hai cách này là hai ca thử riêng, không dùng chạy tay để che lỗi mất filter của navigation.
5. Sau khi truy vấn, kiểm bộ lọc hữu hiệu, trạng thái lần chạy, số dòng và tổng; không cộng một trang đang hiển thị rồi coi là toàn danh sách.
6. So khóa hai chiều: dòng kỳ vọng thiếu ở đích và dòng đích ngoài kỳ vọng. Giữ cả dòng amount bằng 0 hoặc cặp có net 0 nếu hợp đồng yêu cầu.
7. Kiểm số tiền và phân bổ sau chuẩn hóa; ghi sai lệch và nguyên nhân ở từng lớp.
8. Mở một dòng bình thường, một dòng đảo/điều chỉnh và một khóa dễ nhầm để xác minh đúng chứng từ và quyền.
9. Lưu kết quả, giới hạn và người xác nhận. Không mở thêm quyền hay sửa postings trong quá trình đọc đối chiếu.

## 5. Sản phẩm mẫu: giải thích ô doanh thu 225 triệu VND

### 5.1. Bối cảnh và hợp đồng chỉ tiêu

Tất cả dữ liệu ở mục này **giả lập**, không phải kết quả từ một tenant SAP. Đội dự án cần chứng minh một đường đi từ báo cáo tổng hợp đến dòng và chứng từ nguồn trước khi nghiệm thu. Chỉ kiểm ở chế độ đọc.

Hợp đồng mẫu `TRACE-REV-R1`:

| Thuộc tính | Giá trị đã chốt cho case |
|---|---|
| Nguồn | S4P, client 100; một nguồn duy nhất |
| Phạm vi | Ledger 0L; company 1000 và 2000; fiscal year 2026 |
| Kỳ | Posting Date từ 2026-11-01 đến hết 2026-11-30 theo quy tắc ngày của nguồn |
| Measure | Doanh thu thuần phát sinh trên tập tài khoản REV đã duyệt |
| Amount | Canonical FI signed ở tiền tệ công ty VND; debit dương/credit âm trong fixture |
| Công thức báo cáo | `revenue_contribution = -canonical_fi_amount` cho đúng tập REV |
| Trạng thái | Dòng đã posted; không lấy parked, không lọc bỏ chứng từ chỉ vì đã bị đảo |
| Phạm vi dữ liệu R1 | Những dòng trong bảng dưới đã commit trước 08:00 ngày 2026-12-01 |
| Giới hạn | Một cutoff của dữ liệu mẫu để kiểm; không tuyên bố app live cung cấp time-travel |
| Quyền thử chính | U-AB đọc cả hai công ty và mở các chứng từ thuộc scope |
| Hợp đồng đích | Tập đóng góp có tám dòng REV; mở header sẽ có các dòng đối ứng ngoài tập REV |

Bản triển khai thực tế phải bổ sung danh tính app/query/provider và release đã xác minh. Trong case, nhãn “báo cáo tổng” hay “app danh sách” là vai trò của đầu ra, không phải tên App ID giả tạo.

### 5.2. Dữ liệu nguồn có thể tính độc lập

Mỗi hàng dưới là **một dòng REV**. Các mã JE là nhãn giả lập; mỗi chứng từ còn một dòng AR đối ứng bằng trị đối dấu. Hai dòng cân bằng của chứng từ không được cộng chung để tính doanh thu.

| Khóa rút gọn company/JE/line | Posting Date | Vai trò | FI signed, triệu VND | Góp doanh thu, triệu VND |
|---|---|---|---:|---:|
| 1000/JE101/REV | 2026-11-03 | Hóa đơn A1 | −100 | +100 |
| 1000/JE102/REV | 2026-11-08 | Hóa đơn A2 ban đầu | −50 | +50 |
| 1000/JE103/REV | 2026-11-12 | Credit memo A1 | +20 | −20 |
| 1000/JE104/REV | 2026-11-15 | Đảo JE102 | +50 | −50 |
| 1000/JE105/REV | 2026-11-15 | Thay thế A2 | −45 | +45 |
| 2000/JE101/REV | 2026-11-06 | Hóa đơn B1; trùng nhãn JE101 khác công ty | −80 | +80 |
| 2000/JE201/REV | 2026-11-18 | Credit memo B1 | +10 | −10 |
| 2000/JE202/REV | 2026-11-27 | Hóa đơn B2 | −30 | +30 |

Cách tính:

```text
Company1000: 100 +50 −20 −50 +45 = 125
Company2000: 80 −10 +30           = 100
Tổng doanh thu: 125 +100         = 225 triệu VND
Tổng FI signed của tám dòng REV  = −225 triệu VND
```

Số kiểm soát R1 là tám khóa dòng REV duy nhất, tám khóa header có đủ company/năm/nguồn, năm dòng ở 1000 và ba dòng ở 2000. Nếu mở đủ header, có 16 dòng kế toán của fixture vì thêm tám dòng AR đối ứng; tổng FI signed của toàn 16 dòng bằng 0. Đây là kiểm cân bằng chứng từ, **không phải** công thức doanh thu.

### 5.3. Kết quả mong đợi ở từng chặng

| Chặng | Grain và scope | Số dòng/khóa cần kiểm | Kết quả đúng |
|---|---|---:|---|
| Ô doanh thu toàn bộ | Hai công ty, REV, kỳ 11, R1 | Một ô | +225 triệu VND |
| Drilldown Company Code | Cùng measure và R1 | Hai ô con | 1000=125;2000=100 |
| Danh sách REV của 1000 | Accounting-line trong scope 1000 | Năm khóa dòng | FI signed −125; đóng góp doanh thu +125 |
| Danh sách REV toàn scope | Accounting-line của cả hai công ty | Tám khóa dòng | FI signed −225; doanh thu +225 |
| Chọn 1000/JE105/REV | Một dòng đích | Một khóa đầy đủ | REV −45; góp +45 |
| Mở header JE105 | Đúng header 1000/năm 2026 | Hai dòng trong fixture | AR +45, REV −45; cân bằng 0 |
| Mở cùng nhãn JE101 | Khóa header có company | Hai chứng từ khác nhau | Company 1000 có REV −100; company 2000 có REV −80 |

Tên và dấu hiển thị trong một app thực tế có thể khác canonical của fixture. Khi màn hình đích hiển thị −125 mà báo cáo hiển thị +125, kiểm mapping dấu và measure trước khi đánh dấu lệch 250. Không dùng trị tuyệt đối tùy ý cho từng dòng: credit memo và reversal phải giữ tác động giảm.

### 5.4. Hồ sơ truy nguồn bàn giao

Mẫu dưới là **biên bản dữ liệu và kiểm thử**, không phải cú pháp cấu hình SAP:

```yaml
trace_id: TRACE-REV-R1
purpose: explain_monthly_net_revenue
source_context:
  system: S4P
  client: "100"
  ledger: 0L
  companies: ["1000", "2000"]
  fiscal_year: "2026"
  date_role: PostingDate
  date_from: 2026-11-01
  date_to_inclusive: 2026-11-30
  account_scope: REV_APPROVED_SET
  item_status: posted
  amount_contract: canonical_fi_signed_company_currency
  currency: VND
  scale: million
  publication: R1
  fixture_cutoff: 2026-12-01T08:00:00+07:00
measure:
  name: net_revenue_period_movement
  rule: negate_canonical_amount_for_approved_REV_rows
expected:
  contribution_rows: 8
  unique_contribution_keys: 8
  company_1000_rows: 5
  company_1000_revenue: 125
  company_2000_rows: 3
  company_2000_revenue: 100
  total_revenue: 225
navigation_evidence:
  app_and_release_mapping: to_be_completed_on_authorized_test_system
  target_effective_filters: to_be_captured_after_navigation
  selected_item: S4P/100/0L/1000/2026/JE105/REV
  document_scope: header_1000_2026_JE105
  document_expected_lines: [AR, REV]
  document_expected_signed_total: 0
acceptance:
  data_fixture_check: expected_results_only
  live_tenant_navigation: not_executed
```

**Ba quyết định thiết kế:**

1. **Dùng khóa dòng để đối chiếu trước, header để giải thích sau.** Cặp JE102/JE104 triệt tiêu tiền nhưng vẫn là hai sự kiện cần truy được. Đếm header hoặc chỉ kiểm net sẽ không bắt được mất cả cặp.
2. **Giữ canonical FI amount tách khỏi measure doanh thu.** Có thể chứng minh chuyển −45 thành +45 mà vẫn giữ credit memo giảm 20; không đảo toàn bộ journal entry hay lấy `ABS` từng dòng.
3. **Gắn kết quả với scope và người dùng.** Cùng 225 không chứng minh U-A được phép thấy 225. Cũng không lấy một app hiện tại đọc sau cutoff để bác bỏ bản R1 trước cutoff.

### 5.5. Các nhánh ngoại lệ độc lập

Mỗi hàng sau là một ca thử riêng, không cộng các lỗi vào cùng baseline:

| Ca | Tình huống | Số có thể thấy | Kết luận và cách xử lý |
|---|---|---|---|
| E-01: mất cả cặp đảo | Đích thiếu JE102 và JE104 của 1000 | Sáu dòng; doanh thu vẫn 225 | FAIL tập khóa, dù net đúng; tìm điều kiện đã loại hai dòng |
| E-02: chỉ cộng trang đầu | Năm dòng 1000 chia trang, trang đầu có JE101–JE104 | Bốn dòng cộng 80 thay vì 125 | Lấy đủ năm dòng hoặc bằng chứng tổng phía server phù hợp; không đổi filter |
| E-03: join quan hệ | JE105 liên quan hai dòng tài liệu; join làm dòng REV −45 xuất hiện hai lần | Chín dòng và doanh thu 270 | Tách fact đóng góp khỏi quan hệ; không dùng quan hệ 1:N làm grain tiền |
| E-04: có dữ liệu mới | Sau R1, JE108 của 1000 góp +15, posting 30/11, commit 08:05 | Đích đọc 08:07 có chín dòng, tổng 240 | Chênh 15 do thời điểm; kiểm R2 cùng nguồn/đích hoặc snapshot được hỗ trợ, không giả vờ R1 có JE108 |
| E-05: nhầm chứng từ | Chỉ gửi nhãn JE101, bỏ company | Mở −80 thay vì −100 hoặc không xác định | FAIL danh tính; truyền đúng khóa và xác minh điều hướng, không chọn theo amount gần đúng |
| E-06: target không hỗ trợ | Dòng analytic không hiển thị trong app header được chọn | Không tìm thấy một chứng từ | Kiểm loại bản ghi/view/điều kiện app đích; lưu giới hạn, không kết luận nguồn không tồn tại |

SAP **Display Journal Entries (F7697)** có các điều kiện hiển thị và logic amount theo đối tượng/view/ledger; tài liệu Public Edition cũng nêu hạn chế đối với journal entry không có header và ngoại lệ predictive. Vì thế một dòng không xuất hiện trong app này không tự chứng minh thiếu dữ liệu ở báo cáo phân tích. Điều tra đúng loại bản ghi và release; không “sửa” bằng cách tạo thêm header. Xem [Display Journal Entries](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/4e69fcc869d94c348b4577291c7c1a09.html?locale=en-US).

## 6. Quyền xem tổng không tự cấp quyền chứng từ

Chốt ba lớp riêng: được mở ứng dụng, được đọc phạm vi dữ liệu, được mở đối tượng nguồn. Quyền đọc dữ liệu cũng không đồng nghĩa quyền chỉnh sửa/đảo chứng từ.

Ma trận dưới là yêu cầu giả lập cần ánh xạ và thử trong hệ thống, không phải tên role chuẩn SAP:

| Người dùng | Scope được phê duyệt | Ô tổng đúng | Danh sách/đích nguồn được phép |
|---|---|---:|---|
| U-AB | Xem và truy nguồn 1000+2000 | 225 | Tám dòng đóng góp và các chứng từ đúng scope |
| U-A | Xem và truy nguồn 1000 | 125 | Năm dòng; không thấy ba dòng 2000 hay tổng 225 nếu không được cấp |
| U-TOT | Được xem tổng hai công ty, không được xem chi tiết | 225 | Không cung cấp danh sách, URL chi tiết hay export vượt quyền; ghi giới hạn của truy nguồn |
| U-0 | Không có quyền tập dữ liệu | Không có ô dữ liệu được bảo vệ | Không hé tiền, số dòng, tên đối tác hoặc nội dung chứng từ |

Với U-TOT, không ép danh sách rỗng phải cộng bằng 225. Nghiệm thu của tài khoản này là quyền tổng được phép và chi tiết bị chặn đúng thiết kế. Bằng chứng đủ tám dòng phải được một tài khoản được phép đối chiếu trong phạm vi công việc; không gửi toàn bộ tệp chi tiết cho U-TOT để “giải thích số”.

Bộ kiểm quyền nên gồm: mở từ ô, chạy trực tiếp app đích, sửa tham số sang company ngoài scope và thử đường xuất dữ liệu nếu có trong phạm vi nghiệm thu. Tất cả phải giữ đúng giới hạn; một nút bị ẩn không chứng minh đường trực tiếp đã được bảo vệ. Không thử bằng cách thay đổi quyền production trong bài thực hành.

Tài liệu [Manage Journal Entries (New Version)](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/a68062a6cd8a46d8aea1fcfd3b620d0b.html) hướng đến một app có nhiều chức năng, không chỉ đọc. Nếu dùng app quản lý làm đích xem nguồn, hồ sơ nghiệm thu phải ghi thao tác đọc được phép và kiểm chức năng thay đổi không được tự động cấp theo nhu cầu truy nguồn. Quyền và nội dung launchpad phải tra đúng sản phẩm/release, không sao chép một business catalog từ ví dụ khác.

## 7. Hồ sơ bằng chứng để xử lý chênh lệch

### 7.1. Chẩn đoán theo thứ tự ít xâm lấn

| Thứ tự | Kiểm gì | Tác động lên kết luận |
|---|---|---|
| 1 | Lần chạy đã thành công chưa, kết quả có còn là màn hình cũ không? | Không dùng lỗi thực thi làm kết quả 0 |
| 2 | Scope, vai trò ngày, trạng thái, ledger/view có tương đương không? | Sửa mapping hoặc giải thích hai câu hỏi khác nhau |
| 3 | Quyền, toàn bộ trang và tập khóa có đủ không? | Xác định thiếu quyền/thiếu trang/thiếu dữ liệu thực sự |
| 4 | Currency, scaling, dấu và công thức có đúng không? | Chuẩn hóa để so, không đổi bản chất measure |
| 5 | Nguồn/đích có đọc cùng trạng thái dữ liệu không? | Tách biến động mới khỏi lỗi điều hướng |
| 6 | App đích có hỗ trợ loại dòng/header/quan hệ này ở release đó không? | Ghi gap hay dùng đường kiểm chứng khác đã phê duyệt |

Giữ nguyên kết quả ban đầu và ghi kết quả chạy lại thành một lần mới. Không chụp ảnh đích sau khi đã nới date/account đến khi số bằng ô gốc rồi gọi đó là navigation thành công.

### 7.2. Trường hợp số dư có một phần không nằm trong dòng kỳ

Giả sử một ô số dư cuối kỳ là 400, gồm đầu kỳ 300 và phát sinh 100. Một danh sách chỉ có dòng phát sinh 100 không sai chỉ vì không cộng thành 400. Phải chọn tập dữ liệu/bằng chứng giải thích số dư hoặc trình bày cầu nối `300+100=400`.

Trong phạm vi **Balance Sheet/Income Statement (F0708)**, tài liệu SAP mô tả số dư có bao gồm carryforward và một đường drilldown line items không hiển thị phần carryforward. Đó là một trường hợp cụ thể phải giải thích cầu nối, không phải quyền tự thêm một “chứng từ bù 300” vào danh sách. Tham khảo [Balance Sheet/Income Statement](https://help.sap.com/docs/r/0fa84c9d9c634132b7c4abb9ffdd8f06/latest/en-US/b7d38154f9a7033de10000000a441470.html).

### 7.3. Tiêu chí chốt của biên bản

Một kết quả PASS cho U-AB trong case phải có:

- Bản đồ ô 225 →125/100 → tám dòng REV → header đúng của JE105.
- Tám khóa đối chiếu hai chiều; JE102 và JE104 vẫn có dù cặp net 0.
- Mapping dấu từ FI −225 sang doanh thu +225, không trộn toàn bộ 16 dòng journal vào measure.
- Bộ lọc hữu hiệu và dấu mốc dữ liệu R1; quyền đã thử bằng tài khoản U-AB.
- Kết quả các ca âm tính, ít nhất mất cặp đảo, sai khóa, sai quyền và dữ liệu mới.
- Gap app/quan hệ/điểm chưa thử được nêu rõ, người xác nhận và quyết định chấp nhận có phạm vi.

## 8. Lỗi thường gặp và cách sửa

| Sai cách làm / biểu hiện | Hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chỉ mở được app đích rồi báo truy nguồn đạt | Có thể đã mất kỳ, account, ledger hay cell selection | So mapping và bộ lọc hữu hiệu; lưu đúng tập khóa từ chính đường navigation |
| Chỉ kiểm tổng 225 | Mất JE102/JE104 vẫn qua vì net 0 | So tám khóa, số dòng 5/3 và các ca đảo/điều chỉnh |
| Cộng toàn bộ journal entry rồi so doanh thu | Chứng từ cân bằng 0 bị coi là không giải thích được 45 | Giữ tập REV đóng góp riêng, dùng AR để giải thích hạch toán |
| Dùng số JE đơn lẻ | Nhầm JE101 giữa 1000 và 2000 | Dùng khóa đủ nguồn/company/năm và item/view tương ứng |
| Cộng trang đầu hoặc tệp export chưa đủ | Bốn dòng 1000 cho 80 thay vì 125 | Xác minh toàn bộ kết quả, giới hạn xuất và tổng được dùng |
| Lấy ABS hoặc đổi dấu để ép khớp | Credit memo, reversal tăng thay vì giảm doanh thu | Ghi hợp đồng canonical→measure→display và thử từng loại dòng |
| Join bảng quan hệ trực tiếp vào fact tiền | Một dòng 45 thành hai lần, tổng 270 | Tách danh sách liên quan khỏi fact đóng góp hoặc mô hình hóa grain rõ ràng |
| Dùng admin để kết luận cho U-A | Lộ 2000 và không chứng minh giới hạn theo người dùng | Chạy bộ thử quyền đúng tài khoản, cả đường trực tiếp và điều hướng |
| So R1 với dữ liệu live mới rồi kết luận sai | Chênh 15 do commit sau cutoff bị nhầm thành lỗi lọc | Ghi mốc đọc, kiểm cùng trạng thái hoặc giải thích không tái lập được R1 bằng app live |
| Đổi period/loại item đến khi ra cùng số | Che lỗi bộ lọc và phá bằng chứng | Giữ scope được chốt, tạo lần thử mới và ghi rõ thay đổi |

## 9. Bài thực hành

Các tình huống dưới độc lập, số tiền tính bằng triệu VND. Không cần thao tác ghi trên SAP để giải.

### Bài 1. Bàn giao từ ô đến chứng từ

Dùng baseline R1 mục 5: company 1000 có năm dòng doanh thu 100, 50, −20, −50, 45; company 2000 có 80, −10, 30. Người dùng U-AB được phép đọc tất cả tám dòng và header tương ứng. Danh sách đích hiển thị canonical FI amount trái dấu với measure doanh thu.

Lập bảng bốn chặng: ô tổng, company 1000, danh sách REV 1000 và header JE105. Ghi scope/grain, số dòng hoặc khóa và tiền kỳ vọng. Chỉ rõ hai trường hợp “tiền không bằng nhau” nhưng không phải lỗi và ba thông tin bắt buộc phải truyền khi mở header JE105.

### Bài 2. Tổng khớp nhưng danh sách sai

Baseline R1 có tám dòng doanh thu như trên, tổng 225. Một target bỏ cả JE102(+50) và JE104(−50), giữ các dòng khác. Sau một phép làm giàu khác, target lại nhân đôi riêng JE105(+45); đây là ca thứ hai độc lập, không cộng với ca bỏ cặp.

Tính số dòng và tổng từng ca. Viết kết luận đạt/không đạt, hai bằng chứng bắt buộc cho từng ca và cách khoanh vùng mà không sửa số trên báo cáo.

### Bài 3. Mốc dữ liệu thay đổi

R1 của cả hai công ty được tính lúc 08:00 từ tám dòng, tổng 225. JE108 của 1000 có posting 30/11 và góp +15, commit lúc 08:05. Danh sách live mở 08:07 có chín dòng và tổng 240. U-A chỉ có quyền 1000, trước JE108 là 125; U-TOT được xem tổng hai công ty nhưng không chi tiết.

Lập bảng kết quả mong đợi trước/sau commit cho U-AB và U-A. Giải thích kiểm gì trước khi gọi chênh 15 là lỗi. Nêu cách xử lý yêu cầu U-TOT muốn nhận tệp tám/chín dòng để đối chiếu và điều gì không thể cam kết nếu app chỉ đọc hiện tại, không có snapshot R1.

### Bài 4. Header, view và số dư

Một báo cáo số dư của 1000 hiển thị 400, trong đó đầu kỳ 300 và phát sinh kỳ 100. Đường đến danh sách hiện chỉ trả phát sinh 100. Một dòng phân tích khác cần mở chứng từ nhưng app header được chọn không hỗ trợ loại bản ghi đó trong release đã cài. Người kiểm thử đề xuất bỏ đầu kỳ trên báo cáo và tạo thêm chứng từ bù để có thể click được.

Viết biên bản quyết định gồm hai phép đối chiếu hợp lệ, hai gap cần kiểm chứng, bốn ca nghiệm thu tiếp theo và lý do không làm đề xuất sửa dữ liệu. Nêu bằng chứng phải giữ nếu đổi sang đường truy nguồn khác đã được người phụ trách chấp nhận.

## 10. Câu hỏi tự kiểm tra

1. Thêm Company Code vào hàng và nhận 125/100 đã chứng minh đầy đủ tám chứng từ chưa? Vì sao?
2. Tại sao mất một cặp đảo có thể không làm đổi ô tổng nhưng vẫn làm đường truy nguồn không đạt?
3. Khi target hiển thị −125 còn báo cáo hiển thị +125, phải kiểm gì trước khi kết luận lệch 250?
4. Người dùng thấy tổng nhưng bị chặn header có phải luôn là lỗi phân quyền không?
5. Vì sao cùng số chứng từ và cùng amount chưa đủ chứng minh đã mở đúng đối tượng?

## 11. Đáp án gợi ý

<details>
<summary>Đối chiếu bài thực hành</summary>

**Bài 1.** Bảng kết quả mẫu:

| Chặng | Scope/grain | Số đếm | Tiền kỳ vọng |
|---|---|---:|---|
| Ô tổng | REV, hai công ty, kỳ 11, R1 | Một ô | Doanh thu 225 |
| Ô 1000 | Cùng measure, chỉ 1000 | Một ô | Doanh thu 125 |
| Danh sách REV 1000 | Năm accounting-line trong 1000 | Năm khóa duy nhất | FI signed −125, đổi theo công thức ra +125 |
| Header 1000/JE105 | Header đúng năm/nguồn và hai dòng fixture | Hai dòng AR/REV | +45−45=0; riêng REV góp doanh thu +45 |

Hai khác biệt hợp lệ là FI signed trái dấu với measure, và tổng header cân bằng 0 khác đóng góp REV +45. Khi mở header tối thiểu phải giữ company 1000, fiscal year 2026 và JE105; trong landscape nhiều nguồn còn cần nguồn/client hay định tuyến tương đương. Khi cần item/ledger view, truyền thêm định danh tương ứng đã mapping, không đoán từ nhãn REV.

**Bài 2.**

| Ca độc lập | Số dòng | Doanh thu | Kết luận | Bằng chứng và khoanh vùng |
|---|---:|---:|---|---|
| Mất JE102/JE104 | 6 | 225 | FAIL | Anti-join thấy thiếu hai khóa; company 1000 còn 3 thay vì 5 dòng. So bộ lọc trạng thái/đảo và tập nguồn, không chỉ net |
| Nhân đôi JE105 | 9 | 270 | FAIL | Có 9 dòng nhưng 8 khóa nguồn; JE105 có hai đối tác. So cardinality và grain trước/sau join, giữ tiền ở fact độc lập |

Ca một cho thấy tổng 225 là điều kiện không đủ; ca hai cho thấy một phép làm giàu quan hệ có thể thay đổi measure dù mỗi dòng gốc không sửa.

**Bài 3.**

| Tài khoản | R1 trước commit JE108 | Cùng scope sau commit | Quyền và phép kiểm |
|---|---:|---:|---|
| U-AB | Tám dòng, 225 | Chín dòng, 240 | So cùng Posting Date/kỳ, account, ledger, currency và mốc đọc |
| U-A | Năm dòng, 125 | Sáu dòng, 140 | Không thấy dòng 2000 hay ô 240 nếu không được cấp tổng toàn bộ |

Chênh 15 đúng JE108 chưa có tại 08:00; vẫn phải xác minh khóa và thời điểm commit, không chỉ dựa vào số. Có thể kiểm R2 ở cả báo cáo và danh sách hiện tại, hoặc dùng nguồn snapshot/lần công bố thực sự được hỗ trợ để kiểm R1. Nếu app chỉ đọc hiện tại, không cam kết danh sách live tái tạo được R1 chỉ bằng cùng bộ lọc kỳ. U-TOT không được nhận tệp chi tiết vượt quyền; giữ tổng được phép và nhờ người có quyền thực hiện đối chiếu trong phạm vi đã duyệt, không chia sẻ các dòng cho U-TOT.

**Bài 4.** Biên bản quyết định mẫu, trước khi chạy các ca thử trên hệ thống được phép:

| Mục bàn giao | Nội dung quyết định / bằng chứng cần giữ |
|---|---|
| Đối tượng đo | Số dư cuối kỳ 400; không đổi thành nhãn phát sinh để làm khớp danh sách |
| Hai đối chiếu hợp lệ | Nguồn số dư chứng minh `300 + 100 = 400`; tập dòng phát sinh được so với nguồn cùng kỳ để chứng minh riêng 100 |
| Gap G1 | Đường line-item hiện tại không giải thích trực tiếp phần đầu kỳ 300; cần nguồn số dư/carryforward tương đương đã xác minh |
| Gap G2 | App header không hỗ trợ loại bản ghi của dòng đang xét trong release đã cài; cần kiểm đường đọc thay thế và giới hạn của nó |
| Trạng thái chấp nhận | Chưa PASS toàn bộ đường truy nguồn. Chỉ chấp nhận có phạm vi sau khi chủ chỉ tiêu xác nhận cầu nối, nhóm ứng dụng xác nhận đường được hỗ trợ và chủ phân quyền xác nhận quyền đọc |
| Hành động bị bác bỏ | Không bỏ đầu kỳ hoặc tạo chứng từ bù: đó là thay đổi nghiệp vụ để che gap đọc, không phải sửa đường truy nguồn |

Bốn ca nghiệm thu tiếp theo phải ghi đầu vào và kết quả riêng:

| Ca | Đầu vào / thao tác chỉ đọc | Kết quả mong đợi và bằng chứng |
|---|---|---|
| T1 — Cầu nối số dư | Cùng công ty, tài khoản, ledger, tiền tệ và kỳ của ô 400; đọc nguồn đầu kỳ và phát sinh tương đương | Đầu 300, phát sinh 100, cuối 400; giữ định danh nguồn và scope, không thêm posting giả |
| T2 — Dòng phát sinh | Lấy đủ danh sách phát sinh kỳ trong phạm vi người dùng; so với tập nguồn tương ứng | Tập khóa khớp hai chiều và tổng 100; lưu bằng chứng toàn bộ trang, không ép cộng thành 400 |
| T3 — Đúng header và quyền | Mở dòng có header được hỗ trợ bằng đầy đủ khóa, lần lượt với tài khoản được phép và tài khoản không có quyền nguồn | Người được phép mở đúng chứng từ; người thiếu quyền bị chặn, không lộ nội dung. Ghi hai kết quả riêng, không dùng admin thay bằng chứng |
| T4 — Loại bản ghi không được hỗ trợ | Mở dòng đã xác định thuộc giới hạn của app với người có quyền đọc liên quan | Ghi nhận gap ứng dụng thay vì “dữ liệu không tồn tại”; kiểm đường đọc thay thế đã duyệt, không tạo header mới |

Nếu đổi đường truy nguồn, giữ kết quả đường cũ và gap G1/G2, mapping mới, edition/release, phạm vi quyền, cặp kết quả nguồn–đích, ca hồi quy cùng người chấp nhận thay đổi. Các hàng trên là **kết quả kỳ vọng**, chưa phải biên bản ca thử đã chạy; chỉ đóng gap sau khi đã có bằng chứng thực tế phù hợp.

</details>

<details>
<summary>Đối chiếu câu hỏi tự kiểm tra</summary>

1. **Chưa.** 125/100 là phân bổ theo chiều. Cần tập tám khóa dòng đóng góp, bộ lọc tương đương và khả năng mở đúng header được phép; hai subtotal đúng không bảo đảm membership đúng.
2. Cặp +50/−50 có net 0. Bỏ cả cặp vẫn giữ 225 nhưng mất lịch sử, số dòng và chứng từ giải thích, nên phải so khóa hai chiều và đếm dòng.
3. Kiểm định nghĩa amount, dấu canonical, công thức measure, đơn vị và quy tắc hiển thị. Trong hợp đồng mẫu, `revenue = -FI signed` trên REV nên −125 và +125 khớp sau chuyển đổi, không được dùng ABS tùy ý từng dòng.
4. Không. Quyền xem tổng và quyền chi tiết có thể được phê duyệt khác nhau như U-TOT. Chỉ là lỗi khi hành vi trái với thiết kế quyền đã chốt hoặc đường trực tiếp làm lộ dữ liệu bị chặn trên giao diện.
5. Số chứng từ có thể lặp giữa công ty/năm/hệ nguồn; amount có thể trùng ở nhiều giao dịch. Cần khóa đúng đối tượng và scope/view, rồi đối chiếu nội dung dòng được mở.

</details>

## 12. Checklist nghiệm thu đường truy nguồn

- [ ] Đã định danh ô, measure, app/query/provider và edition/release đang kiểm.
- [ ] Đã chốt phát sinh/số dư/tỷ lệ và tập dòng thực sự đóng góp.
- [ ] Bộ lọc hữu hiệu ở nguồn và đích có mapping và kết quả kiểm tương đương.
- [ ] Vai trò ngày, năm/kỳ, key date và cutoff/lần công bố được ghi rõ.
- [ ] Ledger/view, loại tiền tệ, currency, dấu và scaling đã đối chiếu.
- [ ] Có khóa dòng và khóa header phù hợp, không dùng một số chứng từ đơn lẻ.
- [ ] Đã lấy đủ kết quả qua các trang/giới hạn export được phép.
- [ ] Tập khóa được so hai chiều, bao gồm cặp đảo có net 0 khi thuộc scope.
- [ ] Tổng và phân bổ theo công ty/chiều khớp, không chỉ tổng toàn bộ.
- [ ] Đã thử chứng từ thường, đảo/điều chỉnh và khóa dễ nhầm qua đúng đường.
- [ ] Quyền tổng, quyền chi tiết và quyền nguồn đã thử cả ca được phép lẫn bị từ chối.
- [ ] Mọi gap, dữ liệu mới, giới hạn ứng dụng và ca chưa chạy được ghi lại; không dùng sửa postings hay tăng quyền để che lỗi.

## 13. Ghi nhớ

Đường truy nguồn đáng tin là chuỗi bằng chứng từ **ý nghĩa ô → thành viên đóng góp → dòng có khóa → chứng từ đúng và được phép**. Tổng khớp không thay thế tập khóa, mở header không thay thế giải thích measure, và thấy link không thay thế việc kiểm ngữ cảnh/quyền ở đích.

## Tài liệu tham khảo

Các trang dưới là nguồn SAP chính thức đã kiểm tra theo tiêu đề và nội dung được công bố. Các ví dụ trong bài là thiết kế kiểm chứng, không phải kết quả chạy SAP. Chọn lại đúng edition/release trong SAP Help và SAP Fiori Apps Reference Library trước khi dùng cho tenant; đường `latest` có thể thay đổi theo phiên bản.

1. [SAP Help — Journal Entry Analyzer (New Version)](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/0abca34515924eb7b01ead137d066bf3.html): tra khả năng phân tích tổng hợp, drilldown và định danh F0956B trong tài liệu Public Edition.
2. [SAP Help — Display Line Items in General Ledger](https://help.sap.com/docs/r/0fa84c9d9c634132b7c4abb9ffdd8f06/latest/en-US/bd874158706b9144e10000000a4450e5.html): kiểm F2217, lựa chọn all/open/cleared và vai trò posting date/key date khi chọn tập dòng.
3. [SAP Help — Display Journal Entries](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/4e69fcc869d94c348b4577291c7c1a09.html?locale=en-US): tra phạm vi header/line, loại bản ghi và logic amount cần xét khi mở nguồn.
4. [SAP Help — Manage Journal Entries (New Version)](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/a68062a6cd8a46d8aea1fcfd3b620d0b.html): phân biệt nhu cầu đọc với các chức năng quản lý và kiểm tra quyền cho đúng release.
5. [SAP Help — Navigate to Other Apps, Group Reporting](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/6b356c79dea443c4bbeeaf0865e04207/a13b9b4161e34633b4af09fea37c8980.html): ví dụ có phạm vi rõ về chuyển ngữ cảnh từ review booklet và hạn chế khi điều kiện phức tạp.
6. [SAP Help — Balance Sheet/Income Statement](https://help.sap.com/docs/r/0fa84c9d9c634132b7c4abb9ffdd8f06/latest/en-US/b7d38154f9a7033de10000000a441470.html): kiểm trường hợp số dư có carryforward nhưng đường line-item drilldown không mang toàn bộ phần đó.
7. [SAP Fiori Apps Reference Library](https://fal.cloud.sap/): xác minh app đích, Product Suite, Release Version, nội dung triển khai và phân quyền tương ứng; không suy quyền từ việc đã thấy một liên kết.
