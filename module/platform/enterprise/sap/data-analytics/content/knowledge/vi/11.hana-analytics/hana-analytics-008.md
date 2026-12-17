# Đối chiếu số đo tính toán trong HANA với nguồn chứng từ

> **Trọng tâm bài học:** Một số đo trên HANA chỉ được coi là đúng khi truy ngược được về tập chứng từ đúng phạm vi và giải thích được phép tính tại đúng mức chi tiết. **Nguyên tắc cốt lõi:** Đối chiếu khóa, sự hiện diện, số tiền và quy tắc tổng hợp từ dòng chứng từ đến báo cáo; hai tổng tiền bằng nhau không thay thế bằng chứng chi tiết.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Viết hợp đồng đối chiếu cho một số đo: nguồn tham chiếu, khóa, kỳ, trạng thái, tiền tệ, dấu và quy tắc làm tròn.
- Phân biệt số tiền đã ghi nhận trên chứng từ với số tiền được HANA tính lại từ các thành phần.
- Chọn vị trí tính trong calculation view để không biến `SUM(quantity * price)` thành `SUM(quantity) * SUM(price)`.
- Đối chiếu đồng thời sự hiện diện của khóa, số dòng, số tiền và tỷ lệ tại nhiều mức tổng hợp.
- Khoanh vùng sai lệch do join nhân bản, chứng từ đảo, thời điểm dữ liệu, tiền tệ, `NULL` hoặc cách tính tỷ lệ.
- Chuẩn bị bộ bằng chứng đủ để người khác tái lập kết luận mà không thay đổi dữ liệu SAP thực.

## 1. Bối cảnh và phạm vi

Đây là bài thuộc phần **HANA cho phân tích** của module `SAP_DATA_ANALYTICS`. Kết quả cần đạt là một số đo có thể kiểm chứng trước khi đưa lên sản phẩm dữ liệu hoặc báo cáo, kể cả khi lớp tiêu thụ phía sau là SAP Analytics Cloud hay một mô hình trung gian khác. Bài không hướng dẫn ghi sổ, sửa chứng từ, cấu hình giá hay điều chỉnh dữ liệu tài chính.

**Giả định thực hành:** tất cả mã chứng từ, đơn vị, ngày, số tiền và bảng trong ví dụ đều do bài học tự tạo. SQL chỉ gồm `WITH` và `SELECT`; không tạo đối tượng, không cập nhật dữ liệu, không truy cập bảng nghiệp vụ SAP thực. Các bảng biểu diễn hợp đồng dữ liệu học tập, không phải tên bảng chuẩn hay cam kết về cấu trúc của một hệ thống SAP cụ thể. Ví dụ theo cú pháp SAP HANA SQL; cần kiểm tra khả năng tương thích của phiên bản triển khai khi sử dụng trong môi trường học được cấp phép.

Các số liệu kết quả dưới đây đã được tính tham chiếu trên fixture tổng hợp, **chưa phải kết quả thực thi trên tenant HANA**. Nếu có sandbox được phép, cần lưu riêng kết quả thực tế và metadata phiên bản; không đổi nhãn kết quả kỳ vọng thành log chạy.

Quy ước hiển thị: trong bảng và SQL, dấu chấm là dấu thập phân; `684.00 USD` là sáu trăm tám mươi bốn đô la Mỹ, không phải số nghìn. Phần trăm ghi với đơn vị `%`. Không có phép quy đổi EUR sang USD trong tình huống chính.

## 2. Hợp đồng đối chiếu trước khi viết truy vấn

### 2.1. Câu hỏi nghiệp vụ phải đủ cụ thể

“Doanh thu HANA có đúng không?” chưa phải câu hỏi kiểm thử. Một câu hỏi kiểm thử được là:

> Với dữ liệu đã chốt ở cùng mốc trích xuất, tổng tiền thuần của các dòng chứng từ đã ghi nhận trong tháng 10/2026 của đơn vị giả lập C100 có bằng số tiền thuần đã ghi nhận ở nguồn không, khi giữ riêng từng tiền tệ và giữ cả chứng từ đảo hợp lệ?

Câu hỏi này loại bỏ bốn cách so sánh sai thường gặp: khác kỳ, khác trạng thái, khác tiền tệ và khác quy tắc xử lý đảo. Nó vẫn chưa chứng minh công thức tính giá vốn là đúng; đó phải là một đối chiếu có nguồn tham chiếu riêng.

### 2.2. Mẫu hợp đồng áp dụng cho tình huống

| Thành phần | Quyết định trong bài | Bằng chứng cần có ở triển khai thật |
|---|---|---|
| Đối tượng | Tiền thuần theo dòng chứng từ và tổng theo tiền tệ | Định nghĩa nghiệp vụ được chủ sở hữu số đo xác nhận |
| Nguồn tham chiếu | Trích xuất chứng từ đã ghi nhận, có khóa dòng và số tiền đã ghi nhận | Tên nguồn được phép dùng, bộ lọc, phiên bản, thời điểm xuất |
| Nguồn cần kiểm tra | Kết quả số đo tính toán trong HANA | Phiên bản calculation view, truy vấn và tham số thực sự dùng |
| Hạt dữ liệu, hay grain | Một dòng cho mỗi khóa dòng chứng từ | Khóa ghép đầy đủ, không chỉ số chứng từ hiển thị |
| Đơn vị | C100, một nguồn giả lập, một năm tài chính giả lập | Hệ thống nguồn, client nếu áp dụng, đơn vị, năm, ledger nếu cần |
| Thời gian | Ngày ghi nhận từ `2026-10-01`, trước `2026-11-01` | Loại ngày, lịch, múi giờ nếu là timestamp, mốc dữ liệu |
| Trạng thái | Chỉ `POSTED`; loại `DRAFT` | Ánh xạ trạng thái thật và cách xử lý chứng từ bị hủy |
| Dấu | Số lượng của chứng từ đảo âm; không đổi dấu lần nữa | Quy tắc dấu của từng trường tiền, số lượng và loại chứng từ |
| Tiền tệ | Đối chiếu riêng USD và EUR | Trường currency gắn với từng trường amount |
| Độ chính xác | Tiền đã ghi nhận hai chữ số trong fixture; tính trung gian bằng decimal | Precision, scale và quy tắc làm tròn theo nguồn thực |
| Điều kiện đạt | Khóa đầy đủ, không trùng, không thiếu số tiền, chênh dòng bằng 0 | Ngưỡng và ngoại lệ được phê duyệt trước khi chạy |
| Phân quyền | Cùng phạm vi dữ liệu được phép nhìn | Danh tính hoặc vai trò kiểm thử, bộ lọc bảo mật hữu hiệu |

**Không mặc định grain của một chứng từ SAP.** Một số chứng từ cần tổ hợp hệ thống nguồn, đơn vị, năm tài chính, số chứng từ và vị trí. Có trường hợp còn phải phân biệt ledger, loại tiền hoặc phiên bản. Trong fixture, toàn bộ dòng đã cùng đơn vị và năm; vì vậy `DOC_ID + ITEM_ID` đủ định danh. Không mang sự giản lược đó thành khóa chung cho hệ thống thật.

### 2.3. Nguồn độc lập và giới hạn của đối chiếu

Số tiền nguồn phải có vai trò độc lập với công thức đang kiểm tra. Nếu xuất `CALC_NET` từ calculation view rồi dùng chính cột đó làm “số tiền nguồn”, hai bên bằng nhau chỉ chứng minh bản sao bằng bản gốc. Trong bài, `POSTED_NET` là số tiền đã ghi nhận do fixture cung cấp; `CALC_NET` được tính từ số lượng, đơn giá và chiết khấu.

Ở hệ thống thật, công thức `quantity * unit_price * (1 - discount)` có thể không tái tạo được số tiền đã ghi nhận. Pricing procedure, điều kiện giá theo bậc, phụ phí, phân bổ chiết khấu header, tỷ giá hoặc quy tắc làm tròn có thể tham gia. Khi nguồn đã có số tiền nghiệp vụ phù hợp, cần xác định mục đích của số đo: **cộng số tiền đã ghi nhận** hay **mô phỏng giá trị theo một công thức mới**. Hai mục đích không được dùng chung một tiêu chí nghiệm thu mà không giải thích.

## 3. Hiểu đúng phép tính và mức tổng hợp trong HANA

### 3.1. Số đo cộng được và số đo không cộng được

| Số đo | Phép tính ở grain dòng | Cách lên mức tổng | Điều không nên làm |
|---|---|---|---|
| Tiền thuần | `qty * price * (1 - discount)` theo hợp đồng của bài | Cộng các số tiền dòng đã tính và làm tròn | Cộng đơn giá rồi nhân với tổng số lượng |
| Giá vốn | `qty * unit_cost` trong fixture | Cộng giá vốn dòng | Lấy đơn giá vốn trung bình không trọng số rồi nhân tổng lượng |
| Lãi gộp | `net - cost` | Tổng net trừ tổng cost | Bỏ chứng từ âm để “dễ đọc” |
| Biên lãi gộp | `(net - cost) / net` khi net khác 0 | Tính lại từ tổng tử số và mẫu số | Cộng hoặc lấy trung bình đơn giản phần trăm dòng |
| Số chứng từ | Một khóa chứng từ | Đếm khóa duy nhất trong phạm vi cần xem | Cộng số chứng từ của các nhóm có giao nhau |
| Số dư cuối kỳ | Không có trong fixture | Cần định nghĩa thời điểm và chiều cộng phù hợp | Cộng số dư của nhiều ngày như doanh số |

