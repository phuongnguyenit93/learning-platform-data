# Kiểm tra phép tính và tổng hợp ở nhiều cấp chi tiết

> **Trọng tâm bài học:** Kiểm nhiều cấp chi tiết là chứng minh cả tập chứng từ lẫn ý nghĩa của từng ô khi bỏ bớt chiều, không chỉ đối chiếu các tổng bằng nhau. **Nguyên tắc cốt lõi:** Giữ chuẩn độc lập theo cùng manifest, audience và đơn vị; cộng số phát sinh, tính lại tỷ lệ, hợp định danh và chọn ảnh thời gian theo đúng hợp đồng rồi mới kết luận.

## Mục tiêu học tập

- Viết hợp đồng tổng hợp riêng cho amount, quantity, tỷ lệ, distinct count và snapshot.
- Đối chiếu cùng một tập fact ở cấp dòng, nhóm tháng–sản phẩm, công ty và ô tổng mà không trộn đơn vị.
- Phát hiện phép cộng phần trăm, trung bình của trung bình, đếm trùng khách hàng và cộng số tồn xuyên thời gian.
- Giữ ca thiếu dòng 0, sai payload bù tổng, NULL và sai audience trong bộ kiểm thử.
- Tách kết quả oracle cục bộ khỏi ngữ nghĩa đã cấu hình và hành vi consumer thực tế còn phải quan sát.
- Lập phiếu PASS/HOLD/UNKNOWN có phạm vi, dữ kiện còn thiếu và điều kiện kiểm lại trước công bố.

Một bảng chi tiết đúng tiền chưa chứng minh subtotal đúng, và một grand total khớp cũng chưa chứng minh từng chứng từ đúng. Khi bỏ Product khỏi drill-down, hệ thống phải trả lời lại câu hỏi trên tập chứng từ của ô tổng: có chỉ tiêu được cộng, có chỉ tiêu phải tính lại từ tử số và mẫu số, có chỉ tiêu cần hợp các tập định danh, còn số dư cần chọn đúng mốc thời gian.

Bài thuộc chương **Mô hình Datasphere**, module **SAP_DATA_ANALYTICS**. Mục đích là kiểm chứng sản phẩm phân tích từ chứng từ nguồn đã đối soát tới fact và analytic model, không học lại cú pháp cộng nhóm nói chung. Người học cần lập được một hồ sơ nêu rõ: phép tính nào, trên tập nào, ở grain nào, trong currency/unit nào, và bằng chứng nào cho phép nhận kết quả.

**Ranh giới thực hành:** Mọi mã, chứng từ, ngày, số tiền, quantity và snapshot trong bài là dữ liệu tổng hợp. JavaScript chỉ chạy với mảng/Map/Set trong bộ nhớ. Không kết nối SAP, chạy SQL lên tenant, sửa model, mở story, lấy dữ liệu thật, thay quyền, deploy hoặc công bố báo cáo. Các bước preview dưới đây là thiết kế kiểm chứng cho một môi trường được cấp quyền, không phải biên bản đã thực hiện trên SAP.

## 1. Hợp đồng của một ô kết quả

### 1.1 Không bắt đầu bằng tên hàm

“Margin dùng SUM hay AVG?” là câu hỏi thiếu ngữ cảnh. Cần biết cột đang chứa **số tiền lợi nhuận** hay **tỷ suất lợi nhuận**, dữ liệu là số phát sinh hay ảnh số dư, và ô đang hiển thị tập chứng từ nào.

Ví dụ cùng tên “Margin” có thể là:

- `NetMinor − CostMinor`: số tiền, cộng được trong cùng currency và cùng population không chồng lặp.
- `(NetMinor − CostMinor) / NetMinor`: tỷ lệ, không được cộng như số tiền.
- Trung bình tỷ lệ của từng giao dịch: một chỉ tiêu khác, có mẫu số là số giao dịch đủ điều kiện.
- Tỷ lệ của một nhóm khách hàng đã lọc: một tập dữ liệu khác, không phải tỷ lệ toàn công ty.

Không chọn hàm để làm ô tổng trùng một con số mong muốn rồi bỏ qua ý nghĩa. Hãy ghi biểu thức toán học và tập đầu vào trước. Khi hai cách hiểu đều có ích, dùng hai technical measure và hai nhãn khác nhau, không dùng một ô thay đổi nghĩa theo drill-down.

### 1.2 Phiếu đặc tả tối thiểu

| Thuộc tính cần chốt | Câu hỏi phải trả lời | Ví dụ trong bài |
|---|---|---|
| Population | Dòng nào thuộc yêu cầu và tại snapshot nào? | Toàn bộ 12 dòng `SYN_AGG_C17`, gồm bán, trả lại và dòng 0 |
| Grain nguồn | Một dòng là gì? | Một item chứng từ, đủ namespace nguồn và khóa chứng từ |
| Grain ô | Những chiều nào còn được giữ? | Company/Month/Product/Currency/Unit |
| Measure gốc | Cột nào được cộng trước? | NetMinor, CostMinor; quantity chỉ trong cùng unit |
| Công thức | Tính trước hay sau phép tổng nào? | MarginRate của ô = tổng margin tiền / tổng net của ô |
| Định danh đếm | Đếm dòng, chứng từ hay khách hàng? | Customer key = system/client/company/customer |
| Ngoại lệ | NULL, chia 0, currency hỗn hợp xử lý thế nào? | Có flag, không thay giá trị chưa xác định bằng 0 |
| Thời gian | Flow hay stock? Mốc được chọn là gì? | Sales là phát sinh; Stock là ảnh cuối ngày riêng |
| Trình bày | Rounding, scale, suppression ảnh hưởng gì? | Làm tròn tỷ lệ để hiển thị sau tính; vẫn kiểm raw |
| Audience | Người quan sát nhìn thấy tập nào? | `LAB_FULL`, chỉ là nhãn population tổng hợp |

**Một ô tổng là một truy vấn mới theo grain đã bỏ bớt chiều**, không mặc nhiên là phép cộng những ô đang nhìn thấy. Đặc biệt, không lấy ảnh chụp vài dòng preview làm toàn bộ tập con rồi coi tổng của chúng là expected cho grand total.

### 1.3 Những điều được tài liệu SAP xác nhận

SAP mô tả standard aggregation theo các chiều không còn trong drill-down; thứ tự được nêu là standard aggregation, công thức, rồi exception aggregation. Tài liệu cũng dùng First/Last cho stock và chiều khách hàng cho ví dụ đếm. Phải kiểm cấu hình thực tế, không suy ra một phép LAST hoặc COUNT sẽ tự đúng với mọi grain. [SAP: Aggregation and Exception Aggregation](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/aggregation-and-exception-aggregation-88ca394.md)

Calculated measure tham chiếu các measure khác, có biểu thức, exception aggregation và formatting; cột tính trong nguồn và công thức analytic model vì vậy không nên được coi là cùng một tầng. [SAP: Create a Calculated Measure](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/create-a-calculated-measure-cf6bd08.md)

Các công thức, threshold, flag và schema dưới đây là **hợp đồng lab do bài thiết kế**, không phải SLA, metadata mặc định hoặc kết quả chuẩn do SAP cung cấp.

### 1.4 Chuỗi kiểm trước khi tin một ô tổng

Sơ đồ là trình tự lập hồ sơ của lab, không phải kế hoạch thực thi SQL hay luồng gọi SAP. Các nhánh phát sinh, customer và stock dùng hợp đồng riêng; đạt một nhánh không tự làm các nhánh khác đạt.

```mermaid
flowchart TD
    A["Chốt manifest audience và câu hỏi của ô"] --> B["Kiểm full key payload và population chi tiết"]
    B --> C{"Chi tiết đủ và đúng?"}
    C -- Chưa --> H["HOLD: giữ phản ví dụ và owner xác minh"]
    C -- Có --> D["Đối chiếu base totals theo currency và unit"]
    D --> E["Tính lại ratio từ tử số và mẫu số của ô"]
    D --> F["Hợp customer identity trước khi đếm"]
    D --> G["Chọn common date và đủ member của stock"]
    E --> I["So expected ở từng grain đã chốt"]
    F --> I
    G --> I
    I --> J{"Mọi cổng của sản phẩm đều đạt?"}
    J -- Không --> H
    J -- Có --> K["Kiểm filter Top N suppression và format riêng"]
    K --> L{"Context và readback đủ bằng chứng?"}
    L -- Chưa --> M["UNKNOWN consumer và HOLD vận hành"]
    L -- Đủ --> N["Kết luận đúng phạm vi và giữ lịch sử"]
    H --> N
    M --> N
```

## 2. Fixture phát sinh: đủ dữ kiện để tính độc lập

### 2.1 Manifest cố định

| Mục | Giá trị tổng hợp |
|---|---|
| Manifest | `SYN_AGG_C17` |
| Hệ thống/client/ledger | `S4_LAB` / `100` / `0L` |
| Năm tài chính | `2026` |
| Kỳ quan sát | Tháng `2026-11` và `2026-12` |
| Audience | `LAB_FULL`, đọc đúng 12 dòng trong bảng, không có hạn chế ngầm |
| Phạm vi công ty | `C100`, `C200` |
| Khóa fact | system + client + ledger + company + fiscalYear + document + item |
| Document/item | R01…R12 có document `000001`…`000012`, item `001`; mọi mã là chuỗi |
| Amount | Số nguyên minor units đã có dấu; VND scale 1, USD scale 100 trong lab |
| Quantity | Số nguyên theo unit ghi trên dòng, EA và KG không quy đổi |
| Customer key | system + client + company + customer; cùng mã ở hai company là hai member của lab |
| Chính sách tỷ lệ | Được tính với số âm; net tổng bằng 0 thì `DIV0`, không trả 0 |
| Chính sách count khách | Mọi fact trong population, kể cả chỉ trả lại hoặc amount = 0 |

Customer key ở đây là hợp đồng nhận dạng phục vụ bài. Nó không khẳng định các company trong một hệ thống SAP luôn là những khách hàng khác nhau. Nếu doanh nghiệp muốn một khách hàng toàn tập đoàn, cần master/crosswalk được duyệt và expected riêng, không chỉ bỏ company khỏi khóa.

### 2.2 Mười hai dòng nguồn

`NetMinor` là doanh thu thuần và `CostMinor` là chi phí đã chuẩn hóa cùng quy ước dấu. Hàng trả lại giữ net và cost âm; margin tiền là hiệu hai cột đó. Không đảo dấu lần nữa dựa trên việc nhãn dòng là trả lại.

