# Đọc luồng dữ liệu trong calculation view có sẵn

> **Trọng tâm:** Theo dấu một chỉ tiêu qua nguồn, bộ lọc, phép nối và cấp tổng hợp của calculation view đã có, thay vì chỉ nhìn số cuối trên báo cáo. **Nguyên tắc cốt lõi:** mỗi đoạn phải giải thích được đường đi của cột, tập khóa dòng và tổng có đơn vị trong cùng ngữ cảnh truy vấn; lineage đúng không thay thế kiểm tra mất hoặc nhân dòng.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Vẽ lại đường đi từ các nguồn tới đầu ra của calculation view.
- Theo dấu một chỉ tiêu ngược về biểu thức, cột nguồn và chứng từ giả lập.
- Ghi rõ khóa nhận diện dòng, bộ lọc, tham số, điều kiện nối và cấp tổng hợp tại từng đoạn.
- Phân biệt kết luận từ thiết kế với kết quả quan sát trong một lần chạy được cấp phép.
- Giải thích chênh lệch bằng các số kiểm soát thay vì đoán theo tên node.

## 1. Bối cảnh và phạm vi đọc

Một báo cáo trả về doanh thu 580 không tự chứng minh rằng mô hình đúng. Con số có thể đã mất chứng từ ở một phép nối, bị nhân đôi khi lấy mô tả nhiều ngôn ngữ, rồi tình cờ được bộ lọc khác bù lại. Đọc calculation view là giải thích được **dòng nào đi vào, dòng nào bị loại, cột nào thay đổi và phép tính được thực hiện ở cấp chi tiết nào**.

Bài này thuộc chương **HANA cho phân tích** của module **SAP_DATA_ANALYTICS**. Đích đến là hiểu một mô hình đã có trước khi sử dụng số liệu cho báo cáo SAP hoặc chuyển tiếp sang lớp phân tích khác. Không xây calculation view mới, không sửa nguồn, không triển khai, không thay phân quyền và không tối ưu mô hình trong bài này.

Ví dụ giao diện trong tài liệu tham chiếu là **SAP HANA Cloud với SAP Business Application Studio (BAS), mô hình graphical calculation view trong HDI**. Với SAP HANA Platform, SAP Web IDE hoặc SAP HANA studio, cần dùng hướng dẫn đúng phiên bản của hệ thống; không suy rằng vị trí menu, cách đặt tên đối tượng runtime hay chức năng preview đều giống BAS. Bài không giả định người học có quyền truy cập SAP thật.

Toàn bộ tên `CV_LAB_NET_SALES`, `F_BILL_ITEM`, `D_CUSTOMER_TEXT`, mã chứng từ và số liệu bên dưới là **giả lập cho học tập**, không phải nội dung chuẩn SAP. Đây là ca độc lập, không đại diện cho quy tắc ghi nhận doanh thu thực tế. Chỉ đọc bản thiết kế được cung cấp hoặc dữ liệu trong sandbox đã được cho phép. Không xuất dữ liệu khách hàng thật để hoàn thành bài.

## 2. Ba lớp thông tin không được trộn lẫn

### 2.1. Thiết kế, đối tượng đã triển khai và truy vấn tiêu thụ

Khi tiếp nhận một view, trước hết xác định mình đang xem lớp nào:

| Lớp | Cho biết điều gì | Chưa chứng minh được điều gì |
| --- | --- | --- |
| Design-time artifact | Node, mapping, biểu thức và thuộc tính trong bản thiết kế | Bản đó chính là bản đang được báo cáo sử dụng |
| Đối tượng runtime đã triển khai | Đối tượng có thể được truy vấn trong môi trường đã xác định | Kết quả mọi người dùng hoặc mọi ứng dụng đều giống nhau |
| Truy vấn tiêu thụ | Cột yêu cầu, bộ lọc, giá trị tham số và phép tổng hợp của lần đọc cụ thể | Toàn bộ dữ liệu nguồn hoặc mọi đường đi của mô hình |

Ghi tên môi trường, định danh view, phiên bản/bản triển khai được xác nhận và thời điểm dữ liệu. Nếu chưa xác nhận design-time khớp runtime, ghi rõ **“đã đọc thiết kế, chưa xác nhận bản triển khai”**. Không nhấn Deploy chỉ để làm cho hai bản giống nhau.

Sơ đồ node mô tả logic của mô hình, không phải cam kết thứ tự chạy vật lý hay danh sách bảng trung gian đã lưu. Không kết luận “node này chắc chắn chạy trước trên máy chủ” chỉ từ vị trí của nó trên hình. Trong phạm vi bài, ta lần theo quan hệ dữ liệu để hiểu kết quả; không phân tích execution plan.

### 2.2. Định nghĩa, dữ liệu và ngữ cảnh người dùng

Một bộ hồ sơ đọc tối thiểu gồm:

```text
View: CV_LAB_NET_SALES (giả lập)
Bản thiết kế/runtime: ghi định danh thực tế nếu được cung cấp
Câu hỏi: số tiền theo vùng trong tháng 12/2026 của công ty C100
Cột yêu cầu: COMPANY, CURRENCY, REGION_CODE, REGION_TEXT,
            NET_AMOUNT, QTY, AVG_UNIT_AMOUNT
Tham số: IP_FROM = 2026-12-01; IP_TO_EXCL = 2027-01-01;
         IP_COMPANY = C100; IP_LANGUAGE = VI
Bộ lọc thiết kế: STATUS = P
Bộ lọc truy vấn ngoài: không có
Người dùng/kết nối: ghi ngữ cảnh được phép, không ghi mật khẩu/token
Dữ liệu: bộ giả lập cố định của bài
Mức bằng chứng: tính tay hoặc truy vấn sandbox, ghi riêng
```

Hai người mở cùng một view vẫn có thể đang so sánh khác công ty, ngày chốt, ngôn ngữ, quyền dữ liệu hoặc nhóm cột. Vì thế, ảnh chụp một con số không thay thế được hồ sơ trên.

## 3. Đọc node như một hợp đồng dữ liệu

SAP mô tả view node là khối xây dựng của calculation view. Để đọc, không cần ghi nhớ mọi loại node trước; cần biết node nhận gì, thay đổi gì và xuất gì. Tham chiếu: [SAP Help: Working With View Nodes](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-modeling-guide-for-sap-business-application-studio/20ad4018a0ab4f2f84968beb8ab521e2.html).

### 3.1. Projection: chọn cột chưa đủ, phải đọc cả biểu thức và filter

Projection có thể chọn cột, chứa calculated column, tham số và bộ lọc. Vì vậy, đừng hiểu tên `P_FACT` là “đọc nguyên bảng”. Tham chiếu: [SAP Learning: Using Projection Nodes](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/using-projection-nodes_b2e44ea6-aa29-4fc0-a62f-20c7840dce3b).

Với mỗi projection, ghi:

- Nguồn thực sự là bảng, view khác hay đối tượng được ánh xạ qua cơ chế truy cập đã cấu hình.
- Cột nào được đưa lên, đổi tên hoặc không còn xuất hiện.
- Bộ lọc dùng hằng số, tham số hay giá trị phụ thuộc ngữ cảnh.
- Biểu thức tạo cột mới; kiểu dữ liệu, khả năng có `NULL` và điểm làm tròn.

