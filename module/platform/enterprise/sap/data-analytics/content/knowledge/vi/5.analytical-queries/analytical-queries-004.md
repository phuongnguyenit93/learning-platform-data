# Tạo số đo hạn chế theo loại chứng từ đã chốt

> Một số đo hạn chế phải chỉ ra số tiền nào được lấy, loại chứng từ nào được chọn và những dòng nào thực sự đóng góp vào từng ô. Nguyên tắc cốt lõi là hạn chế đúng tập dữ liệu nhưng không làm mất dấu tiền, chứng từ đảo, phạm vi quyền hoặc phần chưa phân loại; tổng đúng chưa đủ chứng minh các cột đúng.

## Mục tiêu học tập

- Phân biệt hạn chế của từng số đo với bộ lọc chung của query và quyền dữ liệu.
- Chọn đúng trường loại chứng từ, measure gốc, grain, dấu và tiền tệ trước khi dựng cột so sánh.
- Đặc tả các nhóm loại bằng điều kiện kiểm chứng được; phát hiện nhóm chồng nhau hoặc bỏ sót mã mới.
- Tính lại kết quả theo khóa dòng, công ty và từng loại, kể cả chứng từ đảo có giá trị bù trừ.
- Lập hồ sơ nghiệm thu có kết quả kỳ vọng, tình huống âm tính và người xác nhận trước khi công bố query.

## 1. Một số đo hạn chế khác gì bộ lọc báo cáo?

Giả sử nhóm kế toán cần một bảng gồm: doanh thu từ hóa đơn, khoản giảm do credit memo, tác động của chứng từ đảo và điều chỉnh khác. Nếu đặt bộ lọc chung chỉ giữ hóa đơn, những cột còn lại không còn cơ hội đọc các dòng cần thiết. Cách làm phù hợp là giữ tập nền đủ rộng theo hợp đồng rồi định nghĩa riêng điều kiện cho mỗi số đo.

Trong bài, **số đo hạn chế — restricted measure** là một measure gốc được đọc trong một tập điều kiện xác định. Việc đặt tên thành “Doanh thu hóa đơn” không tự chứng minh điều kiện đã chọn đúng. Tên, định nghĩa và tập khóa đóng góp phải khớp nhau.

| Thành phần | Câu hỏi cần trả lời | Ví dụ trong bài |
|---|---|---|
| Measure gốc | Đo cái gì ở grain nào? | Doanh thu từ dòng tài khoản REV đã ghi sổ |
| Phạm vi nền | Những dòng nào query có thể đọc? | Nguồn, client, ledger, Posting Date, tiền tệ và quyền |
| Hạn chế riêng | Cột này giữ nhóm nào trong phạm vi nền? | `AccountingDocumentType` thuộc tập mã đã duyệt |
| Phép tính | Tổng hợp và chuyển dấu thế nào? | Tổng FI signed rồi nhân −1 cho revenue |
| Nhãn | Người dùng hiểu giá trị ra sao? | “Credit memo — tác động signed”, không gọi nhầm là trị tuyệt đối |
| Bằng chứng | Dòng nào chứng minh ô đó? | Khóa nguồn đầy đủ, loại, tiền và phiên bản dữ liệu |

Mô hình suy luận cho các số đo thông thường, không có ngoại lệ bỏ qua một chiều lọc:

```text
B = các dòng ở nguồn, cùng phạm vi query và người dùng, cùng mốc dữ liệu
G = điều kiện của hàng/cột đang xem, ví dụ Company Code = A
P_k = điều kiện riêng của số đo k

M_k(G) = tổng RevenueContribution(r), với r thuộc B và G và P_k
```

Đây là hợp đồng để kiểm thử, không phải mô tả tất cả tối ưu hóa thực thi của SAP. Nếu một consumer có constant selection hay hành vi đặc biệt, phải ghi riêng chiều nào bị tác động và kiểm đúng runtime; không dùng mô hình đơn giản để khẳng định mọi cột đều giao với mọi filter.

## 2. Chốt đúng “loại chứng từ” trước khi chọn mã

### 2.1. Loại FI không phải loại Billing

Một hệ thống có thể đồng thời cung cấp loại bút toán FI, loại hóa đơn Billing, loại sales document và loại giao dịch nghiệp vụ. Chúng không thay thế cho nhau. Tài liệu `C_JournalEntryItemBrowser` liệt kê riêng `AccountingDocumentType` và `BillingDocumentType`; đó là hai trường có ý nghĩa khác nhau, không phải hai nhãn của một mã.

Trước khi tạo measure, ghi rõ:

| Mục xác minh | Bằng chứng cần lưu | Điều không được suy đoán |
|---|---|---|
| Trường dùng để hạn chế | Tên kỹ thuật và mô tả của đúng provider | Cột có nhãn “Type” chắc là loại FI |
| Đối tượng được phân loại | FI header, Billing header hay đối tượng khác | Loại hóa đơn và loại bút toán ánh xạ một-một |
| Grain của fact tiền | Khóa dòng và tài khoản/nhóm tài khoản | Loại ở header cho phép cộng toàn bộ tiền header |
| Cấu hình mã | Danh sách mã và diễn giải đã được chủ nghiệp vụ xác nhận | Mã giống hệ khác thì có cùng ý nghĩa |
| Giá trị rỗng hoặc lạ | Mẫu dữ liệu và quy tắc báo ngoại lệ | Rỗng luôn có nghĩa “không có doanh thu” |
| Hệ thống và thời gian hiệu lực | Nguồn/client, phiên bản mapping, ngày áp dụng | Một danh mục hợp lệ vĩnh viễn ở mọi nguồn |

Không dùng các mã chuẩn quen thuộc làm bằng chứng thay cho cấu hình của hệ được chọn. Các mã `ZI`, `ZC`, `ZR`, `ZA`, `ZZ` ở case dưới là **mã giả định trong dữ liệu học tập**, không phải cam kết một tenant SAP có sẵn đúng các mã này.