| ID | Company | Month | Product | Customer | Currency | Unit | NetMinor | CostMinor | Qty |
|---|---|---|---|---|---|---|---:|---:|---:|
| R01 | C100 | 2026-11 | P1 | K01 | VND | EA | 1200000 | 720000 | 12 |
| R02 | C100 | 2026-11 | P1 | K02 | VND | EA | 300000 | 240000 | 3 |
| R03 | C100 | 2026-11 | P2 | K01 | VND | EA | 500000 | 200000 | 1 |
| R04 | C100 | 2026-11 | P2 | K03 | VND | EA | -200000 | -80000 | -1 |
| R05 | C100 | 2026-11 | P2 | K04 | VND | EA | 0 | 0 | 0 |
| R06 | C100 | 2026-12 | P1 | K01 | VND | EA | 600000 | 450000 | 6 |
| R07 | C100 | 2026-12 | P2 | K05 | VND | EA | 400000 | 200000 | 2 |
| R08 | C200 | 2026-11 | P1 | K01 | USD | EA | 10000 | 7000 | 2 |
| R09 | C200 | 2026-11 | P2 | K02 | USD | EA | 20000 | 10000 | 1 |
| R10 | C200 | 2026-12 | P1 | K01 | USD | EA | -5000 | -3500 | -1 |
| R11 | C100 | 2026-11 | P3 | K06 | VND | KG | 900000 | 600000 | 3 |
| R12 | C100 | 2026-12 | P3 | K06 | VND | KG | 400000 | 300000 | 1 |

Không phải mọi bảng SAP đều chứa amount ở scale này. Khi áp dụng thật, xác nhận đơn vị lưu, currency decimal, kiểu số và semantics trước; không lấy quy ước minor của fixture làm công thức đọc ACDOCA, CDS hay mọi currency.

### 2.3 Đường cơ sở trước tổng hợp

Có 12 dòng, 12 khóa fact. Theo company/currency:

| Company/Currency | Số fact | NetMinor | CostMinor | MarginMinor | Khách hàng phân biệt |
|---|---:|---:|---:|---:|---:|
| C100/VND | 9 | 4100000 | 2630000 | 1470000 | 6 |
| C200/USD | 3 | 25000 | 13500 | 11500 | 2 |

Hai tổng tiền tệ phải được trình bày tách biệt. Số khách hàng toàn population bằng 8 theo khóa đã chốt, nhưng không có một tổng amount “4125000” được nghiệm thu. Cộng các số nguyên chỉ vì cùng kiểu dữ liệu không tạo ra cùng đơn vị đo.

Quantity tương ứng là C100/EA=23, C100/KG=4, C200/EA=2. Không có quantity hợp lệ bằng 27 cho C100 nếu bỏ unit; `23 EA + 4 KG` không phải 27 đơn vị chung.

## 3. Chọn phép kiểm theo loại measure

### 3.1 Số phát sinh cộng được trong các tập rời nhau

Với cùng currency và cùng hợp đồng scope, `SUM(NetMinor)` và `SUM(CostMinor)` được cộng giữa các nhóm không giao nhau. Margin tiền có tính tuyến tính:

`SUM(NetMinor − CostMinor) = SUM(NetMinor) − SUM(CostMinor)`.

Đẳng thức đúng khi cả hai phía dùng đúng cùng tập dòng và NULL policy. Nếu cost của một dòng chưa biết rồi bị bỏ qua trong tổng cost, phép trừ hai tổng có thể trả số đẹp nhưng không đại diện cho population đủ điều kiện tính margin. Trong fixture chính, cả 12 dòng có đủ số nguyên hợp lệ; ca NULL được thử riêng và bị chặn trước khi tính.

Không thể suy từ tính cộng của amount rằng kết quả join cũng đúng. R01 nhân đôi và R02 bị thay một payload bù có thể vẫn giữ một số tổng. Cổng dữ liệu chi tiết phải giữ đầy đủ khóa, multiplicity và payload rồi mới dùng tính cộng để hồi tổng.

### 3.2 Tỷ lệ phải tính lại tại grain của ô

Định nghĩa lab:

`MarginRate(G) = [SUM_G(NetMinor) − SUM_G(CostMinor)] / SUM_G(NetMinor)`.

Ví dụ C100/P1/tháng 11: margin 540000, net 1500000, tỷ lệ 36%. R01 có 40%, R02 có 20%; trung bình hai tỷ lệ là 30%, không phải 36%. Cả hai đều là phép tính có thể thực hiện, nhưng câu hỏi khác nhau.

Tổng C100 là `1470000 / 4100000 = 147/410`, xấp xỉ **35,8536585%**. Không cộng tỷ lệ ba sản phẩm; không cộng hai tỷ lệ tháng; không lấy trung bình chúng nếu hợp đồng yêu cầu tỷ suất trên toàn net. Để cuộn nhóm an toàn, mang tử số và mẫu số chưa làm tròn rồi tính lại ở nhóm cha.

Với net âm, tỷ lệ có thể vẫn xác định về số học. C200 tháng 12 có margin −1500 và net −5000, tỷ lệ 30%. Điều đó không có nghĩa có doanh thu bán mới dương; nhãn trả lại và dấu của base measures vẫn cần được thấy. Với các doanh nghiệp không muốn trình bày tỷ lệ khi net âm, phải chốt một policy khác và giữ số tiền gốc để giải trình.

### 3.3 Chia 0 là trạng thái, không phải một tỷ lệ 0%

C100/P2/tháng 11 có quantity `1 − 1 + 0 = 0` nhưng net `500000 − 200000 + 0 = 300000`. Vì thế:

- MarginMinor=180000 và MarginRate=60% vẫn xác định.
- Net/Qty chưa xác định do mẫu số bằng 0.
- Không được thay UnitNet bằng 0 rồi tuyên bố hàng hóa có đơn giá bằng 0.
- Loại toàn nhóm khỏi population để tránh lỗi cũng làm biến mất 300000 net.

R05 tự nó có net=0, cost=0 và qty=0: không có tỷ lệ/đơn giá xác định theo policy, nhưng đây vẫn là fact hợp lệ, vẫn có key và customer K04. Phải kiểm sự hiện diện của nó riêng khỏi tổng tiền.

### 3.4 Distinct count: hợp tập trước khi đếm

C100 có các tập customer:

- Tháng 11: K01, K02, K03, K04, K06 → 5.
- Tháng 12: K01, K05, K06 → 3.
- Cả hai tháng: K01…K06 → 6, **không phải 8**.

Theo product, C100/P1 có 2, P2 có 4, P3 có 1; tổng ba con số là 7 nhưng union vẫn 6. K01 thuộc cả P1/P2. Số fact, số product-customer pair và số customer là ba grain khác nhau.

Nếu chỉ muốn khách hàng có ít nhất một dòng net dương, C100 có K01/K02/K05/K06 → 4. K03 chỉ trả lại và K04 chỉ có dòng 0 bị loại theo policy đó; đây không phải cách “sửa” count 6 mà là chỉ tiêu khác. Phải đặt tên và nêu tiêu chí rõ.

Đừng đồng nhất mọi nhãn COUNT giữa SQL, graphical aggregation, measure và exception aggregation. Tài liệu measure của SAP mô tả COUNT là đếm giá trị phân biệt; cấu hình đó không thay được hợp đồng “đếm dòng” hay “đếm bộ khóa ghép”. [SAP: Specify Measures to Analyze](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/specify-measures-to-analyze-33f7f29.md)

### 3.5 Đơn vị đi cùng số đo

Amount phải gắn currency; quantity phải gắn unit. SAP cung cấp semantic types Amount with Currency và Quantity with Unit, liên kết tới cột đơn vị thích hợp. Đây là metadata quan trọng nhưng không phải bằng chứng phép cộng chéo đơn vị đã trở nên hợp lệ. [SAP: Specify Semantic Types for Measures and Attributes](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/specify-semantic-types-for-measures-and-attributes-f7272c0.md)

Trong lab, chỉ tính Net/Qty khi một ô có đúng một currency, một unit và quantity tổng khác 0. C100 tổng có hai unit nên không công bố UnitNet chung, dù MarginRate ở C100/VND vẫn có nghĩa. Một tỷ lệ margin dùng tiền/tiền khác bản chất với giá dùng tiền/quantity.

Không tự quy đổi KG sang EA hoặc USD sang VND. Nếu cần conversion, phải có bảng rate/factor, ngày hiệu lực, hướng quy đổi, population và policy rounding riêng. Việc ẩn cột Currency/Unit trong table không biến đổi các giá trị nguồn.

## 4. Ma trận kỳ vọng ở ba cấp chi tiết

### 4.1 Cấp nhóm Month–Product, giữ company/currency/unit

Bảng được tính trước từ dữ kiện nguồn, không lấy output đang kiểm làm chuẩn cho chính nó. `Qty=0` tại dòng P2 tháng 11 được giữ nguyên.

| Company | Month | Product | Currency | Unit | Rows | NetMinor | CostMinor | MarginMinor | Qty | Customers |
|---|---|---|---|---|---:|---:|---:|---:|---:|---:|
| C100 | 2026-11 | P1 | VND | EA | 2 | 1500000 | 960000 | 540000 | 15 | 2 |
| C100 | 2026-11 | P2 | VND | EA | 3 | 300000 | 120000 | 180000 | 0 | 3 |
| C100 | 2026-11 | P3 | VND | KG | 1 | 900000 | 600000 | 300000 | 3 | 1 |
| C100 | 2026-12 | P1 | VND | EA | 1 | 600000 | 450000 | 150000 | 6 | 1 |
| C100 | 2026-12 | P2 | VND | EA | 1 | 400000 | 200000 | 200000 | 2 | 1 |
| C100 | 2026-12 | P3 | VND | KG | 1 | 400000 | 300000 | 100000 | 1 | 1 |
| C200 | 2026-11 | P1 | USD | EA | 1 | 10000 | 7000 | 3000 | 2 | 1 |
| C200 | 2026-11 | P2 | USD | EA | 1 | 20000 | 10000 | 10000 | 1 | 1 |
| C200 | 2026-12 | P1 | USD | EA | 1 | -5000 | -3500 | -1500 | -1 | 1 |

Có 9 nhóm, tổng cột Rows=12. Không được nhầm 9 dòng kết quả với 9 fact. Product P2 tháng 11 có 3 fact nhưng quantity tổng 0; một lần suppression theo quantity có thể che cả nhóm nếu người xem chỉ nhìn một measure.

### 4.2 Cấp Company–Month–Currency

| Company | Month | Currency | Rows | NetMinor | CostMinor | MarginMinor | MarginRate chính xác | Customers |
|---|---|---|---:|---:|---:|---:|---|---:|
| C100 | 2026-11 | VND | 6 | 2700000 | 1680000 | 1020000 | 17/45 | 5 |
| C100 | 2026-12 | VND | 3 | 1400000 | 950000 | 450000 | 9/28 | 3 |
| C200 | 2026-11 | USD | 2 | 30000 | 17000 | 13000 | 13/30 | 2 |
| C200 | 2026-12 | USD | 1 | -5000 | -3500 | -1500 | 3/10 | 1 |

Các tỷ lệ là phân số không nhân 100; 17/45 tương ứng khoảng 37,7778%. C100 tháng 11 và tháng 12 đều có EA/KG, nên Qty tổng và UnitNet chung của hai ô này bị gắn `MIXED_UNIT`, không lấy tổng 15+0+3 như quantity chung.

### 4.3 Cấp Company–Currency và grain bị bỏ