Ví dụ `NET_AMOUNT` ở đầu ra có thể chỉ là tên mới của `LINE_AMOUNT`, không phải cột vật lý trùng tên ở nguồn. Nếu nguồn là view khác, tiếp tục theo dấu trong phạm vi được cấp quyền; nếu chưa có định nghĩa nguồn, đánh dấu điểm dừng thay vì bịa logic bên trong.

### 3.2. Join: đọc điều kiện, hướng giữ dòng và số bản ghi khớp

Join cần điều kiện nối và loại nối. Inner join chỉ giữ dòng có đối tác khớp; left outer join giữ dòng bên trái, kể cả không có đối tác bên phải. Một dòng bên trái vẫn có thể tạo nhiều dòng đầu ra nếu khớp nhiều dòng bên phải. Tham chiếu: [SAP Learning: Using Join Nodes](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/using-join-nodes_c942221d-d494-4e08-af8d-3419947c86e2).

Đọc điều kiện đầy đủ, không chỉ đường nối giữa hai hộp. Ví dụ khóa khách hàng có thể cần cả `COMPANY` và `CUSTOMER`; bảng mô tả còn cần `LANG`. Với dữ liệu hiệu lực theo thời gian, cần kiểm tra thêm điều kiện thời gian đã được mô hình hóa, không mặc định mã khách hàng là duy nhất.

Phân biệt:

- **Cardinality khai báo:** quan hệ mô hình công bố, ví dụ phía trái nhiều dòng ứng với tối đa một dòng phía phải.
- **Tính duy nhất quan sát:** kết quả kiểm tra trên tập dữ liệu và điều kiện hiện có.
- **Ràng buộc được bảo đảm:** điều được thiết kế nguồn hoặc quy trình chất lượng dữ liệu thực sự bảo đảm lâu dài.

Cardinality có thể được optimizer sử dụng khi quyết định bỏ qua phép nối không cần thiết; khai báo sai có thể gây kết quả bất ngờ. Một đề xuất từ dữ liệu hiện tại không tự cập nhật theo dữ liệu tương lai. Bài chỉ ghi nhận và báo vấn đề, không sửa cardinality để làm hết chênh lệch. Tham chiếu: [SAP Learning: Optimizing Joins](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/optimizing-joins_c2a47077-c573-4ca3-95e2-be564528354d).

### 3.3. Union: nối thêm dòng, không phải đối chiếu khóa

Union đưa nhiều tập dữ liệu về bộ cột chung. Cần đọc mapping từng nhánh, giá trị hằng và cách xử lý cột không được ánh xạ. Union node thông thường giữ các giá trị lặp như `UNION ALL`; không mặc định nó khử chứng từ trùng. Tham chiếu: [SAP Learning: Working with the Union Node](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/working-with-the-union-node_fbcf93fa-f82c-491a-916f-627b21576e85).

Nếu gặp nhánh Actual và Plan, kiểm tra xem loại dữ liệu/kịch bản có còn được phân biệt ở đầu ra không. Hai nhánh cùng mang chứng từ 100 và 100 có thể tạo 200 ở bước SUM tiếp theo. Aggregation sau union không tự biết dòng nào là bản sao cần loại bỏ. Đừng dùng tổng cuối cùng làm bằng chứng rằng các nhánh không chồng lấn.

### 3.4. Aggregation và calculated column: hỏi “tính ở cấp nào?”

Aggregation nhóm theo thuộc tính và áp dụng hàm tổng hợp cho measure. Trong aggregation node, calculated column được tính sau các hàm tổng hợp; nếu nghiệp vụ cần tính theo dòng trước, phải tìm phép tính ở node phía dưới thích hợp. Tham chiếu: [SAP Learning: Working with Aggregation Nodes](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/working-with-aggregation-nodes_d65e2943-eab2-44a7-ab7b-fdf446a0ed14).

Với mỗi measure, ghi riêng công thức và cấp tính. Ví dụ giả lập:

```text
Cấp dòng chứng từ:
LINE_AMOUNT = QTY * UNIT_PRICE

Cấp nhóm công ty + tiền tệ + vùng:
NET_AMOUNT = SUM(LINE_AMOUNT)
QTY = SUM(QTY)
AVG_UNIT_AMOUNT = NET_AMOUNT / QTY, nếu QTY khác 0
```

Không thay `SUM(QTY * UNIT_PRICE)` bằng `SUM(QTY) * SUM(UNIT_PRICE)`. Cũng không mặc định có thể cộng các giá trị trung bình hoặc lấy trung bình của các trung bình. Cần giữ đúng cấp tính của biểu thức, không chỉ tên cột. SAP minh họa riêng rủi ro tính toán trên các measure đã tổng hợp tại [Generating Calculated Columns](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/generating-calculated-columns_ade323bc-6ab2-4667-aded-3db6c32f6586).

Ngoài cấp nhóm đang hiển thị, nếu thấy Keep Flag hoặc các thuộc tính ảnh hưởng tổng hợp, ghi lại để kiểm tra theo hướng dẫn đúng phiên bản. Không suy ra toàn bộ hành vi chỉ từ số cột đang thấy ở một ảnh preview.

### 3.5. Semantics: ý nghĩa đầu ra, không phải chứng nhận dữ liệu đúng

Semantics nằm ở đỉnh calculation view và mô tả vai trò, ý nghĩa các cột cho bên tiêu thụ. Cần đọc attribute/measure, nhãn, tiền tệ, đơn vị và cột liên quan, thay vì chỉ nhìn tên kỹ thuật. Việc ứng dụng sử dụng thông tin ngữ nghĩa còn phụ thuộc ứng dụng tiêu thụ. Tham chiếu: [SAP Learning: Working with Common Features of Calculation Views](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/working-with-common-features-of-calculation-views_db0c1ca5-73de-43c3-943b-31af594e6dde).

Một cột mang nhãn “Doanh thu VND” không tự chứng minh đã quy đổi sang VND. Phải tìm thấy logic quy đổi hoặc xác nhận mọi dòng cùng tiền tệ. Tương tự, không cộng số lượng chiếc với kilogram chỉ vì cả hai đều mang tên `QTY`. Trong bộ giả lập của bài, tất cả dòng đều là USD và cùng một đơn vị hàng giả định, nên việc cộng được xác định rõ trong đề.

## 4. Tham số và bộ lọc nằm ở đâu trong đường đi?

Không gộp mọi ô nhập trên màn hình thành một loại “filter”. Khi đọc định nghĩa, lập bảng sau:

| Thành phần | Câu hỏi phải trả lời | Ví dụ giả lập |
| --- | --- | --- |
| Filter cố định | Áp dụng tại node nào, với điều kiện gì? | `STATUS = 'P'` tại `P_FACT` |
| Input parameter | Giá trị được dùng trong biểu thức hoặc được truyền xuống đâu? | `IP_FROM` và `IP_TO_EXCL` dùng trong điều kiện ngày |
| Variable | Gắn với thuộc tính nào, có bắt buộc và có mặc định không? | Lựa chọn vùng ở phía tiêu thụ nếu view định nghĩa |
| Filter truy vấn ngoài | Thuộc truy vấn nào, có thay đổi nhóm cột được yêu cầu không? | Chỉ lấy `REGION_CODE = 'N'` |
| Giới hạn dữ liệu theo quyền | Ngữ cảnh nào được áp dụng, đã được phép kiểm tra chưa? | Người dùng chỉ được xem công ty mình phụ trách |