### 2.2. Loại chứng từ không tự xác định toàn bộ chỉ tiêu

Một loại bút toán có thể có nhiều dòng tài khoản, tiền tệ hoặc đối ứng. Nếu chỉ tiêu là doanh thu, cần chứng minh nguồn measure đã chọn đúng các dòng doanh thu. Tổng cả journal có thể bằng 0 trong khi doanh thu không bằng 0. Ngược lại, cùng một loại có thể chứa các điều chỉnh khác dấu; không được ép dấu chỉ bằng nhãn loại.

Một mapping tối thiểu nên có dạng:

| Nhóm nghiệp vụ | Trường dùng | Tập mã đã chốt trong case | Điều kiện chung vẫn áp dụng | Người xác nhận |
|---|---|---|---|---|
| Hóa đơn | `AccountingDocumentType` | `ZI` | Posted, REV, ledger 0L, Posting Date, VND | Chủ chỉ tiêu + kế toán nguồn |
| Credit memo | Cùng trường FI | `ZC` | Như trên, giữ FI signed | Kế toán nguồn |
| Đảo | Cùng trường FI | `ZR` | Không tự loại chứng từ gốc | Kế toán nguồn |
| Điều chỉnh khác | Cùng trường FI | `ZA` | Có thể âm hoặc dương | Chủ chỉ tiêu |
| Chưa phân loại | Cùng trường FI | Ngoài bốn tập trên, kể cả rỗng | Không âm thầm loại khỏi kiểm soát | Người quản lý mapping |

Nếu mapping cần điều kiện theo nhiều trường, phải mô tả đầy đủ biểu thức. Ví dụ `Type = ZC AND AccountGroup = REV` khác với `Type = ZC OR AccountGroup = REV`. Các giá trị trong một danh sách include biểu diễn tập được chọn; include/exclude và nhiều chiều phải được đối chiếu lại với điều kiện hữu hiệu do công cụ lưu, không chỉ ảnh chụp hộp chọn.

## 3. Giữ dấu, grain và phạm vi khi định nghĩa measure

### 3.1. Chọn measure nền trước khi tách loại

Với case của bài:

- Fact đã được giới hạn vào dòng REV, không phải toàn bộ dòng Nợ/Có của journal.
- Một fact là một khóa dòng nguồn có đầy đủ ngữ cảnh hệ/client, ledger, công ty, năm và mã dòng được nguồn chứng minh.
- `FI_Signed` dùng quy ước credit âm, debit dương trong bộ mẫu.
- `RevenueContribution = −FI_Signed` là quy tắc nghiệp vụ **của case**; không mặc định mọi provider SAP đều biểu diễn cùng dấu.
- Đơn vị bảng là triệu VND. Không cộng tiền nguyên tệ khác VND vào bảng này.
- Tổng hợp SUM hợp lệ vì measure là phát sinh dòng doanh thu cộng được trong phạm vi đã chốt, không phải snapshot số dư hay một tỷ lệ.

SAP có thể cung cấp các góc nhìn journal khác nhau và thông tin ledger-specific. Vì vậy phải cố định đúng nguồn và loại amount. Một measure dòng công ty-currency không thay được measure transaction-currency chỉ vì các ô cùng mang nhãn “Amount”.

### 3.2. Hai cách biểu diễn khoản giảm

| Thiết kế | Hóa đơn | Credit memo | Đảo | Công thức net |
|---|---:|---:|---:|---|
| Các cột đều là tác động signed | +270 | −25 | −100 | Cộng các tác động cùng điều chỉnh |
| Cột khoản giảm hiển thị magnitude | +270 | 25 | 100 | Phải trừ các magnitude đã được định nghĩa riêng |

Bài dùng cách đầu. Nếu lấy `ABS` của mọi dòng, credit memo và reversal sẽ tăng doanh thu thay vì giảm. Nếu cột `ZC` đã trả −25 mà công thức lại `Invoice − Credit`, kết quả cộng thêm 25. Nhãn cột phải nêu rõ signed hay magnitude; không dùng đổi dấu hiển thị để thay cho kiểm tra giá trị thực dùng trong công thức.

### 3.3. Nhóm chồng nhau không thể cộng như các phần độc lập

Đặt `M_Invoice = {ZI}` và `M_InvoiceAndCredit = {ZI,ZC}` có thể hữu ích để so sánh, nhưng hai cột chồng ở `ZI`. Cộng chúng sẽ tính hóa đơn hai lần. Một bộ cột chỉ có thể cộng thành total khi đồng thời:

1. Cùng measure nền, scope, dấu, tiền tệ và mốc dữ liệu.
2. Các tập khóa đóng góp không giao nhau.
3. Hợp các tập bao phủ đúng phạm vi total cần đối chiếu.
4. Quy tắc subtotal/total của consumer đã được kiểm chứng.

Kiểm bằng số tiền là chưa đủ: một phần giao có tổng 0 vẫn có thể bị đếm hai lần. Cần kiểm membership theo từng khóa, phân bố số nhóm chứa một khóa và nhóm ngoại lệ chưa được phân loại.

## 4. Quy trình dựng và kiểm chứng trên công cụ phù hợp

SAP mô tả trong **Configuring Fields of the Query** việc tạo restricted measure từ measure của data source, với điều kiện include/exclude theo một hoặc nhiều dimension. Điểm thao tác như `Add` → `Add Restricted Measure` phải tra theo ứng dụng và release thực tế. Tài liệu Public Edition 2608 cũng phân biệt app **Custom Analytical Queries** và app **Custom Analytical Queries and Services**; không áp một đường tạo mới của phiên bản cũ cho mọi môi trường.

Quy trình dưới đây là kế hoạch thực hành, **chưa có tenant thật được thao tác**:

1. **Khóa hồ sơ nguồn.** Xác nhận provider/cube, API/release/capability phù hợp đường phân tích và các trường cần dùng. Nếu dimension loại không có hoặc chỉ có thuộc tính chưa dùng được trong công cụ, ghi gap thay vì tự tạo mã gần giống.
2. **Lưu baseline.** Dùng scope posted REV và danh sách khóa nhỏ đủ các nhánh. Chạy measure gốc trước, cùng user và cutoff; phân biệt bản draft, preview và bản đã được phép tiêu thụ.
3. **Thêm từng số đo.** Chọn đúng base measure; cấu hình tập mã của một nhóm; đặt nhãn, đơn vị và mô tả điều kiện. Lưu định nghĩa hữu hiệu đã giải tham số nếu có.
4. **Đối chiếu ở mức phân biệt được lỗi.** Ban đầu đưa Company Code và loại FI lên hàng để thấy từng phần; sau đó bỏ loại khỏi hàng để kiểm các cột restricted. Không kỳ vọng hai layout có cùng số hàng, nhưng các total phù hợp phải không thay đổi.
5. **Kiểm bộ lọc chung.** Thử scope đầy đủ và một scope bị thu hẹp có chủ đích; biết cột nào thay đổi và vì sao. Không nới quyền hoặc bỏ predicate nguồn để làm cột xuất hiện.
6. **Kiểm tập đóng góp.** Qua đường chi tiết được cấp quyền, so khóa, số dòng và signed amount. Nếu query aggregate không cung cấp dòng, dùng nguồn kiểm soát được duyệt và ghi rõ cách nối bằng chứng.
7. **Kiểm user và đầu ra cuối.** Xác minh cùng định nghĩa ở đường tiêu thụ dự kiến, kể cả total, drill và export. Tạo restricted measure ở query không tự chứng minh an toàn cho mọi báo cáo đích.
8. **Chốt trước công bố.** Lưu kết quả kỳ vọng, bằng chứng thực đo và sai lệch còn mở. Việc publish/transport hay tạo service chỉ thực hiện khi có quyền và quy trình phê duyệt tương ứng.

```mermaid
flowchart TD
    A["Chốt chỉ tiêu và trường loại chứng từ"] --> B["Xác minh provider, grain, dấu và currency"]
    B --> C["Đóng scope query, user và cutoff"]
    C --> D["Đối chiếu measure nền bằng khóa dòng"]
    D --> E["Tạo từng measure với tập mã đã duyệt"]
    E --> F["Kiểm giao nhau và phần chưa phân loại"]
    F --> G["So theo công ty, loại và total"]
    G --> H["Thử filter chung, cặp đảo và mã mới"]
    H --> I["Kiểm total, drill, export theo từng quyền"]
    I --> J{"Đủ bằng chứng nghiệm thu?"}
    J -->|Không| K["Giữ draft và ghi blocker cụ thể"]
    J -->|Có| L["Chốt phiên bản định nghĩa và phạm vi công bố"]
```

Trong ABAP CDS analytical-query kiểu được tài liệu SAP minh họa, restriction có thể được biểu diễn bằng `CASE`. Điều này giúp giải thích tập đóng góp, nhưng đoạn SQL kiểm soát dưới đây **không phải mã CDS triển khai**, không thay quy tắc syntax/runtime của query hoặc quyền tạo object.

## 5. Sản phẩm mẫu: năm cột loại chứng từ cùng một total

### 5.1. Hợp đồng và dữ liệu đầu vào

Tình huống giả định: kế toán cần giải thích doanh thu đã ghi sổ tháng 11/2026 theo loại FI. Phạm vi là hệ TRAIN/client 100, ledger 0L, công ty A và B, nhóm tài khoản REV, Posting Date từ 01/11 đến hết 30/11, company-code currency VND, bản dữ liệu R0 chốt lúc 08:00 ngày 02/12/2026. Đây là mốc học tập, không phải lịch vận hành hay cam kết SLA của SAP.

Bảng chỉ chứa **dòng REV đóng góp vào measure**, không phải journal hoàn chỉnh. Các dòng đối ứng không trình bày ở đây; không dùng tổng bảng này để kiểm cân bằng toàn journal. R1…R9 là nhãn ngắn của các tuple khóa đầy đủ đã có trong hồ sơ nguồn.

| Khóa | Công ty | Loại FI giả định | Diễn giải kiểm soát | FI signed | RevenueContribution |
|---|---|---|---|---:|---:|
| R1 | A | ZI | Hóa đơn gốc | −100 | +100 |
| R2 | A | ZR | Đảo R1 trong cùng kỳ | +100 | −100 |
| R3 | A | ZI | Hóa đơn thay thế | −90 | +90 |
| R4 | A | ZC | Credit memo độc lập | +15 | −15 |
| R5 | A | ZA | Điều chỉnh tăng | −5 | +5 |
| R6 | B | ZI | Hóa đơn | −80 | +80 |
| R7 | B | ZC | Credit memo độc lập | +10 | −10 |
| R8 | B | ZA | Điều chỉnh giảm | +5 | −5 |
| R9 | B | ZZ | Mã mới chưa có trong mapping | −12 | +12 |
| **Tổng** | **A+B** | | **9 khóa REV** | **−157** | **+157** |

Các nhánh ngoài baseline phải được kiểm riêng, không cộng lẫn vào chín dòng trên: parked của A giá trị 40; dòng ledger 2L giá trị 7; posting tháng 12 giá trị 20; một dòng transaction-currency USD 30. Mỗi nhánh vi phạm một điều kiện scope hoặc tiền tệ đã cố định. Không tạo “net revenue tổng” bằng cách cộng 40+7+20+30 vào 157.

### 5.2. Định nghĩa và kết quả hoàn chỉnh