| Phép kiểm | Expected | Phản ví dụ cần chặn |
|---|---|---|
| C100/VND MarginRate | 147/410 | AVG hai tỷ lệ tháng hoặc SUM tỷ lệ sản phẩm |
| C200/USD MarginRate | 23/50 = 46% | AVG 43,3333% và 30% thành 36,6667% |
| C100 distinct customer | 6 | Cộng tháng thành 8 hoặc product thành 7 |
| Toàn population distinct customer | 8 | Dùng mã K01…K06 không có namespace thành 6 |
| C100 Quantity | EA=23; KG=4, không có một scalar chung | Cộng thành 27 |
| Grand amount bỏ Currency | Không xác định một amount chung | Cộng 4100000 VND với 25000 minor USD |
| C100/P2/tháng 11 UnitNet | NULL kèm DIV0 | Trả 0 hoặc bỏ nhóm |

Một ô tổng hiển thị `*`, trống, error hoặc giá trị khác cần được truy ngược tới policy/cấu hình của đúng tầng. Oracle dùng các flag tường minh để người học thấy lý do, không hứa rằng giao diện SAP luôn hiển thị đúng các chuỗi này.

## 5. Snapshot: số tồn không phải phát sinh

### 5.1 Tập dữ liệu độc lập, không join vào sales

Stock fixture có manifest `SYN_STOCK_C17`, cùng phạm vi hệ thống lab nhưng grain khác: **một warehouse/product/unit tại một ngày ảnh**. Dữ liệu này không được cộng hoặc join tùy tiện vào 12 fact bán hàng; nó dùng để kiểm một loại measure khác.

| Date | Warehouse | Product | Unit | ClosingQty |
|---|---|---|---|---:|
| 2026-11-30 | W1 | P1 | EA | 10 |
| 2026-11-30 | W1 | P2 | EA | 4 |
| 2026-11-30 | W2 | P1 | EA | 20 |
| 2026-11-30 | W2 | P2 | EA | 6 |
| 2026-12-31 | W1 | P1 | EA | 8 |
| 2026-12-31 | W1 | P2 | EA | 5 |
| 2026-12-31 | W2 | P1 | EA | 25 |
| 2026-12-31 | W2 | P2 | EA | 7 |

Hợp đồng lab là **ảnh đầy đủ cùng ngày chung** cho bốn warehouse-product, không phải carry-forward theo ngày cuối riêng mỗi member.

- Ngày 30/11: 40 EA.
- Ngày 31/12: 45 EA.
- Closing của cửa sổ hai ngày: 45 EA theo chính sách chọn ảnh 31/12 đầy đủ.
- SUM cả 8 dòng=85 EA là tổng hai ảnh, không phải tồn cuối kỳ.
- MAX của các dòng=25 EA là tồn của một member, không phải tổng tồn cuối kỳ.

Không thể chữa bằng MAX của các tổng ngày: ở fixture gốc MAX(40,45)=45 tình cờ đúng. Trong ca độc lập, W2/P1 ngày 31/12 giảm từ 25 xuống 5; closing thực là 25 còn MAX tổng ngày là 40. Ca này buộc người kiểm phân biệt “lớn nhất” với “cuối cùng”.

### 5.2 Thiếu ảnh cuối không bằng tồn 0

Bỏ dòng W2/P2 của 31/12:

- Cộng các dòng có mặt ở ngày cuối chỉ được 38, không có quyền gọi đây là closing toàn kho.
- Chọn last từng member tới 31/12 rồi cộng lấy giá trị cũ 6 của W2/P2 → 44. Đây là **chính sách carry riêng** và trộn hai ngày ảnh, không đáp ứng hợp đồng cùng ngày.
- Expected đầy đủ 45 không được tự bù bằng cách điền 7 từ trí nhớ vào actual.
- Kết luận đúng cho common-date close là HOLD/INCOMPLETE_SNAPSHOT; cần nguồn bổ sung hoặc một hợp đồng khác được phê duyệt.

Khi thiết kế exception aggregation trên SAP, phải liên kết Date, member grain, hướng First/Last và đường consumer với tài liệu phiên bản. Thành công của phép chọn snapshot trong JavaScript không chứng minh một cấu hình SAP đã được tạo, đã chạy đúng hay được giữ khi đổi drill.

### 5.3 Thời gian nghiệp vụ và thời gian biết dữ liệu

Snapshot “31/12” và lần nạp “02/01” không phải một thời điểm. Nếu có bản sửa của ảnh 31/12 được nhận ngày 03/01, cần phân biệt báo cáo theo dữ liệu đã biết ngày 02/01 với bản restatement. Không append hai phiên bản của cùng ảnh rồi SUM vì đó sẽ nhân số tồn. Bài chưa mô phỏng bitemporal hoặc retention thật; nó chỉ dùng một phiên bản được chốt và thử ca thiếu ảnh một cách tường minh.

## 6. Oracle tự chứa: kiểm kết quả và ca sai trong bộ nhớ

### 6.1 Đọc đúng phạm vi của mã

Mã dưới đây có hai đầu vào tổng hợp: 12 fact phát sinh và 8 dòng stock. Các số expected của nhóm được nhập thành hằng riêng từ bảng tính tay; không gọi cùng một hàm tổng hợp hai lần rồi đặt một lần tên expected, lần còn lại tên actual. Baseline chi tiết là tập chứng từ ban đầu bất biến theo hợp đồng. Candidate được tạo thành bản sao để thử từng lỗi độc lập.

Đơn vị tiền trong mã vẫn là **minor units**; `price` trả phân số minor/unit, không tự đổi USD cent thành USD. Hàm phần trăm chỉ làm tròn khi hiển thị. Các tổng số nguyên nằm trong miền safe integer của fixture; không suy miền này thành thiết kế decimal cho dữ liệu sản xuất.

`Set` chỉ là cấu trúc minh họa union chính xác ở bộ dữ liệu nhỏ; bài không đề nghị kéo danh sách khách hàng thật về máy để cuộn số đo lớn. `MIXED_CURRENCY`, `MIXED_UNIT`, `DIV0` là flag của oracle, không phải tên exception gốc của SAP.

