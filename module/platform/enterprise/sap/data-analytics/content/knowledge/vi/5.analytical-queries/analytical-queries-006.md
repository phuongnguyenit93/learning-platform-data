# Xử lý chỉ tiêu không được cộng dồn qua mọi chiều

> Một ô tổng phải được tính theo ý nghĩa của chỉ tiêu tại đúng phạm vi, không mặc nhiên bằng tổng các ô đang nhìn thấy. Doanh thu phát sinh, số dư cuối ngày, tỷ lệ hoàn thành và số khách hàng duy nhất có thể dùng chung chiều công ty nhưng cần bốn hợp đồng tổng hợp khác nhau.

## Mục tiêu học tập

- Phân loại chỉ tiêu theo khả năng cộng qua từng chiều: tổ chức, thời gian, khách hàng, tiền tệ và phiên bản.
- Đặc tả grain, chiều tham chiếu, thứ tự xử lý và quy tắc dữ liệu thiếu của một chỉ tiêu bán cộng hoặc không cộng.
- Tính độc lập số dư cuối kỳ, bình quân, tỷ lệ và distinct count tại cấp chi tiết lẫn tổng để kiểm chứng analytical query.
- Phân biệt yêu cầu nghiệp vụ với cấu hình exception aggregation được hỗ trợ bởi đúng phiên bản, mô hình và đường tiêu thụ SAP.
- Thiết kế ca nghiệm thu phát hiện tổng sai dù các dòng đúng, hoặc tổng đúng nhưng dữ liệu nền và phạm vi quyền sai.

## 1. Khả năng cộng là quan hệ giữa chỉ tiêu và chiều

Một cột mang kiểu số chưa đủ để trở thành measure được phép `SUM` ở mọi nơi. Cần trả lời: **một giá trị đo cái gì, tại thời điểm nào, của đối tượng nào và có giao nhau với giá trị khác không?**

Ví dụ, số dư phải thu 100 triệu VND ngày 29/11 và 110 triệu ngày 30/11 là hai trạng thái của một phạm vi công nợ. Cộng thành 210 không trả lời câu hỏi “còn phải thu bao nhiêu cuối tháng”. Ngược lại, hai dòng doanh thu posted độc lập trong cùng hợp đồng có thể được cộng thành phát sinh của kỳ.

Một chỉ tiêu có thể cộng theo công ty nhưng không theo ngày. “Không cộng” không có nghĩa là cấm tạo total; nghĩa là total phải được **tính lại bằng quy tắc phù hợp** hoặc được đánh dấu không áp dụng/chưa đủ bằng chứng.

| Loại chỉ tiêu | Qua công ty không giao nhau | Qua thời gian | Total cần làm gì? |
|---|---|---|---|
| Doanh thu posted trong kỳ | Có thể SUM sau kiểm dấu, ledger, currency và phạm vi | Có thể cộng các khoảng rời nhau, không chồng | Tổng các posting đủ điều kiện |
| Phải thu cuối ngày | Có thể SUM cùng ngày chốt, currency và ngữ nghĩa | Không SUM các snapshot | Lấy trạng thái tại ngày chốt đã chọn, rồi tổng đúng scope |
| Phải thu bình quân ngày | Cộng được bình quân của các phạm vi khi cùng lịch, mẫu và trọng số | Không cộng các bình quân kỳ | Tính từ các trạng thái và trọng số đã chốt |
| Actual / plan | Không cộng các tỷ lệ công ty | Không cộng tỷ lệ các tháng | Tổng numerator và denominator phù hợp, rồi chia |
| Khách hàng duy nhất có giao dịch | Không SUM nếu một khách có ở nhiều công ty | Không SUM nếu một khách có ở nhiều ngày/kỳ | Hợp tập danh tính đủ miền, rồi đếm |
| Đơn giá hoặc tỷ giá | Không SUM chỉ vì cùng kiểu số | Không SUM các quan sát | Chọn giá theo điều kiện hoặc tính bình quân có trọng số được duyệt |

Các điều kiện ở bảng là hợp đồng nghiệp vụ, không phải cam kết hệ thống SAP bất kỳ đã được cấu hình như vậy. Một measure có `SUM` mặc định vẫn cần được kiểm chứng theo mọi chiều mà người dùng có thể bỏ khỏi drilldown.

## 2. Phân biệt bán cộng, không cộng và không có nghĩa tại total

### 2.1. Chỉ tiêu bán cộng theo thời gian

Số dư, tồn kho và headcount tại một thời điểm thường cộng được qua các tập đối tượng không giao nhau, nhưng không được cộng qua các lần chụp của chính đối tượng đó.

Hợp đồng “cuối kỳ” cần nêu rõ:

1. Ngày hoặc thời điểm chốt, múi giờ, lịch tài chính và phiên bản dữ liệu.
2. Đối tượng chi tiết phải giữ trước khi chọn trạng thái: tài khoản, công ty, sản phẩm, kho hoặc các khóa thích hợp.
3. Trạng thái tại ngày chốt có được lưu trực tiếp hay phải tính từ đầu kỳ và phát sinh.
4. Dữ liệu thiếu tại ngày chốt được xử lý ra sao; có cho phép mang số gần nhất trước đó sang hay không.
5. Phạm vi tiền tệ và tổ chức của phép cộng sau khi đã chọn trạng thái.

`LAST` không có nghĩa là “số lớn nhất”. Cũng không có nghĩa là hàng cuối tệp, bản ghi nhận sau cùng hay giá trị mang dấu thời gian nạp lớn nhất. Cần chỉ định chiều thời gian và xác minh thứ tự của đúng member/level trong runtime.

### 2.2. Tỷ lệ cần giữ các thành phần có thể tổng hợp

Một tỷ lệ hoàn thành plan nên giữ được actual và plan theo grain phù hợp. Với hợp đồng `SUM(actual) / SUM(plan)`, total được tính lại từ hai thành phần; không cộng hay lấy trung bình đơn giản các tỷ lệ con.