Variable cung cấp lựa chọn lọc động cho thuộc tính ở truy vấn trên view. Nó không cho người đọc tùy chọn chính xác node áp dụng như một biểu thức thiết kế tại node. Tham chiếu: [SAP Learning: Implementing Variables](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/implementing-variables_f5eec29a-e2a4-49f8-a748-f3330edc8a1d).

Input parameter có thể cấp giá trị cho filter expression, calculated column hoặc thành phần xử lý khác; việc có tham số không có nghĩa nó chỉ lọc một cột cùng tên. Với view lồng nhau, theo cả mapping xuống view nguồn, giá trị mặc định và chỗ sử dụng thực tế. Tham chiếu: [SAP Learning: Implementing Input Parameters](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/implementing-input-parameters_d9107a0d-57a2-46a9-9d9c-97136a4ab3a6).

Về logic, “lọc nguồn trước join” và “lọc kết quả sau join” có thể khác nhau, nhất là với outer join. Optimizer có thể biến đổi cách thực hiện khi bảo toàn ngữ nghĩa, nhưng điều đó không làm hai yêu cầu nghiệp vụ khác nhau trở thành một. Cần diễn đạt đúng tập dòng mong muốn trước khi nhận xét vị trí filter.

## 5. Sản phẩm mẫu: hồ sơ đọc doanh thu giả lập theo vùng

### 5.1. Đầu bài và dữ liệu nguồn

View giả lập `CV_LAB_NET_SALES` phục vụ câu hỏi: **trong tháng 12/2026, công ty C100 có số tiền từ các dòng trạng thái P phân theo vùng khách hàng là bao nhiêu?**

Quy ước riêng cho ca này:

- `P` là trạng thái được tính; `C` là trạng thái bị loại. Không suy thành ý nghĩa mã trạng thái chuẩn SAP.
- Một dòng nguồn được nhận diện bởi `(COMPANY, DOC_ID, ITEM_ID)`; bộ dữ liệu này chỉ thuộc một năm và một hệ thống giả lập.
- Ngày dùng để chọn kỳ là `POSTING_DATE`, kiểu ngày, không phải múi giờ hay ngày tạo chứng từ.
- Tháng 12 dùng khoảng nửa mở `2026-12-01 <= POSTING_DATE < 2027-01-01`.
- Không có thuế, chiết khấu, hoàn hàng hoặc chuyển đổi tiền tệ. Số tiền dòng bằng số lượng nhân đơn giá. Các giá trị tiền trong bảng dùng dấu chấm nếu có phần thập phân.

Nguồn `F_BILL_ITEM`:

| COMPANY | DOC_ID | ITEM_ID | POSTING_DATE | CUSTOMER | STATUS | QTY | UNIT_PRICE | CURRENCY |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| C100 | B100 | 10 | 2026-12-01 | K01 | P | 2 | 100 | USD |
| C100 | B100 | 20 | 2026-12-01 | K01 | P | 1 | 50 | USD |
| C100 | B101 | 10 | 2026-12-02 | K02 | P | 3 | 40 | USD |
| C100 | B102 | 10 | 2026-12-02 | K03 | C | 1 | 80 | USD |
| C100 | B103 | 10 | 2026-11-30 | K03 | P | 4 | 25 | USD |
| C100 | B104 | 10 | 2026-12-03 | K03 | P | 2 | 60 | USD |
| C100 | B105 | 10 | 2026-12-03 | K02 | P | 1 | 90 | USD |
| C200 | B106 | 10 | 2026-12-03 | K01 | P | 5 | 20 | USD |

Nguồn `D_CUSTOMER_TEXT`:

| COMPANY | CUSTOMER | LANG | REGION_CODE | REGION_TEXT |
| --- | --- | --- | --- | --- |
| C100 | K01 | VI | N | Bắc |
| C100 | K01 | EN | N | North |
| C100 | K02 | VI | S | Nam |
| C100 | K02 | EN | S | South |

Không có dòng mô tả cho K03. Không được điền K03 vào vùng Bắc hoặc Nam bằng suy đoán.

### 5.2. Bản thiết kế giả lập được giao để đọc

```text
F_BILL_ITEM
  -> P_FACT
       giữ COMPANY, DOC_ID, ITEM_ID, POSTING_DATE, CUSTOMER,
           CURRENCY, QTY
       lọc COMPANY = IP_COMPANY
           POSTING_DATE >= IP_FROM
           POSTING_DATE < IP_TO_EXCL
           STATUS = 'P'
       tính LINE_AMOUNT = QTY * UNIT_PRICE
                                           \
                                            -> J_CUSTOMER (LEFT OUTER)
                                           /     P_FACT.COMPANY = P_TEXT.COMPANY
D_CUSTOMER_TEXT                           /      P_FACT.CUSTOMER = P_TEXT.CUSTOMER
  -> P_TEXT ----------------------------
       lọc LANG = IP_LANGUAGE
       giữ COMPANY, CUSTOMER, REGION_CODE, REGION_TEXT

J_CUSTOMER
  -> A_REGION
       nhóm COMPANY, CURRENCY, REGION_CODE, REGION_TEXT
       NET_AMOUNT = SUM(LINE_AMOUNT)
       QTY = SUM(QTY)
       AVG_UNIT_AMOUNT = NET_AMOUNT / QTY, QTY = 0 thì NULL
  -> Semantics
       COMPANY, CURRENCY, REGION_CODE, REGION_TEXT: attribute
       NET_AMOUNT, QTY, AVG_UNIT_AMOUNT: measure
       NET_AMOUNT liên quan CURRENCY
```

Đây là mô tả logic để đọc, không phải nội dung XML của một artifact thật. Tên node giúp trao đổi nhưng **định nghĩa bên trong mới là bằng chứng**.

Sơ đồ dưới tóm tắt đúng hai nhánh và điểm gộp của bản thiết kế trên. Các số là kết quả kỳ vọng của fixture, không phải thống kê execution plan.

```mermaid
flowchart TD
    F["F_BILL_ITEM: 8 dòng nguồn"] --> PF["P_FACT: lọc phạm vi và tính tiền dòng"]
    D["D_CUSTOMER_TEXT: 4 mô tả"] --> PT["P_TEXT: chọn VI còn 2 khóa"]
    PF --> J["J_CUSTOMER: left outer join theo công ty và khách hàng"]
    PT --> J
    J --> A["A_REGION: gộp vùng, cộng tiền và số lượng"]
    A --> S["Semantics: vai trò cột và liên kết tiền tệ"]
    S --> O["Hồ sơ đầu ra: 3 nhóm, 580 USD, 1 dòng thiếu mô tả"]
```

### 5.3. Lần theo một cột, một dòng và một tổng

**Theo cột `NET_AMOUNT`:** bắt đầu ở Semantics, tìm mapping tới `A_REGION.NET_AMOUNT`, tìm hàm `SUM` và đầu vào `J_CUSTOMER.LINE_AMOUNT`, rồi quay về biểu thức tại `P_FACT`, sử dụng `F_BILL_ITEM.QTY * F_BILL_ITEM.UNIT_PRICE` từ nguồn. Tiếp tục ghi rằng đơn vị tiền là `CURRENCY` từ cùng dòng fact. Cột vùng đến từ nhánh mô tả, không sinh ra số tiền.