```javascript
// SYNTHETIC ONLY. Node.js; no network, SAP API, database or file writes.
const assert = (ok, label) => { if (!ok) throw new Error(label); };
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const eq = (a, b, label) => assert(same(a, b), label);
const clone = x => structuredClone(x);
const throws = (fn, label) => {
  let caught = false;
  try { fn(); } catch (e) { caught = String(e.message).includes(label); }
  assert(caught, 'EXPECTED_' + label);
};
const fixture = [
 ['R01','C100','2026-11','P1','K01','VND','EA',1200000,720000,12],
 ['R02','C100','2026-11','P1','K02','VND','EA',300000,240000,3],
 ['R03','C100','2026-11','P2','K01','VND','EA',500000,200000,1],
 ['R04','C100','2026-11','P2','K03','VND','EA',-200000,-80000,-1],
 ['R05','C100','2026-11','P2','K04','VND','EA',0,0,0],
 ['R06','C100','2026-12','P1','K01','VND','EA',600000,450000,6],
 ['R07','C100','2026-12','P2','K05','VND','EA',400000,200000,2],
 ['R08','C200','2026-11','P1','K01','USD','EA',10000,7000,2],
 ['R09','C200','2026-11','P2','K02','USD','EA',20000,10000,1],
 ['R10','C200','2026-12','P1','K01','USD','EA',-5000,-3500,-1],
 ['R11','C100','2026-11','P3','K06','VND','KG',900000,600000,3],
 ['R12','C100','2026-12','P3','K06','VND','KG',400000,300000,1]
];
const facts = fixture.map((a, i) => {
  const [id, company, month, product, customer, currency, unit, net, cost, qty] = a;
  return {id, sys:'S4_LAB', client:'100', ledger:'0L', year:'2026',
    document:String(i + 1).padStart(6,'0'), item:'001',
    company, month, product, customer, currency, unit, net, cost, qty};
});
const keyFields = ['sys','client','ledger','company','year','document','item'];
const payloadFields = ['month','product','customer','currency','unit','net','cost','qty'];
const tuple = (r, fields) => JSON.stringify(fields.map(k => r[k]));
const fkey = r => tuple(r, keyFields);
const ckey = r => tuple(r, ['sys','client','company','customer']);
const textOK = v => typeof v === 'string' && v.length > 0 && v.trim() === v;
function gate(rows) {
  const seen = new Set();
  for (const r of rows) {
    assert(keyFields.every(k => textOK(r[k])), 'BAD_KEY');
    assert(['month','product','customer'].every(k => textOK(r[k])), 'BAD_ATTRIBUTE');
    assert(r.sys==='S4_LAB' && r.client==='100' && r.ledger==='0L' &&
      r.year==='2026' && ['C100','C200'].includes(r.company) &&
      ['2026-11','2026-12'].includes(r.month), 'OUTSIDE_CONTRACT');
    assert(['VND','USD'].includes(r.currency), 'BAD_CURRENCY');
    assert(['EA','KG'].includes(r.unit), 'BAD_UNIT');
    assert(['net','cost','qty'].every(k => Number.isSafeInteger(r[k])), 'BAD_NUMBER');
    assert(!seen.has(fkey(r)), 'DUP_FACT'); seen.add(fkey(r));
  }
}
function detailDiff(candidate) {
  gate(candidate);
  const exp = new Map(facts.map(r => [fkey(r), tuple(r, payloadFields)]));
  const act = new Map(candidate.map(r => [fkey(r), tuple(r, payloadFields)]));
  let missing=0, extra=0, changed=0;
  for (const [k,v] of exp) {
    if (!act.has(k)) missing++;
    else if (act.get(k)!==v) changed++;
  }
  for (const k of act.keys()) if (!exp.has(k)) extra++;
  return {missing, extra, changed};
}
function emptyState() {
  return {rows:0, net:0, cost:0, qty:0,
    currencies:new Set(), units:new Set(), customers:new Set()};
}
function add(s, r) {
  s.rows++; s.net+=r.net; s.cost+=r.cost; s.qty+=r.qty;
  assert([s.net,s.cost,s.qty].every(Number.isSafeInteger), 'SUM_OVERFLOW');
  s.currencies.add(r.currency); s.units.add(r.unit); s.customers.add(ckey(r));
  return s;
}
function states(rows, dimensions) {
  gate(rows);
  const m=new Map();
  for (const r of rows) {
    const k=tuple(r,dimensions);
    if (!m.has(k)) m.set(k, emptyState());
    add(m.get(k),r);
  }
  return m;
}
function merge(list) {
  const s=emptyState();
  for (const a of list) {
    s.rows+=a.rows; s.net+=a.net; s.cost+=a.cost; s.qty+=a.qty;
    for (const k of ['currencies','units','customers']) for (const v of a[k]) s[k].add(v);
  }
  assert([s.net,s.cost,s.qty].every(Number.isSafeInteger),'SUM_OVERFLOW');
  return s;
}
function fraction(n,d) {
  if (d===0) return null;
  let a=BigInt(n), b=BigInt(d);
  if (b<0n) {a=-a; b=-b;}
  let x=a<0n?-a:a, y=b;
  while(y!==0n) [x,y]=[y,x%y];
  return String(a/x)+'/'+String(b/x);
}
function percent2(n,d) {
  if (d===0) return null;
  let a=BigInt(n), b=BigInt(d);
  if(b<0n){a=-a;b=-b;}
  const sign=a<0n?'-':''; if(a<0n)a=-a;
  const scaled=a*10000n;
  let q=scaled/b; if((scaled%b)*2n>=b)q++;
  return sign+String(q/100n)+'.'+String(q%100n).padStart(2,'0')+'%';
}
function finish(s) {
  const flags=[];
  const moneyOK=s.rows>0 && s.currencies.size===1;
  const qtyOK=s.rows>0 && s.units.size===1;
  if(s.rows===0) flags.push('NO_ROWS');
  if(s.currencies.size>1) flags.push('MIXED_CURRENCY');
  if(s.units.size>1) flags.push('MIXED_UNIT');
  const net=moneyOK?s.net:null, cost=moneyOK?s.cost:null;
  const margin=moneyOK?s.net-s.cost:null, qty=qtyOK?s.qty:null;
  if(moneyOK && net===0)flags.push('NET_DIV0');
  if(moneyOK && qtyOK && qty===0)flags.push('QTY_DIV0');
  return {rows:s.rows,net,cost,margin,qty,customers:s.customers.size,
    marginRate:moneyOK?fraction(margin,net):null,
    marginDisplay:moneyOK?percent2(margin,net):null,
    price:moneyOK&&qtyOK?fraction(net,qty):null, flags};
}
function report(rows, dimensions) {
  return [...states(rows,dimensions)].sort(([a],[b])=>a.localeCompare(b))
    .map(([key,s])=>({key:JSON.parse(key),...finish(s)}));
}
const at = (rows, dimensions, key) => {
  const a=report(rows,dimensions).find(r=>same(r.key,key));
  assert(a!==undefined,'GROUP_NOT_FOUND'); return a;
};
const D=['company','month','product','currency','unit'];
// Expected independently entered from the nine-row arithmetic table.
const expectedGroups = [
 ['C100','2026-11','P1','VND','EA',2,1500000,960000,540000,15,2],
 ['C100','2026-11','P2','VND','EA',3,300000,120000,180000,0,3],
 ['C100','2026-11','P3','VND','KG',1,900000,600000,300000,3,1],
 ['C100','2026-12','P1','VND','EA',1,600000,450000,150000,6,1],
 ['C100','2026-12','P2','VND','EA',1,400000,200000,200000,2,1],
 ['C100','2026-12','P3','VND','KG',1,400000,300000,100000,1,1],
 ['C200','2026-11','P1','USD','EA',1,10000,7000,3000,2,1],
 ['C200','2026-11','P2','USD','EA',1,20000,10000,10000,1,1],
 ['C200','2026-12','P1','USD','EA',1,-5000,-3500,-1500,-1,1]
];
const groupTable = rows => report(rows,D).map(r=>
  [...r.key,r.rows,r.net,r.cost,r.margin,r.qty,r.customers]);
gate(facts);
eq(detailDiff(facts),{missing:0,extra:0,changed:0},'BASELINE_DETAIL');
eq(groupTable(facts),expectedGroups,'ALL_NINE_GROUPS');
const c100=facts.filter(r=>r.company==='C100');
const c200=facts.filter(r=>r.company==='C200');
const c100Result=report(c100,['company','currency'])[0];
eq([c100Result.rows,c100Result.net,c100Result.cost,c100Result.margin,
  c100Result.customers,c100Result.marginRate,c100Result.marginDisplay],
 [9,4100000,2630000,1470000,6,'147/410','35.85%'],'C100_TOTAL');
assert(c100Result.qty===null && c100Result.price===null &&
  c100Result.flags.includes('MIXED_UNIT'),'UNIT_NOT_ADDED');
const c200Result=report(c200,['company','currency'])[0];
eq([c200Result.rows,c200Result.net,c200Result.cost,c200Result.margin,
 c200Result.qty,c200Result.customers,c200Result.marginRate],
 [3,25000,13500,11500,2,2,'23/50'],'C200_TOTAL');
const mixed=report(facts,[])[0];
assert(mixed.net===null && mixed.marginRate===null && mixed.customers===8 &&
 mixed.flags.includes('MIXED_CURRENCY'),'NO_MIXED_MONEY');
const p1=at(facts,D,['C100','2026-11','P1','VND','EA']);
eq(p1.marginRate,'9/25','RATIO_OF_SUMS_36_PERCENT');
assert(3/10!==9/25,'MEAN_OF_40_AND_20_IS_DIFFERENT');
const p2=at(facts,D,['C100','2026-11','P2','VND','EA']);
eq([p2.net,p2.qty,p2.marginRate,p2.price],[300000,0,'3/5',null],'DIV0_GROUP');
assert(p2.flags.includes('QTY_DIV0'),'DIV0_HAS_FLAG');
const r05=report(facts.filter(r=>r.id==='R05'),[])[0];
eq([r05.rows,r05.customers,r05.marginRate,r05.price],[1,1,null,null],'ZERO_IS_PRESENT');
const months=report(c100,['month','currency']);
eq(months.map(r=>[r.key[0],r.net,r.cost,r.customers,r.marginRate]),[
 ['2026-11',2700000,1680000,5,'17/45'],
 ['2026-12',1400000,950000,3,'9/28']],'MONTH_EXPECTED');
eq(months.reduce((n,r)=>n+r.customers,0),8,'SUM_MONTH_COUNTS_WRONG_8');
eq(report(c100,['product','currency']).reduce((n,r)=>n+r.customers,0),7,
 'SUM_PRODUCT_COUNTS_WRONG_7');
eq(new Set(facts.map(r=>r.customer)).size,6,'BARE_CODE_WRONG_6');
eq(report(c100.filter(r=>r.net>0),[])[0].customers,4,'POSITIVE_POLICY_IS_DIFFERENT');
const merged=finish(merge([...states(c100,['month','product','currency','unit']).values()]));
eq(merged,c100ResultKeyless(),'SAFE_STATE_ROLLUP');
function c100ResultKeyless(){const {key,...a}=c100Result;return a;}
eq(report([...facts].reverse(),D),report(facts,D),'ROW_ORDER_INVARIANT');
const lostZero=facts.filter(r=>r.id!=='R05');
eq(report(lostZero,['company','currency']).map(r=>[r.net,r.cost]),
 report(facts,['company','currency']).map(r=>[r.net,r.cost]),'ZERO_LOSS_SAME_MONEY');
eq(detailDiff(lostZero),{missing:1,extra:0,changed:0},'ZERO_LOSS_FOUND');
const compensated=clone(facts);compensated[0].net+=100;compensated[1].net-=100;
eq(groupTable(compensated),expectedGroups,'PAYLOAD_ERRORS_HIDDEN_BY_ALL_GROUPS');
eq(detailDiff(compensated),{missing:0,extra:0,changed:2},'COMPENSATED_PAYLOAD_FOUND');
const wrongKey=clone(facts);wrongKey[4].document='999999';
eq(groupTable(wrongKey),expectedGroups,'WRONG_KEY_SAME_ALL_GROUPS');
eq(detailDiff(wrongKey),{missing:1,extra:1,changed:0},'WRONG_ZERO_KEY_FOUND');
throws(()=>gate([...facts,clone(facts[4])]),'DUP_FACT');
const badNumber=clone(facts);badNumber[0].net=null;
throws(()=>gate(badNumber),'BAD_NUMBER');
const badKey=clone(facts);badKey[0].document=null;
throws(()=>gate(badKey),'BAD_KEY');
const badCurrency=clone(facts);badCurrency[0].currency='';
throws(()=>gate(badCurrency),'BAD_CURRENCY');
const badUnit=clone(facts);badUnit[0].unit=null;
throws(()=>gate(badUnit),'BAD_UNIT');
// Stock fixture is separate. Common-date policy, NOT a SAP implementation.
const stockData=[
 ['2026-11-30','W1','P1','EA',10],['2026-11-30','W1','P2','EA',4],
 ['2026-11-30','W2','P1','EA',20],['2026-11-30','W2','P2','EA',6],
 ['2026-12-31','W1','P1','EA',8],['2026-12-31','W1','P2','EA',5],
 ['2026-12-31','W2','P1','EA',25],['2026-12-31','W2','P2','EA',7]
];
const stocks=stockData.map(([date,warehouse,product,unit,qty])=>
 ({date,warehouse,product,unit,qty}));
const stockKey=r=>tuple(r,['warehouse','product','unit']);
const members=[['W1','P1','EA'],['W1','P2','EA'],['W2','P1','EA'],['W2','P2','EA']]
 .map(JSON.stringify).sort();
function stockGate(rows){
 const seen=new Set();
 for(const r of rows){
  assert(/^2026-(11-30|12-31)$/.test(r.date),'BAD_STOCK_DATE');
  assert(members.includes(stockKey(r)) && Number.isSafeInteger(r.qty),'BAD_STOCK_ROW');
  const k=JSON.stringify([r.date,stockKey(r)]);
  assert(!seen.has(k),'DUP_STOCK');seen.add(k);
 }
}
function commonClose(rows,date){
 stockGate(rows);const selected=rows.filter(r=>r.date===date);
 eq(selected.map(stockKey).sort(),members,'INCOMPLETE_SNAPSHOT');
 return selected.reduce((n,r)=>n+r.qty,0);
}
function carryClose(rows,date){
 stockGate(rows);const m=new Map();
 for(const r of rows.filter(r=>r.date<=date)){
  const k=stockKey(r);if(!m.has(k)||m.get(k).date<r.date)m.set(k,r);
 }
 eq([...m.keys()].sort(),members,'INCOMPLETE_MEMBERS');
 return [...m.values()].reduce((n,r)=>n+r.qty,0);
}
eq(commonClose(stocks,'2026-11-30'),40,'OPEN_STOCK');
eq(commonClose(stocks,'2026-12-31'),45,'CLOSE_STOCK');
eq(stocks.reduce((n,r)=>n+r.qty,0),85,'SUM_ALL_SNAPSHOTS_WRONG');
eq(Math.max(...stocks.map(r=>r.qty)),25,'MAX_ROW_WRONG');
const decreasing=clone(stocks);decreasing[6].qty=5;
eq(commonClose(decreasing,'2026-12-31'),25,'DECREASING_LAST_NOT_MAX');
eq(Math.max(...['2026-11-30','2026-12-31'].map(d=>commonClose(decreasing,d))),40,
 'MAX_DAY_TOTAL_WRONG');
const partialStock=stocks.filter((_,i)=>i!==7);
throws(()=>commonClose(partialStock,'2026-12-31'),'INCOMPLETE_SNAPSHOT');
eq(carryClose(partialStock,'2026-12-31'),44,'CARRY_IS_DIFFERENT_POLICY');
eq(partialStock.filter(r=>r.date==='2026-12-31').reduce((n,r)=>n+r.qty,0),38,
 'PARTIAL_DAY_NOT_CERTIFIED');
throws(()=>stockGate([...stocks,clone(stocks[7])]),'DUP_STOCK');
console.log('FACT rows=12 groups=9; C100 VND4100000 / margin 1470000 / customers6');
console.log('C200 USD25000 / margin11500 / customers2; all scoped customers8');
console.log('STOCK Nov40 Dec45; all85 wrong; partial38; carry 44 different');
console.log('ALL_SYNTHETIC_AGGREGATION_ASSERTIONS_PASSED');
```