| Mã measure | Nhãn công bố | Base/điều kiện riêng | A | B | Total | Khóa đóng góp |
|---|---|---|---:|---:|---:|---|
| BASE | Doanh thu posted REV — cùng scope | Không hạn chế loại FI | 80 | 77 | 157 | R1–R9 |
| M_INV | Hóa đơn — tác động signed | Loại FI thuộc `{ZI}` | 190 | 80 | 270 | R1,R3,R6 |
| M_CM | Credit memo — tác động signed | `{ZC}` | −15 | −10 | −25 | R4,R7 |
| M_REV | Đảo — tác động signed | `{ZR}` | −100 | 0 | −100 | R2 |
| M_ADJ | Điều chỉnh khác — tác động signed | `{ZA}` | 5 | −5 | 0 | R5,R8 |
| M_UNMAPPED | Chưa phân loại — tác động signed | Ngoài bốn tập, bao gồm rỗng nếu có | 0 | 12 | 12 | R9 |

Số 0 trong bảng là **kết quả kỳ vọng theo hợp đồng toán học của mẫu**. Runtime có thể hiển thị ô không phát sinh là rỗng, null-like hoặc 0 theo ngữ nghĩa/consumer; phải ghi và kiểm riêng. Ô `M_ADJ Total=0` có hai dòng +5/−5, khác hẳn việc không có dòng đóng góp. Không dùng hiển thị rỗng của tài khoản không có quyền để kết luận “doanh thu bằng 0”.

Các phép tính độc lập:

```text
A = 100 −100 +90 −15 +5 = 80
B = 80 −10 −5 +12 = 77
BASE = 80 +77 = 157

Các nhóm đã phân loại = 270 −25 −100 +0 = 145
Phần chưa phân loại   = 12
145 +12 = 157
```

Không công bố nhãn “đã giải thích toàn bộ doanh thu” khi còn R9 chưa được chốt nghĩa. Bộ query có thể đạt đối chiếu số học nhưng trạng thái nghiệp vụ vẫn là **chưa nghiệm thu phân loại đầy đủ**. Người quản lý mapping phải xác nhận ZZ thuộc đâu, cần thêm nhóm hay phải điều tra lỗi nguồn; không suy từ số dương 12 rằng nó là hóa đơn.

### 5.3. Biểu thức kiểm soát và hồ sơ bàn giao

SQL sau mô tả cách tính expected từ fixture tối giản. Dữ liệu `revenue` đã được chuẩn hóa theo case; `company`, `dtype` là tên minh họa. Khi chuyển sang môi trường kiểm thử, phải dùng phạm vi, khóa và field mapping thực, không chạy SQL này như một SAP service.

```sql
WITH fixture(row_key, company, dtype, revenue) AS (
  VALUES ('R1','A','ZI',100), ('R2','A','ZR',-100),
         ('R3','A','ZI',90),  ('R4','A','ZC',-15),
         ('R5','A','ZA',5),   ('R6','B','ZI',80),
         ('R7','B','ZC',-10), ('R8','B','ZA',-5),
         ('R9','B','ZZ',12)
)
SELECT company,
       COUNT(*) AS contributing_rows,
       SUM(revenue) AS base,
       SUM(CASE WHEN dtype = 'ZI' THEN revenue ELSE 0 END) AS invoice,
       SUM(CASE WHEN dtype = 'ZC' THEN revenue ELSE 0 END) AS credit_memo,
       SUM(CASE WHEN dtype = 'ZR' THEN revenue ELSE 0 END) AS reversal,
       SUM(CASE WHEN dtype = 'ZA' THEN revenue ELSE 0 END) AS adjustment,
       SUM(CASE WHEN dtype IS NULL
                  OR dtype NOT IN ('ZI','ZC','ZR','ZA')
                THEN revenue ELSE 0 END) AS unmapped
FROM fixture
GROUP BY company;
```

Expected: A có 5 dòng, base 80; B có 4 dòng, base 77. SQL trả các tổng, không thay việc kiểm tập khóa hay quyền. Trong nguồn thật có blank/space hoặc mã chuyển đổi, quy tắc canonical phải được xác định trước; không coi mọi giá trị rỗng biểu diễn bằng SQL NULL.

```yaml
measure_contract:
  id: TRAIN-RM-DTYPE-01
  version: "1"
  status: proposed_pending_business_signoff
  source: TRAIN/client100/provider_verified_for_target_release
  grain: source_qualified_REV_line
  source_type_field: AccountingDocumentType
  currency: VND
  amount_role: company_code_currency
  business_sign: revenue_equals_minus_FI_signed_in_this_fixture
  shared_scope:
    ledger: 0L
    companies: [A, B]
    posting_date: ["2026-11-01", "2026-11-30"]
    posting_state: posted
    account_group: REV
    data_version: R0
  groups:
    M_INV: [ZI]
    M_CM: [ZC]
    M_REV: [ZR]
    M_ADJ: [ZA]
    M_UNMAPPED: complement_within_same_scope_including_missing_type
  expected:
    source_keys: [R1, R2, R3, R4, R5, R6, R7, R8, R9]
    company_A: 80
    company_B: 77
    base_total: 157
    known_total: 145
    unmapped_rows: 1
    unmapped_amount: 12
  decisions_required:
    classification: business_owner_and_source_accountant
    unknown_code: mapping_owner
    runtime_and_fields: query_owner
    access: authorization_owner
  evidence_state: fixture_expected_not_tenant_measured
```

Tên provider trong hồ sơ là chỗ xác minh cần hoàn tất, không phải định danh SAP có thật. Bản bàn giao production phải có object ID/release cụ thể, biểu thức đã lưu trong công cụ, user, thời điểm chạy, ảnh/request hợp lệ, tập đối chiếu và biên bản chấp nhận.

### 5.4. Ba quyết định thiết kế cần bảo vệ

1. **Giữ common scope và type restriction tách biệt.** Các cột được so sánh trong cùng posted REV tháng 11, không để một cột đọc ledger khác hay ngày chứng từ. Nhờ vậy chênh giữa invoice và reversal có nghĩa xác định.
2. **Giữ tác động signed thay vì sửa số theo nhãn.** R2 và R4 đều giảm doanh thu nhưng là hai loại sự kiện khác nhau. Cột signed cho phép cộng về BASE; lineage vẫn giải thích gốc–đảo mà không xóa lịch sử.
3. **Dành cột và số đếm cho phần chưa phân loại.** R9 được bảo toàn trong BASE. Query không có “bộ lọc chữa số” để giấu 12; nghiệm thu kinh doanh bị chặn đúng chỗ, trong khi kỹ thuật vẫn chứng minh 157.