**Theo dòng B104/10:** khóa đầy đủ là `C100, B104, 10`. Dòng có ngày 03/12, trạng thái P, số lượng 2 và đơn giá 60, nên qua `P_FACT` với `LINE_AMOUNT = 120`. K03 không có mô tả; left outer join vẫn giữ dòng với vùng `NULL`. Khi tổng hợp, 120 đóng góp vào nhóm chưa có vùng, không biến mất và không tự thành 0.

**Theo tổng kiểm soát:** cộng năm dòng đủ điều kiện trước join: `200 + 50 + 120 + 120 + 90 = 580 USD`. Nếu chỉ có hai vùng Bắc/Nam mà tổng 460, cần tìm 120 của B104/10 trước khi kết luận nguồn thiếu chứng từ.

### 5.4. Bảng kiểm soát qua các điểm quan sát

Các bước lọc tách dưới đây chỉ để giải thích số học, không khẳng định view tạo ra ba node lọc riêng hoặc máy chủ thực thi tuần tự như bảng.

| Điểm quan sát logic | Số dòng | Tổng QTY | Tổng số tiền tính theo dòng | Giải thích |
| --- | --- | --- | --- | --- |
| Toàn bộ fact giả lập | 8 | 19 | 860 USD | Chưa giới hạn phạm vi |
| Chỉ COMPANY = C100 | 7 | 14 | 760 USD | Loại B106/10: 100 USD |
| Thêm điều kiện tháng 12 | 6 | 10 | 660 USD | Loại B103/10: 100 USD |
| Thêm STATUS = P, đầu ra P_FACT | 5 | 9 | 580 USD | Loại B102/10: 80 USD |
| P_TEXT sau LANG = VI | 2 | Không áp dụng | Không áp dụng | Mỗi khóa COMPANY + CUSTOMER có một mô tả trong bộ mẫu |
| J_CUSTOMER left outer join đúng | 5 | 9 | 580 USD | Một dòng fact không có mô tả |
| A_REGION ở nhóm vùng được yêu cầu | 3 | 9 | 580 USD | Gộp hai dòng Bắc và hai dòng Nam |

“Không áp dụng” khác 0: nhánh mô tả không có số lượng hay tiền để cộng.

Đầu ra theo vùng:

| COMPANY | CURRENCY | REGION_CODE | REGION_TEXT | Số dòng fact đóng góp | QTY | NET_AMOUNT | AVG_UNIT_AMOUNT |
| --- | --- | --- | --- | --- | --- | --- | --- |
| C100 | USD | N | Bắc | 2 | 3 | 250.00 | 83.3333 |
| C100 | USD | S | Nam | 2 | 4 | 210.00 | 52.5000 |
| C100 | USD | NULL | NULL | 1 | 2 | 120.00 | 60.0000 |

`Số dòng fact đóng góp` là số chẩn đoán bổ sung của bài, không mặc định là measure có sẵn trong view. Dòng `NULL` là cách trình bày giá trị chưa biết, không phải chuỗi ký tự `'NULL'` trong dữ liệu.

Nếu cần chỉ tiêu đơn giá bình quân toàn công ty trong ca này, tính lại từ tử số và mẫu số: `580 / 9 = 64.4444` khi hiển thị bốn chữ số thập phân. Không cộng `AVG_UNIT_AMOUNT` của ba vùng. Trung bình đơn giản năm đơn giá dòng là 68, nhưng đó là chỉ tiêu khác, không phải bình quân có trọng số số lượng.

### 5.5. Hồ sơ bàn giao đã điền và lý do thiết kế

Sản phẩm của ca này là **bản đồ luồng + bảng kiểm soát + kết luận có giới hạn**, không phải một view được triển khai. Mục 5.1–5.4 đã cung cấp đầu vào, quy tắc và đầu ra đầy đủ; SQL tự chứa ở mục 7.3 cho một cách biểu diễn lại logic bằng truy vấn chỉ đọc.

| Thành phần bàn giao | Kết quả kỳ vọng đã điền |
| --- | --- |
| Hợp đồng | C100, tháng 12/2026 theo POSTING_DATE, trạng thái P, ngôn ngữ VI; không filter ngoài; dữ liệu tổng hợp cố định |
| Dấu vết cột và dòng | NET_AMOUNT bắt nguồn từ SUM của QTY × UNIT_PRICE; khóa C100/B104/10 đi tới nhóm vùng NULL với 120 USD |
| Đối chiếu tại join | Trước và sau đều 5 dòng, 5 khóa fact, 9 đơn vị và 580 USD; 1 khóa không khớp mô tả, không có khóa bị nhân |
| Đầu ra hoàn chỉnh | Bắc: 250 USD/3 đơn vị; Nam: 210 USD/4 đơn vị; chưa có vùng: 120 USD/2 đơn vị; đơn giá bình quân từng nhóm ở mục 5.4 |
| Quyết định | Chấp nhận tính nhất quán của phép đọc trên fixture; ghi ngoại lệ thiếu mô tả K03, không tuyên bố dữ liệu master đầy đủ hoặc SAP runtime đã đạt |
| Bằng chứng còn thiếu | Chưa có kết quả chạy HANA, định danh bản triển khai thật và phạm vi người dùng thật; không dùng hồ sơ giả lập thay nghiệm thu vận hành |

Ba quyết định cần giải thích khi bàn giao:

1. **Giữ khóa fact cho tới điểm gộp:** số tiền đúng nhưng khóa bị nhân vẫn là lỗi. Theo khóa công ty/chứng từ/dòng giúp chỉ ra B104/10 còn hay mất trước khi đối chiếu tổng theo vùng.
2. **Lọc ngôn ngữ ở nhánh mô tả và dùng left join theo hợp đồng:** VI chọn một mô tả cho K01/K02; left join giữ K03 chưa có mô tả. Hai quy tắc giải quyết hai câu hỏi khác nhau, nên không đổi inner join hoặc dùng DISTINCT để làm tổng đẹp.
3. **Tính tiền ở dòng, tính tỷ lệ sau gộp và giữ tiền tệ:** 580/9 là bình quân có trọng số, không phải tổng ba bình quân vùng. Bản đồ phải chỉ được nơi tạo tử/mẫu và đơn vị của chúng, không chỉ chép nhãn measure.

**Nhánh ngoại lệ:** khi có khóa mô tả trùng, dừng kết luận “một dòng fact ứng với một dòng sau join”, liệt kê khóa cùng số lần khớp và đối chiếu lại quy tắc nguồn trong phạm vi được phép; không tự khử trùng theo số tiền. Nếu yêu cầu nghiệp vụ bắt buộc có vùng cho mọi dòng, K03 làm điều kiện đó **chưa đạt** dù tổng 580 khớp: giữ 120 trong nhóm chưa có vùng và bàn giao vấn đề cho chủ dữ liệu. Nếu QTY của một nhóm bằng 0, kết quả tỷ lệ là NULL theo quy tắc, không ép thành 0 hoặc chia cho 0.

## 6. Dùng lineage đúng chỗ, không thay thế việc đọc logic

Data lineage hỗ trợ truy ngược nguồn và đường đi của cột tới Semantics; với cột tính, cần xem các cột tham gia biểu thức. Với nguồn nhiều tầng, mở tiếp từng mức được phép để tìm điểm xuất phát. Tham chiếu: [SAP Help: Trace Objects with Data Lineage](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-modeling-guide-for-sap-business-application-studio/13538ddb57924150b3ca62a53749dc99.html).

