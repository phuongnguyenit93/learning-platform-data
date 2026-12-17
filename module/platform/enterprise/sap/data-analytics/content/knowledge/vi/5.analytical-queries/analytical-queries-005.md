# Kiểm tra số đo tính toán ở cấp dòng và cấp tổng

> Trọng tâm bài học là chứng minh một số đo tính toán vẫn có đúng nghĩa khi chuyển từ dòng chi tiết lên công ty, kỳ và tổng toàn phạm vi. Nguyên tắc cốt lõi là đối chiếu cả toán hạng, cấp tính và quy tắc tổng hợp: tổng của các tỷ lệ thường không phải tỷ lệ của tổng, còn một công thức đúng ở một ô chưa chứng minh đúng ở mọi mức drilldown.

## Mục tiêu học tập

- Phân biệt dòng dữ liệu nguồn, dòng kết quả truy vấn và ô tổng, xác định công thức được tính ở cấp nào.
- Tính độc lập doanh thu, chi phí, chênh lệch, tỷ suất và đơn giá ở cấp chứng từ, công ty và toàn phạm vi.
- Thiết kế phép thử bắt được lỗi tính sau tổng hợp, tính trước tổng hợp hoặc cộng lại các tỷ lệ không đúng hợp đồng.
- Đặc tả cấp tham chiếu cho số đếm có điều kiện và kiểm chứng exception aggregation trong đúng query/runtime được hỗ trợ.
- Xử lý mẫu số bằng không, dữ liệu thiếu, tiền tệ, làm tròn và phạm vi quyền mà không che sai lệch bằng số 0.

## 1. Phân biệt dòng nguồn, dòng query, ô tổng và dòng xuất

Một bảng hiển thị ba dòng không có nghĩa truy vấn chỉ đọc ba bản ghi. Trước khi kết luận công thức sai, phải biết mỗi hàng đang đại diện cho điều gì.

| Cấp | Ví dụ trong phân tích SAP | Bằng chứng cần có |
|---|---|---|
| Dòng nguồn hoặc fact đã chuẩn hóa | Một dòng hóa đơn được gắn doanh thu và chi phí theo hợp đồng đã kiểm | Khóa đầy đủ, nguồn từng toán hạng, grain và dấu |
| Dòng kết quả query | Công ty × kỳ × tiền tệ; hoặc công ty × chứng từ khi drill thêm | Các chiều đang nhóm, bộ lọc, quyền, giá trị toán hạng đã tổng hợp |
| Subtotal hoặc grand total | Hai công ty cùng kỳ và cùng tiền tệ | Cách tính lại công thức hoặc tổng hợp kết quả theo ngữ nghĩa đã duyệt |
| Dòng xuất hoặc dòng tính tại frontend | Dòng detail, subtotal, grand total hoặc phép tính cục bộ | Loại hàng, phạm vi xuất và nơi công thức thực thi |

“Cấp dòng” trong yêu cầu cần được viết thành một cấp cụ thể. “Tính biên lợi nhuận cho từng dòng” có thể chỉ biên của dòng hóa đơn, hoặc biên của từng dòng công ty đang hiển thị. Hai yêu cầu này có thể tạo cùng giao diện nhưng khác phép tính.

Ví dụ: một công ty có hai dòng bán hàng, doanh thu 90 và 10, chi phí 81 và 0. Biên của hai dòng lần lượt là 10% và 100%; biên công ty là `(100 − 81) / 100 = 19%`, không phải 55% trung bình hai dòng. Cần chốt con số nào trả lời câu hỏi nghiệp vụ.

Sản phẩm bàn giao không chỉ là biểu thức. Phải có **hồ sơ số đo**, một bộ dữ kiện có sức phân biệt và bảng expected cho từng cấp cần hỗ trợ. Các số liệu trong bài là dữ liệu học tập giả định, không phải kết quả đã chạy trên một tenant SAP.

## 2. Chọn thứ tự tính theo nghĩa chỉ tiêu

### 2.1. Một số biểu thức có thể cộng, một số không thể

Gọi `R` là doanh thu thuần, `C` là chi phí được quy thuộc và `Q` là lượng thuần cùng đơn vị. Giả sử dữ liệu cùng phạm vi, cùng tiền tệ và không bị nhân dòng.

| Số đo | Hợp đồng ở một ô kết quả | Cách tính tổng hợp đúng trong hợp đồng này |
|---|---|---|
| Chênh lệch tiền `P` | `R − C` | `SUM(R) − SUM(C)`; bằng `SUM(R − C)` khi cùng tập dòng |
| Biên chênh lệch `M` | `(R − C) / R × 100` | Tính lại từ doanh thu và chi phí của ô tổng |
| Đơn giá thuần `U` | `R / Q` | Tính lại từ tổng doanh thu và tổng lượng cùng đơn vị |
| Số hóa đơn có biên dưới ngưỡng | Đánh giá điều kiện sau khi gom đủ dòng của từng hóa đơn | Đếm một lần ở cấp hóa đơn, sau đó cộng các cờ phù hợp |
| Tỷ trọng công ty trong tập được duyệt | Doanh thu công ty chia tổng của đúng tập tham chiếu | Phải định nghĩa mẫu số, filter và quyền; không tự lấy toàn doanh nghiệp |

Tính cộng được của `R − C` không cho phép nối một bảng chi phí công ty–kỳ vào từng dòng doanh thu. Khi `C` khác grain với `R`, `SUM(R − C)` có thể lặp chi phí. Phải đưa toán hạng về grain tương thích trước, hoặc định nghĩa phép phân bổ có kiểm soát.

Cũng không gọi `P` là lợi nhuận kế toán đầy đủ nếu nó chỉ trừ một loại chi phí. Nhãn trong bài là **chênh lệch sau chi phí được quy thuộc**. Phạm vi chi phí khác thì phải đổi định nghĩa và baseline.

### 2.2. Công thức query khác biểu thức ở lớp dữ liệu