### 6.2 Kết quả có thể tự đối chiếu

Nếu mọi assertion đạt, dòng cuối là `ALL_SYNTHETIC_AGGREGATION_ASSERTIONS_PASSED`. Không dùng sự xuất hiện của một dòng console đã gõ tay trong biên bản thay bằng việc chạy mã lấy từ bản Markdown được lưu; khi thực hành, phải xác minh chính nội dung đã lưu được chạy.

Các ca âm độc lập, không cộng dồn. Ví dụ `compensated` luôn bắt đầu từ baseline, không từ candidate đã mất R05. Điều này giữ được khả năng biết phép kiểm nào thực sự bắt lỗi.

| Ca | Tiền nhóm có thể khớp? | Cổng vẫn phải không đạt |
|---|---|---|
| Thiếu R05 | Có, cả net và cost không đổi | Detail missing=1; count/population/customer thay đổi |
| R01 tăng net 100, R02 giảm 100 | Có, mọi nhóm trong bảng 9 dòng vẫn khớp | Hai payload chi tiết sai |
| Đổi document của R05 | Có, count và mọi giá trị nhóm cũng giữ nguyên | Thiếu một key, thừa một key |
| Lặp R05 | Tiền không đổi | Trùng full fact key trước aggregation |
| Net NULL | SQL tổng có thể bỏ qua nếu không kiểm | BAD_NUMBER; không coi NULL là 0 |
| Bỏ namespace khách hàng | Không đổi amount | Distinct 6 thay vì 8 toàn population |
| Cộng các snapshot | Tổng số học 85 tính được | Không đáp ứng closing 45 |
| Thiếu ảnh W2/P2 cuối | Các dòng có mặt cộng được 38 | Snapshot thiếu; carry 44 là policy khác |

`detailDiff` yêu cầu key duy nhất; duplicate được chặn bởi `gate` trước khi dùng Map. Nếu bỏ cổng này, Map có thể ghi đè một bản sao khiến so sánh có vẻ sạch. Oracle không phải một engine set/bag comparison tổng quát cho schema bất kỳ; nó đủ cho khóa và payload đã công bố của bài.

### 6.3 Những gì oracle không chứng minh

Mã không mô phỏng optimizer, SQL precision/overflow của HANA, association navigation, pushdown, cache, biến analytic model, ngữ nghĩa empty result trên consumer, quyền theo audience hoặc code của SAP. Nó không đặt exception aggregation vào model và cũng không kiểm First/Last trên các chiều thực của một tenant.

Nó chỉ chứng minh các hằng đầu vào, phép tính và cổng quyết định của fixture. Khi oracle đạt mà preview khác, cần kiểm hợp đồng và từng tầng, không sửa expected để chạy theo preview. Khi preview và oracle đồng ý, vẫn chưa đủ khẳng định nguồn thật đúng cut hay người xem thật có cùng population.

## 7. Thiết kế phép kiểm trên các tầng Datasphere

### 7.1 Lập ma trận trước khi xem số trên giao diện

Một lần kiểm tra cần giữ cố định: manifest nguồn, model definition/version, scope, audience, variables, filters, currency/unit, hierarchy selection nếu có và cấu hình trình bày. Đổi một trong các yếu tố đó thì tạo một case khác; không so ô tổng của hai truy vấn khác population rồi gán ngay lỗi cho công thức.

| Case truy vấn lab | Grain cần quan sát | Expected tối thiểu | Cổng cần phân biệt |
|---|---|---|---|
| Q01 | Full fact key và payload | 12 dòng/12 key, không thiếu/thừa/lặp/sai | Chi tiết là baseline, không dùng amount thay key |
| Q02 | Company/Month/Product/Currency/Unit | 9 nhóm ở mục 4.1, Rows hồi về 12 | SourceRows khác số nhóm |
| Q03 | Company/Month/Currency | 4 nhóm ở mục 4.2 | Tỷ lệ tính từ base totals; mixed unit không có Qty scalar |
| Q04 | Company/Currency | C100 4100000/2630000; C200 25000/13500 | Tách tiền và namespace |
| Q05 | C100, bỏ Month khỏi drill | Distinct customer 6 | Không cộng 5 và 3 thành 8 |
| Q06 | C100, bỏ Product khỏi drill | Distinct customer 6 | Không cộng 2, 4, 1 thành 7 |
| Q07 | Bỏ toàn bộ chiều | Customer 8; không có amount chung | Mixed currency được xử lý theo hợp đồng |
| Q08 | Stock ngày 31/12, member chi tiết | 4 member, 45 EA | Ảnh đủ cùng ngày |
| Q09 | Stock cửa sổ gồm cả hai ảnh | Closing 45 EA theo common-date contract | SUM 85, MAX row 25 đều sai |
| Q10 | R05 hoặc nhóm P2 tháng 11 | Key vẫn hiện diện, DIV0 có lý do | Suppression không phải bằng chứng mất nguồn |
| Q11 | Chỉ population C100 | Không xuất hiện C200, Customer 6 | Không nới quyền để làm kết quả khớp full |
| Q12 | Thay thứ tự dòng hoặc đổi trục | Kết quả cùng key/payload không đổi | Không dựa vị trí dòng để so |

Các ID Q01…Q12 là mã hồ sơ của bài, không phải tên API hoặc chức năng gốc trong SAP. Các trường có chữ “Expected” không được chép sang “Observed” khi chưa có phép đọc được cho phép.

### 7.2 Từ base measures đến công thức của ô

Phác thảo thiết kế cho lab:

1. Giữ NetMinor và CostMinor ở fact, có dấu, đúng currency và grain dòng.
2. Với margin tiền, kiểm `net − cost` tại dòng và `sum(net) − sum(cost)` tại nhóm bằng hai phép tính độc lập.
3. Với MarginRate, tham chiếu các base total phù hợp ngữ nghĩa của ô; dùng Q02/Q03/Q04 để thách thức việc tỷ lệ đã bị tính rồi SUM từ nguồn.
4. Giữ Qty gắn unit; UnitNet chỉ được xét tại scope đơn vị phù hợp. Không chữa mixed unit bằng cách gán một unit label cho tổng đã trộn.
5. Đếm khách theo member identity có namespace đã duyệt; xem lại exception dimension/cấu hình count cho đúng tầng, không chuyển một cột numeric mang mã customer thành measure SUM.
6. Xử lý stock ở hợp đồng thời gian riêng; không dùng cùng cấu hình cộng của flow measures cho số tồn.

Mỗi bước là **ý định thiết kế cần kiểm**, không phải bảo đảm cú pháp cấu hình chính xác cho mọi phiên bản. Khi lựa chọn analytic model không diễn đạt được policy bắt buộc, giữ HOLD và thiết kế lớp nguồn/measure thích hợp đã được duyệt. Không ép ngữ nghĩa nghiệp vụ chạy theo tập tùy chọn đang có trên một màn hình.

### 7.3 SQL blueprint chỉ đọc để đối chiếu base totals

Ví dụ dưới đây giả định một relation tổng hợp `LAB_F_C17` đã có đúng 12 dòng và các cột nêu trong bài. Nó không tạo bảng, không nạp dữ liệu, không triển khai view và **chưa được validate/chạy trên SAP HANA**. Kiểu DECIMAL trong blueprint đủ cho số nhỏ của fixture, không phải chuẩn precision cho mọi dữ liệu nguồn.

Phép đọc thứ nhất tách rõ nhóm base rồi mới chia. Alias `InputRows` dùng COUNT(*) của SQL để đếm dòng. Nó không có nghĩa tương tự với mọi lựa chọn COUNT trong model editor.

```sql
-- DESIGN-ONLY. Synthetic relation; no tenant execution performed.
SELECT
    G."Company", G."Month", G."Product", G."Currency", G."Unit",
    G."InputRows", G."NetMinor", G."CostMinor", G."Qty",
    G."NetMinor" - G."CostMinor" AS "MarginMinor",
    CASE WHEN G."NetMinor" = 0 THEN NULL
         ELSE CAST(G."NetMinor" - G."CostMinor" AS DECIMAL(31,8))
              / G."NetMinor" END AS "MarginRateFraction",
    CASE WHEN G."Qty" = 0 THEN NULL
         ELSE CAST(G."NetMinor" AS DECIMAL(31,8)) / G."Qty"
         END AS "UnitNetMinor"
FROM (
    SELECT "Company", "Month", "Product", "Currency", "Unit",
           COUNT(*) AS "InputRows",
           SUM("NetMinor") AS "NetMinor",
           SUM("CostMinor") AS "CostMinor",
           SUM("Qty") AS "Qty"
    FROM "LAB_F_C17"
    GROUP BY "Company", "Month", "Product", "Currency", "Unit"
) G;
```

Relation này được giả định đã qua kiểm scope, NULL, full key và uniqueness. Nếu chưa qua, không có cơ sở dùng tổng của nó làm expected. Các hằng system/client/ledger/year được manifest cố định trong lab; khi thực tế có nhiều giá trị, đưa chúng vào phạm vi hoặc khóa nhóm đúng hợp đồng, không âm thầm bỏ.

Để đếm bộ khóa customer mà không nối chuỗi tùy tiện, phác thảo thứ hai tạo các tuple phân biệt trước. Cả field namespace và customer phải được kiểm không NULL/rỗng trước phép đọc.

```sql
-- DESIGN-ONLY. Count scoped customer tuples, not visible subtotals.
SELECT C."Company", COUNT(*) AS "DistinctCustomers"
FROM (
    SELECT "System", "Client", "Company", "Customer"
    FROM "LAB_F_C17"
    GROUP BY "System", "Client", "Company", "Customer"
) C
GROUP BY C."Company";
```

Expected là C100=6, C200=2. Nếu cần count toàn population, đếm 8 tuple sau bước nhóm trong, không cộng các count của một phân hoạch product có customer giao nhau. HANA phân biệt COUNT(*), COUNT(expression) và COUNT DISTINCT; NULL và duplicate vì vậy phải được kiểm theo đúng dạng sử dụng. [SAP HANA Cloud: COUNT Function](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-sql-reference-guide/count-function-aggregate)

Tại graphical aggregation, các cột không được tổng hợp tham gia grouping; một cột vô tình còn giữ lại có thể làm grain mịn hơn dự kiến. Kiểm danh sách group columns trước khi cho rằng công thức rate sai. [SAP: Aggregate Data in a Graphical View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/aggregate-data-in-a-graphical-view-7733250.md)

### 7.4 Preview phải giữ được ngữ cảnh để tái lập