Không phải mọi tỷ lệ đều dùng công thức này. Tỷ lệ trung bình theo nhân viên, tỷ trọng theo vùng hoặc chỉ số chuẩn hóa có thể có trọng số khác. Người xác nhận nghiệp vụ phải chốt đối tượng và trọng số, không để công cụ tự quyết bằng một nút “Average”.

Đặc biệt, plan công ty–tháng không được lặp theo số dòng chứng từ actual. Phải kiểm chứng hai tập ở grain thích hợp trước khi kết hợp.

### 2.3. Distinct count phải đếm lại tập đối tượng

Số khách duy nhất toàn doanh nghiệp là số phần tử của hợp các tập khách được chọn. Nếu C02 mua hàng ở cả A và B, cộng count của A và B sẽ đếm C02 hai lần.

Danh tính cần đủ miền: nguồn, client hoặc định danh Business Partner đã được quản trị. Hai mã `000123` ở hai hệ thống chưa được chứng minh là cùng một khách. Ngược lại, hai mã địa phương đã được hợp nhất có thể là một khách theo định nghĩa toàn doanh nghiệp. Không tự bỏ tiền tố nguồn để làm count nhỏ đi.

Cũng cần chốt tiêu chí có giao dịch: có ít nhất một posting đủ điều kiện, có doanh thu dương hay còn số dư khác 0 là ba định nghĩa khác nhau. Dùng cột số ròng để suy ra sự tồn tại có thể loại mất khách chỉ có credit memo hoặc giao dịch bù trừ.

### 2.4. Có ô tổng phải để không áp dụng hoặc chưa hoàn chỉnh

Tỷ giá của hai cặp tiền khác nhau không có một tổng số có ý nghĩa. Số dư của nhiều currency chưa quy đổi cũng không được biến thành một amount chung. Tỷ lệ với denominator bằng 0 phải theo chính sách được duyệt; không tự trả 0% để làm báo cáo trông sạch.

“Chưa nhận đủ snapshot B ngày chốt” khác với “B có snapshot số 0”. Việc format cả hai thành dấu gạch có thể che lỗi hoàn chỉnh dữ liệu. Hồ sơ kiểm chứng cần giữ trạng thái, count và phạm vi thiếu, dù giao diện hiển thị giống nhau.

## 3. Grain tham chiếu và thứ tự xử lý là một phần của định nghĩa

### 3.1. Một phép Average có thể trả nhiều kết quả hợp lý khác nhau

Xét dữ liệu số dư giả định, cùng triệu VND và cùng phạm vi:

| Công ty | Ngày 29/11 | Ngày 30/11 |
|---|---:|---:|
| A | 100 | 110 |
| B | 80 | 70 |
| Tổng cùng ngày | 180 | 180 |

Bình quân hai ngày toàn scope là `(180 + 180) / 2 = 180`. Bình quân từng công ty rồi cộng cũng là `105 + 75 = 180`, **vì hai công ty cùng đủ hai quan sát có trọng số bằng nhau**.

Nếu B thiếu ngày 30, hai cách xử lý không còn tự tương đương:

- Bình quân theo các quan sát sẵn có của từng công ty: A = 105; B = 80; cộng = 185.
- Cộng hàng đã có theo ngày rồi lấy bình quân: ngày 29 = 180; ngày 30 chỉ có A = 110; bình quân = 145.
- Theo hợp đồng yêu cầu đủ hai công ty mỗi ngày: **chưa được công bố bình quân hoàn chỉnh**.

185 và 145 không phải hai phương án sửa lỗi được chọn tùy thích. Chúng đang trả hai câu hỏi khác, đều không chứng minh hợp đồng đủ dữ liệu. Nếu chấp nhận một ước tính, phải ghi riêng phương pháp, phạm vi thiếu và người phê duyệt.

### 3.2. Đặc tả pipeline thay vì chỉ ghi “LAST”

Một pipeline khái niệm cho phải thu cuối kỳ:

```text
1. Chọn source/client, ledger, currency role, version và phạm vi quyền.
2. Xác nhận tập đối tượng và ngày chốt của hợp đồng.
3. Tại grain đối tượng × ngày, xác nhận đúng một trạng thái có hiệu lực.
4. Kiểm tra các đối tượng/ngày bắt buộc đã đủ; tách thiếu, null và zero.
5. Chọn trạng thái tại ngày chốt hoặc áp chính sách as-of đã được duyệt.
6. Tổng các đối tượng không giao nhau trong cùng ngữ cảnh đo.
7. Tại từng total/drill, kiểm lại kết quả và phạm vi được phép tiết lộ.
```

Pipeline là yêu cầu cần chứng minh, không phải bản mô tả thứ tự SQL mà mọi analytical engine thực thi. Nếu mô hình exception aggregation thực tế không tái hiện được hợp đồng, cần đổi thiết kế hoặc chặn phạm vi sử dụng, không đổi expected để vừa màn hình.

Chọn last riêng từng công ty có thể trộn ngày A=30/11 với B=29/11. Chọn last sau tổng theo ngày có thể làm B biến mất ở ngày cuối. Cả hai cần kiểm completeness và chính sách ngày chốt, không chỉ kiểm nhãn aggregation.

### 3.3. Đưa yêu cầu vào đúng lớp SAP và đúng consumer

Trong ABAP CDS analytical query, tài liệu SAP mô tả exception aggregation theo các chiều tham chiếu và các bước có thứ tự. Standard aggregation được thực hiện với grain trung gian còn giữ các chiều tham chiếu; với formula measure, phép tính diễn ra tại grain thích hợp trước các bước exception tiếp theo. Vì vậy, tên behavior và danh sách chiều/bước đều là bằng chứng cần lưu.

Không sao chép một annotation của provider vào query hoặc ngược lại. `Aggregation.exception` và `AnalyticsDetails.exceptionAggregationSteps` có phạm vi khác nhau trong tài liệu SAP; ký pháp, giá trị hỗ trợ và loại entity còn phụ thuộc phiên bản. Một tài liệu RAP/OData analytical table cũng không tự xác lập khả năng của ABAP analytical engine đang dùng.