Trong calculation view, Aggregation node tổng hợp theo các thuộc tính tham gia; calculated column đặt tại Aggregation node được tính sau các hàm tổng hợp. Khi cần tính từng dòng trước, đặt phép tính tại node bên dưới, ví dụ Projection. Cần đọc cả truy vấn của lớp tiêu thụ vì phép tổng hợp mà truy vấn yêu cầu có thể thay đổi kết quả. [SAP Learning: Working with Aggregation Nodes](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/working-with-aggregation-nodes_d65e2943-eab2-44a7-ab7b-fdf446a0ed14)

Ví dụ hai dòng có `(qty, price)` lần lượt là `(3, 120)` và `(2, 80)`, chưa tính chiết khấu:

- Đúng theo grain dòng: `3 * 120 + 2 * 80 = 520`.
- Sai do cộng trước: `(3 + 2) * (120 + 80) = 1000`.

Tên cột “Doanh thu” hoặc một lựa chọn SUM trong công cụ báo cáo không tự sửa được việc tính ở sai grain. Điều cần chứng minh là thứ tự thực thi của phép tính so với phép tổng hợp tại mô hình thực tế.

### 3.2. Thiết kế đường kiểm tra

```mermaid
flowchart TD
    A["Chốt hợp đồng số đo và mốc dữ liệu"] --> B["Trích nguồn tham chiếu được phép"]
    B --> C["Kiểm tra khóa và phạm vi dòng"]
    C --> D["Tính tiền tại grain dòng"]
    D --> E["Kiểm tra số dòng sau join"]
    E --> F["Đối chiếu dòng bằng khóa đầy đủ"]
    F --> G["Đối chiếu chứng từ và tiền tệ"]
    G --> H["Tính lại tỷ lệ từ các tổng"]
    H --> I["Lưu bằng chứng và kết luận"]
    E --> J["Phân loại dòng bị nhân bản"]
    F --> K["Phân loại thiếu thừa hoặc lệch tiền"]
    J --> I
    K --> I
```

Sơ đồ không yêu cầu đưa dữ liệu nhạy cảm ra ngoài hệ thống. Trong thực tế, ưu tiên chạy truy vấn trong phạm vi được cấp quyền và chỉ xuất bằng chứng tối thiểu cần thiết.

### 3.3. Kiểu số và tiền tệ là một phần của nghĩa số đo

Dùng `DECIMAL(p,s)` có precision và scale rõ ràng cho phép thử tiền tệ cố định. `p` là tổng số chữ số, `s` là số chữ số thập phân. Không mặc định `DOUBLE` sẽ biểu diễn chính xác mọi phân số thập phân; cũng không mặc định một `CAST` sang scale nhỏ tương đương quy tắc làm tròn nghiệp vụ. Bài dùng `ROUND` trước khi ép về hai chữ số. [SAP Help: Numeric Data Types](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-json-document-store-guide/4ee2f261e9c44003807d08ccc2e249ac.html?locale=en-US&state=PRODUCTION&version=2025_4_QRC)

Số tiền phải đi kèm mã tiền tệ. Gắn semantics amount/currency giúp diễn giải mô hình, nhưng hợp đồng đối chiếu vẫn phải giữ đúng loại tiền và cách chuyển đổi. Chuyển đổi tiền tệ là một phép biến đổi cần cấu hình riêng, không phải thao tác đổi nhãn USD thành EUR. [SAP Help: Associate Measures with Currency](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-modeling-guide-for-sap-web-ide-full-stack/associate-measures-with-currency)

## 4. Sản phẩm mẫu: từ chứng từ đến tổng báo cáo

### 4.1. Dữ liệu đầu vào tổng hợp

Đơn vị giả lập C100 chốt dữ liệu tháng 10/2026 tại một mốc trích xuất nhất quán. Mỗi dòng dưới đây là một dòng chứng từ; đơn vị số lượng là `EA`. Chiết khấu là tỷ lệ, nên `0.10` nghĩa là 10%. Giá và giá vốn là số tiền trên một EA, cùng tiền tệ với dòng.

| DOC_ID | ITEM_ID | Ngày ghi nhận | Trạng thái | Tiền tệ | Qty | Price | Discount | Unit cost | POSTED_NET | POSTED_TAX |
|---|---|---|---|---|---:|---:|---:|---:|---:|---:|
| D100 | 10 | 2026-10-04 | POSTED | USD | 3 | 120.00 | 0.10 | 70.00 | 324.00 | 32.40 |
| D100 | 20 | 2026-10-04 | POSTED | USD | 2 | 80.00 | 0.00 | 50.00 | 160.00 | 16.00 |
| D101 | 10 | 2026-10-10 | POSTED | USD | 1 | 200.00 | 0.05 | 130.00 | 190.00 | 19.00 |
| D102 | 10 | 2026-10-20 | POSTED | USD | 2 | 100.00 | 0.00 | 60.00 | 200.00 | 20.00 |
| D103 | 10 | 2026-10-28 | POSTED | USD | -1 | 200.00 | 0.05 | 130.00 | -190.00 | -19.00 |
| D104 | 10 | 2026-10-29 | DRAFT | USD | 4 | 50.00 | 0.00 | 30.00 | 200.00 | 20.00 |
| D105 | 10 | 2026-10-30 | POSTED | EUR | 1 | 100.00 | 0.00 | 60.00 | 100.00 | 10.00 |
| D106 | 10 | 2026-11-01 | POSTED | USD | 1 | 90.00 | 0.00 | 55.00 | 90.00 | 9.00 |

D103 đảo toàn bộ dòng D101 trong cùng kỳ. Trong tình huống này, cả D101 và D103 vẫn thuộc tập chứng từ đã ghi nhận và được cộng theo dấu. D104 chưa ghi nhận nên không thuộc tập báo cáo. D106 thuộc tháng sau. D105 hợp lệ nhưng chỉ góp vào nhóm EUR.

Số tiền của dòng D104 chỉ là giá trị dự kiến để kiểm tra bộ lọc, không phải một khoản đã được ghi nhận mặc dù tên cột fixture dùng chung. Không suy ra rằng hệ thống thật ghi nhận doanh thu cho trạng thái nháp.

Để có điểm đối chiếu độc lập ở mức chứng từ, nguồn tham chiếu cung cấp thêm các tổng sau cho tập USD trong kỳ. Đây là giá trị chứng từ giả lập được cho trước, không phải kết quả đọc từ calculation view.

| DOC_ID | Tiền thuần nguồn | Thuế nguồn | Tổng gồm thuế nguồn |
|---|---:|---:|---:|
| D100 | 484.00 | 48.40 | 532.40 |
| D101 | 190.00 | 19.00 | 209.00 |
| D102 | 200.00 | 20.00 | 220.00 |
| D103 | -190.00 | -19.00 | -209.00 |
| **Tổng USD** | **684.00** | **68.40** | **752.40** |

Trong dữ liệu thật, không phải mọi chứng từ đều thỏa `gross = net + tax` chỉ với hai thành phần này. Có thể có phí và điều chỉnh khác. Quan hệ trên là hợp đồng riêng của fixture, không phải công thức chung cho tất cả loại chứng từ SAP.

### 4.2. Công thức đã thống nhất

Tại mỗi dòng hợp lệ:

```text
CALC_NET    = ROUND(QTY * UNIT_PRICE * (1 - DISC_RATE), 2, HALF_UP)
CALC_COST   = ROUND(QTY * UNIT_COST, 2, HALF_UP)
CALC_MARGIN = CALC_NET - CALC_COST
DELTA_NET   = CALC_NET - POSTED_NET
```

`HALF_UP` trong công thức mô tả được viết bằng đối số `ROUND_HALF_UP` trong SQL bên dưới. Dấu của QTY đã chứa tác động đảo. Không thêm phép nhân `-1` theo loại chứng từ ở bước sau.

Tại mức tổng theo tiền tệ:

```text
NET_TOTAL    = SUM(CALC_NET)
COST_TOTAL   = SUM(CALC_COST)
MARGIN_TOTAL = NET_TOTAL - COST_TOTAL
MARGIN_PCT   = 100 * MARGIN_TOTAL / NET_TOTAL, nếu NET_TOTAL khác 0
```

Bốn quyết định thiết kế quan trọng:

1. **Tính tiền từng dòng trước khi cộng:** nguồn ghi nhận ở grain dòng và có quy tắc làm tròn dòng. Làm ngược thứ tự có thể đổi cả số tiền lẫn sai số làm tròn.
2. **Giữ dấu và cả cặp đảo:** báo cáo đo biến động ghi nhận trong kỳ, không phải danh sách giao dịch còn hiệu lực sau khi xóa lịch sử. Việc D101 và D103 triệt tiêu tiền không cho phép bỏ dấu vết của hai chứng từ.
3. **Không cộng khác tiền tệ:** USD và EUR là hai nhóm nghiệm thu riêng. Muốn một tổng reporting currency phải có hợp đồng tỷ giá, ngày tỷ giá và làm tròn mới.
4. **Tỷ lệ được tính từ tổng:** tỷ lệ là quan hệ giữa hai số đo, không phải một khoản tiền cộng được. Giữ tử số, mẫu số để kiểm tra được.

### 4.3. Kết quả kỳ vọng trước khi chạy SQL

| DOC_ID | Net USD | Cost USD | Margin USD | Margin % |
|---|---:|---:|---:|---:|
| D100 | 484.00 | 310.00 | 174.00 | 35.9504 |
| D101 | 190.00 | 130.00 | 60.00 | 31.5789 |
| D102 | 200.00 | 120.00 | 80.00 | 40.0000 |
| D103 | -190.00 | -130.00 | -60.00 | 31.5789 |
| **Tổng USD** | **684.00** | **430.00** | **254.00** | **37.1345** |

Nhóm EUR có một dòng, một chứng từ: net `100.00`, cost `60.00`, margin `40.00`, margin `40.0000%`. Tập hợp lệ gồm sáu dòng và năm chứng từ khi xét cả hai loại tiền; riêng USD có năm dòng và bốn chứng từ.

**Ngoại lệ cần diễn giải:** D103 có cả net và margin âm nhưng tỷ lệ dương vì hai số cùng dấu. Không được diễn đạt tỷ lệ dương này là một giao dịch mới sinh lãi dương. Số đo phần trăm và ý nghĩa nghiệp vụ của đảo cần được giải thích cùng số tiền tuyệt đối có dấu.

### 4.4. Sản phẩm bàn giao và cổng nghiệm thu

Sản phẩm đầu-cuối của case gồm hợp đồng mục 2, bộ đầu vào tám dòng ở mục 4.1, công thức và bảng kỳ vọng ở mục 4.2–4.3, truy vấn tự chứa mục 5.1, phép truy nguyên chi tiết mục 5.2 và hồ sơ kết luận đã điền ở mục 9.2. Bốn quyết định thiết kế ở mục 4.2 giải thích vì sao bộ số này có thể truy nguyên, thay vì chỉ tạo ra một ô tổng.

| Ca độc lập và đầu vào đã chốt (Given) | Phép kiểm (When) | Đầu ra bắt buộc và quyết định (Then) |
|---|---|---|
| Tám dòng gốc, C100, POSTED và ngày ghi nhận tháng 10/2026 | Lọc phạm vi, tính và làm tròn từng dòng, cộng riêng theo tiền tệ rồi tính tỷ lệ | Còn sáu dòng/năm chứng từ; USD có 5 dòng/4 chứng từ, net 684.00, cost 430.00, margin 254.00 và 37.1345%; EUR có 1 dòng, 100.00/60.00/40.00 và 40.0000%. Chấp nhận đường cơ sở trong giới hạn fixture. |
| Chỉ ca join phân công mục 6, hai người cùng gắn D100 | Đo số lần mỗi khóa xuất hiện trước khi cộng | USD thành 7 dòng, net 1168.00; giữ hai khóa D100 lỗi và từ chối kết quả dù số chứng từ vẫn bằng 4. Sửa theo ý nghĩa phân công, không sửa tiền nguồn. |
| Chỉ ca bù trừ mục 7, hai khoản 314/170 và hai khóa dòng 0 khác nhau | FULL OUTER JOIN theo khóa sau khi kiểm tra tính hợp lệ từng phía | Hai lệch tiền, một khóa chỉ nguồn và một khóa chỉ mô hình; signed delta 0, abs delta 20.00 ở hai khóa có thể so. Không chấp nhận dù tổng hai phía đều 484.00. |
| Chỉ một ca biên riêng có net tổng bằng 0 | Tính tỷ lệ từ tổng với cổng mẫu số | Margin % là NULL kèm trạng thái mẫu số bằng 0; giữ net/margin tiền để giải thích. Chưa được diễn giải là 0% hay đưa vào trung bình các tỷ lệ. |

Các ca lỗi và ca biên không cộng dồn vào đường cơ sở. Khi chỉ có tính tham chiếu, kết luận là “fixture khớp số kỳ vọng”; nghiệm thu mô hình thật còn đòi hỏi quyền kiểm thử được phê duyệt, cùng mốc dữ liệu, metadata và kết quả chạy thực tế. Thuế, giá vốn nguồn độc lập và quy đổi tiền vẫn nằm ngoài phạm vi đã cam kết.

## 5. Thực hành SQL chỉ đọc: tính đúng và chốt đường cơ sở

### 5.1. Một truy vấn tự chứa

Có thể đọc và tính tay mà không có HANA. Nếu có SQL console HANA được cấp phép cho học tập, truy vấn sau chỉ tạo tập dữ liệu trong phạm vi câu lệnh và trả kết quả; không cần tạo bảng. Không thay fixture bằng dữ liệu thật nếu chưa có quyền truy cập phù hợp.

```sql
WITH raw_items AS (
    SELECT 'D100' AS DOC_ID, '10' AS ITEM_ID,
           '2026-10-04' AS POSTING_DAY, 'POSTED' AS DOC_STATUS,
           'USD' AS CURRENCY_CODE, 3.000 AS QTY,
           120.0000 AS UNIT_PRICE, 0.100000 AS DISC_RATE,
           70.0000 AS UNIT_COST, 324.00 AS POSTED_NET,
           32.40 AS POSTED_TAX
    FROM DUMMY
    UNION ALL SELECT 'D100','20','2026-10-04','POSTED','USD',
                     2.000,80.0000,0.000000,50.0000,160.00,16.00 FROM DUMMY
    UNION ALL SELECT 'D101','10','2026-10-10','POSTED','USD',
                     1.000,200.0000,0.050000,130.0000,190.00,19.00 FROM DUMMY
    UNION ALL SELECT 'D102','10','2026-10-20','POSTED','USD',
                     2.000,100.0000,0.000000,60.0000,200.00,20.00 FROM DUMMY
    UNION ALL SELECT 'D103','10','2026-10-28','POSTED','USD',
                     -1.000,200.0000,0.050000,130.0000,-190.00,-19.00 FROM DUMMY
    UNION ALL SELECT 'D104','10','2026-10-29','DRAFT','USD',
                     4.000,50.0000,0.000000,30.0000,200.00,20.00 FROM DUMMY
    UNION ALL SELECT 'D105','10','2026-10-30','POSTED','EUR',
                     1.000,100.0000,0.000000,60.0000,100.00,10.00 FROM DUMMY
    UNION ALL SELECT 'D106','10','2026-11-01','POSTED','USD',
                     1.000,90.0000,0.000000,55.0000,90.00,9.00 FROM DUMMY
), typed_items AS (
    SELECT DOC_ID, ITEM_ID, CAST(POSTING_DAY AS DATE) AS POSTING_DATE,
           DOC_STATUS, CURRENCY_CODE,
           CAST(QTY AS DECIMAL(13,3)) AS QTY,
           CAST(UNIT_PRICE AS DECIMAL(15,4)) AS UNIT_PRICE,
           CAST(DISC_RATE AS DECIMAL(7,6)) AS DISC_RATE,
           CAST(UNIT_COST AS DECIMAL(15,4)) AS UNIT_COST,
           CAST(POSTED_NET AS DECIMAL(19,2)) AS POSTED_NET,
           CAST(POSTED_TAX AS DECIMAL(19,2)) AS POSTED_TAX
    FROM raw_items
), in_scope AS (
    SELECT *
    FROM typed_items
    WHERE DOC_STATUS = 'POSTED'
      AND POSTING_DATE >= CAST('2026-10-01' AS DATE)
      AND POSTING_DATE < CAST('2026-11-01' AS DATE)
), line_calc AS (
    SELECT DOC_ID, ITEM_ID, CURRENCY_CODE, POSTED_NET, POSTED_TAX,
           CAST(ROUND(QTY * UNIT_PRICE * (1 - DISC_RATE),
                      2, ROUND_HALF_UP) AS DECIMAL(19,2)) AS CALC_NET,
           CAST(ROUND(QTY * UNIT_COST,
                      2, ROUND_HALF_UP) AS DECIMAL(19,2)) AS CALC_COST
    FROM in_scope
), totals AS (
    SELECT CURRENCY_CODE, COUNT(*) AS N_ITEMS,
           COUNT(DISTINCT DOC_ID) AS N_DOCS,
           SUM(POSTED_NET) AS SOURCE_NET,
           SUM(CALC_NET) AS MODEL_NET,
           SUM(POSTED_TAX) AS SOURCE_TAX,
           SUM(CALC_COST) AS MODEL_COST,
           SUM(CALC_NET - POSTED_NET) AS SIGNED_DELTA,
           SUM(ABS(CALC_NET - POSTED_NET)) AS ABS_DELTA,
           SUM(CASE WHEN CALC_NET <> POSTED_NET THEN 1 ELSE 0 END)
               AS N_AMOUNT_MISMATCH
    FROM line_calc
    GROUP BY CURRENCY_CODE
)
SELECT CURRENCY_CODE, N_ITEMS, N_DOCS,
       SOURCE_NET, MODEL_NET, SOURCE_TAX, MODEL_COST,
       MODEL_NET - MODEL_COST AS MODEL_MARGIN,
       ROUND(100.0 * (MODEL_NET - MODEL_COST)
             / NULLIF(MODEL_NET, 0), 4, ROUND_HALF_UP) AS MARGIN_PCT,
       SIGNED_DELTA, ABS_DELTA, N_AMOUNT_MISMATCH
FROM totals
ORDER BY CURRENCY_CODE;
```