### 5.5. Ngoại lệ và ca thử có kết quả dự kiến

Các ca dưới độc lập, mỗi ca bắt đầu lại từ R0 trừ khi ghi rõ R1.

| Mã | Thay đổi/đầu vào | Kết quả kỳ vọng | Dấu hiệu không đạt |
|---|---|---|---|
| T-GLOBAL | Filter chung chỉ giữ ZI | Scope đã đổi: BASE 270; chỉ R1/R3/R6, các nhóm khác không có đóng góp | Vẫn gắn nhãn “toàn bộ posted REV tháng 11” và chấp nhận 270 thay 157 |
| T-NETZERO | Đích bỏ R1 và R2 | Total vẫn 157 nhưng chỉ 7 khóa; M_INV170, M_REV0 | Duyệt vì net không đổi |
| T-MISSING | Đích bỏ riêng R2 | A180/B77/total257; thiếu reversal−100 | Dùng dấu/mapping để ép total trở lại157 |
| T-OVERLAP | Thêm cột `{ZI,ZC}` rồi cộng với M_INV | Cột rộng245; cộng hai cột thành 515 do ZI270 bị tính hai lần | Coi hai cột là hai phần không giao nhau |
| T-ZERO | Giữ R5/R8 | M_ADJ=0 ở total nhưng 2 khóa, A5/B−5 | Zero suppression làm người kiểm tưởng không có điều chỉnh |
| T-REPLAY | Nhận lại R3 cùng khóa/phiên bản/nội dung | Tập hiện hành vẫn 9 khóa; BASE 157, M_INV 270 | Append thành 10 dòng/BASE247/M_INV360 |
| T-LATE | Thêm R10 A/ZC/revenue−8, posting30/11 nhưng đến sau cutoff | Bản mới R1: A72/B77/total 149; M_CM−33, unknown12 | Sửa số R0 trong biên bản cũ hoặc so R1 với R0 không ghi mốc |
| T-UNKNOWN | R9 còn ZZ | Unknown1 dòng/+12; chưa ký phân loại đầy đủ | Tự đổi nhãn ZZ thành ZI vì số dương |

SAP mô tả zero suppression có thể khác nhau giữa giấu theo kết quả tổng 0 và giấu khi mọi giá trị chi tiết đều0. Vì vậy lúc chứng minh cặp bù trừ phải lưu cấu hình hiển thị và bằng chứng chi tiết, không dùng việc hàng bị ẩn làm bằng chứng nguồn không phát sinh.

## 6. Giữ đúng kết quả qua quyền và consumer

### 6.1. Restricted measure không phải cơ chế cấp quyền

Một người dùng được mở query chưa chắc được đọc cả A+B hoặc toàn bộ chứng từ nguồn. Trong case, ma trận được giả định phê duyệt như sau; nhóm phân quyền phải ánh xạ sang cấu hình thật rồi kiểm tra, không có role nào được tạo trong bài.

| Danh tính thử | Phạm vi được duyệt | BASE kỳ vọng R0 | Các cổng phải kiểm |
|---|---|---:|---|
| U-A | Công ty A | 80 | M_INV190, M_CM−15, M_REV−100, M_ADJ5; không lộ 77/157 của ngoài scope |
| U-B | Công ty B | 77 | M_INV80, M_CM−10, M_ADJ−5, unknown12; không có dòng A |
| U-AB | A+B | 157 | Các subtotal và chín khóa phù hợp quyền chi tiết |
| U-TOTAL | Chỉ aggregate A+B đã được duyệt | 157 | Không được nhận raw rows, link nguồn hoặc export chi tiết nếu chưa cấp |
| U-0 | Không được tập dữ liệu bảo vệ | Không có thông tin của tập này | Không hé các subtotal/total 157 qua measure hay đường xuất khác |

Không ép U-TOTAL phải có danh sách rỗng cộng ra 157. Đó là hai mức quyền khác nhau. Người kiểm được cấp nhiệm vụ có thể đối chiếu aggregate với tập nguồn đầy đủ, nhưng không chuyển tập chi tiết ấy cho U-TOTAL.

### 6.2. Không đồng nhất restricted measure ở query, Datasphere và SAC

Tài liệu SAP Datasphere có restricted measure và lựa chọn constant selection theo chiều. Đó là tính năng của lớp mô hình/consumer cụ thể; không phải bằng chứng rằng mọi query S/4HANA có cùng control hay cùng cách bỏ qua filter. Khi đặt thêm restriction ở SAC, lưu cả định nghĩa query gốc lẫn tính toán ở story, để biết một bộ mã đang bị giao thêm hay bị thay ngữ cảnh.

Trước khi chốt cột, chạy đúng đường tiêu thụ dự kiến với cùng user và kiểm ít nhất:

- Cùng measure source, đơn vị và dấu tính toán, không chỉ dấu hiển thị.
- Filter/query variable/row dimension và filter page/story/widget hữu hiệu.
- Các tập mã include/exclude, tham số và phiên bản mapping.
- Hành vi total, ô không phát sinh, zero suppression và mã chưa phân loại.
- Detail/export có giữ scope và có được phép chia sẻ cho người nhận hay không.

Tỷ lệ cần tính ở cấp tổng phù hợp. Với R0, tỷ lệ magnitude credit memo trên hóa đơn của A là `15/190`, B là `10/80`; tỷ lệ toàn phạm vi là `25/270≈9,259%`, không phải trung bình hai tỷ lệ công ty. Quy tắc mẫu số 0 phải được duyệt riêng; một hàm trả 0 khi chia0 không tự biến một tỷ lệ không áp dụng thành 0% có nghĩa nghiệp vụ.

## 7. Lỗi thường gặp và cách sửa