Trong SAP Analytics Cloud, mô hình hỗ trợ có thể cấu hình exception aggregation cùng chiều tham chiếu, chẳng hạn `LAST` theo Date cho một measure tồn tại theo thời gian. Với công thức, thứ tự xử lý và các chiều exception cần được kiểm chứng. Không suy rằng tùy chọn trong SAC import model cũng được áp y hệt lên mọi live connection.

Trong BW/4HANA hoặc analytical model ở kho, xem cấu hình measure, reference characteristic và calculation time tương ứng. Qua nhiều lớp, không để query đã tính đúng total rồi story lại SUM các subtotal không cộng được. Cũng không mặc nhiên giả định mọi thuộc tính aggregation của nguồn được truyền sang đích.

## 4. Hồ sơ chỉ tiêu phải chỉ ra hành vi khi bỏ một chiều

Một hồ sơ tối thiểu nên có cả bảng hành vi, không chỉ một công thức:

| Trường cần chốt | Ví dụ yêu cầu cho phải thu cuối ngày |
|---|---|
| Mã và câu hỏi | AR-END: phải thu còn lại tại cuối ngày được chọn |
| Nguồn chuẩn | Tập snapshot công nợ đã được xác nhận hoặc cầu nối nguồn tương đương |
| Grain lưu | Source/client × company × đối tượng công nợ × ngày × currency × version |
| Cộng theo | Đối tượng/công ty không giao nhau, cùng ngày/currency/nghĩa |
| Không cộng theo | SnapshotDate, version, currency chưa quy đổi |
| Chiều tham chiếu | SnapshotDate và grain đối tượng cần bảo toàn trước khi chọn ngày |
| Ngày chốt | 30/11/2026 theo lịch và múi giờ đã chốt |
| Dữ liệu thiếu | Không công bố toàn scope như đã hoàn chỉnh nếu B thiếu ngày chốt |
| Carry-forward | Chỉ dùng nếu có chính sách as-of và ghi ngày thực tế/độ cũ |
| bỏ Date khỏi drill | Vẫn trả ngày chốt đã chọn, không trả SUM mọi ngày |
| Đường tiêu thụ | Query, provider, version và consumer được xác minh cụ thể |
| Bằng chứng | Selection, run ID, trạng thái nguồn, tập khóa/count, subtotal và quyền |

Có thể viết test “thêm Date vào drill rồi bỏ Date” để quan sát việc tính lại total. Tuy nhiên, không dùng tổng các ô chi tiết làm expected cho một measure không cộng; expected được tính độc lập từ hợp đồng.

```mermaid
flowchart TD
    A["Chốt câu hỏi và đơn vị đo"] --> B["Định danh grain và tập khóa nguồn"]
    B --> C["Liệt kê mọi chiều có thể bỏ khỏi drill"]
    C --> D{"Chỉ tiêu có được SUM qua chiều này?"}
    D -->|Có| E["Kiểm tập rời nhau và cùng ngữ cảnh"]
    D -->|Không| F["Chốt last, average, union hoặc formula"]
    F --> G["Chốt chiều tham chiếu và thứ tự tính"]
    E --> H["Xác nhận completeness, null và zero"]
    G --> H
    H --> I{"Đủ dữ kiện và capability?"}
    I -->|Không| J["Chặn công bố hoặc ghi giới hạn có duyệt"]
    I -->|Có| K["Tính expected độc lập theo scope"]
    K --> L["Chạy leaf, subtotal và grand total"]
    L --> M["Thử thời gian, drill và danh tính khác"]
    M --> N["Lưu bằng chứng và biên bản chấp nhận"]
```

## 5. Sản phẩm mẫu: bốn loại chỉ tiêu trên cùng báo cáo

### 5.1. Bối cảnh và các nguồn không được trộn grain

Doanh nghiệp giả định cần xem doanh thu posted tháng 11/2026, tỷ lệ actual/plan, phải thu cuối ngày 30/11 và khách hàng duy nhất có posting đủ điều kiện. Hai công ty A/B dùng chung miền Business Partner và cùng triệu VND. Mọi số trong case là dữ liệu học tập, không phải kết quả đã chạy trên một tenant SAP.

Nguồn REV-R1 có sáu dòng doanh thu. Khóa rút gọn dưới đây đại diện cho tuple nguồn/client/company/năm/chứng từ/dòng; khi triển khai phải giữ đủ tuple thật. `RevenueContribution` đã được đổi dấu đúng một lần từ signed FI và chỉ gồm ledger/phạm vi tài khoản đã chốt.

| Khóa | Công ty | Khách cùng miền | Loại sự kiện | RevenueContribution |
|---|---|---|---|---:|
| J1 | A | C01 | Hóa đơn posted | +120 |
| J2 | A | C01 | Đảo J1, cùng kỳ | −120 |
| J3 | A | C01 | Hóa đơn thay thế posted | +100 |
| J4 | A | C02 | Credit memo posted | −10 |
| J5 | B | C02 | Hóa đơn posted | +60 |
| J6 | B | C03 | Credit memo posted | −10 |

Nguồn PLAN-R1 có grain công ty × tháng × version budget đã duyệt: A=100, B=200. Không có dòng plan theo từng J1–J6.

Nguồn AR-R1 là snapshot độc lập. Phải thu không được suy bằng cách lấy doanh thu trong bảng REV, vì còn đầu kỳ, thanh toán và các đối tượng khác.

| SnapshotDate | Công ty | AR cuối ngày | Currency | Tình trạng |
|---|---|---:|---|---|
| 29/11/2026 | A | 100 | VND | Hoàn chỉnh theo scope |
| 29/11/2026 | B | 80 | VND | Hoàn chỉnh theo scope |
| 30/11/2026 | A | 110 | VND | Hoàn chỉnh theo scope |
| 30/11/2026 | B | 70 | VND | Hoàn chỉnh theo scope |

### 5.2. Bảng kết quả kỳ vọng hoàn chỉnh