SAP analytic preview cho phép drill rows/columns, filters, totals, zero suppression và variables; việc export kết quả còn phụ thuộc bảo vệ export của model. Lưu cấu hình quan sát cùng kết quả được phép là cần thiết để người khác hiểu ô đang kiểm. [SAP: Preview Data in an Analytic Model](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/preview-data-in-an-analytic-model-9f1fa73.md)

Thiết kế ghi nhận cho từng case:

- Technical model và phiên bản thực sự được tiêu thụ; đừng dùng tên file nguồn thay cho version bằng chứng.
- Chiều rows/columns, key/description đang hiển thị và mọi measure có mặt.
- Variables, filters, khoảng ngày, audience và trạng thái suppression/totals.
- Base values chưa format và giá trị hiển thị; decimal scale và percent formatting.
- Số dòng thuộc phạm vi bằng chứng; nếu chỉ có top-N hoặc giới hạn preview thì ghi là mẫu.
- Nguồn expected độc lập, mốc quan sát và cổng PASS/HOLD/UNKNOWN của đúng phạm vi.

Không yêu cầu người dùng bỏ bảo vệ export, nới DAC hoặc chia sẻ raw customer để lấy một file tiện so. Nếu không có quyền lấy bằng chứng đầy đủ, báo giới hạn và nhờ đúng chủ thể kiểm tại nơi dữ liệu được quản lý. Việc ảnh chụp không thấy chi tiết bị che không chứng minh nguồn không có chi tiết đó.

## 8. Các sai khác thường bị nhầm là lỗi tổng

### 8.1 Filter làm đổi population, suppression làm đổi phần nhìn thấy

Bỏ R05 khỏi hình hiển thị vì mọi measure đang chọn đều 0 không giống với việc R05 bị mất trong fact. Muốn phân biệt, dùng một case riêng chỉ đọc key/count được phép; giữ nguyên filter và version. Không tự kết luận suppression luôn chỉ tác động trình bày trên mọi consumer: phải ghi chính xác thiết lập và quan sát của đường dùng đang kiểm.

Tương tự, “chỉ xem P1/P3” có thể là một filter của tập tính toán hoặc chỉ là một lựa chọn hiển thị/xếp hạng ở consumer. Trong fixture, population C100 chỉ P1/P3 có net 3400000, cost 2310000, margin 1090000 và 3 customer. Toàn C100 vẫn có net 4100000 và 6 customer. Hai con số không mâu thuẫn nếu hợp đồng khác; cũng không được gắn cả hai nhãn “toàn công ty”.

Top-2 theo doanh thu C100 là P1=2100000 và P3=1300000. Nếu contract của total là tổng Top-2 thì 3400000; nếu total bao gồm cả P2 ngoài hai dòng trình bày thì 4100000. Cần xác minh contract và hành vi thực tế, không đổi công thức chỉ để total bằng tổng những dòng đang nhìn.

### 8.2 Làm tròn và tỷ lệ không được dùng để che sai gốc

C100 MarginRate chính xác là 147/410. Hiển thị 35,85% không thay tử số 1470000 hay mẫu số 4100000. Mở drill rồi tính lại từ các tỷ lệ đã hiển thị đã làm mất thông tin. Chênh lệch rounding chỉ được chấp nhận trong sai số phù hợp phép trình bày, không được dùng như tolerance chung cho amount sai 100 minor.

Nếu một báo cáo hiển thị scale nghìn, 4100000 có thể trông như 4100; đây không phải currency conversion. Nếu một field raw chứa fraction `0.358536…` mà bị nhân 100 ở cả formula lẫn formatting, giá trị có thể hiển thị sai một trăm lần. Ghi rõ cột nào chứa fraction và đâu là phần trăm hiển thị.

Đối chiếu phải có hai lớp: giá trị số trước format và representation sau format. Hai kết quả raw khác nhau có thể trùng khi làm tròn; hai string khác định dạng dấu phẩy/chấm có thể đại diện cùng một số. Không so riêng text của ô như payload số.

### 8.3 Tổng đúng do hai lỗi bù nhau

Ca compensated tăng R01 100 và giảm R02 100. Vì cùng company/month/product/currency/unit, **tất cả chín dòng nhóm** vẫn khớp, không chỉ grand total. Bảng báo cáo nhìn hoàn toàn đúng nhưng hai item sai. Vì vậy mục tiêu “kiểm nhiều cấp chi tiết” bao gồm cả fact key/payload, không dừng ở nhiều cách GROUP BY trên cùng dữ liệu lỗi.

Ngược lại, khi key/payload baseline đúng nhưng tỷ lệ total sai, có thể tập trung vào tầng aggregation/formula. Chuỗi cổng giúp định vị: phạm vi → dữ liệu chi tiết → base totals → công thức → exception/time → trình bày/consumer. Không sửa tất cả các tầng cùng lúc vì sẽ mất phản ví dụ chỉ ra nguyên nhân.

### 8.4 Phần rỗng, không có nhóm và zero là ba điều khác nhau

Không có fact nào cho C200/P3 trong fixture. Điều đó khác với P2/C100 tháng 11 có ba fact và quantity tổng bằng 0. Nếu tự dựng tất cả tổ hợp Company×Product rồi điền 0, báo cáo có thể tạo cảm giác mọi tổ hợp đã có chứng từ đủ; nếu bỏ mọi nhóm zero thì lại che sự hiện diện của R05.

Chính sách yêu cầu hiển thị nhóm không phát sinh là một yêu cầu bổ sung, cần danh mục và cách phân biệt `NO_FACTS` với `VALUE_ZERO`. Oracle không tự sinh tổ hợp vắng. Nó cũng không chọn cách SAP/consumer sẽ trình bày tất cả ô rỗng; phải kiểm trong đúng cấu hình được giao.

### 8.5 Audience không phải một biến kỹ thuật có thể bỏ qua

Người xem chỉ có C100 có thể đối chiếu đúng 4100000 VND và 6 customer, không cần và không được đòi thấy C200 chỉ để giống manifest full. Hồ sơ expected của họ phải có scope `C100`; khi so với `LAB_FULL`, cổng context phải báo không tương đương trước khi tính chênh lệch số liệu.

Một dimension ẩn khỏi table không mặc nhiên ẩn dữ liệu khỏi người có quyền, và một filter trong lab không phải bằng chứng cơ chế phân quyền thật đã được kiểm. Bài không tạo hay bypass quyền; nó chỉ yêu cầu gắn population với audience khi chứng nhận phép tính.

## 9. Sản phẩm mẫu: hồ sơ nghiệm thu MULTI_GRAIN_09

### 9.1 Câu chuyện đầu-cuối

Nhóm báo cáo muốn dùng một analytic model để xem doanh thu, margin, customer count theo tháng/sản phẩm và xem stock cuối cửa sổ. Người phân tích nhận hai manifest tổng hợp đã mô tả ở mục 2 và 5. Trước hết họ chốt grain và hai tập dữ liệu độc lập, sau đó tính bảng expected và đối chiếu phần số học của các case Q01…Q12 bằng mô hình bộ nhớ. Các thiết lập và hành vi preview/consumer vẫn chưa được thực hiện; hồ sơ giữ riêng phản ví dụ và kết luận cho từng loại measure.

Sản phẩm giao không phải chỉ một ảnh “tổng đã khớp”. Nó gồm bảng 9 nhóm, bảng 4 tháng-company, tổng currency, tập customer, cổng ratio/price và hồ sơ stock đủ ảnh. Một mục “runtime evidence” để trống có nhãn NOT_EXECUTED không làm mất giá trị của oracle, nhưng cấm nâng kết quả đó thành nghiệm thu tenant thật.

### 9.2 Các quyết định thiết kế có căn cứ

| Quyết định | Lý do | Bằng chứng cần giữ |
|---|---|---|
| Giữ chi tiết có full fact key trước khi so subtotal | Aggregate có thể che cả payload bù nhau và key zero bị đổi | Baseline 12 key; ca compensated và wrongKey |
| Giữ base net/cost và tính lại ratio tại grain ô | Mean/SUM của các tỷ lệ con không trả lời cùng câu hỏi | C100/P1/11 = 36%; C100 tổng = 147/410 |
| Đếm union của customer identity | Cùng khách xuất hiện nhiều tháng/product; mã trần còn đụng namespace | C100 6; toàn population 8; các tổng con sai 8/7/6 |
| Không trả scalar khi currency/unit không tương thích | Kiểu numeric không đủ chứng minh đơn vị giống nhau | Flag MIXED_CURRENCY/MIXED_UNIT; money theo currency |
| Tách stock sang common-date contract | SUM nhiều ảnh hoặc last mỗi member không phải cùng nghĩa | Nov40/Dec45; partial38; carry 44 khác policy |

Không quyết định nào tự cấp quyền deploy. Nếu một model thật dùng exception aggregation, cần bằng chứng cấu hình và query readback phù hợp; nếu chưa có, hồ sơ chỉ ở mức thiết kế và oracle.

### 9.3 Phiếu kết luận mẫu

```text
Artifact: MULTI_GRAIN_09 / SYNTHETIC / IN_MEMORY
Source sales manifest: SYN_AGG_C17
Source stock manifest: SYN_STOCK_C17
Audience: LAB_FULL (synthetic population only)
Sales baseline: 12 rows / 12 full fact keys
Product-month groups: 9; SourceRows sum=12
C100/VND: net=4100000; cost=2630000; margin=1470000 minor
C100 MarginRate: 147/410; display=35.85%; customers=6
C200/USD: net=25000; cost=13500; margin=11500 minor
C200 MarginRate: 23/50; customers=2
All scoped customers: 8; mixed-currency amount NOT DEFINED
Quantity: C100 EA=23, KG=4; C200 EA=2; no mixed-unit scalar
C100/P2/2026-11 UnitNet: NULL with QTY_DIV0
Stock common date: 2026-12-31; 4 member keys; closing=45 EA
Negative controls: lost zero, compensated payload, wrong key,
                   duplicates, NULL, namespace, stock gap all detected
Decision: PASS for the specified synthetic arithmetic and gate model
SAP model metadata / deployed version / consumer readback: NOT EXECUTED
Operational acceptance and publication: HOLD pending authorized evidence
```

Phần fixture PASS và phần vận hành HOLD không mâu thuẫn. Mỗi kết luận có đối tượng chứng minh khác nhau. Không thay NOT_EXECUTED bằng một ID giả, “Success” hoặc thời điểm của lần soạn bài.

### 9.4 Tiêu chí nghiệm thu khép kín sản phẩm mẫu

Chuỗi đầu-cuối của hồ sơ là chốt hai manifest → kiểm 12 fact và 8 dòng stock độc lập → lập expected tại từng grain → thách thức bằng ca âm → lưu phiếu có PASS fixture và HOLD vận hành. Bảng dưới là đầu ra quyết định đi kèm phiếu mục 9.3; không yêu cầu người học thực hiện bất kỳ truy vấn tenant nào.

