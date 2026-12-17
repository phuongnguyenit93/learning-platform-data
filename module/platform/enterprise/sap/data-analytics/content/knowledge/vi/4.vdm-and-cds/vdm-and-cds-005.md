# Đọc liên kết giữa CDS và chứng từ nghiệp vụ gốc

> Trọng tâm của bài là chứng minh một dòng dữ liệu CDS thuộc chứng từ nào, ở cấp đầu hay dòng, và vì sao chứng từ đó góp vào chỉ tiêu. Một association hoặc số tham chiếu giúp tìm đường, nhưng không tự chứng minh quan hệ một-một, quyền xem nguồn hay phép đối chiếu tiền; mỗi điều này cần bằng chứng riêng.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Xác định đối tượng, grain và bộ khóa của một dòng CDS trước khi đi ngược tới chứng từ.
- Phân biệt liên kết kỹ thuật giữa CDS với quan hệ nghiệp vụ như phát sinh từ, điều chỉnh, đảo và bù trừ.
- Lập hồ sơ ánh xạ có kiểu quan hệ, cấp nguồn–đích, điều kiện nối, số đối tác và phạm vi kết luận.
- Đối chiếu số dòng, tập khóa và số tiền có dấu trước/sau khi mở rộng quan hệ.
- Thiết kế ca kiểm thử cho thiếu tham chiếu, thiếu quyền, dữ liệu đến muộn và liên kết chỉ có ở cấp đầu chứng từ.

## 1. Bắt đầu bằng câu hỏi “gốc của điều gì?”

Người dùng chỉ vào một ô doanh thu và yêu cầu “mở chứng từ gốc”. Cụm từ này có thể chỉ bốn đích khác nhau:

| Đích cần tìm | Điều cần giải thích | Bằng chứng thích hợp |
|---|---|---|
| Dòng đóng góp trong mô hình | Dòng nào tạo số của ô báo cáo? | Grain, measure, bộ lọc, khóa và mốc dữ liệu |
| Chứng từ kế toán | Khoản đó được ghi sổ ở đâu? | Đầu và dòng journal entry, tài khoản, ledger/kỳ phù hợp |
| Chứng từ nghiệp vụ trước kế toán | Khoản ghi sổ phát sinh từ hóa đơn, nhập hàng hoặc nghiệp vụ nào? | Đối tượng nguồn có kiểu, khóa, quan hệ được hệ thống hỗ trợ |
| Chứng từ trước nữa trong quy trình | Hóa đơn có liên quan đơn hàng/giao hàng nào? | Document flow hoặc tham chiếu đúng cấp dòng, không suy từ tên khách hàng |

Một đường đi thành công tới hóa đơn không thay cho việc chỉ ra dòng hạch toán. Ngược lại, một dòng kế toán nhập tay có thể hoàn toàn hợp lệ dù không có hóa đơn bán hàng trước nó.

**Sản phẩm của bài:** một hồ sơ truy vết cho đúng một chỉ tiêu và một lát dữ liệu, gồm danh tính CDS, bảng khóa, quan hệ có kiểu, đối chiếu số và ma trận quyền. Hồ sơ phải nói rõ đường nào đã kiểm chứng và đường nào mới là giả thuyết cần xác nhận.

Trong bài, “gốc” không có nghĩa là luôn đọc bảng database trực tiếp. Nguồn chuẩn có thể là CDS/API/ứng dụng đã được phép sử dụng. Việc thấy một trường trong công cụ phát triển không cấp quyền đọc dữ liệu qua mọi giao diện.

## 2. Phân biệt các lớp đối tượng trước khi theo association

### 2.1. CDS là nguồn tiêu thụ, chứng từ là đối tượng nghiệp vụ

Một CDS có thể biểu diễn đầu chứng từ, dòng ghi sổ, một phép tổng hợp hoặc thuộc tính làm giàu. Tên gần nhau không có nghĩa là cùng grain.

| Ví dụ nguồn SAP | Cách đọc phù hợp | Không nên kết luận |
|---|---|---|
| `I_JournalEntry` | Tra thông tin đầu chứng từ kế toán | Mỗi hàng là một dòng doanh thu |
| `I_JournalEntryItem` | Tra dòng journal entry ở ngữ cảnh mà tài liệu của view quy định | Số dòng của nó luôn đồng nhất với posting-view item |
| `I_OperationalAcctgDocItem` | Tra chi tiết dòng chứng từ kế toán theo operational/posting view | Chỉ đổi tên cột là có thể nối một-một với mọi dòng Universal Journal |
| `I_BillingDocument` | Tra thông tin đầu Billing document | Số tiền đầu hóa đơn được cộng một lần trên mỗi dòng FI |
| `I_BillingDocumentItem` | Tra Billing ở cấp item | Một item Billing luôn tạo đúng một dòng FI |