| Cách làm sai/biểu hiện | Hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chọn Billing Type cho mapping loại FI | Manual FI có thể rỗng Billing type; các nhóm sai đối tượng | Lưu tên kỹ thuật, nguồn và đối tượng; kiểm mẫu header–item trước chọn field |
| Đặt filter chung ZI rồi tạo cột ZC | Cột credit trống và net bị nâng thành 270 | Giữ phạm vi nền đầy đủ; đặt ZI/ZC ở từng measure và thử T-GLOBAL |
| Cột ZC đã −25 nhưng công thức lại trừ nó | Khoản giảm thành tăng | Chốt signed/magnitude ở nhãn, dữ liệu và công thức; trace R4−15 |
| Lấy ABS cho mọi loại | Tổng mất nghĩa đảo/credit | Bảo toàn signed contribution; magnitude là measure riêng có định nghĩa |
| Loại cả gốc và đảo vì net 0 | Total157 vẫn đúng nhưng thiếu hai khóa | So chín khóa, từng group và lineage; T-NETZERO phải fail |
| Cộng các cột có tập mã giao nhau | M_INV 270 bị tính hai lần trong 515 | Đánh dấu cột so sánh không cộng; kiểm số nhóm chứa từng khóa |
| Dùng NOT IN làm nhóm khác nhưng quên mã rỗng | Loại mất ngoại lệ, tổng các nhóm không khớp BASE | Kiểm biểu diễn missing, liệt kê cả blank/null theo hợp đồng nguồn |
| Ghép danh mục loại có nhiều ngôn ngữ rồi SUM | Một dòng tiền nhân nhiều lần | Kiểm khóa/ngôn ngữ/hiệu lực và cardinality; so fact trước/sau join |
| Quy đổi bằng NODIM để cộng các currency | Total trông hợp lệ nhưng mất đơn vị | Nhóm riêng currency hoặc quy đổi theo rate/date/source đã duyệt |
| Duyệt bằng tài khoản admin và preview | Không chứng minh quyền người dùng hay service cuối | Thử U-A/U-B/U-TOTAL/U-0 ở đúng consumer, total, drill và export |
| Mã mới bị gán nhóm theo dấu tiền | Người dùng được một phân loại chưa được xác nhận | Giữ unknown, số đếm và owner; chỉ đổi mapping bằng phiên bản đã duyệt |
| Nhận lại cùng fact bằng append | BASE 157 thành 247 dù không có nghiệp vụ mới | Chứng minh khóa/phiên bản và quy tắc current state; log giao nhận tách fact |

## 8. Bài thực hành

### Bài 1. Lập định nghĩa ba cột độc lập

Một provider thử nghiệm có dòng REV posted bằng triệu VND, cùng tháng 11 và ledger 0L. Trường loại FI `DocType` được chủ nguồn xác nhận: I=invoice, C=credit memo, A=adjustment. Dữ liệu: K1/A/I/+60; K2/A/C/−10; K3/B/I/+40; K4/B/A/−5; K5/B/X/+7. Tất cả tiền đã là RevenueContribution.

Lập bảng định nghĩa measure Invoice, Credit và Adjustment; thêm cột chưa phân loại, đối chiếu từng công ty và BASE. Nêu trạng thái công bố khi X chưa được xác nhận. Không đổi field sang một loại Billing chỉ vì có nhãn gần giống.

### Bài 2. Tổng bằng nhau nhưng hai cột không đúng

Dùng R0 chín dòng ở mục 5. Target T bỏ cả R1(+100,ZI) và R2(−100,ZR), giữ các dòng khác. Một người báo “Tổng 157 nên pass”.

Tính số dòng, M_INV, M_REV và total của T; liệt kê khóa thiếu và ít nhất hai bằng chứng làm rõ lỗi. Sau đó xét cột C1=`{ZI}` và C2=`{ZI,ZC}` trên R0 đầy đủ: tính C1+C2 và phần giao bị tính lặp.

### Bài 3. Filter chung, ký hiệu 0 và tỷ lệ

Một query dùng số đo signed theo mẫu. Ở R0, filter chung bị lưu `DocType=ZI`; người xem vẫn muốn so invoice, credit, reversal và adjustment của toàn bộ posted REV. Một report khác giữ đủ scope nhưng giấu hàng khi tổng 0.

Viết kết quả mong đợi khi filter chỉ ZI, giải thích vì sao các nhóm khác không có đóng góp và vì sao không thể dùng nó để xác nhận R0. Với scope đầy đủ, nêu bằng chứng cần giữ cho M_ADJ Total 0. Tính tỷ lệ credit magnitude/invoice tại A, B và total; nêu cách xử lý nếu một công ty có invoice 0 nhưng credit 5.

### Bài 4. Bàn giao khi có mã mới và dữ liệu đến muộn

R0 đã đối chiếu BASE 157, A80/B77, unknown12/R9. Ngày 03/12 xuất hiện R10/A/ZC/−8 có Posting Date 30/11. Cùng lúc, user U-A thử xem một story và nhận total 149 của A+B. Nhóm kỹ thuật đề nghị ghi đè R0 bằng 149 và gán ZZ vào invoice để xóa cột unknown.

Lập biên bản quyết định gồm số R0/R1, những phần được giữ, những phần chưa được duyệt, người xác nhận và ba ca nghiệm thu có đầu vào–expected–bằng chứng. Không coi các kết quả kỳ vọng là đã đo trên tenant.

## 9. Câu hỏi tự kiểm tra

1. Vì sao restricted measure ZC không nhất thiết còn dữ liệu khi filter chung chỉ giữ ZI?
2. Hai cột có thể cộng thành total khi các tập mã khác nhau nhưng một nhóm có tổng tiền0 hay không?
3. Vì sao không dùng loại chứng từ làm quy tắc đổi dấu tuyệt đối cho mọi nguồn?
4. `M_ADJ=0`, không có fact đóng góp và U-0 không có quyền khác nhau thế nào?
5. Một total giống nhau ở preview và SAC chứng minh được những gì, còn thiếu những gì để nghiệm thu cột restricted?