Quy trình đọc trên bản thiết kế hoặc ảnh/export đã được cấp:

1. Bắt đầu từ câu hỏi nghiệp vụ và danh sách cột đầu ra cần hiểu.
2. Tìm `NET_AMOUNT` tại Semantics, theo mapping xuống node tổng hợp.
3. Ghi hàm, biểu thức và tất cả đầu vào của phép tính, không chỉ một đường đang được tô sáng.
4. Theo nhánh fact tới các filter và tham số; ghi khóa dòng trước khi khóa biến mất ở bước gộp.
5. Theo nhánh vùng tới điều kiện join, bộ lọc ngôn ngữ và tính duy nhất của nguồn mô tả.
6. Gắn các số kiểm soát của ca mẫu vào sơ đồ để giải thích dòng bị loại, giữ hoặc nhân thêm.

Lineage trả lời “cột này có nguồn từ đâu”, nhưng một đường nguồn đúng vẫn có thể đi qua join gây nhân dòng. Nó cũng không tự chứng minh mọi dòng nguồn đã được lấy vào kết quả. Cần kết hợp đường cột với hợp đồng node và bảng số liệu.

**Impact analysis là chiều câu hỏi khác:** “nếu view này thay đổi, đối tượng nào phụ thuộc nó?”. Không dùng danh sách phụ thuộc làm bằng chứng rằng từng chứng từ được truy vết đầy đủ. Khả năng nhìn thấy đối tượng bên ngoài container phụ thuộc quyền và công cụ; kết quả trống không chứng minh không có bên tiêu thụ. Tham chiếu: [SAP Help: Trace Dependent Objects to Analyze Impacts](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-modeling-guide-for-sap-business-application-studio/df9ca3197a6544ff90c7b37eb4280404.html).

Nếu công cụ không hiển thị được lineage, vẫn hoàn thành bản đồ thủ công từ định nghĩa đã được cấp. Không yêu cầu thêm quyền quản trị, mở rộng quyền catalog hoặc truy vấn đối tượng ngoài phạm vi chỉ để có một sơ đồ đẹp hơn.

## 7. Kiểm chứng đọc: so sánh cùng một câu hỏi

### 7.1. Điều kiện trước khi preview

Data Preview ở BAS và Database Explorer hỗ trợ xem đầu ra và SQL tạo kết quả; BAS còn có hỗ trợ preview node trung gian. Khả năng cụ thể phụ thuộc công cụ, bản phát hành và quyền. Tham chiếu: [SAP Learning: Checking the Output of a Calculation View](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/checking-the-output-of-a-calculation-view_c1e23968-e5d7-4e4a-9ed9-3feb6bbb0342) và [Productivity Aids for Efficient Calculation View Development](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/productivity-aids-for-efficient-calculation-view-development_b95d6dcb-d24d-468d-bf2b-48c92be864e0).

Trong bài, mặc định dùng dữ liệu giả lập và tính tay. Chỉ chạy preview khi sandbox, kết nối, người dùng và thao tác đó đã được cho phép. Nếu một chức năng yêu cầu kích hoạt, triển khai hoặc tạo đối tượng, dừng ở đọc định nghĩa và ghi thiếu bằng chứng runtime; không thực hiện thay đổi như một “bước đọc” ngầm định.

Trước mỗi lần quan sát được phép:

- Ghi đúng view runtime và bản triển khai cần so sánh.
- Ghi người dùng/kết nối đang thực thi; không dùng người quyền cao để che lỗi quyền của báo cáo.
- Ghi tham số, filter, danh sách cột và hàm tổng hợp thực tế của truy vấn.
- Dùng phạm vi nhỏ đã duyệt và cùng mốc dữ liệu; nếu nguồn thay đổi giữa hai lần đọc, chưa thể quy chênh lệch hoàn toàn cho mô hình.
- Phân biệt giới hạn số dòng hiển thị với tổng số dòng toàn bộ tập kết quả. Không cộng màn hình chỉ có 100 dòng rồi gọi đó là tổng nguồn.

Một truy vấn CUBE có thể thay đổi mức tổng hợp theo cột được yêu cầu; truy vấn có `GROUP BY` và hàm do bên gọi chỉ định cũng cần được đọc riêng. Vì vậy, lưu câu truy vấn thực tế, không chỉ ảnh kết quả. Tham chiếu: [SAP Learning: Working with Aggregation Nodes](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/working-with-aggregation-nodes_d65e2943-eab2-44a7-ab7b-fdf446a0ed14).

### 7.2. Bộ ba số kiểm soát

Tại mỗi đoạn có nguy cơ thay đổi dữ liệu, ưu tiên ghi:

1. **Số dòng:** có gộp, mất hay nở dòng không?
2. **Số khóa fact phân biệt:** có nhân nhiều bản của cùng khóa không?
3. **Tổng measure có đơn vị:** thay đổi có được giải thích bởi filter hoặc quy tắc nghiệp vụ không?

Với ca đúng, trước/sau join là `5 dòng / 5 khóa fact / 580 USD`; có `1 khóa fact không khớp mô tả`. Sau aggregation chỉ còn 3 dòng kết quả, nhưng vẫn có 5 dòng fact đóng góp. Không so 5 với 3 rồi kết luận mất hai chứng từ.

Cùng tổng 580 chưa đủ để xác nhận đúng: một trường hợp khác có thể mất dòng +100 và nhân thêm dòng +100. Phải kiểm cả tập khóa và phân bổ theo nhóm khi cần đối chiếu.

### 7.3. SQL giả lập để đọc logic, không truy cập bảng thật

Đoạn dưới là một câu `WITH ... SELECT` tự chứa cho **SAP HANA SQL sandbox được phép**, chỉ dùng hằng số và `DUMMY`. Nó không tạo view, không ghi bảng, không gọi hệ thống SAP nguồn và không phải script triển khai. Có thể hoàn thành bài bằng cách tính tay mà không chạy nó. Các CTE biểu diễn logic cố định của ca này, không mô phỏng đầy đủ mọi tính năng động, phân quyền hay tối ưu của calculation view thật. Mã được cung cấp để học, không được coi là bằng chứng đã chạy trên SAP.