| Measure / scope | A | B | A+B | Quy tắc grand total |
|---|---:|---:|---:|---|
| Revenue tháng 11 | 90 | 50 | 140 | SUM sáu posting hợp lệ |
| Budget tháng 11 | 100 | 200 | 300 | Một giá trị mỗi company–tháng–version |
| Actual / budget | 90% | 25% | 46,6667% | `140/300×100`, không trung bình 90% và 25% |
| AR cuối 30/11 | 110 | 70 | 180 | Chọn đúng 30/11, rồi SUM hai công ty |
| AR bình quân 29–30/11 | 105 | 75 | 180 | Hai ngày đủ dữ liệu và cùng trọng số 1/2 |
| Khách duy nhất có posting | 2 | 2 | 3 | `A={C01,C02}`, `B={C02,C03}`, hợp có 3 khách |

Trong case này, phải thu cuối kỳ là `110 + 70 = 180`. AR cuối kỳ và AR bình quân cùng bằng 180 **một cách tình cờ**. Điều đó không biến hai measure thành cùng một chỉ tiêu: A/B cuối kỳ là 110/70, còn A/B bình quân là 105/75.

Doanh thu A=`120−120+100−10=90`; B=`60−10=50`. Hai tỷ lệ con có trung bình `(90+25)/2=57,5%`, khác 46,6667%. Nếu plan A lặp theo bốn dòng actual và plan B theo hai dòng, denominator sai=`4×100+2×200=800`, tỷ lệ sai=`140/800=17,5%`.

Phải thu SUM mọi snapshot=`100+80+110+70=360`. MAX riêng từng công ty=`110+80=190`. Cả hai sai câu hỏi cuối 30/11, dù các số đầu vào đều đúng. Việc chỉ thử grand total 180 cũng không phân biệt được cuối kỳ với bình quân; phải thử subtotal A/B.

Khách C02 có credit memo tại A vẫn được tính theo định nghĩa “có posting đủ điều kiện”. Nếu đổi thành “khách có revenue dương”, đó là một measure khác cần tên và expected khác. Không sửa bộ lọc để ép count toàn scope thành tổng count công ty.

### 5.3. Hồ sơ bàn giao của case

```yaml
contract_id: NONADDITIVE-R1
scope:
  companies: [A, B]
  period: '2026-11'
  currency: VND
  amount_scale: million
  revenue_source: REV-R1
  budget_source: PLAN-R1
  ar_source: AR-R1
  snapshot_date: '2026-11-30'
measures:
  REV:
    rule: sum_qualified_posting_contributions
    expected: {A: 90, B: 50, TOTAL: 140}
  ACHIEVEMENT:
    rule: sum_actual_divided_by_sum_plan
    components: [REV, BUDGET]
    expected_total_percent: 46.6666666667
    zero_denominator: not_applicable_with_explicit_status
  AR_END:
    rule: complete_common_date_then_sum_disjoint_scope
    reference_dimension: SnapshotDate
    expected: {A: 110, B: 70, TOTAL: 180}
    missing_snapshot: incomplete_no_unqualified_total
  AR_AVG_2D:
    rule: complete_daily_scope_then_equal_weight_mean
    dates: ['2026-11-29', '2026-11-30']
    expected: {A: 105, B: 75, TOTAL: 180}
  CUSTOMER_DISTINCT:
    rule: cardinality_of_union_of_qualified_identity_sets
    identity_domain: shared_business_partner_domain
    expected: {A: 2, B: 2, TOTAL: 3}
implementation_status: expected_contract_not_verified_tenant_configuration
```

Hồ sơ phải bổ sung query/provider/version, giá trị biến hữu hiệu, người chạy, run ID và mốc đọc từng nguồn khi thực thi thật. YAML không phải cấu hình CDS hoặc SAC có thể import trực tiếp.

### 5.4. Ba quyết định thiết kế

1. **Giữ numerator và denominator có danh tính riêng.** REV và budget có grain khác nhau. Tính total từ 140 và 300 tránh cả bình quân tỷ lệ sai lẫn fanout plan. Lưu cả hai thành phần giúp người kiểm giải thích 46,6667%.
2. **Tách thời gian snapshot khỏi thời gian phát sinh.** AR-END giữ ngày 30/11; REV dùng cả kỳ tháng 11. AR-AVG có hai ngày và trọng số riêng. Không để một date filter chung âm thầm đổi cả ba câu hỏi.
3. **Đếm lại danh tính tại total.** Giữ miền Business Partner và tập đóng góp cho distinct count; không dùng count 2 của A cộng count 2 của B. Total 3 có bằng chứng C02 giao nhau và có ca thử quyền riêng.

### 5.5. Ngoại lệ độc lập: thiếu snapshot, đổi kỳ và posting muộn

Các nhánh sau bắt đầu độc lập từ baseline, không cộng dồn lên nhau:

| Nhánh | Dữ kiện thay đổi | Expected và quyết định |
|---|---|---|
| MISS-DATE | AR-R1 chưa nhận dòng B ngày 30/11 | Không công bố AR-END 180 như đã xác minh đủ; A = 110 là phần đã có, B thiếu khác 0 |
| APPROVED-ASOF | Nghiệp vụ cho phép dùng B ngày 29/11 thay ngày 30, có bằng chứng không có snapshot mới | Tổng as-of là 110+80=190, phải gắn ngày/độ cũ của B; không gọi là snapshot chung 30/11 |
| ZERO | B có snapshot 30/11 số 0 và đã kiểm đủ | AR-END A+B=110; đây không phải nhánh MISS-DATE |
| LATE-REV | J7 của A posted 30/11, contribution −5, đến sau cutoff REV-R1 | REV-R2 A = 85/B = 50/total 135; tỷ lệ mới 45%; giữ REV-R1 và biên bản điều chỉnh |
| JOIN | Text join làm mỗi J1–J6 lặp hai lần | 12 dòng nhưng 6 khóa; REV 280, chưa được dùng sửa công thức tỷ lệ để bù |
| NETZERO | Đích mất cả J1/J2 | REV vẫn 140 và distinct vẫn 3; FAIL tập khóa 6 so 4 dù các tổng chính có thể khớp |
| NEXT-PERIOD | Tháng 12 có actual A = 110/B = 70, plan A = 100/B = 100 | Ratio tháng 12=90%; gộp hai tháng=`(140+180)/(300+200)=64%`, không trung bình tỷ lệ tháng |