| Given — Dữ kiện | When — Phép kiểm trên fixture | Then — Kết luận đúng phạm vi |
|---|---|---|
| SYN_AGG_C17, LAB_FULL và 12 fact đủ key/payload | So chi tiết trước khi tính Q02–Q04 | 12 key; 9 nhóm product-month; SourceRows hồi 12; C100/VND4100000 và C200/USD25000 minor giữ riêng |
| Base net/cost cùng tập tại mỗi ô | Tính MarginRate lại sau tổng hợp và xét mẫu số | P1/C100/tháng11 là 36%; C100 là 147/410; C200 là 23/50; không dùng SUM/AVG tỷ lệ con như kết quả tương đương |
| Customer identity có namespace theo manifest | Hợp tập khi bỏ Month hoặc Product | C100 có 6, toàn scope có 8; count con 8/7 hay mã trần 6 không thay thế đúng identity |
| SYN_STOCK_C17 với bốn member cùng ngày cuối | Chọn 31/12 rồi kiểm coverage trước tổng | Baseline closing 45 EA; thiếu W2/P2 giữ HOLD common-date, không gắn carry 44 thành ảnh cuối đủ |
| Ca mất R05, compensated hoặc wrongKey được thử độc lập | So full key/payload dù báo cáo nhóm có thể khớp | Giữ phát hiện detail và HOLD đúng ca; không sửa expected hoặc loại dòng 0 để làm bộ kiểm xanh |
| Chỉ có ảnh Top-2 hoặc chưa có runtime/version/audience đầy đủ | Đánh giá context trước so total với phần nhìn thấy | Fixture chỉ P1/P3 là 3400000; toàn C100 là 4100000; context UNKNOWN và vận hành HOLD, không đổi quyền hoặc bịa Observed |

### 9.5 Nhánh ngoại lệ và cách tiếp tục

- **Mất R05:** Giữ ca lỗi, trả missing key cho người phụ trách dữ liệu; không bỏ key khỏi expected chỉ vì amount không đổi.
- **Amount NULL hoặc trùng fact:** Dừng trước tổng hợp, ghi khóa/receipt và lý do trong phạm vi được phép; không gán 0 hay DISTINCT để qua cổng.
- **Tỷ lệ subtotal sai nhưng base totals đúng:** Giữ dữ liệu, kiểm đúng tầng formula/exception và population; không sửa signs nguồn để “cân” phần trăm.
- **Stock thiếu ngày cuối:** HOLD common-date closing; chủ dữ liệu xác minh ảnh thiếu hoặc đề xuất policy carry riêng. Không đưa 44 dưới nhãn ảnh 31/12 đầy đủ.
- **Chỉ có preview mẫu hoặc audience khác:** Giữ UNKNOWN cho phạm vi đầy đủ. Tính đúng trên phần nhìn thấy không chứng minh toàn bộ dữ liệu người khác được phép đọc.

Sau khi có một thay đổi được duyệt, chạy lại bộ case trên đúng manifest/definition mới và giữ lịch sử kết luận cũ. Không ghi đè biên bản HOLD bằng PASS mà thiếu mối liên hệ baseline và nguyên nhân đã xử lý.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Dấu hiệu hoặc hậu quả trong fixture | Cách sửa cụ thể |
|---|---|---|
| Cộng MarginRate của các dòng | Phần trăm phình ra, tổng không còn tỷ suất trên net | Giữ net/cost tiền; chia hai tổng đúng population |
| AVG tỷ lệ P1 tháng 11 | 30% thay vì 36% | Tính margin 540000 chia net 1500000; nếu muốn mean giao dịch phải đặt tên khác |
| Cộng distinct theo tháng/product | C100 thành 8 hoặc 7 thay vì 6 | Hợp customer keys rồi đếm ở grain total |
| Dùng mã K01… không namespace | Toàn population thành 6 thay vì 8 | Chốt identity và kiểm cross-company mapping |
| Cộng EA với KG hoặc VND với USD | Một scalar trông hợp lệ nhưng mất nghĩa | Giữ unit/currency; conversion phải có hợp đồng riêng |
| Gán 0 khi Qty tổng 0 | P2 tháng 11 được gắn đơn giá 0 dù net 300000 | Trả trạng thái chia 0, vẫn giữ base amounts và nhóm |
| Chỉ so các subtotal | Ca R01/R02 sai bù vẫn khớp mọi nhóm | Đối chiếu từng full key/payload trước phép cuộn |
| Xóa dòng 0 trước kiểm | R05 mất mà hai tổng tiền giữ nguyên | Kiểm count/key, distinct và policy suppression riêng |
| SUM cả hai ảnh stock | 85 được gọi là closing thay vì 45 | Chốt common date và kiểm đủ bốn member tại ngày đó |
| Dùng MAX để thay LAST | Ca stock giảm cho 40 thay vì closing 25 | Phân biệt thứ tự ngày với độ lớn; thử ca giảm |
| Carry âm thầm khi thiếu ảnh | 44 trộn ngày bị gắn nhãn ảnh cuối đủ | HOLD hợp đồng cùng ngày; chỉ carry khi policy khác được duyệt |
| Sửa total để bằng dòng đang thấy | Top-2 và total toàn công ty bị lẫn | Ghi filter/ranking/suppression và contract của ô tổng |

## Bài thực hành

Các bài dưới đây độc lập, dùng dữ liệu ở mục 2 và 5. Không gọi SAP thật hoặc thay bất kỳ model/table nào. Nộp bảng số, điều kiện kết luận và ca phản ví dụ; không chỉ nộp ảnh dòng PASS của oracle.

### Bài 1. Hồi tổng từ product-month

**Đầu vào:** Chín nhóm tại mục 4.1, population C100 toàn hai tháng.

**Yêu cầu:** Tính net, cost, margin và quantity theo unit; tính MarginRate chính xác. Nêu số nhóm trung gian, số fact được đại diện và lý do không được cộng customer counts để kết luận khách toàn C100. Đối chiếu với bảng nguồn, không lấy số hiển thị đã làm tròn làm đầu vào.

### Bài 2. Hai định nghĩa trung bình

**Đầu vào:** R01/R02 thuộc P1 tháng 11; tỷ lệ R01=40%, R02=20%. Sau đó xét toàn C100 theo hai tháng ở mục 4.2.

**Yêu cầu:** Tính mean tỷ lệ hai giao dịch và tỷ suất P1 trên net; viết đúng câu hỏi mà mỗi kết quả trả lời. Với C100 toàn kỳ, viết công thức tổng đúng bằng tử/mẫu, chỉ ra vì sao average hai tỷ lệ tháng không được thay thế công thức đó. Không cần làm tròn quá hai chữ số ở phần trình bày.

### Bài 3. Count của ai, trên population nào?

**Đầu vào:** Khóa customer theo manifest. So ba yêu cầu: C100 mọi fact; C100 chỉ khách có ít nhất một dòng net dương; toàn hai company mọi fact.

**Yêu cầu:** Liệt kê tập member cho từng yêu cầu, tính count, so với phép cộng count theo tháng/product. Thử một candidate chỉ dùng mã customer; giải thích vì sao thay policy identity không được coi là tối ưu kỹ thuật tương đương.

### Bài 4. Tổng vẫn đúng nhưng không đủ dữ liệu

**Đầu vào:** Ba ca riêng từ baseline: A bỏ R05; B tăng R01 net 100 và giảm R02 net 100; C đổi document của R05 thành `999999`. Giữ mọi trường khác không đổi.

**Yêu cầu:** Với mỗi ca, báo số fact/key, thiếu/thừa/sai payload, ảnh hưởng tiền và ảnh hưởng đến các nhóm 9 dòng. Chọn cổng bắt lỗi đầu tiên và viết một câu HOLD không suy ra nguyên nhân kỹ thuật chưa quan sát.

### Bài 5. Ảnh stock cuối kỳ

**Đầu vào:** Stock baseline ở mục 5. Ca X chỉ xóa W2/P2 ngày 31/12. Ca Y chỉ đổi W2/P1 ngày 31/12 từ 25 thành 5; hai ca không cộng dồn.

**Yêu cầu:** Cho baseline, X và Y, tính tổng các dòng ngày cuối, common-date close nếu chứng minh được, carry từng member nếu xét policy đó, và MAX tổng ngày. Phân biệt con số tính được với kết luận được phép ghi dưới nhãn “ảnh cuối đủ”. Nêu bằng chứng còn thiếu ở X.

### Bài 6. Viết phiếu đối chiếu có giới hạn

**Đầu vào:** Oracle baseline đạt. Người kiểm chỉ có một ảnh table hiển thị Top-2 product C100, P1/P3, cùng một tổng 4100000. Chưa biết Top-2 là filter population hay chỉ giới hạn hiển thị; không có model version hoặc settings suppression/variables. Không có SAP runtime readback được phép trong bài.

**Yêu cầu:** Tính tổng population chỉ P1/P3 và tổng toàn C100; viết phiếu phân biệt PASS số học của fixture với UNKNOWN của context ảnh. Liệt kê thông tin cần bổ sung để so cùng điều kiện. Không đề nghị bỏ bảo vệ export, tăng quyền hoặc tự chạy truy vấn thật.

<details>
<summary>Đáp án gợi ý cho sáu bài thực hành</summary>

**Bài 1.** C100 có 6 nhóm product-month đại diện 9 fact. Net=4100000, cost=2630000, margin=1470000 minor VND. Quantity EA=23, KG=4; không có Qty tổng chung. MarginRate=147/410≈35,8536585%, display 35,85%. Customer C100 có union 6; cộng các count 2+3+1+1+1+1=9 là số lượt member trong các nhóm product-month, không phải 6 khách phân biệt. Cộng theo month được 8, theo product được 7; cả ba đều sai nếu gắn nhãn cùng distinct total 6.

**Bài 2.** Mean hai tỷ lệ giao dịch=(40%+20%)/2=30%, trả lời “giao dịch trung bình có tỷ suất bao nhiêu” với hai giao dịch có trọng số bằng nhau. Tỷ suất trên net=(480000+60000)/(1200000+300000)=540000/1500000=36%. C100 toàn kỳ dùng (1020000+450000)/(2700000+1400000)=147/410; không dùng (17/45+9/28)/2. Lý do là các tháng có net khác nhau; với dữ liệu có net âm còn không được ngầm diễn giải mọi trọng số như tỷ trọng dương. Cần giữ công thức đúng population thay vì áp dụng quy tắc mean một cách cơ học.

**Bài 3.** C100 mọi fact: K01/K02/K03/K04/K05/K06 →6. C100 có ít nhất một net dương: K01/K02/K05/K06 →4. Toàn hai company: sáu member của C100 cộng C200/K01 và C200/K02 →8. Count tháng C100 5+3=8, product 2+4+1=7, không thay union 6. Mã trần toàn scope chỉ còn 6 và gộp sai hai member C200 vào C100. Nếu có một identity toàn tập đoàn được doanh nghiệp duyệt thì tạo contract/expected khác, không tự bỏ namespace.