## 10. Đáp án gợi ý

<details>
<summary>Đối chiếu Bài thực hành</summary>

**Bài 1.** Dùng cùng base RevenueContribution, field DocType của provider và scope đề bài. Các định nghĩa I/C/A là ba nhóm không giao; X vẫn được giữ trong BASE và unknown.

Phiếu định nghĩa của bộ bài tập phải đi kèm bảng kết quả, không chỉ đặt nhãn cột:

| Measure | Base và điều kiện riêng trong cùng scope | Khóa đóng góp của bộ mẫu | Expected signed total, triệu VND |
|---|---|---|---:|
| Invoice | `SUM(RevenueContribution)` trên `DocType IN {I}` | K1, K3 | +100 |
| Credit | Cùng base, `DocType IN {C}`; giữ dấu khoản giảm | K2 | −10 |
| Adjustment | Cùng base, `DocType IN {A}`; không ép dấu theo nhãn | K4 | −5 |
| Unknown | Cùng base, mã ngoài `{I,C,A}` hoặc missing theo hợp đồng canonical của nguồn | K5 có mã X; mẫu này chưa có missing | +7 |

Ledger 0L, tháng 11, trạng thái posted, dòng REV, đơn vị triệu VND và phạm vi quyền là **điều kiện chung**, không được thay bằng filter chỉ chọn I. Khi cấu hình công cụ thật, lưu biểu thức include/exclude hữu hiệu và cách biểu diễn missing đã xác minh; biểu thức trong bảng là hợp đồng kiểm soát, không phải cú pháp triển khai chung cho mọi runtime.

| Hàng | Invoice `{I}` | Credit `{C}` | Adjustment `{A}` | Unknown ngoài I/C/A | BASE | Khóa |
|---|---:|---:|---:|---:|---:|---|
| A | 60 | −10 | 0 | 0 | 50 | K1,K2 |
| B | 40 | 0 | −5 | 7 | 42 | K3,K4,K5 |
| Total | 100 | −10 | −5 | 7 | 92 | 5 khóa |

Đối chiếu `100 − 10 − 5 + 7 = 92` và tập năm khóa cho thấy bộ cột kỹ thuật bao phủ BASE mà không giao nhau. Điều này không đồng nghĩa mã X đã có nghĩa nghiệp vụ: phân loại đầy đủ chưa đạt vì X chưa được owner xác nhận; có thể giữ bản kiểm thử có unknown, không ký một nhãn “đã phân loại hết” bằng cách giấu 7.

**Bài 2.** T còn 7 dòng; M_INV=90+80=170; M_REV không có dòng, giá trị toán học kỳ vọng 0; total vẫn 157. Thiếu R1/R2 là lỗi completeness dù net của chúng0. Bằng chứng: anti-join tập khóa, số dòng theo group và trace gốc–đảo; không chỉ ảnh total. Các measure khác giữ −25/0/12 theo scope R0.

Trên R0 đầy đủ: C1=270; C2=270−25=245; C1+C2=515. Ba khóa R1/R3/R6 và amount 270 thuộc cả hai cột. Hai cột là các phạm vi so sánh chồng nhau, không phải phân rã của BASE 157.

**Bài 3.** Khi filter chung chỉ ZI, có R1/R3/R6; A190/B80/BASE 270. M_INV 270, các nhóm ZC/ZR/ZA/unknown không còn dòng đóng góp; không khẳng định mọi consumer buộc hiển thị 0 thay ô rỗng. Phạm vi đó khác scope R0 đã được chốt nên không nghiệm thu “toàn bộ” bằng 270. Với scope đầy đủ, M_ADJ 0 phải truy được R5+5/R8−5, subtotal A5/B−5 và cấu hình zero suppression.

| Phạm vi | Credit magnitude | Invoice | Tỷ lệ đúng |
|---|---:|---:|---:|
| A | 15 | 190 | Khoảng 7,895% |
| B | 10 | 80 | 12,5% |
| Total | 25 | 270 | Khoảng 9,259% |

Không lấy trung bình hai tỷ lệ công ty. Khi invoice 0 và credit 5, tỷ lệ theo công thức trên không xác định; hiển thị trạng thái không áp dụng/theo chính sách được duyệt và giữ hai measure gốc. Không tự gán 0% hoặc 100% để làm biểu đồ đẹp.

**Bài 4.** Biên bản cần tách bốn vấn đề thay vì một thao tác “sửa query”:

| Mục | R0 giữ nguyên | R1 hoặc quyết định mới | Người/bằng chứng cần có |
|---|---|---|---|
| Dữ liệu | 9 khóa, A80/B77/157, cutoff cũ | 10 khóa, A72/B77/149; M_CM−33 | Kế toán nguồn xác nhận R10 và Posting Date; log mốc dữ liệu |
| Mapping | Unknown R9/+12 | Chưa được gán vào invoice nếu chưa có nghĩa nghiệp vụ | Mapping owner + chủ chỉ tiêu duyệt mã/phiên bản |
| Công bố | Không ghi đè biên bản R0 | Chỉ phát hành R1 khi quy trình điều chỉnh cho phép | Chủ báo cáo ký phạm vi và bằng chứng sau sửa |
| Quyền | U-A chỉ được A | U-A thấy149 của A+B là lỗi lộ total | Người phụ trách phân quyền điều tra đúng story/query/service |

Ba ca nghiệm thu tối thiểu:

| Ca | Đầu vào | Expected | Bằng chứng cần thu, chưa phải kết quả đã đo |
|---|---|---|---|
| LATE-R1 | U-AB, scope tháng 11, R1 gồm R10 | A72/B77/149, M_CM−33, unknown12, đúng 10 khóa | Tập khóa và subtotal nguồn–query, định danh R1/cutoff |
| ROLE-A | U-A chạy cùng R1 ở story, total/drill/export phù hợp quyền | Chỉ A72; không lộ B77/toàn tổng149 | Request/run theo U-A và ca từ chối đường ngoài phạm vi |
| MAP-UNKNOWN | R9 còn ZZ, mapping v1; thử replay cùng R10 | Unknown1/+12; fact hiện hành không nhân; không tự thành invoice | Phiên bản mapping, tập khóa trước/sau, biên bản owner |