Nếu công nợ cuối 30/11 thực sự thay đổi sau correction, phải có source/version mới của AR. Không tự đổi AR-R1 từ thay đổi của REV-R2.

### 5.6. Nghiệm thu theo người dùng và cấp tổng

Ma trận dưới đây là yêu cầu quyền đã giả định được duyệt. Cấu hình SAP thực tế vẫn phải được ánh xạ và thử; quyền ở nguồn không tự chứng minh mọi mô hình đích đã được bảo vệ.

| Người dùng | Scope | REV / budget / ratio | AR-END | Distinct khách |
|---|---|---|---:|---:|
| U-A | Chỉ A | 90 / 100 / 90% | 110 | 2 |
| U-B | Chỉ B | 50 / 200 / 25% | 70 | 2 |
| U-AB | A+B | 140 / 300 / 46,6667% | 180 | 3 |
| U-0 | Không có dữ liệu của tập bảo vệ | Không lộ các thành phần hoặc total qua đường được kiểm | Không lộ 180/110/70 | Không lộ tập hoặc count ngoài quyền |

Không lấy export của admin làm expected trực tiếp cho U-A. Tập tham chiếu của U-A phải giới hạn đúng A trước khi tính tất cả các measure. Cũng không cộng kết quả distinct của U-A và U-B để tạo kết quả của U-AB.

## 6. Chọn cấu hình và giới hạn đường tiêu thụ có thể chứng minh

Phiếu triển khai cần tách ba tầng:

- **Yêu cầu:** measure nào bán cộng/không cộng qua chiều nào, reference grain và expected.
- **Khả năng sản phẩm:** đúng loại CDS query/provider, edition/release, app tạo query, model/connection và behavior được hỗ trợ.
- **Bằng chứng thực thi:** definition hiện hành và kết quả của từng run/drill dưới danh tính thực tế.

Trong Custom Analytical Queries hoặc công cụ tương ứng được tenant hỗ trợ, kiểm tra khả năng biểu đạt calculation/exception aggregation tại đúng release. Nếu UI không cho chọn một behavior hay reference dimension cần thiết, không ghi “đã cấu hình” và không dùng tính toán Excel thủ công để giả kết quả query đã đạt. Có thể đề xuất một mô hình hoặc query khác, nhưng phải giới hạn phạm vi được chấp nhận.

Với CDS do đội phát triển được phép xây dựng, yêu cầu họ cung cấp definition, thứ tự exception steps và dimension references của đúng artifact; sau đó chạy bộ nghiệm thu. Bài này không cung cấp snippet annotation dùng chung mọi release vì nhầm lớp/runtime có thể cho một query hoạt động nhưng trả sai total.

Nếu dữ liệu đã bị rút gọn thành count khách theo company–tháng, có thể không còn đủ thông tin để tính distinct toàn doanh nghiệp hoặc qua nhiều tháng. Đặt lại aggregation từ SUM thành một hàm khác không khôi phục được danh tính đã mất. Cần giữ/đưa thêm grain danh tính phù hợp, hoặc giới hạn báo cáo ở cấp mà count có bằng chứng.

Tương tự, một feed chỉ có bình quân từng nhóm mà không có count/trọng số không đủ cho bình quân toàn scope. Một snapshot cuối tháng không đủ để dựng bình quân từng ngày của tháng. Đó là giới hạn dữ liệu, không chỉ là lỗi trình bày.

## 7. Bộ kiểm chứng phải chủ động thay drill, khoảng thời gian và scope

Bắt đầu bằng một bộ nhỏ tính tay được, sau đó mở rộng dưới tải đại diện; không đánh đổi tính đúng bằng một tùy chọn chạy nhanh hơn chưa được kiểm.

| Ca | Thao tác / đầu vào | Expected theo baseline | Bằng chứng giữ lại |
|---|---|---|---|
| NA-01 | REV theo A/B rồi grand total | 90/50/140; sáu khóa | Tập posting, subtotal và query output |
| NA-02 | Bỏ Company khỏi ratio | 46,6667%, components 140/300 | Các component không bị nhân hoặc bỏ |
| NA-03 | AR theo Date rồi bỏ Date với key date 30/11 | A = 110/B = 70/total 180 | Ngày hữu hiệu, count snapshot và definition |
| NA-04 | Đổi measure AR-END sang AR-AVG | A = 105/B = 75/total 180 | Subtotal khác dù grand total bằng nhau |
| NA-05 | Khách theo Company rồi bỏ Company | 2/2 nhưng total 3 | Tập A/B, hợp và miền danh tính |
| NA-06 | Bỏ cả J1/J2 trong bản target thử | FAIL completeness dù REV 140 | Anti-join tuple nguồn–đích |
| NA-07 | Bỏ B ngày 30 trong snapshot thử | Chặn total hoàn chỉnh | Manifest phạm vi/ngày thiếu; không đổi thành 0 |
| NA-08 | U-A chạy và thử drill/export | Chỉ scope A,90%/110/2 | Tham chiếu dưới U-A và ca không lộ B |
| NA-09 | Chọn thêm tháng 12 ở nhánh đã cho | Ratio hai tháng 64% | Components 320/500 và phạm vi hai kỳ |
| NA-10 | So query và story qua đường tiêu thụ đã chọn | Các measure cùng hợp đồng khớp | Definition nguồn/đích, selection và run ID hai phía |

Trạng thái “PASS expected tính tay” khác “PASS trên tenant”. Nếu chưa có quyền hoặc hệ thống kiểm thử, giữ cột observed là chưa chạy. Không điền expected vào observed để đóng biên bản.

Khi chênh lệch xuất hiện, kiểm lần lượt: selection/danh tính → tập khóa/completeness → grain/multiplicity → phép đo và đơn vị → reference dimensions/step order → công thức total → lớp hiển thị. Không sửa dữ liệu nguồn hoặc cấp thêm quyền chỉ để hai total nhìn giống nhau.

## 8. Lỗi thường gặp và cách sửa