**Bài 4.** A: 11 dòng/11 key; missing 1, extra 0, changed 0. Tiền tất cả nhóm còn lại và tổng net/cost không đổi; nhóm P2 tháng 11 Rows còn 2 và Customers còn 2. B: 12 dòng/12 key; missing 0, extra 0, changed 2; mọi nhóm 9 dòng, cả các tiền và count, vẫn khớp vì hai dòng cùng nhóm bù nhau. C: 12 dòng/12 key; missing 1, extra 1, changed 0 trên key chung; mọi nhóm giữ nguyên. Cổng detail key/payload phải giữ HOLD; chỉ có bằng chứng sai dữ liệu theo fixture, chưa có bằng chứng lỗi replication, mapping hay optimizer thực.

**Bài 5.** Baseline: ngày cuối 45; common-date 45; carry 45; MAX tổng ngày 45, chỉ tình cờ bằng closing. X: ngày cuối 38; common-date không chứng nhận vì thiếu W2/P2; carry 44 theo policy khác; tổng ngày trước 40 nên MAX tổng ngày 40. Cần ảnh/biên bản nguồn của W2/P2 tại 31/12 hoặc quyết định thay policy có nêu rõ mốc không đồng nhất, không tự điền 7. Y: ngày cuối 25; common-date 25; carry 25; MAX tổng ngày 40, sai nếu gọi closing. X và Y là hai ca độc lập.

**Bài 6.** Chỉ P1/P3: net 3400000, cost 2310000, margin 1090000 minor VND; toàn C100 net 4100000, cost 2630000, margin 1470000. Có thể ghi PASS riêng số học của fixture, context ảnh UNKNOWN, chưa nhận đã nghiệm thu tổng của model. Cần model/runtime version, manifest/snapshot, audience, tất cả filters/variables, ranking có thay population hay không, suppression/totals, raw so với formatting và phạm vi bằng chứng. Khi chưa có quyền/chưa có readback thì giữ HOLD vận hành, không tạo ID hay kết quả giả.

</details>

## Câu hỏi tự kiểm tra

Trả lời nhanh theo hợp đồng của bài trước khi mở gợi ý. Đây là câu hỏi phân biệt khái niệm, không thay thế bảng số cần nộp trong các bài thực hành.

1. Vì sao hai truy vấn cùng dùng SUM vẫn có thể không cùng grain, dù cả hai đều nhóm theo Company? Cột còn giữ nhưng không được tổng hợp ảnh hưởng thế nào?
2. Một ô C200 tháng 12 có net và margin cùng âm, tỷ lệ 30%. Kết quả đó có tự chứng minh bán mới sinh lãi dương hay cho phép đảo dấu số nguồn không?
3. Khi subtotal bỏ bớt chiều, phần trăm cần trạng thái nào để cuộn đúng, còn distinct customer cần trạng thái nào? Vì sao chỉ mang số hiển thị là không đủ?
4. Ở cùng C100/VND, vì sao MarginRate toàn công ty có nghĩa nhưng UnitNet chung chưa có nghĩa? Metadata đơn vị có tự quy đổi hoặc hợp thức hóa phép cộng không?
5. C200/P3 không có nhóm và R05 là fact có tất cả số đo 0. Có được coi hai trường hợp là cùng một dữ kiện để điền hoặc xóa dòng hàng loạt không?
6. Nếu số tồn ngày cuối giảm, phép MAX trên tổng ngày bộc lộ lỗi gì mà baseline tăng có thể che? Khi thiếu một member, LAST mỗi member còn trả lời cùng câu hỏi common-date không?
7. Một ảnh consumer hiển thị 35,85% và oracle cũng hiển thị 35,85%. Còn những cổng nào phải kiểm trước khi nhận equality và nghiệm thu vận hành?

<details>
<summary>Đáp án gợi ý cho bảy câu hỏi tự kiểm tra</summary>

**Câu 1.** Grain phụ thuộc toàn bộ group columns, không chỉ Company. Product hoặc Unit còn trong projection mà không được tổng hợp làm mỗi tổ hợp tạo nhóm riêng; kiểm danh sách nhóm và khóa output trước khi so ô. Cùng SUM không chứng minh hai truy vấn cùng population, NULL policy hoặc cùng đơn vị.

**Câu 2.** Không. Tỷ lệ 30% là thương của hai số âm theo policy lab; net −5000 và margin −1500 vẫn là tác động của trả lại. Giữ dấu base measures và nhãn ngữ cảnh. Nếu cần chặn tỷ lệ khi net âm thì lập policy/expected riêng, không sửa chứng từ để làm tỷ lệ có vẻ thuận mắt.

**Câu 3.** Ratio cần tử số và mẫu số chưa làm tròn, rồi chia lại trên cùng population; distinct cần union của đúng identity, không SUM các count nhóm giao nhau. Một tỷ lệ đã format hay một count scalar đã mất thông tin để khôi phục hai trạng thái đó trong trường hợp tổng quát.

**Câu 4.** MarginRate chia hai tổng tiền cùng VND nên có cùng cơ sở đơn vị và population. UnitNet cần quantity có một unit phù hợp nhưng C100 chứa cả EA và KG; không có mẫu số scalar chung được duyệt. Binding currency/unit giúp mô tả nghĩa chứ không cung cấp bảng factor/rate hay quyền cộng khác đơn vị.

**Câu 5.** Không. Không có nhóm nghĩa là không có fact trong population hiện xét; R05 có full key và customer K04, phải giữ trong count/coverage dù amount 0. Muốn hiển thị tổ hợp không phát sinh cần danh mục và flag NO_FACTS riêng; suppression hoặc điền 0 không được thay bằng chứng nguồn.

**Câu 6.** MAX chọn độ lớn, không chọn thứ tự thời gian. Khi W2/P1 cuối giảm thành 5, closing 25 khác MAX tổng ngày 40; baseline 40→45 tình cờ làm hai phép trùng. LAST từng member ở ca thiếu cho 44 bằng cách dùng lại một ảnh cũ, khác hợp đồng bốn member cùng ngày 31/12 nên common-date vẫn HOLD.

**Câu 7.** Phải so raw tử/mẫu và phạm vi chính xác trước format; hai raw khác nhau có thể cùng làm tròn. Còn phải có manifest/cut, audience, model definition/runtime, filter/variable/ranking/suppression, coverage và readback được phép. Agreement string và PASS oracle không tạo các bằng chứng đó; thiếu thì UNKNOWN context và HOLD vận hành.

</details>

## Checklist nghiệm thu

- [ ] Hợp đồng mỗi ô nêu population, grain, công thức, identity đếm, currency/unit và audience; không dùng một nhãn Margin cho hai câu hỏi khác nhau.
- [ ] Sales SYN_AGG_C17 và stock SYN_STOCK_C17 giữ hai manifest/grain riêng; không join hoặc cộng tùy tiện hai tập.
- [ ] Sales có 12 full key duy nhất, đủ namespace và payload; R05=0 cùng số âm vẫn hiện diện trước aggregation.
- [ ] Chín nhóm product-month hồi SourceRows 12; C100/VND4100000 và C200/USD25000 minor được so riêng theo expected độc lập.
- [ ] Margin tiền hồi bằng hai cách, ratio giữ tử/mẫu chưa làm tròn; C100 147/410 và C200 23/50 không bị SUM/AVG tỷ lệ con thay thế.
- [ ] Distinct customer dùng union identity đúng namespace; C100 6/toàn scope 8 không bị count tháng/product hoặc mã trần che sai lệch.
- [ ] Quantity tách EA/KG, UnitNet chỉ có một currency/unit và mẫu số khác 0; DIV0/NULL không bị đoán thành 0 hoặc làm mất nhóm.
- [ ] Closing có đủ bốn member tại ngày 31/12; baseline 45, ca giảm 25 và ca thiếu ảnh giữ đúng kết luận, không lẫn SUM 85/MAX/carry 44.
- [ ] Lost-zero, compensated, wrongKey, duplicate và NULL có cổng detail riêng; tổng nhóm khớp không làm các ca sai thành PASS.
- [ ] Filter, Top-N, zero suppression, total scope và format được ghi cùng lần quan sát; ảnh mẫu không được gọi coverage đầy đủ.
- [ ] Raw và representation được kiểm riêng; không đổi tolerance amount chỉ vì có rounding phần trăm hoặc scale hiển thị.
- [ ] Phiếu giữ lịch sử manifest/case và PASS fixture tách khỏi runtime chưa chạy; không có dữ liệu thật, secret, đổi quyền, deploy hay kết luận công bố khi còn thiếu bằng chứng.

## Những điều phải mang theo khi kiểm một model thật

Giữ câu hỏi nghiệp vụ, grain và expected ở ngoài ảnh chụp output. Bắt đầu từ scope và full fact key; đối chiếu base totals, rồi kiểm công thức, distinct identity, thời gian và representation. Không có một loại “total chuẩn” dùng chung cho mọi measure.

Một bộ phép kiểm đáng tin phải có ít nhất một ca mà grand total đúng nhưng item sai, một ca count/tiền không thấy dòng 0 bị mất, một khách lặp giữa các nhóm, một mẫu số tổng bằng 0, và một số tồn giảm để phân biệt LAST với MAX. Bài đã cung cấp các ca như vậy để người học không chỉ nhớ tên hàm.

Không chuyển kết quả synthetic sang tenant bằng cách thay nhãn. Sau cùng, người có thẩm quyền vẫn phải xác minh đúng model, dữ liệu nguồn, quyền consumer và bằng chứng cùng cut trong môi trường được giao. Bản này là thiết kế và kiểm chứng ngoại tuyến; không phải chứng nhận SAP runtime hoặc cho phép công bố báo cáo.

## Tài liệu tham khảo

Các nguồn chính thức sau được đối chiếu ngày **17/12/2026**. Khi áp dụng, kiểm lại tài liệu đúng release, editor, loại measure và đường consumer. Số liệu, mã case, contract, flags và oracle là thiết kế gốc của bài, không trích từ bộ dữ liệu SAP.

1. [Aggregation and Exception Aggregation](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/aggregation-and-exception-aggregation-88ca394.md): thứ tự các tầng tính và ví dụ stock/customer count.
2. [Create a Calculated Measure](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/create-a-calculated-measure-cf6bd08.md): biểu thức, exception aggregation và formatting ở analytic model.
3. [Specify Measures to Analyze](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/specify-measures-to-analyze-33f7f29.md): vai trò measure, aggregation và unit column.
4. [Specify Semantic Types for Measures and Attributes](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/specify-semantic-types-for-measures-and-attributes-f7272c0.md): amount/currency và quantity/unit.
5. [Preview Data in an Analytic Model](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/preview-data-in-an-analytic-model-9f1fa73.md): drill, filters, totals, suppression, variables và giới hạn export.
6. [Aggregate Data in a Graphical View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/aggregate-data-in-a-graphical-view-7733250.md): grouping và Aggregation node, không đồng nhất mọi tầng COUNT.
7. [COUNT Function, SAP HANA Cloud SQL Reference](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-sql-reference-guide/count-function-aggregate): COUNT(*)/expression/DISTINCT và NULL trong SQL; không phải nhãn COUNT mặc định của mọi công cụ.