Theo tài liệu **Calculated Measures** của ABAP Analytics, số đo dùng `@Aggregation.default: #FORMULA` lấy các toán hạng đã tổng hợp rồi mới tính biểu thức. Đây là ngữ nghĩa của mô hình được tài liệu mô tả, không phải lời khẳng định rằng mọi phép nhân hoặc chia viết trong mọi CDS đều chạy sau tổng hợp. [Tài liệu SAP](https://help.sap.com/viewer/67127c83ae1a4917b6b65ec222416894/sap_cross_product_abap/en-US/57b9b2d9f8d249748460069fc2feff51.html).

Một biểu thức xử lý trên từng bản ghi ở provider và một formula trong analytical query có thể cùng mang nhãn “Margin” nhưng khác cấp tính. Tương tự, một calculated measure tại SAC hoặc phép tính cục bộ trong công cụ tiêu thụ là một lớp khác; không suy cấu hình của nó từ annotation ở nguồn.

Cần ghi rõ bốn thông tin:

1. Công thức nằm ở provider, analytical query, model đích hay frontend.
2. Toán hạng là base measure, restricted measure hay một formula khác.
3. Aggregation mặc định, các chiều tham chiếu và bước exception aggregation nếu có.
4. Consumer thực tế đang chạy, phiên bản và bằng chứng kết quả; preview bảng không thay thế runtime phân tích.

### 2.3. Kiểm chứng bằng nhiều layout, không sửa total cho đẹp

Với tỷ suất của tổng, khi thêm hoặc bớt chiều drilldown mà giữ nguyên tập fact, giá trị ở grand total phải được tái tính từ cùng tổng `R` và `C`. Các phần trăm chi tiết có thể thay đổi vì grain thay đổi, nhưng không được cộng chúng để ép thành total.

Nếu consumer có lựa chọn tính lại hoặc hiển thị total theo một cách khác, lưu lựa chọn đó trong hồ sơ. Đừng chỉ kiểm màn hình đang mở rồi mặc định mọi đường xuất đều có cùng hành vi. Tổng ẩn trên giao diện vẫn là một kết quả phải được nghiệm thu khi được yêu cầu.

## 3. Ghi hồ sơ số đo trước khi nhập công thức

Một đặc tả đủ dùng có thể viết ngắn như sau. Đây là hợp đồng logic, không phải cú pháp có thể dán nguyên vào mọi trình tạo query.

```yaml
measure_contract:
  id: MARGIN_AFTER_ATTRIBUTED_COST_V1
  business_label: Bien chenh lech sau chi phi duoc quy thuoc
  numerator: NET_REVENUE_MINUS_ATTRIBUTED_COST
  denominator: NET_REVENUE
  scale: 100
  display_unit: percent
  calculation_level: current_query_cell_after_operand_aggregation
  total_rule: recompute_from_total_operands
  row_grain_of_fixture: billing_document_item
  currency: VND
  quantity_unit: EA
  scope: posted_documents_of_period_2026_11_in_ledger_0L
  reversal_policy: retain_signed_movements_in_selected_period
  zero_denominator: not_applicable_with_reason
  missing_operand: incomplete_not_zero
  reference_precision: unrounded_decimal
  display_decimals: 2
  owner: business_metric_owner
  implementation_owner: analytical_query_owner
  acceptance_state: expected_only_not_tenant_verified
```

`zero_denominator` và `missing_operand` là chính sách nghiệp vụ, không phải tên tùy chọn có sẵn của SAP. Nhóm triển khai phải ánh xạ sang chức năng thực tế hoặc đầu ra kiểm soát bổ sung. Nếu môi trường không biểu diễn được chính sách đã chốt, ghi nhận khoảng thiếu thay vì âm thầm đổi chính sách.

Đối với chỉ tiêu `U = R / Q`, đơn vị là triệu VND/EA nếu `R` đang tính theo triệu VND và `Q` theo EA. Nếu consumer thể hiện đơn vị khác, phải trace cả hệ số scale. Với `M`, ghi rõ số 33,33 mang nghĩa 33,33%, không phải 0,3333% hoặc 3.333,33%.

Đối với số đếm hóa đơn dưới ngưỡng, cần một hồ sơ riêng: khóa hóa đơn đầy đủ, phạm vi loại chứng từ, cấp đánh giá điều kiện, ngưỡng, xử lý denominator và cách đếm sau khi đánh giá. Không dùng hồ sơ tỷ suất của tổng để ngầm xác định số đếm này.

## 4. Quy trình kiểm từ toán hạng tới grand total

### 4.1. Đi theo cùng một tập dữ liệu

```mermaid
flowchart TD
    A["Chot chi tieu, scope va nguoi thu"] --> B["Lay fact va toan hang co khoa"]
    B --> C["Doi chieu grain, dau, currency va unit"]
    C --> D["Tinh expected cap dong"]
    D --> E["Tong hop toan hang theo cong ty"]
    E --> F["Tinh lai formula tai moi o"]
    F --> G["Doi chieu grand total doc lap"]
    G --> H["Doi layout va kiem exception grain"]
    H --> I["Thu zero, missing, replay va quyen"]
    I --> J["Luu bang chung va ket luan co pham vi"]
    C --> K["Chan nghiem thu khi grain hoac don vi sai"]
    I --> K
```

Không giải thích tỷ suất khi bản thân doanh thu và chi phí chưa khớp. Một số 27,93% đúng do cả numerator lẫn denominator cùng bị nhân hai lần vẫn không chứng minh dữ liệu đúng.

### 4.2. Bộ chạy tối thiểu

| Run | Layout | Điều phải kiểm |
|---|---|---|
| D1 | Đúng khóa dòng fact, `R`, `C`, `Q`, `P`, `M` | Cả dòng âm, cặp đảo và dòng có quantity khác nhau |
| D2 | Công ty × currency × unit | Subtotal `R/C/Q`, tính lại `P/M/U` |
| D3 | Chỉ tổng cùng currency/unit | Formula của tổng, không phải tổng hoặc trung bình formula con |
| D4 | Thêm chứng từ rồi ẩn chứng từ | Total bất biến nếu scope không đổi; số đếm có điều kiện theo đúng cấp |
| D5 | Một tài khoản chỉ được công ty A | Cả numerator và denominator chỉ theo scope được phép |
| D6 | Consumer/export thực tế được giao | Không cộng detail và total; giữ giá trị chưa làm tròn để giải thích sai biệt |

Lưu selection, actual parameter values, người chạy, mốc dữ liệu, danh tính query/provider, trạng thái thực thi và công thức hữu hiệu. Một variant giữ được bộ lọc không bảo đảm nguồn không thay đổi giữa hai lần chạy.

## 5. Sản phẩm mẫu: biên ở dòng đúng nhưng total sai

### 5.1. Bối cảnh, nguồn và dữ kiện

Nhóm quản trị muốn xem doanh thu, chi phí được quy thuộc, chênh lệch và biên chênh lệch theo công ty cho kỳ 11/2026. Bộ dữ kiện `CALC-R0` đã được giả định chốt về nghiệp vụ; hai công ty dùng VND, lượng là EA. Mốc đọc nguồn của R0 được giữ riêng với ngày hạch toán.

Fact học tập ở grain **dòng hóa đơn**, không phải một dòng sổ cái có sẵn đồng thời cột doanh thu và chi phí. Khi triển khai thật, doanh thu và chi phí có thể đến từ các dòng hạch toán hoặc nguồn khác nhau; mapping/quy thuộc từng toán hạng phải có bằng chứng, không nối chỉ bằng số hóa đơn rồi mặc định một-một.

Khóa đầy đủ của mỗi fact gồm hệ nguồn `S4-T`, client `100`, công ty, năm tài chính `2026`, số chứng từ Billing, item và ledger `0L` theo hợp đồng này. Ký hiệu L1–L8 chỉ để trình bày, không thay tuple khóa. Dấu doanh thu và chi phí đã được chuẩn hóa theo hướng tăng/giảm nghiệp vụ; không áp phép đảo dấu này cho mọi tài khoản SAP.

| Khóa mẫu | Công ty | Billing / item | Loại | R: triệu VND | C: triệu VND | Q: EA | P = R−C |
|---|---|---|---|---:|---:|---:|---:|
| L1 | A | BA01 / 10 | Hóa đơn | 120 | 84 | 10 | 36 |
| L2 | A | BA01 / 20 | Hóa đơn | 80 | 48 | 20 | 32 |
| L3 | A | BA02 / 10 | Credit memo | −20 | −12 | −5 | −8 |
| L4 | A | BA03 / 10 | Hóa đơn | 50 | 35 | 5 | 15 |
| L5 | A | BA04 / 10 | Đảo BA03 | −50 | −35 | −5 | −15 |
| L6 | B | BB01 / 10 | Hóa đơn | 90 | 81 | 30 | 9 |
| L7 | B | BB02 / 10 | Hóa đơn | 30 | 12 | 2 | 18 |
| L8 | B | BB03 / 10 | Credit memo | −10 | −4 | −1 | −6 |
| **Tổng** | **A+B** | **8 dòng, 7 hóa đơn/chứng từ Billing** | | **290** | **209** | **56** | **81** |

Các dòng đều thuộc scope đã chọn. L4/L5 cùng net 0 nhưng phải giữ trong tập khóa và kiểm chứng vì chúng giải thích diễn biến nghiệp vụ. Đơn vị EA ở đây là đơn vị chung đã được chốt cho fixture; không cộng tự do mọi sản phẩm hoặc mọi đơn vị thực tế.

### 5.2. Expected tại dòng

| Khóa | P: triệu VND | M = P/R ×100 | U = R/Q: triệu VND/EA |
|---|---:|---:|---:|
| L1 | 36 | 30% | 12 |
| L2 | 32 | 40% | 4 |
| L3 | −8 | 40% | 4 |
| L4 | 15 | 30% | 10 |
| L5 | −15 | 30% | 10 |
| L6 | 9 | 10% | 3 |
| L7 | 18 | 60% | 15 |
| L8 | −6 | 60% | 10 |

Tỷ suất 40% của L3 không có nghĩa credit memo tạo thêm kết quả kinh doanh tốt. Nó là phép chia hai giá trị âm trong hợp đồng dấu. Khi phân tích hiệu quả của nhóm hóa đơn bán mới, cần restricted scope riêng; không thay dấu âm bằng trị tuyệt đối để làm bảng dễ nhìn.

### 5.3. Expected tại công ty và total

```text
A: R = 120 + 80 - 20 + 50 - 50 = 180
   C = 84 + 48 - 12 + 35 - 35 = 120
   Q = 10 + 20 - 5 + 5 - 5 = 25
   P = 180 - 120 = 60
   M = 60 / 180 * 100 = 33.333333... %

B: R = 90 + 30 - 10 = 110
   C = 81 + 12 - 4 = 89
   Q = 30 + 2 - 1 = 31
   P = 110 - 89 = 21
   M = 21 / 110 * 100 = 19.090909... %

Total: R = 290; C = 209; Q = 56; P = 81
       M = 81 / 290 * 100 = 27.931034... %
       U = 290 / 56 = 5.178571... trieu VND/EA
```

| Mức | Dòng / khóa nguồn | R | C | Q | P | M hiển thị 2 chữ số | U hiển thị 4 chữ số |
|---|---|---:|---:|---:|---:|---:|---:|
| A | 5 / 5 | 180 | 120 | 25 | 60 | 33,33% | 7,2000 |
| B | 3 / 3 | 110 | 89 | 31 | 21 | 19,09% | 3,5484 |
| Toàn scope | 8 / 8 | 290 | 209 | 56 | 81 | 27,93% | 5,1786 |

Sai lầm dễ nhìn thấy:

- Cộng tỷ suất tám dòng: `30 +40 +40 +30 +30 +10 +60 +60 = 300%`.
- Trung bình không trọng số tám dòng: `300/8 = 37,5%`.
- Trung bình tỷ suất hai công ty: `(33,333333... +19,090909...)/2 = 26,212121...%`.
- Cả ba đều khác tỷ suất của tổng `27,931034...%`; không chọn một cách vì nó gần số mong muốn.

Trong fixture này, `SUM(P)` và `SUM(R)−SUM(C)` cùng bằng 81. Sự trùng này đúng vì hai toán hạng có cùng grain, cùng tập dòng và phép trừ tuyến tính. Với số đo tỷ suất, total phải tính lại; với chi phí khác grain, ngay cả total chênh lệch cũng cần xét lại điều kiện.

### 5.4. Phiếu kết quả hoàn chỉnh để bàn giao

| Thuộc tính | Nội dung chốt cho CALC-R0 |
|---|---|
| Sản phẩm | Query hiển thị R, C, Q, P, M, U theo công ty và total; bảng detail kiểm chứng riêng |
| Ngữ nghĩa | Chênh lệch sau chi phí được quy thuộc, không khẳng định lợi nhuận kế toán đầy đủ |
| Scope | S4-T/client100, kỳ11/2026, ledger0L, posted, A+B, VND và EA, mốc R0 |
| Formula P | R−C trên toán hạng cùng grain; cộng được trong fixture |
| Formula M | (R−C)/R×100, tính lại tại ô kết quả và total |
| Formula U | R/Q, cùng đơn vị, tính lại từ tổng toán hạng |
| Expected dữ liệu | 8 khóa, A5/B3; giữ L4/L5 dù net 0 |
| Expected kết quả | A180/120/60 và 33,33%; B110/89/21 và 19,09%; total290/209/81 và 27,93% |
| Trạng thái | Expected độc lập; chỉ nghiệm thu tenant sau khi thực thi và lưu bằng chứng |
| Người xác nhận | Chủ chỉ tiêu chốt nghĩa; chủ dữ liệu xác minh mapping; chủ query chứng minh runtime; QA đối chiếu |

Ba quyết định thiết kế có lý do rõ ràng:

1. **Giữ toán hạng cạnh formula.** Nếu chỉ hiển thị 27,93%, người kiểm không biết 290/209 có đúng hay cả hai cùng bị nhân. R/C/Q là số kiểm soát bắt buộc trong giai đoạn nghiệm thu.
2. **Không lấy trung bình phần trăm.** Doanh thu từng dòng và công ty không bằng nhau; tính từ tổng toán hạng bảo toàn định nghĩa biên trên phạm vi đang xét.
3. **Kiểm tập khóa độc lập với số tiền.** Bỏ L4/L5 làm dữ liệu còn sáu khóa nhưng R/C/P/Q và M/U của toàn scope vẫn không đổi. Total đúng không bù được mất vết chứng từ đảo.

### 5.5. Các nhánh ngoại lệ độc lập

Mỗi nhánh bắt đầu lại từ R0, không cộng dồn trừ khi được nói rõ.

| Nhánh | Thay đổi | Expected và kết luận |
|---|---|---|
| E-KEY | Đích bỏ L4 và L5 | 6 khóa; total vẫn 290/209/81 và 27,93%; FAIL tính đầy đủ/trace |
| E-JOIN | Mỗi fact lặp đúng hai lần vì nối text không chốt ngôn ngữ | 16 dòng/8 khóa; R580/C418/P162/Q112; M vẫn 27,93%, U vẫn 5,1786; FAIL grain |
| E-MISSING | C của L2 chưa nhận được, không phải0 | Không công bố M/P toàn scope hoàn chỉnh; không tự đổi C48 thành 0 để ra M44,48% |
| E-ZERO | Một ô độc lập có R = 0, C = 5, Q = 0 | P−5 có nghĩa; M và U không áp dụng theo hợp đồng, kèm lý do; không trình bày0% như kết quả kinh doanh |
| E-LATE | Credit memo mới của A, R−10/C−6/Q−2, posting thuộc kỳ nhưng đến sau R0 | R1: 9 khóa; A170/114/23/P56; total280/203/54/P77; M27,50%, U5,185185...; giữ R0 và ghi nhận phiên bản mới |
| E-ROLE | U-A chỉ được A; U-B chỉ được B; U-0 không có scope | U-A33,33%, U-B19,09%; không dùng mẫu số 290 cho U-A; U-0 không nhận total hoặc chi tiết bảo vệ |

Với E-MISSING, phép tính sai nếu điền 0 là P129 và `129/290×100 = 44,482758...%`. Số này không phải ước lượng được phép mà là kết quả của một giả định không được duyệt. Trạng thái thiếu toán hạng phải đi cùng giá trị và phạm vi ảnh hưởng.

## 6. Số đếm có điều kiện phải giữ đúng cấp tham chiếu

Đây là một fixture riêng, không cộng vào CALC-R0. Cần đếm **hóa đơn bán mới có biên dưới 20%**, tính biên từ toàn bộ item của từng hóa đơn. Tất cả dùng cùng công ty, kỳ, VND; khóa hóa đơn vẫn bao gồm nguồn/client/công ty/năm/loại đối tượng, không chỉ chuỗi I1.

| Hóa đơn / item | R | C | P | Biên item |
|---|---:|---:|---:|---:|
| I1 / 10 | 90 | 85 | 5 | 5,5556% |
| I1 / 20 | 10 | 0 | 10 | 100% |
| I2 / 10 | 10 | 9 | 1 | 10% |
| I2 / 20 | 90 | 0 | 90 | 100% |
| I3 / 10 | 50 | 45 | 5 | 10% |

| Hóa đơn | R | C | P | Biên hóa đơn | Cờ dưới 20% |
|---|---:|---:|---:|---:|---:|
| I1 | 100 | 85 | 15 | 15% | 1 |
| I2 | 100 | 9 | 91 | 91% | 0 |
| I3 | 50 | 45 | 5 | 10% | 1 |
| **Toàn scope** | **250** | **139** | **111** | **44,4%** | **2 hóa đơn** |

Ba cách tính cho ba nghĩa khác nhau:

- Đếm item có biên dưới 20% cho 3 item; không phải số hóa đơn được yêu cầu.
- Tính biên toàn scope 44,4% rồi xét ngưỡng cho 0; đã mất cấp hóa đơn.
- Gom đúng hóa đơn, tính biên 15%/91%/10%, tạo cờ 1/0/1 rồi cộng cho 2; đúng hợp đồng này.

Tài liệu SAP về **Formula Exception Aggregation** mô tả việc giữ các chiều tham chiếu khi tính formula rồi thực hiện bước tổng hợp ngoại lệ. Do đó, phải mô hình hóa rõ cấp đánh giá và thứ tự bước, không chỉ chọn tên hàm SUM. [Tài liệu SAP](https://help.sap.com/docs/ABAP_Cloud/abap-analytics/9c8fa069ca1f49a6bbba82aa16ea45b5.html?locale=en-US&state=PRODUCTION&version=s4_hana).

Hợp đồng logic ở đây là: gom đủ item theo khóa hóa đơn → tính biên → đánh giá điều kiện → cộng cờ theo phạm vi người dùng. Tùy phiên bản và công cụ, có thể cần formula exception aggregation hoặc một mô hình trung gian phù hợp. Không khẳng định một cấu hình hoặc cú pháp áp dụng cho tất cả query. Phải kiểm chứng khi ẩn chiều hóa đơn, đổi layout, thêm hierarchy và chạy consumer thực tế.

Đặc biệt, COUNT giá trị có mặt không tự đồng nghĩa đếm hóa đơn thỏa điều kiện. Phải biết giá trị0, null và dòng không tồn tại được hàm xử lý thế nào. Nếu có danh sách được duyệt gồm hóa đơn không phát sinh, lưu cả chính sách tính những hóa đơn đó.

## 7. Mẫu số, đơn vị, độ chính xác và consumer là cổng riêng

### 7.1. Bằng không khác thiếu dữ liệu

| Trạng thái | Ví dụ | Cách kết luận trong hợp đồng bài |
|---|---|---|
| R thật sự 0 và C0 | Cặp bù trừ đã kiểm đủ | P0; tỷ suất không áp dụng vì0/0 |
| R thật sự 0 và C5 | Chi phí phát sinh không có doanh thu | P−5; M không áp dụng, vẫn hiển thị toán hạng và lý do |
| R chưa nhận đủ | Batch nguồn thất bại | Chưa biết denominator, không gọi là 0 |
| R âm | Phạm vi hoàn trả thuần | Tính theo quy tắc đã duyệt và giải thích ý nghĩa; không lấy ABS tùy tiện |
| Người dùng không có dữ liệu được phép | U-0 | Không suy doanh thu bằng 0 hoặc tiết lộ mẫu số ngoài quyền |

Trong tài liệu cấu hình **Custom Analytical Queries của SAP S/4HANA Cloud Public Edition**, `NDIV0` trả0 khi phép chia cho0. Đây là hành vi kỹ thuật có thể dùng khi phù hợp; nó **không quyết định** rằng doanh nghiệp phải coi mọi tỷ suất0/0 là0%. `NODIM` bỏ thông tin đơn vị khỏi giá trị số, không thực hiện chuyển đổi tiền tệ hoặc làm hai đơn vị vốn không tương thích trở nên cùng nghĩa. [Tài liệu SAP](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0f69f8fb28ac4bf48d2b57b9637e81fa/cc4f03e7e20a4542bd8c19e9b70ae039.html).

Không dùng tên hàm trên như cú pháp phổ quát cho analytical query đời khác. Chọn tài liệu đúng môi trường, xem syntax assistance và kiểm behavior thực tế bằng ca0/0, số khác 0 chia 0, null và giá trị âm.

### 7.2. Không tính tỷ suất từ các tổng không cùng đơn vị

SAP mô tả thứ tự xử lý aggregation, currency/unit và formula trong **Aggregation Steps**. Cần giữ mã tiền tệ/đơn vị và chính sách chuyển đổi; một total không có currency duy nhất không phải bằng chứng được phép cộng trị số. [Tài liệu SAP](https://help.sap.com/docs/abap-cloud/abap-analytics/4930a72d0f794b0f99d2f66320ad39ae.html).

Nếu R gồm 100 VND và 100 USD, không tạo một revenue200 rồi chia cho một tổng cost trộn tương tự. Chọn tách currency hoặc quy đổi theo currency đích, ngày/loại tỷ giá và quy tắc lỗi đã duyệt. Tỷ suất từng nhóm có thể trông cùng đơn vị phần trăm, nhưng average không trọng số vẫn không trở thành tỷ suất toàn doanh nghiệp.

Tương tự, R/Q với Q gồm EA và KG không có một đơn giá chung nếu chưa có chính sách chuyển đổi hoặc giới hạn sản phẩm phù hợp. Bỏ nhãn đơn vị để tránh cảnh báo không sửa được ngữ nghĩa.

### 7.3. Tính bằng độ chính xác gốc, làm tròn khi trình bày

Với R0, so M gốc `81/290×100`; giá trị hiển thị là 27,93%. Không lấy hai số đã làm tròn33,33 và 19,09 để dựng expected total. Lưu công thức, scale, kiểu số, số chữ số hiển thị và dung sai được chủ chỉ tiêu chấp nhận.

Một phép chia integer, làm tròn trung gian hoặc nhân 100 hai lần có thể sai ngay ở cấp dòng. Bộ kiểm thử phải có phân số không hữu hạn như 60/180 và 21/110 để lỗi hiện rõ; chỉ dùng các tỷ suất25%,50%,100% có thể che lỗi precision.

### 7.4. Khi đưa sang Datasphere, BW/4HANA hoặc SAC

Lập bảng mapping cho từng đường tiêu thụ: source measure → model measure → formula → unit/scale → total rule. Chọn rõ tính ở nguồn hay ở đích, tránh query trả sẵn phần trăm nhưng model đích lại SUM cột phần trăm hoặc đảo dấu thêm lần nữa.

Tài liệu SAC **About Dimensions and Measures** có quy tắc aggregation/exception aggregation và giới hạn theo loại model/account. Không bê nguyên cấu hình ABAP query sang SAC rồi coi là tương đương; cần kiểm model, loại kết nối, công thức và consumer cụ thể. [Tài liệu SAP](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/60ecbe219c894261bbf205892e3913d0.html?locale=en-US&state=PRODUCTION&version=release).

Nếu cần so hai hệ, so R/C/Q trước, sau đó P/M/U và tập khóa ở scope được phép. Việc cùng hiển thị 27,93% chưa chứng minh một query live và một model import có cùng mốc nguồn hoặc cùng kiểm soát quyền.

## 8. Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
|---|---|---|
| Total là 300% | SUM tám phần trăm của R0 | Tính lại 81/290×100; giữ cột kiểm soát R/C |
| Total là 37,5% | AVG tỷ suất các item không cùng trọng số | Chốt tỷ suất của tổng; không dùng AVG trừ khi đó là chỉ tiêu khác được duyệt |
| Hai công ty cho 26,21% | Lấy mean của 33,33% và 19,09% | Tính trên R290/C209 của cùng scope |
| R/C bị nhân đôi nhưng M vẫn đúng | Join sai grain làm numerator và denominator cùng scale | So 8 khóa,8 dòng và các toán hạng; tách quan hệ làm giàu |
| Số hóa đơn biên thấp thành 0 hoặc3 | Điều kiện tính ở total hoặc item thay vì hóa đơn | Gom đủ khóa hóa đơn, tính biên rồi đếm cờ; fixture riêng phải ra 2 |
| Thiếu cost được điền 0 | Không phân biệt missing với cost thật sự 0; R0 thành 44,48% | Mang trạng thái đầy đủ của toán hạng, chặn công bố phần chưa đủ |
| Mẫu số 0 hiển thị 0% không giải thích | Dùng hàm chống lỗi chia 0 thay quyết định nghiệp vụ | Thử riêng 0/0 và −5/0; duyệt chính sách và trạng thái đi kèm |
| Dùng NODIM để cộng VND và USD | Bỏ đơn vị nhưng không quy đổi | Tách currency hoặc xác minh phép chuyển đổi và tỷ giá |
| U-A nhận tỷ suất60/290 | Dùng denominator toàn scope vượt quyền hoặc sai nghĩa | Cả hai toán hạng cùng scope A; tỷ suất A60/180 |
| Dòng xuất cộng cả detail/subtotal/total | Lẫn loại hàng; số kiểm soát bị cộng nhiều lần | Gắn loại hàng, chỉ so tổng độc lập theo cùng hợp đồng |
| Đổi layout làm mất chiều đếm tham chiếu | Cấu hình exception aggregation không giữ cấp nghiệp vụ | Thử có/không chiều tham chiếu và kiểm lại mapping; không vá bằng giữ cột trên màn hình |
| Làm tròn từng item rồi cộng | Precision trung gian khác chính sách | Tính từ toán hạng gốc; chỉ làm tròn đúng vị trí được chốt |

## 9. Bài thực hành

### Bài 1. Chọn hai chỉ tiêu khác nhau

Một công ty có hai item cùng currency/unit: X có R90/C81, Y có R10/C0. Nhóm kinh doanh yêu cầu tỷ suất của toàn doanh thu; nhóm chất lượng yêu cầu trung bình không trọng số biên của hai item. Lập bảng R/C/P/M cho X,Y,total; đặt hai tên chỉ tiêu, expected và cách tính total riêng. Giải thích vì sao một số 55% và một số 19% không phải cùng công thức bị lỗi.

### Bài 2. Tổng phần trăm đúng nhưng toán hạng sai

Dùng R0 ở mục 5. Target T1 nhân mỗi fact đúng hai lần. Target T2 bỏ L4/L5. Tính dòng/khóa, R,C,P,Q,M và U cho mỗi target; lập bảng kết luận đối chiếu. Yêu cầu nêu ít nhất hai bằng chứng ngoài M/U và một cách khoanh vùng nguyên nhân cho từng target.

### Bài 3. Đếm đúng cấp hóa đơn

Fixture riêng có bốn item: I1/10 R90/C85; I1/20 R10/C0; I2/10 R10/C9; I2/20 R90/C0. Hai hóa đơn cùng công ty/kỳ/VND. Cần đếm hóa đơn có biên dưới 20%. Lập bảng expected theo item, hóa đơn và total; so với cách đếm item và cách xét điều kiện ở total. Đề xuất cấp tham chiếu và ba ca chạy để chứng minh cấu hình không phụ thuộc việc hiện cột hóa đơn.

### Bài 4. Công bố lại, mẫu số 0 và quyền

R0 toàn scope có R290/C209/P81. Sau cutoff, R1 nhận credit memo của A với R−10/C−6/Q−2; không có thay đổi khác. Một target thêm E-LATE nhưng báo M27,93% do tái sử dụng total cũ. Cùng đợt thử, ô Z độc lập có R = 0/C = 5 và U-A thấy total doanh thu280 của A+B dù chỉ được A. Viết biên bản chấp nhận/từ chối riêng cho ba vấn đề, expected R1, hai bằng chứng phải lưu và ba ca hồi quy. Không cộng ô Z vào fixture R1.

## 10. Câu hỏi tự kiểm tra

1. Dòng công ty hiển thị trong query khác dòng fact như thế nào đối với một formula?
2. Điều kiện nào làm `SUM(R−C)` bằng `SUM(R)−SUM(C)`, và vì sao join khác grain có thể phá điều kiện đó?
3. Vì sao cùng 27,93% chưa chứng minh hai mô hình có cùng dữ liệu?
4. NDIV0 và NODIM giải quyết điều gì về kỹ thuật, không quyết định điều gì về nghiệp vụ?
5. Vì sao một số đếm có điều kiện cần dimension/khóa tham chiếu ngay cả khi người dùng không muốn nhìn thấy dimension đó?

## 11. Đáp án gợi ý

<details>
<summary>Mở đáp án Bài thực hành</summary>

**Bài 1.** Hai dòng tạo P9 và 10, tổng R100/C81/P19.

| Mức hoặc chỉ tiêu | R | C | P | M / kết quả | Cách giải thích |
|---|---:|---:|---:|---:|---|
| Item X | 90 | 81 | 9 | 10% | 9/90×100 |
| Item Y | 10 | 0 | 10 | 100% | 10/10×100 |
| Biên toàn doanh thu | 100 | 81 | 19 | 19% | 19/100×100; tính lại từ tổng toán hạng |
| Trung bình biên item không trọng số | Không dùng tổng R làm trọng số | Không áp dụng | Không áp dụng | 55% | (10+100)/2; mỗi item có trọng số như nhau, không phải tỷ suất của doanh thu 100 |

Đặt tên thứ hai nêu rõ “trung bình không trọng số theo item”. Total của nó phải giữ khóa item làm cấp tham chiếu đã duyệt; không tính lại thành 19% rồi giữ nhãn55%, cũng không dùng55% thay cho chỉ tiêu doanh thu.

**Bài 2.** Kết quả toán hạng khác nhau nhưng công thức có thể trùng.

| Target | Dòng / khóa | R | C | P | Q | M | U | Kết luận |
|---|---|---:|---:|---:|---:|---:|---:|---|
| Expected R0 | 8/8 | 290 | 209 | 81 | 56 | 27,931034...% | 5,178571... | Baseline |
| T1 nhân hai | 16/8 | 580 | 418 | 162 | 112 | 27,931034...% | 5,178571... | FAIL grain và toán hạng |
| T2 bỏ L4/L5 | 6/6 | 290 | 209 | 81 | 56 | 27,931034...% | 5,178571... | FAIL tập khóa/trace đảo |

T1 cần profile số bản ghi theo khóa trước/sau join và số đối tác text theo ngôn ngữ/hiệu lực. T2 cần anti-join danh sách tám khóa với target, nhận diện chính xác hai khóa thiếu và kiểm bộ lọc loại chứng từ. Các bằng chứng này bổ sung chứ không thay thế R/C/Q theo A/B.

**Bài 3.** I1 có R100/C85/P15/M15%; I2 có R100/C9/P91/M91%. Count đúng bằng 1. Có hai item biên thấp (I1/10 và I2/10), nên đếm item sai thành 2. Total R200/C94/P106/M53%; xét điều kiện ở total sai thành 0. Cấp tham chiếu là tuple hóa đơn đầy đủ; item được gom trước khi xét ngưỡng.

| Cấp / khóa | R | C | P | Biên | Cờ dưới 20% |
|---|---:|---:|---:|---:|---:|
| Item I1/10 | 90 | 85 | 5 | 5,5556% | 1, chỉ là cờ item |
| Item I1/20 | 10 | 0 | 10 | 100% | 0, chỉ là cờ item |
| Item I2/10 | 10 | 9 | 1 | 10% | 1, chỉ là cờ item |
| Item I2/20 | 90 | 0 | 90 | 100% | 0, chỉ là cờ item |
| Hóa đơn I1 | 100 | 85 | 15 | 15% | 1 hóa đơn |
| Hóa đơn I2 | 100 | 9 | 91 | 91% | 0 hóa đơn |
| Total hai hóa đơn | 200 | 94 | 106 | 53% | Tổng cờ hóa đơn là 1, không xét lại ngưỡng tại total |

| Ca chạy | Expected cần chứng minh |
|---|---|
| Layout có đủ hóa đơn và item | Toán hạng từng item khớp; I1 cờ 1, I2 cờ 0; count 1 |
| Chỉ hiện công ty và total | Count vẫn 1 dù không hiển thị khóa hóa đơn; biên total53% là số đo khác |
| Chỉ lọc I2 hoặc một scope chỉ cho I2 | Count 0, biên 91%; không giữ count 1 từ toàn scope hoặc dùng numerator ngoài quyền |

Không viết một nhãn SUM hay COUNT như bằng chứng đã cấu hình đúng. Lưu actual query settings/runtime và kết quả ở từng ca.

**Bài 4.** R1 đúng: A R170/C114/P56/Q23; B R110/C89/P21/Q31; total R280/C203/P77/Q54. M toàn scope 27,50%, U5,185185...; M của A32,941176...%.

| Vấn đề | Quyết định | Expected / bằng chứng bổ sung |
|---|---|---|
| R1 dùng total M cũ 27,93% | Chưa chấp nhận bản công bố R1 | Formula phải tính lại 77/280×100=27,50%; trace R/C tới credit memo và query run mới |
| Ô Z với R = 0/C = 5 | Giữ P−5, không chấp nhận M0% như tỷ suất có ý nghĩa | Áp chính sách không áp dụng có lý do, không gộp Z vào R1; thử kiểu dữ liệu và chức năng denominator thực tế |
| U-A lộ total280 | FAIL quyền, độc lập với độ đúng công thức | U-A chỉ A: R170/C114/P56/M32,941176...%; không lộ B hoặc280 qua chart/detail/export |

Hai bằng chứng tối thiểu: bảng chênh R0–R1 có khóa credit memo, mốc nguồn và actual operands; bộ kết quả có danh tính người dùng, scope/quyền, query/version cùng trạng thái denominator. Chủ chỉ tiêu xác nhận ngữ nghĩa/công bố; chủ dữ liệu xác nhận completeness; chủ query và phân quyền sửa lỗi rồi QA chạy lại.

Ba nhóm hồi quy sau độc lập; lưu cả expected và observed, không ghi kết quả giả định thành bằng chứng đã chạy tenant.

| Nhóm thử | Đầu vào và phạm vi | Expected để quyết định đạt | Bằng chứng cần giữ |
|---|---|---|---|
| R1 và tái lập R0 | R0 cộng đúng một credit memo A: R−10/C−6/Q−2; người có quyền A+B | R1 đủ 9 khóa; A170/114/P56/Q23, B110/89/P21/Q31; total280/203/P77/Q54, M27,50%, U5,185185... | Khóa credit memo, mốc nguồn R0/R1, toán hạng từng cấp và query run; chạy lại R0 vẫn cho 8 khóa và M27,93% khi đúng snapshot R0 còn khả dụng |
| Denominator và missing | Các ô riêng: R0/C0; R0/C5; R thiếu hoặc C thiếu; không gộp vào R1 | Hai ô đủ toán hạng lần lượt P0 và P−5, M không áp dụng có lý do; ô thiếu không bị đổi thành số0 hoặc công bố P/M hoàn chỉnh | Giá trị gốc, cờ completeness, trạng thái và cách hiển thị thực tế; phân biệt chia0 với dữ liệu chưa biết |
| Quyền xuyên đường tiêu thụ | R1 với U-A và U-0; total, detail và export được giao | U-A chỉ A: 6 khóa nếu xuất detail, R170/C114/P56/Q23/M32,941176...%; U-0 không có dữ liệu bảo vệ; không lộ B hay total280 | Danh tính, quyền hữu hiệu, selection và kết quả từng đường; không dùng tài khoản toàn quyền làm bằng chứng thay thế |

Giữ R0 với mốc cũ; nếu nguồn không hỗ trợ snapshot hoặc bản trích xuất R0 thì ghi rõ chưa tái lập được R0. Không ghi đè biên bản27,93% thành 27,50% rồi gọi là tái lập.

</details>

<details>
<summary>Mở đáp án Câu hỏi tự kiểm tra</summary>

1. Dòng công ty đã gom nhiều fact theo các chiều hiệu lực. Formula tại ô này có thể lấy toán hạng đã cộng; không phải cứ nhìn thấy một dòng là công thức đã chạy trên từng bản ghi nguồn.
2. Hai toán hạng phải cùng tập dòng/grain, cùng scope và đơn vị, không có missing bị xử lý khác. Một bảng cost khác grain bị lặp khi join làm đổi SUM(C), nên dù biểu thức trừ tuyến tính vẫn tính trên dữ liệu sai.
3. Nhân cả R/C/Q hai lần vẫn giữ M/U; bỏ cặp net-zero cũng giữ total. Phải thêm số dòng, khóa, operands, A/B, mốc dữ liệu và quyền.
4. NDIV0 giúp xác định kết quả kỹ thuật khi chia 0 theo tài liệu công cụ; NODIM bỏ đơn vị. Chúng không chứng minh tỷ suất0% có ý nghĩa, dữ liệu đã đủ, currency đã quy đổi hay quantity đã cùng đơn vị.
5. Cần giữ cấp đánh giá điều kiện trước khi đếm. Nếu đánh giá tại item hoặc công ty thì trả lời câu hỏi khác; ẩn chiều hiển thị không cho phép engine mất khóa nghiệp vụ cần cho tính toán.

</details>

## 12. Checklist nghiệm thu số đo tính toán

- [ ] Mỗi chỉ tiêu có tên, numerator/denominator, đơn vị, scale và chủ xác nhận rõ ràng.
- [ ] Phân biệt grain fact, dòng query, cấp tham chiếu điều kiện và grand total.
- [ ] Hai toán hạng đã đối chiếu từ nguồn, cùng phạm vi; không lặp bảng cost hoặc plan khác grain.
- [ ] Dấu âm, chứng từ đảo và credit memo được giữ đúng theo chỉ tiêu và kỳ.
- [ ] R/C/Q và số dòng/khóa khớp trước khi chấp nhận M/U.
- [ ] Total của tỷ suất và đơn giá được tính theo hợp đồng, không SUM hoặc AVG tùy tiện.
- [ ] Các ca denominator 0, âm và missing có expected và trạng thái phân biệt được.
- [ ] Currency/unit được giữ hoặc quy đổi có bằng chứng; không dùng bỏ đơn vị thay quy đổi.
- [ ] Độ chính xác, kiểu số, scale và dung sai đã chốt; không tính expected từ số hiển thị đã làm tròn.
- [ ] Exception aggregation có cấp tham chiếu đầy đủ và qua thử đổi layout/ẩn chiều trong đúng runtime.
- [ ] U-A/U-B/U-0 qua thử numerator, denominator, total, detail và đường xuất được yêu cầu.
- [ ] Biên bản lưu query/provider/version, selection, mốc nguồn, người chạy, expected/observed, sai lệch và quyết định công bố.

## 13. Ghi nhớ

Một số đo tính toán phải giữ được **nghĩa của ô**, không chỉ giữ được biểu thức. Hãy chứng minh toán hạng trước, thứ tự tính sau, rồi kiểm công thức ở dòng nghiệp vụ, subtotal và total. Trường hợp số tổng trông đúng nhất đôi khi là trường hợp cần kiểm khóa và grain kỹ nhất.

## Tài liệu tham khảo

Chọn đúng product/release và kiểu query/consumer trước khi áp dụng. Các công thức và bộ số CALC-R0 trong bài là đặc tả kiểm chứng độc lập, không phải cấu hình đã được publish hoặc kết quả tenant thật.

1. [SAP ABAP Analytics — Calculated Measures](https://help.sap.com/viewer/67127c83ae1a4917b6b65ec222416894/sap_cross_product_abap/en-US/57b9b2d9f8d249748460069fc2feff51.html): tra formula measure, toán hạng đã tổng hợp và ví dụ tính tỷ lệ trong analytical query.
2. [SAP ABAP Analytics — Aggregation Steps](https://help.sap.com/docs/abap-cloud/abap-analytics/4930a72d0f794b0f99d2f66320ad39ae.html): tra thứ tự standard aggregation, xử lý currency/unit, exception aggregation và formula.
3. [SAP ABAP Analytics — Formula Exception Aggregation](https://help.sap.com/docs/ABAP_Cloud/abap-analytics/9c8fa069ca1f49a6bbba82aa16ea45b5.html?locale=en-US&state=PRODUCTION&version=s4_hana): tra chiều tham chiếu và thứ tự tính formula ở grain cần giữ rồi tổng hợp kết quả.
4. [SAP S/4HANA Cloud Public Edition — Configuring Fields of the Query](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0f69f8fb28ac4bf48d2b57b9637e81fa/cc4f03e7e20a4542bd8c19e9b70ae039.html): tra calculated/restricted measure, trợ giúp cú pháp, NDIV0, NODIM và cấu hình exception aggregation của công cụ được tài liệu mô tả.
5. [SAP Analytics Cloud — About Dimensions and Measures](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/60ecbe219c894261bbf205892e3913d0.html?locale=en-US&state=PRODUCTION&version=release): đối chiếu cách cấu hình aggregation, exception aggregation và giới hạn của model/account khi kiểm ở SAC.
6. [SAP Support Content — AfO: New Calculated and Restricted Measures](https://help.sap.com/docs/SUPPORT_CONTENT/bwplaolap/3361383075.html): phân biệt các loại phép tính mới trong Analysis for Office và mối liên hệ với analytic engine; không suy rằng mọi phép tính cục bộ đều đồng nhất với query nguồn.