| Cách sai / biểu hiện | Hệ quả cụ thể | Cách sửa có thể kiểm chứng |
|---|---|---|
| SUM snapshot qua Date | AR 360 thay vì cuối kỳ 180 | Chốt ngày và completeness, rồi kiểm A = 110/B = 70 |
| Dùng MAX thay LAST | Chọn B = 80 ở 29/11 thay B = 70 tại 30/11, total 190 | Dùng nghĩa thời gian và đúng reference dimension; thêm ca giá trị giảm |
| Chọn last từng đối tượng không kiểm ngày | Trộn A = 30/11 với B = 29/11 | Gắn as-of và chính sách độ cũ; chặn nếu yêu cầu cùng ngày |
| Bình quân các tỷ lệ công ty | 57,5% thay 46,6667% | Tính lại từ actual 140/plan 300; giữ hai component |
| Join plan vào dòng actual | Denominator 800, ratio 17,5% | Tổng hợp về grain tương thích hoặc tách measure trước tính |
| SUM distinct count | Toàn scope thành 4 thay 3 | Giữ đủ danh tính và đếm hợp tập ở đúng scope |
| Đếm khách bằng revenue ròng>0 khi hợp đồng là có posting | A mất C02 có credit memo; total có thể vẫn 3 | Chốt tiêu chí tồn tại, kiểm tập danh tính và dấu |
| Coi missing/null là 0 | Chấp nhận total thiếu B ngày chốt | Giữ trạng thái completeness và ca zero riêng |
| AVG trên dữ liệu thưa không chốt mẫu | 185 hoặc 145 được trình bày như bình quân đầy đủ | Chốt lịch/trọng số/chính sách missing trước tính |
| SUM tỷ lệ hoặc bình quân các tháng khác denominator | Total thời gian không đúng 64% | Cộng numerator/denominator trên các khoảng rời nhau rồi tính |
| Cho rằng total đúng là đủ | Mất cặp đảo vẫn 140; AR-END/AVG cùng 180 | So khóa, subtotal và ca phân biệt có giá trị tăng/giảm |
| Áp tùy chọn từ một model lên mọi consumer | Query đúng nhưng story/import total khác | Kiểm đúng model/connection/release và thử lại từng đường tiêu thụ |

## 9. Bài thực hành

### Bài 1. Chọn ngày cuối và xử lý snapshot thiếu

Hai kho W1/W2, cùng sản phẩm và EA, có tồn cuối ngày: W1 ngày 1=30, ngày 2=20; W2 ngày 1=10, ngày 2=15. Hợp đồng yêu cầu tồn cuối ngày 2 của cả hai kho, không cho carry-forward.

Lập bảng expected theo kho/toàn scope cho tồn cuối ngày 2 và bình quân hai ngày đủ dữ liệu. Tính kết quả SUM tất cả snapshot và SUM MAX theo kho để chứng minh chúng không thay được cuối kỳ. Sau đó xét độc lập trường hợp W2 thiếu ngày 2: ghi phần đã biết, điều chưa được công bố và bằng chứng cần lấy.

### Bài 2. Tỷ lệ không cộng và denominator bằng 0

Tháng M, công ty X actual 80/plan 100; Y actual 120/plan 300. Cả hai cùng currency/scale, plan một hàng công ty–tháng. Hãy tính tỷ lệ X/Y/total, trung bình tỷ lệ sai và chỉ ra hai số nguồn cần xuất cùng total. Ở nhánh độc lập, Y có actual 120/plan 0; chính sách của bài là trả không áp dụng khi denominator 0 ở một ô, nhưng total được tính từ các component theo scope đã chốt.

Nêu expected nhánh đó theo Y và X+Y; giải thích vì sao không lấy trung bình tỷ lệ con. Đề xuất hai ca nghiệm thu phát hiện plan bị nhân theo số dòng actual.

### Bài 3. Khách duy nhất qua công ty và tháng

Trong cùng miền danh tính, tháng M: X={K1,K2},Y={K2,K3}. Tháng M+1: X={K1,K4},Y={K3,K4}. Một nguồn target chỉ lưu bốn count công ty–tháng là 2/2/2/2, không còn ID khách.

Lập bảng distinct theo từng tháng/toàn hai tháng, cả theo công ty và X+Y. So với SUM count. Nêu dữ liệu hoặc giới hạn sử dụng cần có khi target chỉ còn bốn count; đừng bịa lại ID từ total.

### Bài 4. Tổng bằng nhau nhưng measure và quyền khác nhau

Ngày D1, số dư A = 100/B = 80; ngày D2, A = 110/B = 70. Cả hai ngày hoàn chỉnh, cùng VND. Query Q quảng cáo “cuối D2”; hiển thị A = 105/B = 75/total 180. Query R hiển thị A = 110/B = 70/total 180. U-A chỉ được A nhưng nhận grand total 180 ở cả hai query.

Viết biên bản chấp nhận/từ chối tách riêng ngữ nghĩa, số liệu và quyền. Đưa ít nhất ba ca kiểm tra có input/expected để bảo vệ quyết định. Cho biết còn cần bằng chứng definition và observed nào trước khi xác nhận đã sửa.

## 10. Câu hỏi tự kiểm tra

1. Một số dư có thể cộng theo công ty nhưng không theo Date vì sao? Điều kiện nào vẫn phải kiểm khi cộng công ty?
2. Tại sao đổi một measure thành LAST chưa giải quyết được snapshot thiếu ở một đối tượng?
3. Vì sao total tỷ lệ không nhất thiết là trung bình tỷ lệ con? Khi nào cần biết trọng số thay vì chỉ biết tỷ lệ?
4. Đếm distinct toàn doanh nghiệp từ hai count công ty có thể không làm được khi nào? Tên/mã khách cùng hình thức đã đủ chưa?
5. Vì sao nên thử cả subtotal và total khi AR-END và AR-AVG có cùng total 180? Quyền có thể làm expected thay đổi thế nào?

## 11. Đáp án gợi ý

<details>
<summary>Đối chiếu bốn bài thực hành</summary>

**Bài 1.** Expected khi đủ dữ liệu:

| Chỉ tiêu | W1 | W2 | Toàn scope |
|---|---:|---:|---:|
| Cuối ngày 2 | 20 | 15 | 35 EA |
| Bình quân hai ngày | 25 | 12,5 | 37,5 EA |
| SUM mọi snapshot | 50 | 25 | 75 EA, không phải tồn cuối |
| MAX theo kho rồi SUM | 30 | 15 | 45 EA, không phải 35 |

Ngày 1 tổng 40, ngày 2 tổng 35, bình quân 37,5. Khi thiếu W2 ngày 2, W1=20 là phần đã biết; W2 chưa biết, không tự là 0 hoặc 10. Không công bố total 35 hay 30 như tồn cuối ngày 2 đã đủ. Cần manifest đúng scope và bản snapshot W2 ngày 2 cùng thời điểm/version hoặc quyết định đổi hợp đồng; hợp đồng hiện tại không cho carry-forward.

**Bài 2.** Baseline X=`80/100=80%`,Y=`120/300=40%`; total=`200/400=50%`. Trung bình đơn giản là 60%, sai hợp đồng; phải xuất numerator 200 và denominator 400 cùng selection/scale/version. Nhánh Y plan 0: ô Y không áp dụng, vì denominator 0. Total vẫn được tính ở scope X+Y từ actual 200/plan 100, bằng 200% theo chính sách bài; không lấy trung bình 80% với một số 0% tự chế.

Hai ca thử:

| Ca | Input | Expected |
|---|---|---|
| Phân rã actual | Tách actual X = 80 thành hai posting 30+50, plan X vẫn một hàng 100 | X vẫn 80%; denominator X = 100, total 400 ở baseline |
| Nhận lại đúng posting | Lượt giao lại cùng khóa/nội dung của X, không có sự kiện mới | Actual hiện hành không tăng; plan không lặp; tỷ lệ và tập khóa giữ đúng |

Một log các lần giao nhận có thể tăng hàng, nhưng tập actual hiện hành dùng tính tỷ lệ không được append giao lại. Không dùng `SUM(DISTINCT plan_amount)` để sửa fanout vì hai công ty có thể có plan bằng nhau hợp lệ.

**Bài 3.** Bảng đếm lại từ tập ID:

| Khoảng | X | Y | X+Y | SUM count con sai ở đâu? |
|---|---:|---:|---:|---|
| M | 2 | 2 | 3 | K2 ở cả X/Y,2+2 thành 4 |
| M+1 | 2 | 2 | 3 | K4 ở cả X/Y,2+2 thành 4 |
| M và M+1 | 3:K1/K2/K4 | 3:K2/K3/K4 | 4:K1/K2/K3/K4 | Tổng bốn count 8; cộng hai count tháng 3+3 cũng thành 6 |

Target chỉ có 2/2/2/2 không chứng minh được giao nhau. Cần giữ ID đủ miền và tập thành viên có thể hợp/đếm trong phạm vi được phép, hoặc một thiết kế distinct aggregation phù hợp có thể kiểm chứng. Nếu chưa có, chỉ chấp nhận bốn ô company–tháng mà nguồn chứng minh được; chặn total cross-company/cross-time. Không suy ID hay giao tập từ bốn count.

**Bài 4.** Biên bản phải kết luận theo từng cổng, không dùng total 180 làm bằng chứng thay cho ngữ nghĩa và quyền:

| Đối tượng / cổng | Observed từ đề | Expected / quyết định |
|---|---|---|
| Q — ngữ nghĩa và số liệu cuối D2 | A = 105/B = 75/total 180 | Không đạt: phải là A = 110/B = 70/total 180. Total khớp không bù được subtotal sai |
| R — số liệu cuối D2 trong scope A+B | A = 110/B = 70/total 180 | Đạt fixture số học này; chưa đủ để chấp nhận definition, các nhánh biên và quyền |
| Q và R — quyền U-A | Người chỉ được A vẫn nhận total 180 | Không đạt ở cả hai; expected cuối D2 của U-A là 110. Chưa duyệt R toàn bộ trước khi sửa và thử lại quyền; Q bị từ chối cả về số liệu lẫn quyền |

Các subtotal của Q trùng với bình quân hai ngày `(100+110)/2 = 105` và `(80+70)/2 = 75`. Đây là dấu hiệu để kiểm tra thứ tự tính và behavior, **không đủ để kết luận implementation thực sự đang dùng AVG** khi chưa xem definition và bằng chứng chạy. Không mở rộng quyền U-A để làm cho total 180 trở thành hợp lệ; phải sửa phạm vi tính/hiển thị theo hợp đồng đã cho.

| Cổng | Input / thao tác | Expected / bằng chứng |
|---|---|---|
| Ngữ nghĩa | Q/R, key date D2, đủ A/B | A = 110/B = 70/total 180; definition dùng đúng referenceDate/ngày chốt, không bình quân |
| Ca phân biệt | Thêm Date vào drill, so D1/D2 rồi bỏ Date | D1 A = 100/B = 80; D2 A = 110/B = 70; bỏ Date vẫn cuối D2 chứ không SUM 360 |
| Quyền | U-A chạy tổng, chi tiết, drill/export trong phạm vi kiểm | Chỉ A = 110, không lộ B = 70 hay total 180; lưu tham chiếu và actual output dưới U-A |
| Hoàn chỉnh | Bản thử bỏ B tại D2 | Trạng thái chưa hoàn chỉnh; không tự mang B = 80 từ D1 sang |

Đội model/query cung cấp artifact/release, behavior, reference dimension và thứ tự tính. Người kiểm lưu actual selection/run ID/source snapshot/version và kết quả observed từng cổng. Trước khi chạy lại chỉ ghi dự kiến sửa, không ghi PASS từ expected. Chủ chỉ tiêu xác nhận nghĩa cuối kỳ và người quản trị quyền xác nhận phạm vi quyền; họ không xác nhận thay kết quả chưa thực thi.

</details>

<details>
<summary>Đối chiếu năm câu hỏi tự kiểm tra</summary>