Tách điều chỉnh dữ liệu hợp lệ khỏi lỗi quyền và lỗi phân loại giúp giữ đúng số nhưng không công bố một kết quả thiếu kiểm soát.

</details>

<details>
<summary>Đối chiếu Câu hỏi tự kiểm tra</summary>

1. Điều kiện riêng không tự lấy lại những dòng đã bị filter chung loại trong hợp đồng thông thường. Phải kiểm effective context; không tùy tiện bật một chế độ đặc biệt để né scope đã duyệt.
2. Khác tên hoặc total0 chưa đủ. Chỉ được cộng khi tập đóng góp thật sự không giao và bao phủ total; một phần giao gồm cặp bù trừ có net 0 vẫn làm sai membership/trace.
3. Type phân loại nghiệp vụ, không bảo đảm quy ước biểu diễn amount của mọi provider. Phải trace source sign, measure và formula; giữ credit/reversal như tác động có nghĩa, không lấy ABS hàng loạt.
4. M_ADJ 0 trong case có hai fact bù nhau. Không có fact là trạng thái dữ liệu khác, có thể hiển thị khác theo consumer. U-0 không được dữ liệu nên không có bằng chứng để kết luận giá trị kinh doanh 0.
5. Nó chứng minh hai ô đang so có cùng giá trị quan sát, chưa chứng minh scope, user/cutoff, base measure, từng loại, tập khóa, signed semantics, total hoặc quyền export. Cần kiểm đủ hồ sơ ở đường tiêu thụ cuối.

</details>

## 11. Checklist nghiệm thu định nghĩa số đo hạn chế

- [ ] Đã xác định đúng hệ/release, provider và công cụ query được cấp quyền.
- [ ] Trường loại kỹ thuật và đối tượng FI/Billing đã được chủ nguồn xác nhận.
- [ ] Grain/khóa dòng và tài khoản đóng góp của base measure đã có bằng chứng.
- [ ] Vai trò amount/currency, đơn vị và quy tắc dấu dùng trong công thức được ghi riêng khỏi format.
- [ ] Common scope theo ledger, trạng thái, trường ngày và mốc dữ liệu đã được lưu.
- [ ] Mỗi measure có biểu thức include/exclude hữu hiệu, nhãn và mapping version.
- [ ] Các nhóm được đánh dấu là phân rã hay so sánh chồng; đã kiểm giao nhau bằng khóa.
- [ ] Mã mới/missing có số đếm, số tiền, owner và cổng quyết định; không bị lọc mất.
- [ ] Từng cột, subtotal công ty và BASE đã được đối chiếu; cặp net-zero vẫn được truy lại.
- [ ] Đã thử filter chung, replay, dữ liệu đến muộn và hành vi zero suppression/ô rỗng.
- [ ] User đại diện đã được kiểm ở total, detail, navigation/export theo quyền được duyệt.
- [ ] Biên bản phân biệt expected với tenant measured, lưu blocker và người chấp nhận trước publish.

## 12. Ghi nhớ

Số đo hạn chế là một hợp đồng chọn và đo, không phải phép đổi nhãn cột. Bắt đầu từ measure gốc có grain và dấu đúng; giữ scope chung nhất quán; chứng minh tập khóa đóng góp của từng loại. Chỉ ký phân loại đầy đủ khi phần chồng và phần chưa biết đã được xử lý bằng bằng chứng, không bằng cách ép total cho đẹp.

## 13. Tài liệu tham khảo

Các nguồn sau là tài liệu SAP chính thức đã tra cứu. Kiểm lại product/release và consumer trước khi áp dụng; không coi ví dụ của ABAP CDS, Datasphere hay SAC là cùng một bộ control.

1. [SAP S/4HANA Cloud Public Edition — Configuring Fields of the Query](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0f69f8fb28ac4bf48d2b57b9637e81fa/cc4f03e7e20a4542bd8c19e9b70ae039.html): tra restricted measure, điều kiện dimension và các tính chất field trong query.
2. [SAP S/4HANA Cloud Public Edition — Custom Analytical Queries and Services](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/4ef099d254cd4f8a96df001496f53952.html): tra app hiện hành, khả năng thiết kế query và ý nghĩa các lựa chọn zero suppression.
3. [SAP S/4HANA Cloud Public Edition — Custom Analytical Queries](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c0c54048d35849128be8e872df5bea6d/33f3a229ecfe438ca6b2053c48b4e1bb.html): đối chiếu giới hạn tạo mới của app này trong tài liệu2608 và đường sang app Services.
4. [SAP — CDS Query: Restricted Measures, CDS View Example6](https://help.sap.com/docs/SUPPORT_CONTENT/abapcdsaq/3361382690.html): hiểu ví dụ kỹ thuật restriction qua CASE trong loại CDS analytical query được mô tả.
5. [SAP S/4HANA On-Premise — Journal Entry Item Browser, C_JournalEntryItemBrowser](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ee6ff9b281d8448f96b4fe6c89f2bdc8/98a0b7ae68b14856acad8228201f77d7.html): phân biệt các field loại FI, Billing, ngày và ngữ cảnh dòng; không mặc định mọi custom provider đều có toàn bộ field này.
6. [SAP S/4HANA Cloud — Journal Entries](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/b050d7531a4d424de10000000a174cb4.html): tra journal, thông tin ledger-specific và khác biệt entry view với reporting view.
7. [SAP Datasphere — Create a Restricted Measure](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/bfb43ddc98bc4162bc4196faf3e5d8c6.html): đối chiếu restriction/constant selection ở lớp Datasphere; không suy thành hành vi chung cho mọi S/4HANA query.