SAP mô tả `I_JournalEntry` ở cấp header và `I_JournalEntryItem` ở cấp item; tài liệu operational item lại mô tả một góc nhìn posting khác. Vì vậy cần đọc tài liệu của đúng đối tượng, edition và release, không đồng nhất hai mô hình chỉ vì đều có cột “Item”. [Journal Entry](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ee6ff9b281d8448f96b4fe6c89f2bdc8/bc3ccd578b90a856e10000000a44147b.html), [Journal Entry Item](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ee6ff9b281d8448f96b4fe6c89f2bdc8/47dce95760521070e10000000a44147b.html), [Accounting Document Item: Operational View](https://help.sap.com/docs/PRODUCT_ID/ee6ff9b281d8448f96b4fe6c89f2bdc8/f585d657f8a28a3de10000000a441470.html).

### 2.2. Có hai loại cạnh, không trộn lẫn

- **Cạnh mô hình:** CDS A dùng CDS B làm nguồn, hoặc A có association tới B. Nó giải thích nơi trường đến từ và cách kỹ thuật truy cập quan hệ.
- **Cạnh nghiệp vụ:** dòng hạch toán phát sinh từ item Billing; credit memo điều chỉnh một hóa đơn; chứng từ đảo tham chiếu chứng từ bị đảo; bù trừ liên quan khoản phải thu.

Đường mô hình có thể giúp tìm bằng chứng của cạnh nghiệp vụ, nhưng bản thân một dependency không nói rằng mọi hàng của B là chứng từ gốc của mọi hàng trong A.

Ví dụ, association tới khách hàng giải thích thuộc tính khách hàng. Nó không chứng minh một dòng FI và một hóa đơn của cùng khách hàng có quan hệ phát sinh từ nhau. Khách hàng, ngày và số tiền giống nhau chỉ tạo một ứng viên đối chiếu, chưa tạo khóa quan hệ đáng tin cậy.

### 2.3. Tham chiếu phải có kiểu và ngữ cảnh

Một trường tham chiếu cần được hiểu bằng tổ hợp:

1. Đối tượng nguồn là loại gì: Billing, journal entry, purchasing hay một loại khác?
2. Khóa có cấu trúc nào, thuộc hệ thống/client nào và ở cấp header hay item?
3. Năm tài chính/công ty/ledger nào cần thiết cho đối tượng đích?
4. Quan hệ này là phát sinh từ, điều chỉnh, đảo hay chỉ tham chiếu tự do?
5. Giá trị có được công cụ/API hỗ trợ giải mã và điều hướng không?

Tên như `OriginalReferenceDocument`, `ReferenceDocument` hoặc trường nhập tham chiếu của người dùng không thể thay thế cho nhau. Không cắt một chuỗi thành số chứng từ và năm theo vị trí ký tự nếu chưa có hợp đồng cấu trúc của đúng loại nguồn. Không dùng trường văn bản tự do làm khóa quan hệ chỉ vì trông giống mã hóa đơn.

Trong API Operational Journal Entry Item, SAP công bố các thuộc tính tham chiếu cùng các trường định danh; sự có mặt của một thuộc tính là điểm bắt đầu tra cứu, không phải lời bảo đảm rằng nó luôn đủ để xác định một item nguồn. Các trường như `ReferenceDocumentType`, `OriginalReferenceDocument`, `ReferenceDocumentLogicalSystem` và `AccountingDocumentItemRef` được tài liệu đánh dấu optional; phải kiểm tra giá trị thật và quy tắc của đúng loại nghiệp vụ, không suy rằng mọi dòng đều có đủ tham chiếu. [Operational Journal Entry Item](https://help.sap.com/docs/SAP_S4HANA_CLOUD/b978f98fc5884ff2aeb10c8fdeb8a43b/efabeff3bf8b4066ac03f0965d0a9327.html).

## 3. Đọc một association như một hợp đồng dữ liệu

### 3.1. Kiểm tra đủ sáu thành phần

| Thành phần | Câu hỏi phải trả lời | Bằng chứng cần lưu |
|---|---|---|
| Source entity | Dòng xuất phát có grain gì? | Tên CDS và bộ khóa source thực tế |
| Target entity | Đích là đầu hay dòng chứng từ? | Tên CDS/API/ứng dụng đích và khóa |
| Điều kiện quan hệ | Những trường nào thực sự tham gia điều kiện nối? | Mapping source → target, điều kiện cố định và tham số |
| Cardinality | Mỗi khóa source có thể khớp bao nhiêu target? | Khai báo và kết quả profiling 0/1/n |
| Điều kiện hữu hiệu | Có ngôn ngữ, hiệu lực, loại chứng từ, trạng thái hay bộ lọc không? | Ngày tham chiếu, phạm vi và quy tắc giữ/loại |
| Quyền và đường đọc | Kết quả áp dụng cho ai, qua runtime nào? | Danh tính thử, quyền nguồn/đích, kết quả âm tính |

Có thể đọc các thành phần này bằng công cụ được cấp quyền, ví dụ metadata của nguồn, định nghĩa association hoặc phần chi tiết CDS. Không cần mở rộng quyền chỉ để “xem cho đủ”; nếu thiếu bằng chứng thì ghi phần thiếu và người có trách nhiệm xác nhận.

### 3.2. Khai báo cardinality không thay bằng chứng duy nhất

Trong ABAP CDS, khi truy cập thuộc tính qua association nhiều đích, kết quả có thể bị nhân dòng. Việc đổi khai báo thành to-one không phải một thao tác khử trùng dữ liệu. SAP cũng lưu ý rằng khai báo to-one trong path expression không tự kiểm tra tính duy nhất của kết quả tại runtime. [CDS View Entity, cardinality](https://help.sap.com/docs/abap-cloud/abap-keywords/cds-ddl-cds-view-entity-cardinality), [Path expression, cardinality](https://help.sap.com/docs/abap-cloud/abap-keywords/cds-ddl-cds-view-entity-path-expr-cardinality).

Với một quan hệ dùng để thêm tên khách hàng mà vẫn giữ grain FI, mong đợi thường là một tên hữu hiệu cho mỗi khóa trong scope. Với quan hệ tới lịch sử điều chỉnh hoặc danh sách item của header, nhiều dòng có thể đúng. Khi đó phải tách đầu ra quan hệ khỏi fact tiền, hoặc có quy tắc phân bổ được nghiệp vụ duyệt.

**Ba số tối thiểu trước và sau khi làm giàu:**

- Số dòng kết quả.
- Số khóa fact phân biệt.
- Tổng signed amount theo đúng tiền tệ, tài khoản và phạm vi.

Đếm thêm các source có 0, 1 và nhiều đối tác. Tổng có thể tình cờ đúng khi một số dòng bị nhân và một số dòng bị mất, nên ba số trên vẫn phải đi kèm tập khóa và subtotal.

### 3.3. Header link không chứng minh item link

Một FI header tham chiếu được đúng Billing header là bằng chứng ở cấp header. Muốn gán FI item cho từng Billing item, cần thêm quan hệ được hỗ trợ ở cấp item hoặc một quy tắc phân bổ có chủ sở hữu.

Không lấy `AccountingDocumentItem = BillingDocumentItem`. Đây là hai định danh thuộc hai mô hình khác nhau; định dạng số giống nhau không tạo quan hệ. Cũng không nối `LedgerGLLineItem` với posting-view item bằng cách ép số nguyên rồi bỏ số 0 đầu.

Tài liệu Billing phân biệt rõ header và item, trong đó Billing item có bộ khóa riêng. Các đối tượng tạm, preliminary hoặc request cũng không được tự coi là hóa đơn đã ghi sổ của chỉ tiêu. Chọn đúng family và trạng thái nguồn rồi mới đối chiếu. [Billing Document](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c0c54048d35849128be8e872df5bea6d/116ddcc5a4f244a1a138c4a8146f8dc9.html), [Billing Document Item](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c0c54048d35849128be8e872df5bea6d/2485c474abf344b8b25756b29ac18c1a.html).

## 4. Quy trình từ một số báo cáo tới chứng từ có thể kiểm chứng

```mermaid
flowchart TD
    A["Chốt chỉ tiêu và mốc dữ liệu"] --> B["Đọc grain và khóa CDS xuất phát"]
    B --> C["Tách fact tiền khỏi thuộc tính và quan hệ"]
    C --> D["Xác định kiểu đối tượng nguồn"]
    D --> E["Đọc điều kiện và cấp liên kết"]
    E --> F{"Khóa đích và cấp dòng đã đủ?"}
    F -->|"Chưa đủ"| G["Ghi khoảng thiếu, không gán item tùy ý"]
    F -->|"Đủ"| H["Đếm đối tác và đối chiếu tập khóa"]
    H --> I["Mở chứng từ bằng đường được cấp quyền"]
    I --> J["So dấu, tiền tệ, ngày và trạng thái"]
    J --> K["Thử ngoại lệ và tài khoản khác phạm vi"]
    K --> L["Lưu hồ sơ bằng chứng và giới hạn kết luận"]
```

1. **Khóa selection của ô báo cáo:** công ty, ledger nếu phù hợp, tài khoản, khoảng ngày/kỳ, loại tiền, đơn vị và trạng thái đã chốt.
2. **Lấy tập dòng đóng góp đúng runtime:** nếu chỉ được phép xem aggregate thì người kiểm soát có quyền phù hợp cung cấp chứng cứ khác; không lách quyền để lấy dòng.
3. **Gắn khóa nguồn bền vững:** thêm hệ nguồn/client trong môi trường đa nguồn, giữ số 0 đầu và phân biệt năm tài chính với năm lịch.
4. **Theo từng cạnh có bằng chứng:** ghi đích, kiểu quan hệ, điều kiện nối và cấp kết luận; không chỉ lưu ảnh sơ đồ.
5. **Đối chiếu trước khi tin vào đường dẫn:** tổng hợp ngược các dòng thuộc chỉ tiêu, không cộng mọi dòng của header hay mọi chứng từ trong document flow.
6. **Kiểm thử ngược:** từ chứng từ đích quay về đúng tập đóng góp. Một URL mở được nhưng dẫn nhầm công ty hoặc chỉ hiện header không đạt tiêu chí item-level.

Các bước này kiểm chứng sản phẩm dữ liệu; chúng không tạo một quan hệ chuẩn SAP mới và không khẳng định mọi edition có cùng công cụ hay tên association.

## 5. Sản phẩm mẫu: hồ sơ truy vết doanh thu 175 triệu VND

### 5.1. Phạm vi và tập fact

Đây là bộ dữ liệu **giả định để học**, không phải dữ liệu tenant. Nhãn J1, B1 và tên trường của hồ sơ dưới đây là định danh trong case, không phải tên CDS/association chuẩn.

Hệ nguồn `SRC-P`, client `100`, kỳ theo Posting Date tháng 11/2026, tiền tệ công ty VND. Bộ fact đã được chọn đúng các dòng tài khoản doanh thu posted theo hợp đồng. Signed FI dùng Nợ dương/Có âm; measure doanh thu bằng âm của signed FI cho đúng nhóm tài khoản này. Không áp dụng công thức đó cho mọi tài khoản khác.

| Dòng fact | Công ty | Năm tài chính | Số FI | FI item trong mẫu | Signed FI, triệu VND | Doanh thu | Nguồn nghiệp vụ được chứng minh |
|---|---|---|---|---|---:|---:|---|
| F1 | 1000 | 2026 | 700001 | 002 | −60 | 60 | Invoice B1, Billing 910001/item 000010 |
| F2 | 1000 | 2026 | 700001 | 003 | −40 | 40 | Invoice B1, Billing 910001/item 000020 |
| F3 | 1000 | 2026 | 700002 | 002 | +20 | −20 | Credit memo B2, Billing 910002/item 000010 |
| F4 | 1000 | 2026 | 700003 | 002 | −15 | 15 | Journal entry nhập tay J3, không có Billing nguồn |
| F5 | 2000 | 2026 | 700001 | 002 | −80 | 80 | Invoice B3, Billing 910003/item 000010 |
| **Tổng** | | | **4 FI header** | **5 khóa fact** | **−175** | **175** | **4 item Billing + 1 dòng không có Billing** |

Các nhãn FI trong case: J1 là header 1000/2026/700001; J2 là 1000/2026/700002; J3 là 1000/2026/700003; J4 là 2000/2026/700001. Chúng đều thuộc SRC-P/client 100.

Bộ khóa FI của mẫu gồm source/client/company/year/document/item. F1 và F5 cùng số FI/item nhưng khác công ty nên là hai dòng hợp lệ. Nếu source thực tế cần ledger và ledger-specific line để định danh grain thì hợp đồng phải giữ chúng; không coi khóa posting view của mẫu là khóa chung cho mọi CDS.

Bảng chỉ chứa lát doanh thu, **không phải toàn bộ bút toán**. Ví dụ J1 có tổng net Billing 100, thuế 10 và phải thu 110: các dòng doanh thu −60/−40, thuế −10 và phải thu +110 cân bằng về 0. Không so doanh thu 100 với tổng mọi dòng header bằng 0 hoặc số phải thu 110 rồi gọi là chênh lệch chưa giải thích.

### 5.2. Quan hệ nguồn phải được lưu riêng

| Mã cạnh | Source của quan hệ | Target | Kiểu quan hệ | Phạm vi bằng chứng |
|---|---|---|---|---|
| L1 | F1 | B1/item 000010 | Phát sinh từ | Có mapping item đã được người phụ trách nguồn xác nhận |
| L2 | F2 | B1/item 000020 | Phát sinh từ | Có mapping item; không dùng số item FI để đoán |
| L3 | F3 | B2/item 000010 | Phát sinh từ | FI phản ánh credit memo riêng |
| L4 | B2/item 000010 | B1/item 000010 | Điều chỉnh một phần | Credit 20 không hủy toàn bộ invoice 100 |
| L5 | F5 | B3/item 000010 | Phát sinh từ | Khóa B3 khác B1; cùng FI number không làm trùng |
| L6 | F4 | J3 header | Thuộc chứng từ kế toán | Không có Billing là hợp lệ theo nguồn nhập tay |

Giả định case cung cấp được L1/L2/L3/L5 ở cấp item. Trong một hệ thống chỉ có tham chiếu header, không được tự nhận đã chứng minh các cạnh này. Khi ấy kết luận hợp lệ là “J1 liên quan B1 ở cấp đầu”, còn phân bổ F1/F2 cho hai item là khoảng thiếu phải xử lý.

L4 là quan hệ giải thích; **không đưa invoice B1 vào fact thêm lần nữa** khi truy từ credit memo về invoice trước nó. Tương tự, mở document flow không có nghĩa là tất cả node trong flow được cộng vào cùng measure.

### 5.3. Kết quả kiểm soát và lỗi join có thể tính tay

```text
Công ty 1000: revenue = 60 + 40 − 20 + 15 = 95
Công ty 2000: revenue = 80
Toàn phạm vi: revenue = 175; signed FI = −175
Số dòng fact = số khóa fact phân biệt = 5
Nhánh có Billing: 60 + 40 − 20 + 80 = 160
Nhánh FI nhập tay: 15; 160 + 15 = 175
```

Nếu nối F1/F2 tới toàn bộ item B1 chỉ bằng Billing document, mỗi dòng FI của J1 gặp hai item. Tổng đóng góp của J1 từ 100 bị thành 200. Với left join giữ F4:

| Đại lượng | Đúng trước join | Join header → tất cả item sai |
|---|---:|---:|
| Số dòng kết quả | 5 | 7 |
| Số khóa FI phân biệt | 5 | 5 |
| Doanh thu công ty 1000 | 95 | 195 |
| Doanh thu công ty 2000 | 80 | 80 |
| Toàn phạm vi | 175 | 275 |

Nếu thêm inner join và làm mất F4, kết quả sai lại thành 260. Không sửa bằng `SUM(DISTINCT amount)`: hai dòng khác khóa cùng tiền vẫn là hai khoản hợp lệ, và phép distinct trên amount không thể phục hồi quan hệ bị sai.

**Cách đúng:** giữ fact tiền ở grain FI; dùng quan hệ item đã kiểm chứng cho đầu ra item-level. Một đầu ra chỉ giải thích header có thể nhóm riêng danh sách FI theo khóa header rồi trình bày quan hệ tới B1, không rải số tiền header lên từng hàng tiền.

### 5.4. Phiếu bàn giao hoàn chỉnh

```yaml
trace_contract:
  id: TRACE-REV-2026-11-R1
  data_context:
    source_system: SRC-P
    client: '100'
    posting_period: '2026-11'
    company_scope: ['1000', '2000']
    currency_role: company_code_currency
    currency: VND
    unit: million
    state: R1
  fact:
    object: posted_revenue_account_line_in_case
    key: [source_system, client, company, fiscal_year, fi_document, fi_item]
    signed_rule: debit_positive_credit_negative
    business_measure: negative_of_signed_for_revenue_accounts_only
    expected_rows: 5
    expected_distinct_keys: 5
    revenue_by_company: {'1000': 95, '2000': 80}
  relations:
    billing_item_mapping: verified_for_F1_F2_F3_F5_in_case
    manual_posting: F4_has_no_billing_source_by_design
    correction: B2_item_000010_adjusts_B1_item_000010_by_20
    join_guard: no_fact_duplication_or_loss
  acceptance:
    total_revenue: 175
    billing_backed_revenue: 160
    manual_revenue: 15
    item_level_evidence: L1_L2_L3_L5
    header_only_is_not_item_proof: true
    source_navigation: permitted_path_with_full_target_key
    permissions: separate_matrix_per_user
```

Trong hồ sơ triển khai, thay nhãn case bằng danh tính CDS/API, release, cột khóa và bằng chứng thật. Giá trị `verified` ở đây chỉ mô tả dữ kiện giả định của bài, không phải kết quả đã chạy trên SAP của người đọc.

**Ba phân tích thiết kế:**

1. **Tách tiền khỏi cạnh giải thích:** F3 tạo doanh thu −20; L4 chỉ giúp hiểu nguồn điều chỉnh, không tạo thêm tiền 100 từ invoice gốc.
2. **Tôn trọng khác grain:** FI và Billing không cùng loại dòng; có header link nhưng thiếu item link thì giữ kết luận ở header, không chia tiền theo item một cách ngầm định.
3. **Giữ nhánh không có Billing:** F4 nằm trong posted revenue nên vẫn thuộc 175. Chuyển nó thành “không khớp” bằng inner join làm sai phạm vi chỉ tiêu, không làm dữ liệu sạch hơn.

### 5.5. Ngoại lệ độc lập và kết quả mong đợi

Các nhánh sau bắt đầu độc lập từ R1, không cộng dồn chúng.

| Nhánh | Dữ kiện thay đổi | Kỳ vọng đúng | Điều không được làm |
|---|---|---|---|
| Chỉ có header mapping J1→B1 | Không có L1/L2 item-level | Đối chiếu J1 net 100 với B1 net 100; ghi item mapping chưa chứng minh | Gán F1/F2 theo số thứ tự item |
| Mất quyền mở B2 | Người thử vẫn được xem FI F3 | Giữ F3 trong số được cấp; kết luận link chưa xác minh bởi danh tính đó | Coi nguồn không tồn tại hoặc xin toàn quyền |
| Source Billing nạp sau FI | F3 đã có, B2 chưa tới kho | Revenue vẫn 175; đưa cạnh chờ vào danh sách đối soát có chủ sở hữu | Drop F3 để có tỷ lệ match 100% |
| Adjustment đến muộn | Dòng F6 công ty 1000, signed +5, posting 30/11, nhận 04/12 | R2 revenue 170, A = 90, B = 80; giữ R1 và lý do thay đổi | Ghi đè bằng chứng R1 hoặc gọi F6 là replay |
| Đảo J1 ở tháng 12 | Chứng từ đảo J1 có hai dòng REV signed +60/+40, đối ứng đầy đủ, posting tháng 12 và tham chiếu header/item theo nguồn | Tháng 11 vẫn 175; riêng phát sinh đảo tháng 12 tạo revenue −100; gộp hai tháng 75 trong nhánh | Xóa F1/F2 khỏi tháng 11 vì J1 bị đảo sau đó |
| Nhận lại F1 | Cùng khóa, phiên bản và nội dung | Tập hiện hành vẫn 5 dòng, revenue 175; log giao nhận có thể nhiều hơn | Append thêm 60, biến doanh thu thành 235 |

Một bản ghi mới khác khóa có thể trùng số tiền và ngày với bản cũ mà vẫn hợp lệ. Ngược lại, cùng khóa nhưng nội dung thay đổi phải được xử lý theo hợp đồng cập nhật nguồn, không tự gọi là trùng giao nhận.

## 6. Quyền đi theo đường tiêu thụ, không đi theo mũi tên sơ đồ

| Danh tính thử của case | Phạm vi được duyệt | Kết quả mong đợi | Ca chặn |
|---|---|---|---|
| U-A | FI công ty 1000 và nguồn liên quan trong nhiệm vụ | Revenue 95; F1–F4; truy nguồn đúng quyền | Không thấy F5/B3 hoặc total 175 nếu không được cấp |
| U-B | FI công ty 2000 | Revenue 80; F5 | Không mở B1/B2 theo URL của U-A |
| U-AB | Cả hai công ty, đủ quyền nguồn tương ứng | 95/80/175, năm khóa | Không suy quyền ghi từ quyền đọc |
| U-TOTAL | Chỉ aggregate hai công ty được duyệt | Revenue 175 | Không cung cấp raw key, danh sách hoặc tệp chứng từ |
| U-0 | Không có quyền đối với tập được bảo vệ | Không nhận chi tiết hay aggregate của tập này | Không hé 175/95/80 qua export, tooltip hoặc link trực tiếp |

Ma trận là yêu cầu nghiệm thu, không khẳng định SAP tự cung cấp những role tên như trên. Phải ánh xạ vào cơ chế của đúng edition/runtime và kiểm tra bằng người dùng đại diện.

Trong ABAP CDS tổng quát, không có kế thừa tự động mọi access control lên mọi view tiêu thụ. Đồng thời các framework và đường phân tích có quy tắc riêng. Vì vậy không lấy việc base CDS đã có DCL làm bằng chứng duy nhất cho custom view, query, API và ứng dụng đích; kiểm tra từng đường cần dùng mà không bỏ qua kiểm soát. [Access Control](https://help.sap.com/docs/abap-cloud/abap-data-models/cds-authorization-concept).

Khi source trả rỗng, ghi một trong các trạng thái có bằng chứng: thiếu quyền, không có bản ghi trong snapshot, không thuộc selection, liên kết chưa đủ khóa hoặc chưa phân loại. Rỗng không đồng nghĩa số tiền bằng 0 và cũng không tự chứng minh quan hệ sai.

## 7. Hồ sơ tối thiểu để người khác đọc lại được

Hồ sơ tốt phải chứa một đường truy vết có thể lặp lại, không chỉ có tên view và ảnh chụp chứng từ.

- **Danh tính nguồn:** hệ, client, edition/release, tên CDS và đường tiêu thụ đã được phép.
- **Định nghĩa grain:** cả source fact, target chứng từ và bridge quan hệ; nêu rõ các số item thuộc mô hình nào.
- **Mapping trường:** cột và điều kiện thật; giữ các điều kiện công ty, năm, ledger, loại nguồn, ngôn ngữ/hiệu lực khi cần.
- **Bằng chứng nghiệp vụ:** ai xác nhận quan hệ, loại quan hệ và phạm vi header/item; không dùng “do số tiền giống nhau” làm xác nhận.
- **Bằng chứng định lượng:** số dòng, distinct keys, đối tác 0/1/n, tổng có dấu, subtotal và dòng thiếu/dư.
- **Bằng chứng thời gian:** selection, thời điểm đọc, trạng thái batch/snapshot và version của mapping.
- **Bằng chứng quyền:** người thử và đường đi; dữ liệu được phép thấy và kết quả phải bị chặn.
- **Ngoại lệ:** missing key, header-only, source chưa tới, không có Billing theo thiết kế, quyền chưa đủ; người xử lý và điều kiện chấp nhận.

Không dùng extraction-enabled, released hoặc analytical như ba từ đồng nghĩa. Nếu hồ sơ sẽ được chuyển sang Datasphere/BW/4HANA, cần xác minh thêm hợp đồng trích xuất của chính source và connection; linkage đúng trong S/4HANA chưa tự chứng minh dữ liệu downstream đủ hoặc cập nhật đúng.

Một liên kết không còn tìm thấy sau nâng cấp cần được đối chiếu lại với tài liệu và metadata release mới. Không đổi tên association trong hồ sơ rồi coi hồi quy đã qua: bộ khóa, grain, rule và các ca quyền/số học cũng phải được kiểm chứng.

## 8. Lỗi thường gặp và cách sửa

| Cách làm sai hoặc biểu hiện | Hệ quả | Cách sửa có thể kiểm chứng |
|---|---|---|
| Ghép bằng số chứng từ trần | F1 và F5 bị lẫn vì cùng số FI/item | Dùng khóa source-qualified và ngữ cảnh công ty/năm/grain; kiểm cả hai dòng còn tồn tại |
| Coi FI item bằng Billing item | Gán sai sản phẩm hoặc khoản điều chỉnh | Chỉ dùng bridge cấp item được xác nhận; thiếu bridge thì công bố header-only |
| Cộng Billing header trên mỗi dòng FI | Invoice 100 thành 200 trên F1/F2 | Tách metric theo grain, aggregate ở lớp có chủ sở hữu; không cộng header lặp |
| Mở to-many rồi gọi đó là làm giàu vô hại | Năm fact thành bảy hàng và revenue 275 | Profile số đối tác, kiểm count/key/signed totals, sửa quan hệ hoặc tách đầu ra |
| Inner join loại dòng không có Billing | F4 nhập tay 15 biến mất, scope 175 bị thiếu | Giữ fact hợp lệ; phân loại quan hệ không áp dụng và nguồn chờ riêng |
| Theo credit memo về invoice rồi cộng cả hai | Cùng invoice được ghi nhận nhiều lần | Cạnh điều chỉnh là bằng chứng giải thích; tiền chỉ lấy một lần từ fact trong contract |
| So net hóa đơn với AR có thuế | Chênh 10 ở J1 bị gán nhầm là lỗi CDS | So cùng loại tiền/số đo: net 100, tax 10, AR 110; dùng cầu nối có định nghĩa |
| Không mở được nguồn thì coi nguồn thiếu | Sai chẩn đoán quyền thành dữ liệu lỗi | Phân loại theo danh tính/runtime; thử đúng quyền đã được cấp, không bỏ kiểm soát |
| Đổi cardinality thành to-one để tổng trở lại | Che quan hệ không duy nhất, có thể sai kết quả | Chứng minh unique bằng dữ liệu và scope; xử lý nguyên nhân thay vì sửa nhãn |
| Dùng mốc Billing mới với FI R1 cũ | Đối chiếu một phiên bản không tồn tại | Cố định snapshot hoặc trình bày cầu nối thời điểm và phạm vi ảnh hưởng |

## 9. Bài thực hành

### Bài 1. Phân biệt ba cấp chứng minh

Một CDS trả hai FI revenue item thuộc J10, signed lần lượt −70 và −30. Header J10 có tham chiếu B10. Billing B10 có hai item net 60 và 40, tổng net 100. Không có mapping cấp item trong bộ bằng chứng; cả hai phía cùng company/currency/snapshot, không có tax trong phép so net này.

Lập bảng ba kết luận: đã chứng minh gì, chưa chứng minh gì, cần thêm bằng chứng nào. Nêu có được gán FI −70 cho item 60 bằng vị trí hàng hay không; chỉ ra một phép đối chiếu hợp lệ ở cấp header.

### Bài 2. Số tổng đổi sau khi thêm thuộc tính

Fact REV có bốn dòng cùng VND: P1=+100, P2=−20, P3=+50, P4=+10 theo dấu doanh thu; P1/P2 thuộc A, P3/P4 thuộc B. Sau join, số đối tác tương ứng là 2/2/1/0. Phép left join giữ P4 một lần dưới nhãn thiếu thuộc tính.

Tính tổng gốc và tổng sau join, subtotal A/B, số dòng và distinct fact keys. Lập một bảng chẩn đoán để quyết định có nghiệm thu hay không. Đề xuất cách giữ grain và cách thể hiện P4 mà không tự bịa target.

### Bài 3. Quyền hay thiếu dữ liệu?

Tại snapshot T0, FI A có ba dòng doanh thu +60,+40,−10; B có một dòng +70. U-A chỉ được A. U-A thấy 90 trong báo cáo, nhưng không mở được Billing của dòng −10 do thiếu quyền nguồn đã được ghi nhận. QA-AB được cả hai scope và nguồn, xác nhận đúng quan hệ của bốn dòng.

Lập ma trận U-A, QA-AB, U-TOTAL (chỉ được aggregate A+B) và U-0 (không được tập dữ liệu). Nêu kết luận về dòng −10, số mong đợi và ít nhất hai phép thử âm tính. Không xem việc U-A bị từ chối mở nguồn là lý do xóa dòng khỏi 90.

### Bài 4. Chốt hồ sơ khi nhận lại và điều chỉnh sau công bố

Dùng R1 của case mẫu: A = 95, B = 80/tổng 175, năm khóa. Lượt E1 giao lại F1 cùng khóa/phiên bản/nội dung. Sau đó E2 có F6 công ty 1000, signed +5, posting 30/11, nhận 04/12; F6 có đúng khóa mới nhưng mới chỉ chứng minh được Billing header, chưa đủ item bridge.

Lập biên bản gồm trạng thái của E1/E2, số kiểm soát mong đợi, cách giữ bản R1 và hai đường kết luận FI versus item-source. Đề xuất ít nhất ba ca nghiệm thu có đầu vào/kết quả cụ thể và người cần xác nhận khoảng thiếu. Không giả định mọi hợp đồng bắt buộc chặn toàn bộ báo cáo chỉ vì một liên kết item chưa đầy đủ.

## 10. Câu hỏi tự kiểm tra

1. Vì sao cùng số tiền và khách hàng chưa chứng minh một FI item phát sinh từ một Billing item?
2. Một association khai báo to-one có đủ để kết luận dữ liệu chỉ có một đối tác không? Vì sao?
3. Khi chỉ có link header, có được tuyên bố đã truy nguồn được mọi item không?
4. Tại sao không cộng mọi dòng của một journal entry rồi so với doanh thu của riêng tài khoản REV?
5. Một người dùng thấy tổng hợp đúng nhưng không có quyền chứng từ phải được nghiệm thu thế nào?

## 11. Đáp án gợi ý

<details>
<summary>Mở đáp án và giải thích cho bốn bài thực hành</summary>

**Bài 1.**

| Loại kết luận | Kết quả |
|---|---|
| Đã chứng minh | Hai FI item thuộc J10; J10 liên quan B10 ở header; revenue 100 đối chiếu được net 100 trong cùng scope đã cho |
| Chưa chứng minh | Item FI 70/30 phân bổ vào item Billing 60/40 như thế nào; không suy một-một từ hai hàng mỗi bên |
| Bằng chứng tiếp theo | Quan hệ item chính thức hoặc mapping được chủ nguồn xác nhận; nếu có phân bổ thì phải có rule, version và kiểm tổng riêng |

Không gán theo vị trí. Phép so header 100 = 100 hợp lệ trong giả định, nhưng không đủ để khẳng định mỗi item bằng nhau. Chênh 70 với 60 chưa phải lỗi số học nếu chưa có quan hệ item.

**Bài 2.**

| Phạm vi | Gốc | Sau left join | Delta |
|---|---:|---:|---:|
| A | 80 | `100×2−20×2=160` | +80 |
| B | 60 | `50+10=60` | 0 |
| Tổng | 140 | 220 | +80 |
| Số dòng | 4 | 6 | +2 |
| Distinct fact keys | 4 | 4 | 0 |

Có hai source nhiều đối tác, một source một đối tác và một source 0 đối tác; P4 được left join giữ. Không nghiệm thu dù distinct keys còn 4. Làm rõ key/scope của dimension để chọn đúng đối tác nếu nghiệp vụ là to-one; nếu to-many hợp lệ thì tách quan hệ khỏi fact hoặc phân bổ theo rule được duyệt. P4 mang trạng thái thiếu target, không nhận tên đoán và không bị xóa.

**Bài 3.**

| Danh tính | Số được phép | Chi tiết và đường nguồn | Ca thử cần đạt |
|---|---:|---|---|
| U-A | 90 | Ba dòng A; Billing −10 bị từ chối theo quyền nguồn đã nêu | Không thấy B 70 hay total 160 qua đường không được cấp |
| QA-AB | 160, A = 90, B = 70 | Bốn dòng và nguồn trong quyền | Tập khóa và mapping đủ bốn dòng, không chỉ so 160 |
| U-TOTAL | 160 | Không có dòng hoặc chứng từ | Thử drill/export không lộ raw key, dòng hoặc link chi tiết |
| U-0 | Không được aggregate của tập này | Không chi tiết/nguồn | Gọi báo cáo, export và link trực tiếp không hé 90/70/160 |

Dòng −10 vẫn là FI hợp lệ đã được QA xác nhận, nên U-A vẫn có 90. Ghi giới hạn chứng minh nguồn bởi danh tính U-A; không biến từ chối quyền thành thiếu bản ghi. Hai ca âm tính tối thiểu là U-A cố mở B và U-TOTAL cố lấy raw detail, ngoài thử U-0.

**Bài 4.**

| Sự kiện/đầu ra | Quyết định và số kiểm soát |
|---|---|
| E1 cùng khóa/phiên bản/nội dung F1 | Nhận lại không thêm fact; hiện hành vẫn 5 khóa,95/80/175 |
| E2 là F6 mới | Không khử trùng vì trùng kỳ; khi nhận hợp lệ, sáu khóa; A = 90, B = 80/tổng 170, signed −170 |
| Bản đã công bố | Giữ R1=175, cutoff và selection; nếu cho phép cập nhật, phát hành R2=170 có giải thích −5 |
| Đối chiếu FI | Có thể xác minh sáu fact và số FI theo gate chỉ tiêu, với quyền và snapshot đúng |
| Truy nguồn item F6 | Chưa chứng minh; chỉ ghi header link đã kiểm tra, người phụ trách Billing/FI xác nhận item bridge hoặc rule |

Biên bản cần tách kết quả dữ liệu, quyền và mức chứng minh nguồn. Có thể nghiệm thu theo bảng sau, trong đó các số tiền đều là triệu VND theo đúng selection đã cho:

| Ca thử và đầu vào | Kết quả mong đợi | Bằng chứng và người xác nhận |
|---|---|---|
| T1 — Giao E1 hai lần, cùng khóa/phiên bản/nội dung F1 | Vẫn năm khóa hiện hành; A/B = 95/80, tổng 175; log giao nhận được phép có nhiều bản giao | So tập khóa và count trước/sau, log áp dụng; người vận hành luồng xác nhận replay không tạo fact mới |
| T2 — Áp dụng E2 hợp lệ rồi giao lại chính F6 | Sáu khóa; A/B = 90/80, tổng 170, signed −170; lần replay không tạo khóa thứ bảy | Tham chiếu độc lập từ sáu fact và trạng thái nạp hoàn tất; chủ chỉ tiêu xác nhận phép đổi dấu và người vận hành xác nhận tính đầy đủ |
| T3 — Mở nguồn F6 bằng danh tính có quyền trong R2 | Chỉ kết luận header link đã kiểm tra; item bridge vẫn là khoảng thiếu, không gán F6 vào một item bằng vị trí | Khóa header, kết quả mở nguồn và gap có chủ sở hữu; người phụ trách Billing/FI xác nhận giới hạn và điều kiện bổ sung bridge |
| T4 — U-A, U-TOTAL và U-0 chạy trên cùng R2 | U-A có 90, không lộ B 80 hay tổng 170 qua đường không được cấp; U-TOTAL chỉ có tổng 170; U-0 không nhận số/dòng thuộc tập được bảo vệ | Run theo từng danh tính, thử drill/export/link trực tiếp; người phụ trách phân quyền xác nhận kết quả theo ma trận đã duyệt |

Chủ chỉ tiêu quyết định có phát hành R2 hay không; nếu phát hành thì lưu R1 và R2 thành hai bản với cutoff, selection và lý do chênh −5 riêng. Nếu sản phẩm giao là báo cáo FI, có thể chấp nhận có điều kiện theo policy với gap nguồn hiển thị rõ; nếu hợp đồng bắt buộc mọi dòng phải có item lineage, đầu ra item-level chưa đạt. Không xóa F6 hoặc giả mạo bridge để vượt gate.

</details>

<details>
<summary>Mở đáp án cho năm câu hỏi tự kiểm tra</summary>

1. Các thuộc tính giống nhau không phải khóa quan hệ; có nhiều giao dịch độc lập trùng người mua, ngày và tiền. Cần kiểu nguồn, khóa và mapping nghiệp vụ được xác nhận.
2. Không. Khai báo là thông tin mô hình và có thể được optimizer sử dụng; phải chứng minh số đối tác theo dữ liệu/scope, không sửa to-one để che fanout.
3. Không. Header xác định phạm vi cha; item cần bằng chứng hoặc rule riêng. Nói đúng giới hạn giúp tránh gán sai sản phẩm và phân bổ.
4. Journal entry còn có đối ứng, thuế và tài khoản khác. Tổng toàn bút toán có thể 0, AR có thể 110, trong khi revenue 100; so cùng measure hoặc có cầu nối rõ.
5. Kiểm đúng scope aggregate và các đường phải bị chặn. Không buộc người chỉ có tổng phải cung cấp chứng từ, cũng không dùng tổng đúng để miễn kiểm soát quyền nguồn.

</details>

## 12. Checklist nghiệm thu hồ sơ liên kết CDS–chứng từ

- [ ] Đã ghi đúng edition/release, hệ nguồn/client, CDS và đường tiêu thụ được phép.
- [ ] Grain của source fact, target header/item và bridge quan hệ được tách rõ.
- [ ] Bộ khóa giữ đủ ngữ cảnh và định dạng; FI item không bị đồng nhất với Billing item.
- [ ] Tham chiếu có loại đối tượng, cấu trúc khóa và bằng chứng; không dùng text tự do để đoán.
- [ ] Điều kiện association, bộ lọc và số đối tác 0/1/n đã được xác minh trong scope.
- [ ] Trước/sau làm giàu vẫn đúng số fact, distinct keys và signed totals/subtotals mong đợi.
- [ ] Quan hệ đảo/điều chỉnh/bù trừ không bị cộng thêm như fact mới ngoài hợp đồng.
- [ ] Dòng không có Billing theo thiết kế và nguồn chưa tới được phân loại, không bị inner join xóa.
- [ ] Phép đối chiếu cùng loại tiền, dấu, thời gian và số đo; có cầu nối net/tax/AR nếu cần.
- [ ] Mốc dữ liệu, version mapping và chính sách điều chỉnh sau công bố cho phép tái lập kết quả.
- [ ] Người dùng được phép và không được phép đã được thử ở aggregate, detail, nguồn và export.
- [ ] Khoảng thiếu header-only/item mapping có chủ sở hữu và điều kiện chấp nhận, không được ghi thành đã xác minh.

## 13. Ghi nhớ

Đọc được quan hệ nghĩa là giải thích được **dòng nào, khóa nào, kiểu quan hệ nào, ở cấp nào và trong quyền/mốc nào**. Đường liên kết phải giữ nguyên ý nghĩa của tiền, không làm fact biến mất hay nhân lên; một số tổng khớp và một màn hình mở được vẫn chưa đủ để chứng minh truy nguồn chính xác.

## Tài liệu tham khảo

Các trang dưới đây là nguồn chính thức, đã kiểm tra tên và phạm vi. Khi triển khai, chọn lại đúng edition/release của hệ thống; không dùng metadata của một bản khác để cam kết association, field hay khả năng trích xuất trên tenant chưa kiểm chứng.

1. [SAP — Journal Entry, I_JournalEntry](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ee6ff9b281d8448f96b4fe6c89f2bdc8/bc3ccd578b90a856e10000000a44147b.html): tra phạm vi header kế toán, thuộc tính và điều kiện quyền của view.
2. [SAP — Journal Entry Item, I_JournalEntryItem](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ee6ff9b281d8448f96b4fe6c89f2bdc8/47dce95760521070e10000000a44147b.html): tra ngữ cảnh dòng Universal Journal; không đồng nhất với posting-view item.
3. [SAP — Accounting Document Item: Operational View](https://help.sap.com/docs/PRODUCT_ID/ee6ff9b281d8448f96b4fe6c89f2bdc8/f585d657f8a28a3de10000000a441470.html) và [Operational Journal Entry Item API](https://help.sap.com/docs/SAP_S4HANA_CLOUD/b978f98fc5884ff2aeb10c8fdeb8a43b/efabeff3bf8b4066ac03f0965d0a9327.html): tra operational/posting item và các thuộc tính tham chiếu được công bố cho từng giao diện.
4. [SAP — Billing Document](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c0c54048d35849128be8e872df5bea6d/116ddcc5a4f244a1a138c4a8146f8dc9.html) và [Billing Document Item](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c0c54048d35849128be8e872df5bea6d/2485c474abf344b8b25756b29ac18c1a.html): đối chiếu header/item, khóa và phạm vi loại chứng từ; đọc lưu ý về dữ liệu tạm trước khi lọc.
5. [SAP ABAP Keyword Documentation — CDS View Entity, cardinality](https://help.sap.com/docs/abap-cloud/abap-keywords/cds-ddl-cds-view-entity-cardinality) và [Path expression, cardinality](https://help.sap.com/docs/abap-cloud/abap-keywords/cds-ddl-cds-view-entity-path-expr-cardinality): tra hệ quả nhiều đối tác và giới hạn của khai báo cardinality trong đường truy cập.
6. [SAP ABAP Data Models — Access Control](https://help.sap.com/docs/abap-cloud/abap-data-models/cds-authorization-concept): tra phạm vi đánh giá quyền CDS và nguyên tắc không tự suy kế thừa quyền giữa các entity.