1. Số dư là trạng thái tại một thời điểm, không phải phát sinh của từng ngày. Có thể cộng các công ty nếu đối tượng không chồng, cùng ngày, currency, ngữ nghĩa và version và đủ dữ liệu; không cộng snapshot của chính đối tượng qua thời gian.
2. LAST chỉ chọn theo quy tắc/reference đã cấu hình. Nếu đối tượng thiếu ngày chốt, nó có thể bị loại hoặc lấy ngày cũ tùy thiết kế; cả hai chưa chứng minh hợp đồng đủ snapshot cùng ngày.
3. Tỷ lệ tổng phụ thuộc các component/trọng số. Với actual/plan, denominator khác nhau làm bình quân tỷ lệ con sai. Nếu chỉ có tỷ lệ mà không có denominator hoặc trọng số đúng, có thể không tính lại total được.
4. Khi tập khách có giao nhau mà không còn ID/tập thành viên, count con không đủ suy count hợp. Cần miền danh tính và chính sách đồng nhất mã; cùng tên hoặc cùng chuỗi mã không chứng minh cùng khách.
5. Total bằng nhau có thể che nhầm phép đo, như A = 105/B = 75 so A = 110/B = 70. Subtotal giúp phân biệt, còn expected theo U-A phải tính lại từ scope A; không lấy total admin ngoài quyền làm chuẩn cho người dùng hẹp.

</details>

## 12. Checklist nghiệm thu chỉ tiêu không cộng qua mọi chiều

- [ ] Câu hỏi, đơn vị, currency role, khoảng phát sinh hoặc ngày snapshot đã được ghi rõ.
- [ ] Grain, khóa, version và tập đối tượng cần bảo toàn trước aggregation có bằng chứng.
- [ ] Có ma trận chỉ tiêu × chiều nêu nơi SUM hợp lệ và nơi cần quy tắc khác.
- [ ] Reference dimensions và thứ tự calculation/exception aggregation của đúng artifact/runtime được lưu.
- [ ] Khả năng biểu đạt hợp đồng ở đúng edition/release/model/connection đã được xác minh.
- [ ] Cuối kỳ có ca giá trị giảm để phân biệt LAST với MAX và ca thiếu snapshot riêng với zero.
- [ ] Bình quân có lịch, mẫu, trọng số và chính sách missing được xác nhận; không dùng AVG mơ hồ.
- [ ] Tỷ lệ giữ đủ numerator/denominator; total được tính lại, không SUM/AVG tỷ lệ con.
- [ ] Distinct count giữ miền danh tính, định nghĩa có giao dịch và ca giao nhau giữa nhóm/kỳ.
- [ ] Không có fanout khi ghép actual với plan/snapshot hoặc khi thêm text/dimension.
- [ ] Đã thử leaf/subtotal/grand total, thay drill/thời gian và danh tính; giữ cả count/tập khóa dù total đúng.
- [ ] Biên bản tách expected khỏi observed, scope đã đạt khỏi phần chưa đủ; có người xác nhận và phiên bản sau điều chỉnh.

## 13. Ghi nhớ

Không hỏi “measure này có SUM không?” một cách độc lập. Hãy hỏi **được cộng qua chiều nào, tại grain nào, sau bước nào và với dữ liệu/quyền nào**. Khi total cần last, average, union hoặc tính lại công thức, cấu hình phải chứng minh đúng hợp đồng đó; một con số đẹp không thay được bằng chứng.

## Tài liệu tham khảo

Các liên kết sau là tài liệu SAP chính thức đã kiểm tra tên/trang. Chọn đúng product, release và runtime trước khi áp dụng. Dữ liệu, quyền, chính sách ngày chốt và quy tắc missing của case là giả định học tập, không phải mặc định chung của SAP.

1. [SAP ABAP Cloud — (Formula) Exception Aggregation](https://help.sap.com/docs/ABAP_Cloud/abap-analytics/9c8fa069ca1f49a6bbba82aa16ea45b5.html?locale=en-US&state=PRODUCTION&version=s4_hana): chiều tham chiếu và thứ tự standard aggregation, formula, các bước exception trong analytical engine.
2. [SAP ABAP Keyword Documentation — AnalyticsDetails.exceptionAggregationSteps.exceptionAggregationBehavior](https://help.sap.com/docs/abap-cloud/abap-keyword/analyticsdetails-exceptionaggregationsteps-exceptionaggregationbehavior): khai báo behavior theo exception steps và ví dụ measure không cộng qua thời gian; kiểm hỗ trợ cụ thể của đối tượng đang dùng.
3. [SAP ABAP Platform — Aggregation Annotations](https://help.sap.com/docs/ABAP_PLATFORM_NEW/cc0c305d2fab47bd808adcad3ca7ee9d/5e5d319bd1a74552b99a36dfc739f74d.html?locale=en-US&state=PRODUCTION&version=202110.002): phạm vi annotation provider và phân biệt với exception steps trong analytical query; không sao chép nguyên cấu hình sang runtime khác.
4. [SAP Analytics Cloud — About Dimensions and Measures](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/60ecbe219c894261bbf205892e3913d0.html?locale=en-US&state=PRODUCTION&version=release): aggregation, exception dimension và ví dụ LAST theo Date; kiểm đúng loại model/connection, null/no data và khả năng hỗ trợ.
5. [SAP Analytics Cloud — Aggregations in Formulas](https://help.sap.com/docs/PRODUCT_ID/00f68c2e08b941f081002fd3691d86a7/ce7b148eeac942f6ad1d076d73d1e6fd.html?locale=en-US&state=PRODUCTION&version=release): thứ tự aggregation/formula và vai trò của các chiều exception trong xử lý công thức.
6. [SAP Support Content — Simple CDS Query with Exception Aggregation AVG](https://help.sap.com/docs/SUPPORT_CONTENT/abapcdsaq/3361383073.html): ví dụ analytical query tính AVG với reference field; không suy AVG luôn có cùng mẫu/trọng số với nghiệp vụ.
7. [SAP BW/4HANA — Calculating Commutative Formulas After Aggregation](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/836daf4fc84940e386464ab19493cd4a.html): tài liệu phiên bản 2023 SPS09 về tối ưu thứ tự tính cho công thức phù hợp; không dùng để khẳng định phép tính bất kỳ hoán đổi được với SUM.