Cú pháp tham khảo: [SAP HANA SQL Reference: SELECT và WITH](https://help.sap.com/docs/HANA_CLOUD_DATABASE/c1d3f60099654ecfb3fe36ac93c121bb/20fcf24075191014a89e9dc7b8408b26.html) và [TO_DATE](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-sql-reference-guide/to-date-function-data-type-conversion).

```sql
WITH F_BILL_ITEM AS (
    SELECT 'C100' AS COMPANY, 'B100' AS DOC_ID, 10 AS ITEM_ID,
           TO_DATE('2026-12-01', 'YYYY-MM-DD') AS POSTING_DATE,
           'K01' AS CUSTOMER, 'P' AS STATUS,
           CAST(2 AS DECIMAL(15,3)) AS QTY,
           CAST(100 AS DECIMAL(15,2)) AS UNIT_PRICE,
           'USD' AS CURRENCY FROM DUMMY
    UNION ALL SELECT 'C100','B100',20,TO_DATE('2026-12-01','YYYY-MM-DD'),
           'K01','P',1,50,'USD' FROM DUMMY
    UNION ALL SELECT 'C100','B101',10,TO_DATE('2026-12-02','YYYY-MM-DD'),
           'K02','P',3,40,'USD' FROM DUMMY
    UNION ALL SELECT 'C100','B102',10,TO_DATE('2026-12-02','YYYY-MM-DD'),
           'K03','C',1,80,'USD' FROM DUMMY
    UNION ALL SELECT 'C100','B103',10,TO_DATE('2026-11-30','YYYY-MM-DD'),
           'K03','P',4,25,'USD' FROM DUMMY
    UNION ALL SELECT 'C100','B104',10,TO_DATE('2026-12-03','YYYY-MM-DD'),
           'K03','P',2,60,'USD' FROM DUMMY
    UNION ALL SELECT 'C100','B105',10,TO_DATE('2026-12-03','YYYY-MM-DD'),
           'K02','P',1,90,'USD' FROM DUMMY
    UNION ALL SELECT 'C200','B106',10,TO_DATE('2026-12-03','YYYY-MM-DD'),
           'K01','P',5,20,'USD' FROM DUMMY
), D_CUSTOMER_TEXT AS (
    SELECT 'C100' AS COMPANY, 'K01' AS CUSTOMER, 'VI' AS LANG,
           'N' AS REGION_CODE, 'Bắc' AS REGION_TEXT FROM DUMMY
    UNION ALL SELECT 'C100','K01','EN','N','North' FROM DUMMY
    UNION ALL SELECT 'C100','K02','VI','S','Nam' FROM DUMMY
    UNION ALL SELECT 'C100','K02','EN','S','South' FROM DUMMY
), P_FACT AS (
    SELECT COMPANY, DOC_ID, ITEM_ID, CUSTOMER, CURRENCY, QTY,
           CAST(QTY * UNIT_PRICE AS DECIMAL(18,2)) AS LINE_AMOUNT
    FROM F_BILL_ITEM
    WHERE COMPANY = 'C100'
      AND POSTING_DATE >= TO_DATE('2026-12-01','YYYY-MM-DD')
      AND POSTING_DATE <  TO_DATE('2027-01-01','YYYY-MM-DD')
      AND STATUS = 'P'
), P_TEXT AS (
    SELECT COMPANY, CUSTOMER, REGION_CODE, REGION_TEXT
    FROM D_CUSTOMER_TEXT
    WHERE LANG = 'VI'
), A_REGION AS (
    SELECT F.COMPANY, F.CURRENCY, D.REGION_CODE, D.REGION_TEXT,
           COUNT(*) AS ITEM_ROWS,
           SUM(F.QTY) AS QTY,
           SUM(F.LINE_AMOUNT) AS NET_AMOUNT,
           SUM(CASE WHEN D.CUSTOMER IS NULL THEN 1 ELSE 0 END)
               AS UNMATCHED_ROWS
    FROM P_FACT F
    LEFT OUTER JOIN P_TEXT D
      ON F.COMPANY = D.COMPANY AND F.CUSTOMER = D.CUSTOMER
    GROUP BY F.COMPANY, F.CURRENCY, D.REGION_CODE, D.REGION_TEXT
)
SELECT COMPANY, CURRENCY, REGION_CODE, REGION_TEXT, ITEM_ROWS,
       QTY, NET_AMOUNT,
       CAST(CASE WHEN QTY = 0 THEN NULL ELSE NET_AMOUNT / QTY END
            AS DECIMAL(18,4)) AS AVG_UNIT_AMOUNT,
       UNMATCHED_ROWS
FROM A_REGION
ORDER BY REGION_CODE;
```

Đối chiếu ba nhóm với bảng ở mục 5.4, không dựa vào vị trí của dòng `NULL` trong thứ tự hiển thị. `UNMATCHED_ROWS` lần lượt là 0 cho Bắc, 0 cho Nam và 1 cho nhóm thiếu mô tả. Các giá trị chẩn đoán này chỉ áp dụng cho phép nối đúng của ca mẫu; nếu một khóa khớp nhiều dòng mô tả thì `COUNT(*)` sau join không còn là số dòng fact gốc.

## 8. Lỗi thường gặp và cách sửa

Các cách sửa sau là sửa **bản đọc hoặc giả thuyết trên fixture**; thay đổi thiết kế thật cần quy trình và người có thẩm quyền riêng.

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Đọc tên P_FACT rồi coi là nguyên bảng nguồn | Bỏ sót lọc công ty/ngày/trạng thái; dùng 860 thay 580 USD | Chép điều kiện và biểu thức của node, ghi lần lượt phạm vi 8→7→6→5 dòng trong hồ sơ logic |
| Chỉ theo NET_AMOUNT bằng lineage rồi xác nhận đủ dòng | Lineage cho nguồn cột, không chứng minh độ phủ khóa hoặc số lần khớp join | Kèm bảng trước/sau join 5 dòng/5 khóa/580 USD và dấu vết khóa B104/10 |
| Bỏ LANG ở nhánh mô tả | K01/K02 khớp hai ngôn ngữ; 5 dòng nở thành 9, tiền thành 1040 USD | Xác minh điều kiện VI và tính duy nhất theo khóa join trong fixture; không dùng DISTINCT để che nở dòng |
| Gọi tổng 460 là fact thiếu 120 | Có thể do inner join hoặc filter loại vùng NULL phía tiêu thụ | Tìm điểm đầu B104/10 biến mất; so trước join, sau join và SQL báo cáo với cùng phạm vi |
| So 3 dòng A_REGION với 5 dòng P_FACT rồi báo mất dữ liệu | Hai điểm có grain khác nhau; 3 là số nhóm, không phải số dòng chứng từ | Ghi khóa nhóm ở từng điểm và đối chiếu số dòng fact đóng góp cùng tổng, không chỉ số dòng hiển thị |
| Cộng bình quân vùng hoặc nhân các tổng số lượng và đơn giá | Phép tính bị đặt sai cấp; kết quả mang tên giống nhưng ý nghĩa khác | Theo LINE_AMOUNT = QTY × UNIT_PRICE trước gộp, rồi tính lại 580/9 cho toàn phạm vi |
| Thấy nhãn USD/VND rồi cho là đã quy đổi | Nhãn Semantics không tạo tỷ giá hoặc logic chuyển đổi | Theo cột tiền tệ và biểu thức nguồn; tách đơn vị khi chưa có phép quy đổi được xác nhận |
| Kết luận view đúng từ một ảnh preview | Chưa chốt bản triển khai, user, tham số, cột yêu cầu hoặc giới hạn hiển thị | Lưu truy vấn và hồ sơ mục 2.2/7.1; đánh dấu chưa xác nhận thay vì Deploy hoặc mở rộng quyền |

## 9. Bài thực hành

Giữ nguyên dữ liệu mục 5. Mỗi câu dưới là **một giả thuyết độc lập**, không cộng dồn thay đổi của câu trước. Chỉ phân tích trên giấy hoặc trong bản mô phỏng giả lập, không sửa calculation view thật. Với Bài 1–4, nộp phép tính, tập dòng/nhóm được giữ và kết luận; với Bài 5, nộp bảng giả thuyết–bằng chứng; với Bài 6, nộp mẫu hồ sơ so sánh và điều kiện được kết luận.

1. Nhánh `P_TEXT` quên điều kiện `LANG = 'VI'`. Join vẫn là left outer join với điều kiện công ty và khách hàng. Dự đoán số dòng và tổng số tiền ngay sau join; chỉ ra chứng từ bị nhân.
2. Mọi thứ đúng như ca gốc nhưng `J_CUSTOMER` là inner join. Dòng nào biến mất? Tổng còn lại là bao nhiêu? Có thể gọi đó là “nguồn thiếu doanh thu” chưa?
3. So hai yêu cầu: (a) chỉ giữ `REGION_CODE = 'N'` ở kết quả sau join; (b) lọc vùng N ở nhánh mô tả trước left join và không có filter vùng ở kết quả. Hai yêu cầu có cùng số tiền không?
4. Điều kiện `LINE_AMOUNT >= 100` được áp dụng cho từng dòng fact trước tổng hợp. So với điều kiện `NET_AMOUNT >= 100` áp dụng cho nhóm vùng sau tổng hợp, tổng còn lại có giống nhau không?
5. Báo cáo chỉ hiện hai nhóm Bắc và Nam, tổng 460; một bản kiểm soát ghi 580. Hãy nêu ít nhất hai giả thuyết phân biệt được bằng bằng chứng, không khẳng định lỗi join chỉ từ tổng.
6. Một người đọc ra 580, người khác đọc ra số khác. Trước khi yêu cầu sửa view, cần thu những dữ kiện nào về truy vấn và ngữ cảnh?

## 10. Đáp án gợi ý bài thực hành

<details>
<summary>Mở lời giải và lý do cho Bài 1–6</summary>

### Câu 1: thiếu điều kiện ngôn ngữ gây nở dòng

K01 có hai dòng mô tả và đóng góp 250 USD, K02 có hai dòng mô tả và đóng góp 210 USD. Mỗi dòng fact của hai khách hàng bị lặp hai lần. K03 không khớp, nhưng left join vẫn giữ một dòng 120 USD.

```text
Số dòng sau join = 2*2 + 2*2 + 1 = 9
Số khóa fact phân biệt = 5
Tổng tiền = 2*250 + 2*210 + 120 = 1040 USD
Tổng QTY = 2*3 + 2*4 + 2 = 16
```

Các khóa bị nhân là B100/10, B100/20, B101/10 và B105/10 của C100. B104/10 không bị nhân. Bằng chứng cần là số bản ghi khớp trên khóa công ty + khách hàng và ngôn ngữ ở nhánh mô tả. Không dùng `DISTINCT` hoặc đổi cardinality như một cách sửa tự phát; cần xác định quy tắc chọn mô tả.

### Câu 2: inner join loại dòng không có master

B104/10 của K03 mất vì không có đối tác mô tả. Còn 4 dòng, tổng `580 - 120 = 460 USD`, QTY `9 - 2 = 7`. Fact vẫn có dòng đó, nên không thể báo nguồn thiếu dựa trên đầu ra join. Cần ghi rõ “dòng tồn tại trước join nhưng không còn sau inner join” rồi kiểm quy tắc nghiệp vụ có chấp nhận loại dòng chưa được mô tả không.

### Câu 3: lọc kết quả khác lọc nhánh phải

(a) Filter vùng N ở kết quả giữ 2 dòng fact của K01, tổng 250 USD.

(b) Nhánh mô tả chỉ có K01; left join vẫn giữ cả 5 dòng fact. K02 và K03 đi vào nhóm vùng `NULL`, tổng chung vẫn 580 USD, trong đó nhóm chưa có vùng là `210 + 120 = 330 USD`.

Không chỉ nhìn hai tổng khác nhau; cần nói rõ (b) là giữ tất cả fact nhưng chỉ bổ sung mô tả cho vùng N, không phải chọn doanh thu vùng N.

### Câu 4: bộ lọc ở hai cấp chi tiết trả lời hai câu hỏi

Lọc theo dòng `LINE_AMOUNT >= 100` giữ B100/10 = 200, B101/10 = 120 và B104/10 = 120: 3 dòng, tổng 440 USD. Hai dòng 50 và 90 đã bị loại trước khi cộng vào vùng.

Lọc theo nhóm `NET_AMOUNT >= 100` của ca gốc giữ cả ba nhóm 250, 210 và 120: tổng 580 USD. Câu hỏi “các dòng đủ lớn” khác câu hỏi “các vùng có tổng đủ lớn”.

### Câu 5: cùng hiện tượng có thể có nhiều nguyên nhân

- Inner join làm mất K03: kiểm dòng B104/10 trước và sau join với cùng tham số.
- Left join đúng nhưng báo cáo loại vùng rỗng: kiểm SQL/filter tiêu thụ và nhóm `NULL` tại đầu ra view.
- Ngữ cảnh quyền hoặc phạm vi khác làm không thấy dòng: so người dùng được phép, công ty, kỳ và mốc dữ liệu; không thử vượt quyền.

Hai giả thuyết đầu cùng cho 460 trong bộ mẫu, nên tổng tiền không đủ phân biệt. Cần xác định **điểm đầu tiên** dòng không còn xuất hiện.

### Câu 6: thu hồ sơ có thể tái lập trước khi sửa

Cần view runtime/bản triển khai, người dùng/kết nối, ngày chốt dữ liệu, tham số, filter, danh sách cột yêu cầu, hàm tổng hợp và giới hạn hiển thị. Nếu một bên chỉ có ảnh, đề nghị bản truy vấn hoặc cấu hình tiêu thụ đã được phép chia sẻ. Không lấy tài khoản người kia hoặc cấp thêm quyền cho mình để so cho nhanh.

</details>

## 11. Câu hỏi tự kiểm tra

1. Vì sao bản thiết kế có biểu thức đúng vẫn chưa chứng minh báo cáo đang dùng biểu thức đó?
2. Lineage và impact analysis khác nhau ở chiều câu hỏi nào? Kết quả lineage không nhìn thấy một nguồn có chứng minh nguồn không tồn tại không?
3. Một phép union có hai nhánh cùng mang một chứng từ có tự ngăn tính hai lần không? Cần đọc thêm thông tin gì?
4. Input parameter và variable có phải hai tên cho cùng một filter thuộc tính không?
5. Vì sao một measure tỷ lệ cần truy lại tử số/mẫu số, thay vì chỉ đọc thuộc tính SUM tại đầu ra?
6. Trên fixture, kiểm tra 5 dòng và 580 USD trước/sau join có đủ để bảo đảm mọi dữ liệu tương lai đều duy nhất theo khóa mô tả không?
7. Nếu preview node đòi triển khai hoặc tạo đối tượng mà bạn chỉ được phép đọc, kết quả bàn giao hợp lệ là gì?

<details>
<summary>Mở gợi ý trả lời tự kiểm tra 1–7</summary>

1. Thiết kế và đối tượng runtime có thể không cùng bản; truy vấn tiêu thụ còn chọn cột, tham số và cách tổng hợp. Cần định danh bản triển khai và truy vấn đang dùng trước khi suy từ thiết kế sang báo cáo.
2. Lineage đi về nguồn và luồng tạo dữ liệu; impact analysis tìm đối tượng phụ thuộc nếu nguồn thay đổi. Giới hạn quyền/công cụ có thể che nguồn, nên phải ghi điểm chưa xác nhận, không kết luận không tồn tại.
3. Không. Union thông thường giữ dòng lặp; phải đọc mapping, phạm vi hai nhánh và dấu phân loại như Actual/Plan. SUM phía trên không tự quyết định đâu là bản sao không hợp lệ.
4. Không. Variable gắn lựa chọn lọc với thuộc tính; input parameter có thể được dùng trong biểu thức, filter hoặc truyền xuống view nguồn. Muốn biết tác động phải theo đúng chỗ dùng và giá trị thực tế.
5. Tỷ lệ thường không cộng được qua nhóm. Trong ca này phải tính lại tổng tiền chia tổng số lượng ở grain được yêu cầu; cộng bình quân vùng làm thay đổi ý nghĩa chỉ tiêu.
6. Không. Đó là bằng chứng trong bộ mẫu và phạm vi đã chốt; tính duy nhất lâu dài cần được bảo đảm bởi mô hình/quy trình nguồn. Đề xuất cardinality từ dữ liệu một thời điểm không phải ràng buộc tự cập nhật.
7. Dừng thao tác thay đổi và bàn giao bản đồ logic, kết quả tính trên fixture cùng mục thiếu bằng chứng runtime. Không Deploy, tạo đối tượng hoặc nâng quyền để hoàn tất một yêu cầu chỉ đọc.

</details>

## 12. Checklist nghiệm thu bản đọc mô hình

- [ ] Ghi rõ câu hỏi, tên view, môi trường và thiết kế/runtime nào đã hoặc chưa được xác nhận.
- [ ] Chốt công ty, khoảng ngày, trạng thái, ngôn ngữ, mốc dữ liệu và filter tiêu thụ.
- [ ] Lưu danh sách cột, cách tổng hợp, người dùng/kết nối được phép và giới hạn hiển thị của lần quan sát nếu có.
- [ ] Theo NET_AMOUNT tới biểu thức dòng và cột nguồn, đồng thời ghi vị trí tạo tử/mẫu của tỷ lệ.
- [ ] Ghi khóa dòng trước gộp và khóa nhóm sau gộp; không nhầm số dòng nhóm với số chứng từ.
- [ ] Đọc đầy đủ điều kiện/loại join, tính duy nhất quan sát của mô tả và điều kiện ngôn ngữ.
- [ ] Đối chiếu trước/sau join trên fixture đủ 5 dòng, 5 khóa, 9 đơn vị và 580 USD.
- [ ] Giữ K03/B104/10 trong nhóm chưa có vùng 120 USD và phân biệt ngoại lệ master với mất fact.
- [ ] Kiểm tra riêng biến thể nở dòng và mất dòng; không dùng tổng khớp hoặc DISTINCT làm bằng chứng duy nhất.
- [ ] Xác nhận tiền tệ/đơn vị và grain tính tỷ lệ; nếu mẫu số 0 thì tuân thủ kết quả NULL của hợp đồng.
- [ ] Phân biệt mức bằng chứng tính tay, SQL minh họa và runtime thực; ghi nguồn/mapping chưa đọc được.
- [ ] Chỉ dùng dữ liệu và thao tác được phép, không ghi nguồn, Deploy, đổi cardinality hoặc mở rộng quyền trong bài đọc này.

## 13. Tổng kết: viết kết luận đọc mô hình có thể kiểm tra lại

Một bản đọc tốt không chỉ liệt kê “projection → join → aggregation”. Nó gắn được luồng với ý nghĩa và số kiểm soát:

```text
Kết luận cho ca giả lập CV_LAB_NET_SALES:

Phạm vi: C100; 01/12/2026 <= POSTING_DATE < 01/01/2027; STATUS = P;
         IP_LANGUAGE = VI; không có filter ngoài.

Nguồn fact có 8 dòng; sau phạm vi còn 5 khóa fact, 9 đơn vị, 580 USD.
LINE_AMOUNT được tính theo dòng trước tổng hợp.
P_TEXT chọn VI, có 2 khóa công ty + khách hàng trong bộ mẫu.
Left join giữ đủ 5 dòng fact; K03 không khớp, đóng góp 120 USD.
Đầu ra nhóm vùng: Bắc 250; Nam 210; chưa có vùng 120 USD.
Không gộp nhóm chưa có vùng vào một vùng có tên.
Đơn giá bình quân toàn phạm vi: 580/9, không cộng trung bình vùng.

Mức bằng chứng: tính trên bộ dữ liệu giả lập của bài.
Chưa xác nhận: runtime SAP, phiên bản triển khai, quyền người dùng thực,
               dữ liệu ngoài bộ mẫu, quy tắc doanh thu sản xuất.
```

Nếu đang ghi nhận một view thực đã được giao đọc, thay các số giả lập bằng bằng chứng được phép thu; không sao chép các kết quả trên như thể đã quan sát trong hệ thống. Với nguồn hoặc mapping chưa được cấp, ghi điểm chưa xác nhận và ảnh hưởng của nó tới kết luận.

**Dấu hiệu đã hiểu bài:** có thể giải thích đường đi của B104/10, chứng minh 580 không biến thành 1040 do mô tả nhiều ngôn ngữ, phân biệt tổng hợp theo dòng với theo vùng và chỉ ra giới hạn của bằng chứng hiện có. Khi đó, calculation view không còn là một sơ đồ nhiều hộp mà là một chuỗi quy tắc dữ liệu có thể đối chiếu.

## 14. Tài liệu tham khảo

Nguồn kỹ thuật dưới đây là tài liệu chính thức SAP cho SAP HANA Cloud. Fixture, con số và điều kiện nghiệm thu của bài do tình huống học tập quy định, không phải quy trình doanh thu sản xuất do SAP ban hành. Các trang được liên kết trực tiếp trong phần lý thuyết bổ sung chi tiết theo từng tính năng; chọn đúng sản phẩm/phiên bản khi áp dụng.

1. [SAP Learning — Using Join Nodes](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/using-join-nodes_c942221d-d494-4e08-af8d-3419947c86e2): tra loại join và điều kiện nối để giải thích dòng được giữ hoặc không có đối tác.
2. [SAP Learning — Working with Aggregation Nodes](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/working-with-aggregation-nodes_d65e2943-eab2-44a7-ab7b-fdf446a0ed14): tra grain tổng hợp, calculated column và tác động của truy vấn tiêu thụ.
3. [SAP Help — Trace Objects with Data Lineage](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-modeling-guide-for-sap-business-application-studio/13538ddb57924150b3ca62a53749dc99.html): tra đường nguồn của đối tượng/cột và giới hạn nhìn thấy nguồn ngoài container.
4. [SAP Learning — Checking the Output of a Calculation View](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/checking-the-output-of-a-calculation-view_c1e23968-e5d7-4e4a-9ed9-3feb6bbb0342): tra Data Preview và ngữ cảnh công cụ khi so kết quả đầu ra.
5. [SAP Learning — Working with the Union Node](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/working-with-the-union-node_fbcf93fa-f82c-491a-916f-627b21576e85): tra mapping nhánh, giá trị hằng và việc giữ giá trị lặp.
6. [SAP Learning — Working with Common Features of Calculation Views](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/working-with-common-features-of-calculation-views_db0c1ca5-73de-43c3-943b-31af594e6dde): tra Semantics, vai trò attribute/measure và liên kết tiền tệ/đơn vị.