`SUM` là hàm tổng hợp; việc chọn cột GROUP BY ở đây chủ ý giữ tiền tệ. Tham khảo cú pháp và kiểu kết quả trong [SAP Help: SUM Function](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-sql-reference-guide/sum-function-aggregate?locale=en-us). `NULLIF(MODEL_NET, 0)` trả về NULL khi mẫu số bằng 0, thay vì thực hiện phép chia đó. [SAP Help: NULLIF Function](https://help.sap.com/docs/SAP_HANA_PLATFORM/4fe29514fd584807ac9f2a04f6754767/20e5f7fe751910149ecdc8ee8a8a5c85.html)

Kết quả dự kiến:

| Currency | Items | Docs | Source net | Model net | Source tax | Model cost | Margin | Margin % | Signed delta | Abs delta | Mismatch |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| EUR | 1 | 1 | 100.00 | 100.00 | 10.00 | 60.00 | 40.00 | 40.0000 | 0.00 | 0.00 | 0 |
| USD | 5 | 4 | 684.00 | 684.00 | 68.40 | 430.00 | 254.00 | 37.1345 | 0.00 | 0.00 | 0 |

### 5.2. Đọc kết quả mà không kết luận quá mức

Truy vấn này chứng minh phép tính đã thống nhất khớp với `POSTED_NET` của fixture. Nó chưa kiểm tra giá vốn với một nguồn giá vốn độc lập, chưa tính lại thuế và chưa thử một lỗi trích xuất làm mất đồng thời cả hai phía. `SOURCE_TAX` chỉ là số kiểm soát đi kèm; không gắn nhãn “thuế đã được kiểm chứng” chỉ vì cột đó được cộng ra đúng.

Bộ đếm mismatch đơn giản trong truy vấn đường cơ sở dựa trên dữ liệu fixture đầy đủ, không NULL, không trùng khóa. Khi đọc dữ liệu bên ngoài, phải kiểm tra các điều kiện này trước; so sánh `NULL <> số_tiền` không cho TRUE. Mục 7 minh họa đối chiếu tách sự hiện diện và thiếu dữ liệu khỏi chênh lệch tiền.

Để kiểm tra từng dòng của đường cơ sở, giữ nguyên các CTE của truy vấn, thay riêng câu SELECT cuối bằng câu dưới. Đây là phần SELECT thay thế, không phải một câu lệnh độc lập vì `line_calc` chỉ tồn tại trong câu WITH của nó.

```sql
SELECT DOC_ID, ITEM_ID, CURRENCY_CODE,
       POSTED_NET, CALC_NET, CALC_COST,
       CALC_NET - CALC_COST AS CALC_MARGIN,
       CALC_NET - POSTED_NET AS DELTA_NET
FROM line_calc
ORDER BY CURRENCY_CODE, DOC_ID, ITEM_ID;
```

Kiểm tra D100/10: `3 * 120 * 0.90 = 324`; cost `3 * 70 = 210`; margin `114`. D100/20 có net `160`, cost `100`, margin `60`. Tổng hai dòng D100 phải ra `484`, `310`, `174`. Đây là một đường truy nguyên ngắn từ công thức đến chứng từ, không chỉ từ công thức đến một tổng toàn hệ thống.

### 5.3. Ánh xạ sang calculation view mà không triển khai thay đổi

Trong một buổi rà soát mô hình đã có, lập bảng ánh xạ đọc sau; không tạo hoặc deploy view chỉ để hoàn thành bài:

| Điểm kiểm tra | Điều cần đọc | Bằng chứng mong đợi |
|---|---|---|
| Projection nguồn | Trường ngày, trạng thái, khóa và amount gốc | Không mất thành phần khóa; rõ bộ lọc nghiệp vụ |
| Projection tính dòng | Công thức net/cost và kiểu dữ liệu | Tính trước aggregation cần cộng tiền dòng |
| Join bổ sung thuộc tính | Điều kiện join, ngôn ngữ, hiệu lực, vai trò | Không nhân bản hoặc làm mất fact ngoài hợp đồng |
| Aggregation | Thuộc tính nhóm, SUM các tiền dòng | Cùng tiền tệ và grain kỳ vọng |
| Phép tính tỷ lệ phía trên | Tử số, mẫu số và xử lý mẫu số 0 | Tỷ lệ từ tổng, không SUM phần trăm |
| Semantics và truy vấn tiêu thụ | Currency, measure, tham số, GROUP BY | Số đo người dùng thấy thực sự khớp đường kiểm tra |

Tên và bố trí giao diện tùy công cụ, phiên bản. Bảng này mô tả việc kiểm chứng logic, không khẳng định một cấu hình chung có thể thay cho việc đọc mô hình hiện hành.

## 6. Khoanh vùng lỗi join: số tiền phình lên dù công thức dòng đúng

### 6.1. Dữ kiện lỗi tổng hợp

Báo cáo thử nghiệm bổ sung nhân viên phụ trách. Bảng phân công có hai người cho D100 nhưng mô hình join trực tiếp rồi cộng toàn bộ net. Khi không phân bổ theo trọng số, cùng một dòng fact xuất hiện hai lần.

```sql
WITH fact AS (
    SELECT 'D100' AS DOC_ID, '10' AS ITEM_ID,
           CAST(324.00 AS DECIMAL(19,2)) AS NET,
           CAST(210.00 AS DECIMAL(19,2)) AS COST FROM DUMMY
    UNION ALL SELECT 'D100','20',160.00,100.00 FROM DUMMY
    UNION ALL SELECT 'D101','10',190.00,130.00 FROM DUMMY
    UNION ALL SELECT 'D102','10',200.00,120.00 FROM DUMMY
    UNION ALL SELECT 'D103','10',-190.00,-130.00 FROM DUMMY
), assignment AS (
    SELECT 'D100' AS DOC_ID, 'S01' AS SELLER_ID FROM DUMMY
    UNION ALL SELECT 'D100','S02' FROM DUMMY
    UNION ALL SELECT 'D101','S01' FROM DUMMY
    UNION ALL SELECT 'D102','S02' FROM DUMMY
    UNION ALL SELECT 'D103','S01' FROM DUMMY
)
SELECT f.DOC_ID, f.ITEM_ID,
       COUNT(*) AS COPIES_AFTER_JOIN,
       MAX(f.NET) AS SOURCE_LINE_NET,
       SUM(f.NET) AS JOINED_NET,
       SUM(f.NET) - MAX(f.NET) AS DELTA_NET
FROM fact f
LEFT OUTER JOIN assignment a ON a.DOC_ID = f.DOC_ID
GROUP BY f.DOC_ID, f.ITEM_ID
HAVING COUNT(*) <> 1
ORDER BY f.DOC_ID, f.ITEM_ID;
```

Kết quả:

| DOC_ID | ITEM_ID | Copies | Source line net | Joined net | Delta net |
|---|---|---:|---:|---:|---:|
| D100 | 10 | 2 | 324.00 | 648.00 | 324.00 |
| D100 | 20 | 2 | 160.00 | 320.00 | 160.00 |

`MAX(f.NET)` ở phép thử này chỉ dùng để hiển thị lại giá trị của **một dòng fact đã biết duy nhất trước join**. Không dùng MAX như cách chữa tổng tiền trong mô hình thật. Nếu fact đã trùng trước join, MAX có thể che mất lỗi ấy; phải kiểm tra uniqueness phía fact trước.

Sau join lỗi, toàn bộ tập USD có bảy dòng thay vì năm; vẫn chỉ bốn mã chứng từ. Net thành `1168.00`, cost thành `740.00`, margin thành `428.00`. Phần chênh net là `1168 - 684 = 484`, đúng bằng net D100 bị lặp thêm một lần. Đây là dấu hiệu khoanh vùng, chưa phải bằng chứng duy nhất; bảng copies theo khóa mới chỉ ra dòng bị lặp.

### 6.2. Phương án sửa phải theo ý nghĩa phân công

- Nếu một chứng từ thực sự chỉ có một người phụ trách chính tại ngày ghi nhận, chọn đúng vai trò và khoảng hiệu lực theo quy tắc đã được xác nhận. Không dùng “lấy dòng đầu tiên” làm quy tắc thay thế.
- Nếu cần báo cáo đầy đủ tiền cho từng người, mỗi người có thể thấy D100 là `484`, nhưng tổng các dòng theo người sẽ không cộng được về doanh thu toàn đơn vị. Số đo này phải được đặt tên và diễn giải rõ.
- Nếu cần doanh thu phân bổ cộng được, phải có trọng số phân bổ nghiệp vụ. Ví dụ riêng D100 chia đều 50/50 thì mỗi người nhận net `242`; tổng hai người vẫn `484`. Cách phân bổ và làm tròn phần dư phải được phê duyệt, không tự giả định chia đều trong dữ liệu thật.
- Nếu chỉ kiểm tra sự tồn tại của phân công, có thể thiết kế một phép kiểm tra tồn tại thay vì mở rộng fact; vẫn cần xác nhận việc thiếu phân công có loại chứng từ hay không.

Không chữa lỗi bằng `SUM(DISTINCT NET)`. Hai dòng hợp lệ có cùng số tiền sẽ bị gộp mất. Cũng không đổi cardinality từ n:m thành n:1 để buộc kết quả “trông đúng”. Cardinality mô tả quan hệ dữ liệu, có thể ảnh hưởng tối ưu hóa; khai báo sai có thể cho kết quả khác khi chọn thêm thuộc tính. [SAP Help: Impact of Incorrect Join Cardinality Settings](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-performance-guide-for-developers/impact-of-incorrect-join-cardinality-settings)

### 6.3. Thử thay đổi drill-down

Kiểm tra cùng số đo ở ba truy vấn: chỉ tiền tệ; tiền tệ và chứng từ; tiền tệ, chứng từ và người phụ trách. Nếu hợp đồng nói thuộc tính người phụ trách là một chiều mô tả một-một, tổng phải giữ nguyên. Nếu đó là chiều phân bổ hoặc chiều chồng lấn, phải dùng tiêu chí riêng tương ứng.

Một tổng chỉ đúng khi bỏ chiều ra nhưng sai khi đưa chiều vào là bằng chứng cần đọc lại join và truy vấn, không phải lý do yêu cầu người dùng đừng drill-down. Lưu cả hai kết quả trong biên bản để tái lập hiện tượng.

## 7. Tổng bằng nhau vẫn sai: kiểm tra khóa và chênh lệch bù trừ

### 7.1. Một ca độc lập với tình huống join

Ca nhỏ sau **không cộng dồn** với dữ liệu lỗi mục 6. Nguồn có D100/10 = `324`, D100/20 = `160`, cộng `484`. Mô hình trả `314` và `170`, vẫn cộng `484`. Ngoài ra, một dòng nguồn giá trị 0 bị mất và một dòng 0 lạ xuất hiện trong mô hình. So sánh tổng tiền không phát hiện được bất kỳ lỗi nào trong bốn lỗi đó.

Truy vấn tự chứa sau nhóm riêng mỗi phía, giữ số dòng và số NULL trước khi ghép. Việc nhóm nhằm chẩn đoán, không có nghĩa chấp nhận khóa trùng.

```sql
WITH source_raw AS (
    SELECT 'D100' AS DOC_ID, '10' AS ITEM_ID,
           CAST(324.00 AS DECIMAL(19,2)) AS NET FROM DUMMY
    UNION ALL SELECT 'D100','20',160.00 FROM DUMMY
    UNION ALL SELECT 'D200','10',0.00 FROM DUMMY
), model_raw AS (
    SELECT 'D100' AS DOC_ID, '10' AS ITEM_ID,
           CAST(314.00 AS DECIMAL(19,2)) AS NET FROM DUMMY
    UNION ALL SELECT 'D100','20',170.00 FROM DUMMY
    UNION ALL SELECT 'D201','10',0.00 FROM DUMMY
), src AS (
    SELECT DOC_ID, ITEM_ID, COUNT(*) AS SRC_ROWS,
           SUM(CASE WHEN NET IS NULL THEN 1 ELSE 0 END) AS SRC_NULLS,
           SUM(NET) AS SOURCE_NET
    FROM source_raw
    GROUP BY DOC_ID, ITEM_ID
), mdl AS (
    SELECT DOC_ID, ITEM_ID, COUNT(*) AS MODEL_ROWS,
           SUM(CASE WHEN NET IS NULL THEN 1 ELSE 0 END) AS MODEL_NULLS,
           SUM(NET) AS MODEL_NET
    FROM model_raw
    GROUP BY DOC_ID, ITEM_ID
), paired AS (
    SELECT COALESCE(s.DOC_ID, m.DOC_ID) AS DOC_ID,
           COALESCE(s.ITEM_ID, m.ITEM_ID) AS ITEM_ID,
           s.SRC_ROWS, m.MODEL_ROWS, s.SRC_NULLS, m.MODEL_NULLS,
           s.SOURCE_NET, m.MODEL_NET,
           CASE
             WHEN s.DOC_ID IS NULL THEN 'ONLY_MODEL'
             WHEN m.DOC_ID IS NULL THEN 'ONLY_SOURCE'
             WHEN s.SRC_ROWS <> 1 OR m.MODEL_ROWS <> 1 THEN 'DUPLICATE_KEY'
             WHEN s.SRC_NULLS > 0 OR m.MODEL_NULLS > 0 THEN 'NULL_AMOUNT'
             WHEN s.SOURCE_NET <> m.MODEL_NET THEN 'AMOUNT_MISMATCH'
             ELSE 'MATCH'
           END AS CHECK_RESULT
    FROM src s
    FULL OUTER JOIN mdl m
      ON s.DOC_ID = m.DOC_ID AND s.ITEM_ID = m.ITEM_ID
)
SELECT DOC_ID, ITEM_ID, SRC_ROWS, MODEL_ROWS,
       SOURCE_NET, MODEL_NET, CHECK_RESULT,
       CASE WHEN SRC_ROWS = 1 AND MODEL_ROWS = 1
                 AND SRC_NULLS = 0 AND MODEL_NULLS = 0
            THEN MODEL_NET - SOURCE_NET
            ELSE NULL END AS DELTA_WHEN_COMPARABLE
FROM paired
ORDER BY DOC_ID, ITEM_ID;
```

Kết quả dự kiến:

| Khóa | Source net | Model net | Kết quả | Delta khi so sánh được |
|---|---:|---:|---|---:|
| D100/10 | 324.00 | 314.00 | AMOUNT_MISMATCH | -10.00 |
| D100/20 | 160.00 | 170.00 | AMOUNT_MISMATCH | 10.00 |
| D200/10 | 0.00 | NULL | ONLY_SOURCE | NULL |
| D201/10 | NULL | 0.00 | ONLY_MODEL | NULL |

`DELTA_WHEN_COMPARABLE` chỉ được xuất khi mỗi phía có đúng một dòng và không có số tiền NULL. Với khóa trùng, các tổng nhóm có thể hữu ích để điều tra nhưng chưa phải delta của một cặp dòng hợp lệ; truy vấn giữ trạng thái `DUPLICATE_KEY` và để delta này NULL.

Dùng trường khóa bắt buộc không NULL để nhận diện sự hiện diện ở hai phía. Trong triển khai thật, phải kiểm tra khóa thiếu trước khi ghép; không nối trên các trường khóa không đầy đủ và mong FULL OUTER JOIN tự giải quyết ý nghĩa của NULL. Thêm mọi thành phần khóa và tiền tệ cần thiết vào cả GROUP BY lẫn điều kiện join.

### 7.2. Hai số chênh lệch phục vụ hai câu hỏi

Với các dòng có mặt và hợp lệ ở cả hai phía:

```text
SIGNED_DELTA = SUM(MODEL_NET - SOURCE_NET)
ABS_DELTA    = SUM(ABS(MODEL_NET - SOURCE_NET))
```

Ở ca bù trừ: signed delta bằng `0`, nhưng abs delta bằng `20`. Số thứ nhất trả lời tổng báo cáo lệch bao nhiêu. Số thứ hai phát hiện sai lệch tại grain đang kiểm tra, không phải một khoản tiền nghiệp vụ để ghi nhận. Không tính abs delta sau khi đã cộng chênh lệch vì `ABS(SUM(delta))` vẫn bằng 0 trong ca này.

Ngoài ra cần đếm riêng `ONLY_SOURCE`, `ONLY_MODEL`, `DUPLICATE_KEY` và `NULL_AMOUNT`. Có thể tính một bridge tổng bằng cách coi phía vắng mặt là 0 **sau khi đã gắn cờ hiện diện**, nhưng không được dùng phép thay NULL bằng 0 để xóa các lỗi khóa hoặc lỗi thiếu số tiền.

## 8. Những điều kiện biên phải đưa vào bộ kiểm thử

### 8.1. Làm tròn dòng hay tổng

Một ca làm tròn độc lập có hai dòng, mỗi dòng giá trị chưa làm tròn là `1.005`. Theo quy tắc làm tròn half-up đến hai chữ số:

- Làm tròn từng dòng rồi cộng: `1.01 + 1.01 = 2.02`.
- Cộng rồi làm tròn: `ROUND(2.010, 2) = 2.01`.
- Chênh `0.01` đến từ thứ tự xử lý, không nhất thiết do HANA tính sai.

Phép thăm dò SQL chỉ đọc:

```sql
WITH amounts AS (
    SELECT CAST(1.005 AS DECIMAL(10,3)) AS AMOUNT FROM DUMMY
    UNION ALL SELECT CAST(1.005 AS DECIMAL(10,3)) FROM DUMMY
)
SELECT SUM(ROUND(AMOUNT, 2, ROUND_HALF_UP)) AS ROUND_LINES_THEN_SUM,
       ROUND(SUM(AMOUNT), 2, ROUND_HALF_UP) AS SUM_THEN_ROUND
FROM amounts;
```

Cú pháp ROUND có tham số số chữ số và chế độ làm tròn; cần chọn chế độ theo nguồn, không chỉ theo mặc định của công cụ. [SAP Help: ROUND Function](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-sql-reference-guide/round-function-numeric?locale=ja-JP)

Không chữa chênh lệch bằng cách nâng ngưỡng đến khi tất cả đều qua. Nếu nguồn làm tròn dòng, mô hình phải có cùng quy tắc hoặc có bridge giải thích chênh lệch được chấp thuận. Ngưỡng tiền tệ cần theo đơn vị tiền và grain kiểm tra; một ngưỡng chung `0.01` không mặc nhiên phù hợp cho mọi tiền tệ và mọi số lượng dòng.

### 8.2. NULL, số 0 và không có dòng

Ba trạng thái này khác nhau:

| Trạng thái | Ví dụ | Cách xử lý kiểm thử |
|---|---|---|
| Có dòng, tiền bằng 0 | Dòng miễn phí hợp lệ | Giữ khóa, kiểm tra đủ dòng và nguồn gốc số 0 |
| Có dòng, tiền NULL | Thiếu giá hoặc thiếu ánh xạ | Gắn lỗi thiếu dữ liệu; không tự gán là doanh thu 0 |
| Không có dòng | Chưa trích xuất được chứng từ | Gắn thiếu khóa; không che bằng phép cộng tiền |

`COALESCE(discount, 0)` chỉ đúng nếu nghiệp vụ xác định thiếu discount nghĩa là không có chiết khấu. Nếu NULL nghĩa là chưa lấy được điều kiện giá, thao tác ấy biến dữ liệu chưa biết thành số tiền có vẻ hợp lệ. Đối với bộ kiểm thử nhận dữ liệu ngoài fixture, kiểm tra tỷ lệ NULL ở mọi thành phần bắt buộc trước khi tính.

Nếu tổng net bằng 0, biên lãi phần trăm không xác định theo công thức của bài. Trả NULL kèm trạng thái “mẫu số bằng 0”, không gán 0% để biểu diễn rằng không có lãi. Ngay cả khi tử số cũng bằng 0, đó vẫn không phải bằng chứng về một tỷ lệ 0%.

### 8.3. Đảo chứng từ và chọn ngày

Trong tình huống chính, D101 và D103 cùng kỳ nên net cộng lại bằng 0. Nếu D103 được ghi nhận ngày `2026-11-02`, báo cáo tháng 10 vẫn phải có D101 `190`; tháng 11 mới nhận `-190`, theo hợp đồng ngày ghi nhận. Không sửa báo cáo tháng 10 bằng cách xóa D101 chỉ để hai kỳ cùng bằng số dư hiện tại.

Phải phân biệt ngày chứng từ, ngày ghi nhận, ngày tạo dữ liệu và ngày trích xuất. Bộ lọc dùng ngày nào thì cả hai phía dùng cùng nghĩa ngày đó. Dùng khoảng nửa mở `[đầu kỳ, đầu kỳ sau)` giúp tránh nhập nhằng điểm cuối; nếu trường là timestamp, còn phải thống nhất múi giờ và cách chuyển ngày nghiệp vụ.

### 8.4. Quy đổi tiền tệ

Bài chính không quy đổi vì thiếu tỷ giá tham chiếu là một dữ kiện có chủ ý. Nếu báo cáo yêu cầu net USD quy đổi từ EUR, hợp đồng mới cần ít nhất: tiền gốc, tiền đích, loại tỷ giá, ngày tỷ giá, hướng quy đổi, xử lý thiếu tỷ giá và vị trí làm tròn. SAP HANA calculation views có khả năng chuyển đổi tiền tệ với cấu hình tương ứng; điều đó không tự xác định thay doanh nghiệp bộ quy tắc phải dùng. [SAP Learning: Implementing Currency Conversion](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/implementing-currency-conversion_b9e42abd-1708-467d-a6d7-8a61912202f7)

Giữ cả amount/currency gốc và amount/currency đã chuyển đổi trong bằng chứng. Khi số quy đổi sai nhưng số gốc đúng, khoanh vùng tỷ giá và làm tròn trước khi nghi ngờ công thức tiền thuần.

### 8.5. Dữ liệu đến muộn và phạm vi phân quyền

So sánh nguồn lúc 09:00 với bản sao HANA mới đồng bộ đến 08:50 có thể cho chênh lệch thật tại thời điểm xem nhưng không phải lỗi công thức. Ghi rõ mốc trích xuất, mốc hoàn tất nạp và danh sách chứng từ đến sau mốc. Sau khi cùng mốc dữ liệu, chạy lại cùng truy vấn để phân biệt lỗi chuyển đổi và độ trễ.

Tương tự, nếu một vai trò chỉ xem một đơn vị còn nguồn tham chiếu chứa nhiều đơn vị, tổng khác nhau không tự chứng minh sai HANA. So sánh cùng phạm vi được phép, lưu danh tính hoặc vai trò kiểm thử ở mức cần thiết; không tắt phân quyền hoặc dùng tài khoản đặc quyền để ép hai tổng bằng nhau. Khi cần kiểm thử với vai trò khác, thực hiện theo quy trình cấp quyền đã được chấp thuận.

## 9. Quy trình nghiệm thu và bộ bằng chứng

### 9.1. Chạy đối chiếu theo thứ tự có thể giải thích

1. **Chốt hợp đồng:** ghi định nghĩa số đo, grain, nguồn tham chiếu và tiêu chí đạt trước khi nhìn kết quả.
2. **Đồng bộ phạm vi:** xác nhận cùng ngày nghiệp vụ, trạng thái, tiền tệ, đơn vị, mốc dữ liệu và phạm vi phân quyền.
3. **Kiểm tra tính hợp lệ đầu vào:** khóa bắt buộc không NULL, khóa không trùng, trường tính bắt buộc đầy đủ, không nhầm đơn vị giá.
4. **Chốt đường cơ sở nguồn:** số dòng, số chứng từ, tổng net/tax theo tiền tệ, một số chứng từ mẫu gồm cả ngoại lệ.
5. **Kiểm tra từng phép biến đổi:** ghi count và tổng tiền trước/sau join, bộ lọc và bước tính dòng. Đừng chờ đến tầng báo cáo mới đếm dòng.
6. **Ghép hai phía bằng khóa:** phân loại thiếu, thừa, trùng, NULL và lệch tiền. Giữ mẫu sai lệch đủ để truy về chứng từ.
7. **Nâng mức đối chiếu:** dòng → chứng từ → ngày hoặc đơn vị → tiền tệ; tính lại tỷ lệ ở từng mức phù hợp.
8. **Thử thay đổi drill-down:** xác nhận chiều mô tả không làm đổi tổng ngoài thiết kế, chiều phân bổ có bảo toàn tổng theo hợp đồng.
9. **Lập bridge và kết luận:** mọi khác biệt phải có nhãn nguyên nhân, bằng chứng và quyết định xử lý; không chỉ ghi “sai do dữ liệu”.
10. **Chạy lại sau sửa:** xác nhận lỗi đã hết và không làm hỏng ca đảo, tiền tệ, làm tròn, mẫu số 0 hay bộ lọc ngày.

### 9.2. Mẫu hồ sơ kết quả cho tình huống

| Trường hồ sơ | Nội dung mẫu |
|---|---|
| Mã lần kiểm thử | HANA-RECON-SYN-01 |
| Nguồn | Fixture tổng hợp trong bài, phiên bản nội dung kèm truy vấn |
| Phạm vi | C100; ngày ghi nhận tháng 10/2026; POSTED; USD và EUR tách riêng |
| Định nghĩa | Net làm tròn dòng, cost theo fixture, margin = net - cost |
| Kết quả USD chuẩn | 5 dòng; 4 chứng từ; net 684.00; cost 430.00; margin 254.00 |
| Kết quả EUR chuẩn | 1 dòng; 1 chứng từ; net 100.00; cost 60.00; margin 40.00 |
| Chứng từ ngoại lệ | D103 đảo D101; D104 ngoài trạng thái; D106 ngoài kỳ |
| Ca lỗi được phát hiện | Join phân công làm lặp D100; ca bù trừ tiền và thiếu/thừa dòng 0 |
| Giới hạn kết luận | Chưa xác minh giá vốn với nguồn độc lập; chưa tính lại thuế; không quy đổi tiền |
| Quyết định | Đường cơ sở fixture đạt; hai ca lỗi minh họa không đạt và không được dùng làm số báo cáo |

Hồ sơ thật cần bổ sung thời điểm chạy, phiên bản mô hình/truy vấn, tham số, danh tính kiểm thử, mốc nguồn và nơi lưu bằng chứng được phép. Chỉ lưu trường cần cho truy nguyên; che dữ liệu cá nhân hoặc thông tin nhạy cảm không phục vụ đối chiếu.

### 9.3. Tiêu chí đạt không chỉ có tổng tiền

Với đường cơ sở của bài, kết luận đạt khi đồng thời:

- Không có khóa thiếu, khóa thừa hoặc khóa trùng trong phạm vi đã thống nhất.
- Không có NULL ở các thành phần tiền bắt buộc.
- Mọi dòng so sánh có delta net bằng 0; signed delta và abs delta đều bằng 0.
- Tổng chứng từ khớp bảng tham chiếu; tổng tiền tệ khớp kết quả kỳ vọng.
- Margin và tỷ lệ khớp phép tính từ các thành phần đã nêu; EUR không lẫn vào USD.
- Bộ lọc loại đúng D104, D106 và giữ đúng D103.
- Khi đổi drill-down, hành vi của số đo phù hợp hợp đồng của từng chiều.
- Những nội dung chưa được kiểm chứng được ghi rõ, không suy rộng kết luận.

Nếu có sai lệch được phép do làm tròn hoặc mốc dữ liệu, phân loại riêng là ngoại lệ đã giải thích và lưu người phê duyệt, ngưỡng, ngày hết hiệu lực nếu có. Không gọi chung cả sai lệch chưa biết nguyên nhân và sai lệch đã chấp thuận là “đạt”.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Nguyên nhân hoặc hậu quả | Cách kiểm tra và sửa phù hợp |
|---|---|---|
| Chỉ đối chiếu tổng net | Lệch âm và dương triệt tiêu, dòng 0 mất không bị thấy | Ghép khóa, đếm thiếu/thừa, dùng cả signed và abs delta ở grain dòng |
| Tính `SUM(qty) * SUM(price)` | Đã cộng các mức giá không cộng được trước khi nhân | Tính tiền đúng grain ở node bên dưới rồi mới cộng |
| Đặt tất cả calculated measure ở node trên cùng | Một số công thức cần dữ liệu dòng đã bị tổng hợp mất | Phân loại công thức: tiền dòng ở dưới, tỷ lệ từ tổng ở trên |
| Dùng `SUM(DISTINCT amount)` chữa join trùng | Xóa cả các khoản hợp lệ tình cờ bằng nhau | Sửa quan hệ join, hiệu lực, vai trò hoặc quy tắc phân bổ |
| Chỉ đếm `DISTINCT DOC_ID` | D100 vẫn là một chứng từ dù dòng bị lặp hai lần | Đếm dòng và kiểm tra khóa dòng trước/sau từng join |
| Gán n:1 cho quan hệ thực n:m | Khai báo không phản ánh dữ liệu, có thể ảnh hưởng kết quả tối ưu hóa | Chứng minh quan hệ bằng khóa và dữ liệu, rồi mới đặt cardinality |
| Loại toàn bộ chứng từ đảo | Tổng doanh số thay đổi sai so với hợp đồng biến động trong kỳ | Giữ dấu theo nguồn, kiểm tra cặp đảo và ngày ghi nhận |
| Đổi NULL thành 0 ngay từ đầu | Dữ liệu thiếu trông giống giao dịch có số tiền 0 hợp lệ | Tách cờ hiện diện, cờ thiếu amount và giá trị số |
| Lấy trung bình các margin % | Trọng số và tác động chứng từ âm bị xử lý sai | Cộng margin, cộng net rồi chia; xử lý net bằng 0 riêng |
| Cộng 684 USD và 100 EUR thành 784 | Tổng không có đơn vị tiền tệ hợp lệ | Tách tiền tệ hoặc dùng hợp đồng quy đổi đầy đủ |
| Tăng tolerance để bỏ hết sai lệch | Lỗi công thức hoặc mất dữ liệu bị che | Giải thích nguyên nhân trước, duyệt ngưỡng theo grain và đơn vị |
| Dùng dữ liệu từ chính view làm nguồn độc lập | Chỉ xác minh kết quả tự sao chép | Dùng chứng từ hoặc nguồn tham chiếu được thẩm định riêng |
| So sánh khác mốc nạp hoặc khác vai trò | Nhầm độ trễ hoặc phạm vi bảo mật thành lỗi công thức | Chốt cùng mốc dữ liệu và phạm vi quyền được phép |

Không phải mọi khác biệt giữa nguồn và HANA đều cần “sửa HANA”. Nếu HANA đang tính đúng một số đo khác định nghĩa, cần sửa định nghĩa, tên số đo hoặc hợp đồng tiêu thụ. Nếu dữ liệu nguồn sai, phải đưa bằng chứng cho chủ sở hữu xử lý theo quy trình; bài học không cho phép sửa trực tiếp chứng từ.

## Bài thực hành

### Bài tập 1. Khôi phục đường truy nguyên của D100

Từ dữ liệu mục 4, tính net, cost và margin từng dòng D100. Cộng lên chứng từ, đối chiếu với bảng header, rồi tính margin %. Chỉ ra tại sao tổng net khác tổng gồm thuế.

<details>
<summary>Đáp án bài tập 1</summary>

- D100/10: net `3 * 120 * (1 - 0.10) = 324`; cost `3 * 70 = 210`; margin `114`.
- D100/20: net `2 * 80 = 160`; cost `2 * 50 = 100`; margin `60`.
- Chứng từ: net `484`; cost `310`; margin `174`; margin `% = 100 * 174 / 484 = 35.9504%` khi hiển thị bốn chữ số.
- Thuế nguồn hai dòng: `32.40 + 16 = 48.40`; tổng gồm thuế `484 + 48.40 = 532.40`.
- Net và gross là hai số đo khác nhau. So net HANA `484` với gross nguồn `532.40` sẽ tạo chênh giả `-48.40` dù cả hai đều đúng định nghĩa riêng.

</details>

### Bài tập 2. Chứng minh lỗi join và chọn cách xử lý

Sau join phân công ở mục 6, báo cáo USD trả net `1168` và vẫn đếm được bốn chứng từ. Xác định chênh lệch, số dòng bị thêm và hai khóa bị ảnh hưởng. Nếu nghiệp vụ muốn chia đều doanh thu D100 cho hai người, mỗi người nhận bao nhiêu net và margin?

<details>
<summary>Đáp án bài tập 2</summary>

- Net lệch `1168 - 684 = 484`.
- Số dòng tăng từ 5 lên 7; thêm một bản sao cho D100/10 và một bản sao cho D100/20.
- D100/10 từ `324` thành `648`; D100/20 từ `160` thành `320`.
- Nếu quy tắc chia đều được chấp thuận, mỗi người nhận net `484 * 0.5 = 242`, cost `310 * 0.5 = 155`, margin `174 * 0.5 = 87`.
- Đây là một số đo phân bổ. Không tự đưa chia đều vào mô hình thật khi chưa có quyết định nghiệp vụ. Đổi COUNT sang DISTINCT không sửa được tiền bị nhân bản.

</details>

### Bài tập 3. Tỷ lệ và chứng từ đảo

Tính margin % của tổng USD. So với trung bình đơn giản bốn tỷ lệ chứng từ ở mục 4. Nếu D103 bị loại khỏi kỳ, net và margin sẽ thành bao nhiêu? Điều đó có phù hợp hợp đồng hiện tại không?

<details>
<summary>Đáp án bài tập 3</summary>

- Tỷ lệ đúng của tổng: `100 * 254 / 684 = 37.1345%`.
- Trung bình bốn tỷ lệ chưa làm tròn là khoảng `34.7771%`, không phải tỷ lệ tổng. Các chứng từ có trọng số tiền khác nhau; chứng từ đảo còn mang dấu âm.
- Nếu loại D103: net `684 - (-190) = 874`; cost `430 - (-130) = 560`; margin `314`.
- Không phù hợp hợp đồng đo các chứng từ POSTED trong tháng theo dấu. D103 hợp lệ trong kỳ và phải giữ. Có thể định nghĩa một báo cáo khác, nhưng phải đổi rõ phạm vi và không gọi nó là cùng số đo.

</details>

### Bài tập 4. Phát hiện tổng khớp giả

Với ca mục 7, tính signed delta, abs delta cho các dòng có mặt ở hai phía. Đếm số dòng lệch tiền, số khóa chỉ nguồn và số khóa chỉ mô hình. Giải thích vì sao không nên thay mọi NULL thành 0 trước khi phân loại.

<details>
<summary>Đáp án bài tập 4</summary>

- Hai delta so sánh được: `-10` và `+10`; signed delta `0`, abs delta `20`.
- Hai dòng lệch tiền; một khóa chỉ nguồn D200/10; một khóa chỉ mô hình D201/10.
- Hai khóa vắng mặt đều có số tiền 0 ở phía tồn tại. Nếu ghép rồi đổi NULL thành 0 và chỉ so tiền, chúng sẽ trông giống dòng khớp. Phải giữ cờ hiện diện bằng khóa và số dòng.
- Kết luận không đạt, dù tổng nguồn và mô hình đều bằng `484`.

</details>

### Bài tập 5. Thiết kế ba ca biên

Viết kết quả mong đợi cho: hai dòng `1.005` theo quy tắc làm tròn dòng; net tổng bằng 0 với margin khác 0; và một dòng thiếu discount nhưng chưa có quy tắc nghiệp vụ cho NULL. Nêu loại bằng chứng cần bổ sung trước khi chấp thuận báo cáo.

<details>
<summary>Đáp án bài tập 5</summary>

- Hai dòng `1.005`: làm tròn half-up từng dòng ra `1.01`, tổng `2.02`. Nếu cộng trước ra `2.01`, cần sửa thứ tự hoặc chứng minh nguồn dùng quy tắc khác; không tự nâng tolerance.
- Net bằng 0: margin % theo công thức không xác định; trả NULL và cờ mẫu số bằng 0. Vẫn giữ net và margin tiền để người đọc hiểu tình huống.
- Discount NULL chưa rõ nghĩa: không tự mặc định 0. Gắn thiếu dữ liệu đầu vào và yêu cầu chủ sở hữu xác định NULL là không chiết khấu hay chưa có dữ liệu.
- Bằng chứng cần có: quy tắc làm tròn nguồn, định nghĩa tỷ lệ khi mẫu số 0 và ý nghĩa NULL đã được xác nhận; kèm bộ dữ liệu đầu vào, truy vấn, kết quả chi tiết và phạm vi lần chạy.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai tổng net bằng nhau chưa đủ để nghiệm thu?
2. Tại sao khóa chỉ có số chứng từ có thể không đủ trong SAP?
3. Khi nào nên tính một calculated amount trước aggregation, và khi nào tính tỷ lệ sau aggregation?
4. Với tập USD, tại sao phải giữ cả D101 và D103 dù chúng triệt tiêu tiền?
5. Có thể cộng USD và EUR nếu trong Semantics đã gắn mã tiền tệ không?
6. Điều gì cần kiểm tra khi thêm một chiều vào báo cáo làm đổi tổng?
7. Báo cáo net đã khớp có đồng nghĩa giá vốn và thuế đã được kiểm chứng không?
8. Làm sao phân biệt một dòng tiền 0 bị mất với một dòng tiền 0 hợp lệ?

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. Sai lệch các dòng có thể bù trừ; dòng 0 có thể mất hoặc thừa; khóa có thể trùng. Cần đối chiếu sự hiện diện, uniqueness, NULL và delta dòng.
2. Số chứng từ có thể chỉ duy nhất trong một hệ thống, đơn vị hoặc năm; một chứng từ có nhiều dòng, ledger hay loại tiền. Phải xác nhận khóa đúng của nguồn đang dùng.
3. Amount theo dòng cần giữ các thành phần ở grain dòng rồi cộng kết quả. Tỷ lệ tổng cần tính từ tử số và mẫu số đã tổng hợp, với quy tắc cho mẫu số 0.
4. Đây là tập biến động POSTED theo ngày ghi nhận trong kỳ. Giữ cả hai bảo toàn lịch sử, số chứng từ và đường truy nguyên; loại tùy ý làm sai tổng và phạm vi.
5. Không. Gắn semantics không biến hai đơn vị tiền tệ thành cùng đơn vị. Cần tách nhóm hoặc thực hiện chuyển đổi theo hợp đồng đầy đủ.
6. Điều kiện join, cardinality thực, tính duy nhất của chiều, hiệu lực, ngôn ngữ, bộ lọc và hành vi tổng hợp của truy vấn tiêu thụ; đồng thời xác định chiều có phải chiều phân bổ/chồng lấn không.
7. Không. Phải có đối chiếu riêng cho từng số đo hoặc xác định rõ phần nào chỉ là dữ liệu minh họa. Trong bài, cost được tính theo fixture, tax chỉ được cộng làm số kiểm soát.
8. Dùng khóa và cờ hiện diện trước khi thay NULL bằng giá trị hiển thị. Dòng 0 hợp lệ vẫn có khóa nguồn và khóa mô hình; dòng bị mất chỉ hiện diện một phía.

</details>

## Checklist nghiệm thu

- [ ] Đã ghi rõ tên số đo, công thức và nguồn tham chiếu độc lập.
- [ ] Đã xác nhận grain và toàn bộ thành phần khóa, kể cả phạm vi hệ thống/năm khi cần.
- [ ] Đã thống nhất loại ngày, khoảng kỳ, mốc trích xuất và tình trạng nạp.
- [ ] Đã thống nhất trạng thái hợp lệ, quy tắc hủy/đảo và cách giữ dấu.
- [ ] Đã tách amount theo đúng currency và đơn vị số lượng/đơn vị giá.
- [ ] Đã kiểm tra precision, scale, vị trí và chế độ làm tròn.
- [ ] Đã đếm khóa trùng, khóa thiếu, khóa thừa và trường đầu vào NULL.
- [ ] Đã so số dòng và tổng tiền trước/sau từng join đáng kể.
- [ ] Đã đối chiếu delta ở mức dòng, chứng từ và tổng tiền tệ.
- [ ] Đã dùng cả signed delta và abs delta, không chỉ tổng thuần.
- [ ] Đã tính tỷ lệ từ tổng và có trạng thái cho mẫu số bằng 0.
- [ ] Đã thử drill-down và giải thích rõ chiều mô tả, phân bổ hoặc chồng lấn.
- [ ] Đã xác nhận phạm vi phân quyền mà không tắt cơ chế bảo mật.
- [ ] Đã lưu truy vấn, tham số, phiên bản và các ngoại lệ có thể tái lập.
- [ ] Đã ghi giới hạn kết luận, không coi net khớp là mọi số đo đều đúng.
- [ ] Không thực hiện sửa chứng từ, thay đổi mô hình thật hoặc cập nhật dữ liệu để làm đẹp kết quả.

## Tổng kết

**Kết luận:** đường đối chiếu đáng tin cậy bắt đầu ở khóa chứng từ và kết thúc ở một tổng có cùng nghĩa, cùng phạm vi, cùng đơn vị. HANA tính ra một con số không đủ; người kiểm chứng phải chỉ ra được con số đó hình thành từ dòng nào, qua phép biến đổi nào và còn giới hạn kiểm chứng nào.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để kiểm tra đặc tính HANA, không cung cấp các số liệu giả lập của bài. Đọc đúng tài liệu sản phẩm và phiên bản đang triển khai; không lấy quy tắc của data lake relational engine thay cho SAP HANA database.

1. [SAP Learning — Working with Aggregation Nodes](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/working-with-aggregation-nodes_d65e2943-eab2-44a7-ab7b-fdf446a0ed14): thứ tự calculated column/aggregation và ảnh hưởng của grain.
2. [SAP Help — Numeric Data Types](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-json-document-store-guide/4ee2f261e9c44003807d08ccc2e249ac.html?locale=en-US&state=PRODUCTION&version=2025_4_QRC): DECIMAL có precision/scale và đặc tính số dấu phẩy động.
3. [SAP Help — SUM Function](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-sql-reference-guide/sum-function-aggregate?locale=en-us): hàm tổng hợp trong SAP HANA SQL.
4. [SAP Help — NULLIF Function](https://help.sap.com/docs/SAP_HANA_PLATFORM/4fe29514fd584807ac9f2a04f6754767/20e5f7fe751910149ecdc8ee8a8a5c85.html): xử lý mẫu số bằng 0 trong phép chia minh họa.
5. [SAP Help — ROUND Function](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-sql-reference-guide/round-function-numeric?locale=ja-JP): cú pháp tham số và chế độ làm tròn, trang chính thức bản tiếng Nhật.
6. [SAP Help — Impact of Incorrect Join Cardinality Settings](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-performance-guide-for-developers/impact-of-incorrect-join-cardinality-settings): rủi ro khai báo cardinality không phản ánh dữ liệu.
7. [SAP Help — Associate Measures with Currency](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-modeling-guide-for-sap-web-ide-full-stack/associate-measures-with-currency): ngữ nghĩa amount/currency trong mô hình.
8. [SAP Learning — Implementing Currency Conversion](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/implementing-currency-conversion_b9e42abd-1708-467d-a6d7-8a61912202f7): các thành phần cần lưu ý khi chuyển đổi tiền tệ.
