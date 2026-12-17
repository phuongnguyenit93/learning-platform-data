# So sánh kết quả đồ họa với truy vấn SQL kiểm chứng

> **Trọng tâm bài học:** Hai kết quả cùng count và tổng tiền có thể cùng sai hoặc che bản sao, khóa thiếu và payload sai. **Nguyên tắc cốt lõi:** So cùng hợp đồng, cut và audience bằng expected độc lập, kiểm multiplicity và NULL trước khi tách kết luận equality, chất lượng và runtime.

## Mục tiêu học tập

- Phân biệt SQL sinh từ graphical view, SQL oracle độc lập và phép đọc lại runtime.
- Thiết kế manifest ràng buộc snapshot, scope, grain, kiểu dữ liệu, đơn vị và audience của hai phía.
- Kiểm chứng cấu trúc, khóa, multiplicity và payload NULL-safe thay vì chỉ nhìn count hoặc tổng currency.
- Tính và giải thích các ca mất dòng 0, bản sao bù khóa thiếu, đổi dấu và sai payload bù tổng.
- Thiết kế ca kiểm common-mode để không tin hai đường cùng lỗi chỉ vì chúng đồng ý.
- Lập hồ sơ PASS/HOLD/UNKNOWN có giới hạn bằng chứng, giữ riêng chất lượng enrichment và SAP runtime chưa kiểm.

Một graphical view cho tám dòng, truy vấn SQL cũng cho tám dòng và tổng tiền bằng nhau. Điều đó chưa chứng minh hai kết quả tương đương: một dòng chứng từ có thể bị thay bằng bản sao của dòng khác, một khoản điều chỉnh bị đổi dấu, hoặc thuộc tính khách hàng bị gắn sai mà số tổng vẫn giữ nguyên. Việc kiểm chứng cần đi từ **cùng hợp đồng dữ liệu** tới **từng khóa và từng giá trị**, không chỉ từ hai màn hình trông giống nhau.

Bài thuộc chương **Biến đổi Datasphere** của module **SAP_DATA_ANALYTICS**. Trong chuỗi xây dựng và kiểm chứng sản phẩm dữ liệu từ chứng từ SAP, bài tập trung vào đường kiểm tra độc lập cho graphical view; không hướng dẫn lại toàn bộ trình thiết kế view hoặc triển khai một hệ thống báo cáo. Kiến thức áp dụng cho việc chuẩn bị bằng chứng trước khi dùng kết quả trong mô hình dữ liệu, báo cáo hay kế hoạch.

**Ranh giới thực hành:** Mọi object, người dùng, chứng từ, snapshot và số tiền trong bài đều tổng hợp. SQL là bản thiết kế truy vấn chỉ đọc, chưa được chạy hoặc kiểm cú pháp trên SAP HANA/Datasphere. JavaScript chỉ thao tác mảng trong bộ nhớ, không kết nối SAP, không đọc dữ liệu thật, không import, deploy, expose, đổi quyền hay ghi bảng. Tên bảng lab không phải tên bảng chuẩn SAP. Kết quả mô phỏng không thay thế nghiệm thu tenant.

## 1. Ba thứ dễ bị gọi chung là “SQL kiểm chứng”

### 1.1 SQL sinh từ chính graphical view

Trong graphical view, **Preview SQL** cho xem mã SQL được sinh cho node đang chọn. Đây là công cụ tốt để giải thích một đường nối, một filter hoặc một biểu thức đang được diễn dịch ra sao. Nhưng sao chép chính SQL đó rồi thấy kết quả giống view chỉ cho biết hai cách quan sát cùng thiết kế nhất quán; nếu thiết kế nối thiếu company, lỗi có thể có mặt ở cả hai phía. Theo tài liệu SAP, Data Viewer còn giới hạn tối đa 1.000 dòng hiển thị; ảnh chụp preview không phải bằng chứng đối chiếu toàn bộ tập. [SAP: Viewing Object Data](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/viewing-object-data-b338e4a.md)

Ví dụ, view và SQL được sao chép đều dùng Inner Join, trong khi hợp đồng yêu cầu giữ mọi dòng chứng từ. Hai công cụ cùng trả sáu dòng không chứng minh sáu là đúng. Khi hai dòng mất có số tiền bằng 0, tổng tiền còn tiếp tục che lỗi.

### 1.2 SQL oracle viết từ hợp đồng

Một **oracle** là chuẩn đối chiếu được dựng độc lập. Người viết bắt đầu bằng phạm vi, grain, khóa, chính sách tham chiếu, dấu tiền và quy tắc NULL đã thống nhất; không chép nguyên cây node rồi đổi tên alias. SQL oracle có thể dùng cùng bảng nguồn hợp lệ, nhưng phải có thiết kế đủ độc lập để bắt được lỗi ở view đang kiểm.

Độc lập không có nghĩa tin SQL hơn đồ họa. Cả hai đều có thể sai. Với fixture nhỏ, cần một bảng expected tính tay để kiểm tra cả SQL lẫn đồ họa. Với dữ liệu lớn, cần thêm bằng chứng nguồn và các bất biến nghiệp vụ; không được tự coi truy vấn thứ hai là chân lý chỉ vì nó được viết bằng tay.

### 1.3 SQL đọc lại runtime

Truy vấn đọc output đã triển khai trả lời một câu hỏi khác: **người dùng và đường tiêu thụ cụ thể đang nhận gì?** Bản draft có thể khác bản runtime. SAP phân biệt định nghĩa design-time được lưu với phiên bản run-time được tạo khi deploy; trạng thái Changes to Deploy cho biết có khác biệt cần triển khai. Bài này chỉ lập kế hoạch nhận diện phiên bản, không thực hiện deploy để làm hai phía giống nhau. [SAP: Saving and Deploying Objects](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/saving-and-deploying-objects-7c0b560.md)

Ba loại bằng chứng hỗ trợ nhau nhưng không thay nhau:

| Bằng chứng | Trả lời được | Không tự chứng minh |
|---|---|---|
| SQL sinh cho node | Node hiện tại được diễn đạt thế nào | Hợp đồng nghiệp vụ đúng, mọi source đúng mốc |
| SQL oracle độc lập | Hợp đồng đã được diễn đạt và tính ra kết quả nào | Oracle không có lỗi; runtime đang dùng đúng phiên bản |
| Readback output đúng audience | Đường đọc được phép thực sự trả tập nào | Dữ liệu nền đầy đủ nếu không có nguồn chuẩn |
| Bảng expected độc lập của fixture | Từng ca nhỏ phải có kết quả gì | Khả năng thực thi, quyền, tải hoặc snapshot thật của SAP |

## 2. Chốt hợp đồng đối chiếu trước khi xem sai khác

### 2.1 Manifest không chỉ có tên view

Một phép so sánh có ý nghĩa khi nó buộc hai phía vào cùng điều kiện. Trong bài, manifest `LAB_COMPARE_M17` có các giá trị dưới đây. Đây là dữ kiện học tập, không phải metadata có sẵn của SAP.

| Thuộc tính | Giá trị và ý nghĩa |
|---|---|
| Sản phẩm | Danh sách dòng chứng từ đã làm giàu vùng khách hàng |
| Grain | Một dòng trên một khóa chứng từ nguồn đầy đủ |
| Snapshot nguồn | `S0_DOC` và `S0_CUSTOMER`, được chốt cùng hợp đồng M17 |
| Nguồn logic | `S4LAB`, client `100`, ledger `0L` |
| Phạm vi | Company `0010`, năm tài chính `2026`, ngày ghi sổ từ 01/11/2026 đến trước 01/12/2026 |
| Danh tính đối chiếu | Persona tổng hợp `U_COMPARE_0010`, chỉ phạm vi 0010 theo manifest |
| Khóa | SYSTEM + CLIENT + LEDGER + COMPANY + FISCAL_YEAR + DOCUMENT + ITEM |
| Dấu và đơn vị | `SIGNED_MINOR` đã có dấu theo hợp đồng nguồn; không đổi dấu lần nữa |
| Tiền tệ | VND và USD là hai nhóm riêng; minor VND là đồng, minor USD là cent trong fixture |
| Join | Giữ chứng từ bằng Left Join; master duy nhất theo SYSTEM/CLIENT/COMPANY/CUSTOMER |
| NULL | Khóa chứng từ không NULL; customer có thể NULL; region có thể NULL; NULL không bằng chuỗi rỗng |
| Phép so | Kiểm cấu trúc, khóa, số bản sao, payload và tổng currency; thứ tự dòng không phải tiêu chí |
| Phạm vi kết luận | Logic fixture; chưa có xác nhận runtime, phân quyền hoặc giao dịch snapshot trên SAP |

Không suy rằng chạy hai SELECT gần nhau sẽ tự tạo một snapshot chung. Nếu remote source vẫn thay đổi, một lần đọc có thể nhìn trạng thái khác lần còn lại. Cần nguồn chuẩn có thể đọc lại hoặc một phương án chốt mốc được người có quyền xác nhận. Thiếu điều đó thì kết luận là **chưa đủ điều kiện so cùng mốc**, không phải tự quy mọi chênh lệch thành lỗi graphical view.

Company `0010` là chuỗi. Dùng số `10` rồi thêm số 0 vào lúc xuất có thể che việc đã gộp các định danh khác nhau ở bước trước. Document và item cũng giữ dạng chuỗi, không dùng tên khách hàng hay số tiền thay khóa.

### 2.2 Khóa đúng trước, payload sau

Khóa trả lời “đây là dòng nào”. Payload trả lời “dòng ấy có nội dung gì”. Với M17:

- Khóa gồm bảy trường kể trên, mỗi trường có giá trị khác NULL và không rỗng.
- Payload gồm POSTING_DATE, CUSTOMER_SOURCE, CUSTOMER_MATCHED, REGION, ENRICHMENT_STATUS, CURRENCY và SIGNED_MINOR.
- Nhãn F01–F10 trong đề chỉ để giải thích; nhãn không thuộc khóa hay payload sản phẩm.
- Snapshot ID nằm trong manifest của phép đọc. Không tự thêm vào khóa để một dòng sai snapshot trở thành một dòng hợp lệ khác.
- Số thứ tự màn hình, vị trí trong mảng và thứ tự sau sort không phải định danh nguồn.

Nếu có aggregate, phải đổi hợp đồng output và khóa nhóm trước. Không lấy SQL chi tiết tám dòng so trực tiếp với output tổng hợp bốn nhóm rồi chữa bằng DISTINCT. Bài này cố ý giữ grain chi tiết; kiểm tổng là lớp bổ sung, không thay lớp chi tiết.

### 2.3 Phân quyền là một đầu vào, không phải thứ tạm tắt

Cùng SQL nhưng khác audience có thể trả tập khác nhau. Cần ghi người dùng, đường đọc và phạm vi được phép của mỗi phía. Data access control gắn lọc dữ liệu với tiêu chí quyền, nhưng hiệu lực còn phụ thuộc object và đường dùng; không được suy quyền consumer từ một lần preview của modeler. Chỉ đối chiếu trong ngữ cảnh đã được phê duyệt, không đọc bảng nền rộng hơn để “làm chuẩn” hoặc bỏ lớp bảo vệ. [SAP: Securing Data with Data Access Controls](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Access-Control/securing-data-with-data-access-controls-a032e51.md)

Trong fixture, persona chỉ là hằng số để phát hiện so sai manifest. Nó không mô phỏng cơ chế đăng nhập, quyền hoặc DAC của SAP. Nếu cần xác nhận tenant thật mà thiếu quyền xem một node, ghi giới hạn và giao đúng người có quyền cung cấp bằng chứng; không xin quyền quản trị như điều kiện mặc định cho bài kiểm tra.

### 2.4 Luồng kiểm chứng và các cổng không được bỏ qua

Sơ đồ mô tả thứ tự lập bằng chứng, không phải workflow đã chạy trên SAP. Nhánh dữ kiện không đủ phải dừng trước phép so; nhánh dữ liệu sai phải giữ sai khác có khóa, không đổi hợp đồng để làm hai phía khớp.

```mermaid
flowchart TD
    A["Chốt M17 scope grain cut và audience"] --> B{"Hai phía cùng điều kiện đã xác minh?"}
    B -- Chưa --> U["UNKNOWN: giữ phần thiếu và owner"]
    B -- Có --> C["Dựng expected độc lập từ nguồn"]
    C --> D["Gắn output node và phiên bản đang đọc"]
    D --> E{"Schema khóa và tính duy nhất đạt?"}
    E -- Không --> H["HOLD: giữ bằng chứng lỗi cụ thể"]
    E -- Có --> F["So tần suất tuple và payload NULL-safe"]
    F --> G["Kiểm riêng tổng từng currency"]
    G --> I{"Đủ tập và không có sai khác?"}
    I -- Không --> H
    I -- Có --> J["PASS equality cho đúng phạm vi"]
    J --> K["Đánh giá riêng enrichment và runtime"]
    U --> L["Lưu hồ sơ và điều kiện kiểm lại"]
    H --> L
    K --> L
```

## 3. Fixture nguồn và chuẩn kỳ vọng độc lập

### 3.1 Chứng từ raw

Các trường chung của mọi dòng: SYSTEM=`S4LAB`, CLIENT=`100`, LEDGER=`0L`, FISCAL_YEAR=`2026`, ITEM=`001`. Cột Company, Document, ngày và customer bên dưới giữ dạng chuỗi. `NULL` trong bảng có nghĩa giá trị null thật, không phải chuỗi bốn ký tự.

| Nhãn | Company | Document | Posting date | Customer | Currency | SIGNED_MINOR |
|---|---|---|---|---|---|---:|
| F01 | 0010 | D001 | 2026-11-01 | C01 | VND | 1000000 |
| F02 | 0010 | D002 | 2026-11-02 | C01 | VND | -200000 |
| F03 | 0010 | D003 | 2026-11-03 | C99 | VND | 0 |
| F04 | 0010 | D004 | 2026-11-04 | C02 | VND | 300000 |
| F05 | 0010 | U001 | 2026-11-05 | C01 | USD | 12345 |
| F06 | 0010 | U002 | 2026-11-06 | C04 | USD | -345 |
| F07 | 0010 | D005 | 2026-11-07 | C03 | VND | 300000 |
| F08 | 0010 | U003 | 2026-11-08 | NULL | USD | 0 |
| F09 | 0020 | D001 | 2026-11-01 | C01 | VND | 400000 |
| F10 | 0010 | D010 | 2026-12-01 | C01 | VND | 50000 |

F09 ngoài company nhưng cố tình trùng document với F01. F10 nằm đúng biên loại của khoảng ngày nửa mở. Nếu dùng điều kiện `<= '2026-12-01'`, F10 có thể bị đưa nhầm vào tháng 11. Đây là lỗi phạm vi, không phải một loại chênh lệch cho phép.

### 3.2 Master khách hàng

SYSTEM và CLIENT giống tập fact. Khóa master là SYSTEM/CLIENT/COMPANY/CUSTOMER. Trường REGION nullable. Bản C02 tồn tại nhưng thuộc tính region chưa có; điều đó khác với không có bản master.

| Company | Customer | REGION |
|---|---|---|
| 0010 | C01 | NORTH |
| 0010 | C02 | NULL |
| 0010 | C03 | SOUTH |
| 0010 | C04 | EAST |
| 0020 | C01 | WEST |

Không có master C99. Không có một master với customer NULL. Không tạo bản giả UNKNOWN để tự lấp chỗ thiếu. Trong ca âm, thêm một master trùng khóa chỉ để chứng minh kiểm soát phải bắt fan-out; đó không phải chỉ dẫn sửa dữ liệu thật.

Quy tắc ENRICHMENT_STATUS áp dụng theo thứ tự:

1. CUSTOMER_SOURCE là NULL → `MISSING_KEY`.
2. Customer nguồn có giá trị nhưng không match master → `NO_MASTER`.
3. Match master nhưng REGION là NULL → `NULL_REGION`.
4. Còn lại → `OK`.

Không suy match từ `REGION IS NOT NULL`. Với F04, REGION NULL nhưng master C02 đã match. Cần giữ CUSTOMER_MATCHED hoặc một cờ hiện diện đáng tin cậy ở phía master. Nếu dùng COALESCE(region,'UNKNOWN') quá sớm, người đọc mất khả năng phân biệt ba loại thiếu và một giá trị chữ UNKNOWN hợp lệ.

### 3.3 Expected viết trước khi chạy triển khai

Sau lọc có tám khóa. Chuẩn dưới được dựng trực tiếp từ hai bảng nguồn và quy tắc M17; JavaScript phía sau nhập nó bằng hằng số riêng, không gọi lại hàm triển khai để tạo expected.

| Nhãn | CUSTOMER_SOURCE | CUSTOMER_MATCHED | REGION | ENRICHMENT_STATUS | Currency | SIGNED_MINOR |
|---|---|---|---|---|---|---:|
| F01 | C01 | C01 | NORTH | OK | VND | 1000000 |
| F02 | C01 | C01 | NORTH | OK | VND | -200000 |
| F03 | C99 | NULL | NULL | NO_MASTER | VND | 0 |
| F04 | C02 | C02 | NULL | NULL_REGION | VND | 300000 |
| F05 | C01 | C01 | NORTH | OK | USD | 12345 |
| F06 | C04 | C04 | EAST | OK | USD | -345 |
| F07 | C03 | C03 | SOUTH | OK | VND | 300000 |
| F08 | NULL | NULL | NULL | MISSING_KEY | USD | 0 |

Các tổng tự tính:

- VND: `1000000 - 200000 + 0 + 300000 + 300000 = 1400000` minor, năm dòng.
- USD: `12345 - 345 + 0 = 12000` minor, ba dòng, tức 120 USD theo quy ước fixture.
- Có năm dòng `OK`, một `NO_MASTER`, một `NULL_REGION`, một `MISSING_KEY`.
- Có hai dòng tiền bằng 0: D003 và U003; chúng không được biến mất.
- Hai chứng từ D004 và D005 cùng 300000 VND vẫn là hai giao dịch hợp lệ.

**Hai kết luận độc lập:** Nếu output đúng bảng expected, logic làm giàu được PASS trong fixture. Chất lượng phân vùng của cả tám dòng vẫn HOLD khi hợp đồng consumer bắt buộc mỗi dòng có region, vì F03/F04/F08 còn ngoại lệ. Không sửa expected thành chỉ năm dòng OK để biến chất lượng chưa đạt thành phép so thành công.

## 4. Thiết kế hai đường tính mà không sao chép cùng sai sót

### 4.1 Đường graphical cần được kiểm

Thiết kế dự kiến trên giấy là: nguồn fact → filter phạm vi → Left Join với customer đủ bốn cột → projection giữ bảy khóa và payload → calculated status → output chi tiết. Không Aggregation, không Distinct Values, không filter `REGION IS NOT NULL` sau join.

SAP cho phép chọn join type, mapping và cardinality trong graphical view; mapping tự gợi ý theo tên cột cần được kiểm nghĩa. Khai báo cardinality có mặt trong SQL preview, nhưng không phải thao tác sửa khóa master trùng. Trong M17, duy nhất master phải được kiểm từ dữ liệu trước khi tin quan hệ nhiều-một. [SAP: Create a Join in a Graphical View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/create-a-join-in-a-graphical-view-947d6d8.md)

Khi phân tích một kết quả sai, ghi node đầu tiên nơi tập khác chuẩn. Nếu F09 xuất hiện ngay sau filter, chưa cần điều tra calculated status. Nếu sau filter có tám dòng nhưng sau join thành chín, kiểm multiplicity master trước khi chỉnh phép cộng. Cách lần vết theo node giảm việc sửa nhầm biểu hiện cuối.

### 4.2 SQL oracle chi tiết

SQL sau diễn đạt hợp đồng từ đầu. Các tên LAB_DOC_S0 và LAB_CUSTOMER_S0 là quan hệ giả định chứa đúng fixture. Đây không phải lệnh tạo bảng, và bài không yêu cầu tạo SQL view trên tenant. Khi đưa vào môi trường thật, người có quyền phải điều chỉnh tên/kiểu, kiểm chức năng được hỗ trợ và gắn bằng chứng snapshot; không chỉ thay tên bảng rồi chạy.

```sql
SELECT
    d."SYSTEM", d."CLIENT", d."LEDGER", d."COMPANY",
    d."FISCAL_YEAR", d."DOCUMENT", d."ITEM",
    d."POSTING_DATE",
    d."CUSTOMER" AS "CUSTOMER_SOURCE",
    c."CUSTOMER" AS "CUSTOMER_MATCHED",
    c."REGION",
    CASE
        WHEN d."CUSTOMER" IS NULL THEN 'MISSING_KEY'
        WHEN c."CUSTOMER" IS NULL THEN 'NO_MASTER'
        WHEN c."REGION" IS NULL THEN 'NULL_REGION'
        ELSE 'OK'
    END AS "ENRICHMENT_STATUS",
    d."CURRENCY", d."SIGNED_MINOR"
FROM "LAB_DOC_S0" AS d
LEFT JOIN "LAB_CUSTOMER_S0" AS c
    ON  d."SYSTEM" = c."SYSTEM"
    AND d."CLIENT" = c."CLIENT"
    AND d."COMPANY" = c."COMPANY"
    AND d."CUSTOMER" = c."CUSTOMER"
WHERE d."SYSTEM" = 'S4LAB'
  AND d."CLIENT" = '100'
  AND d."LEDGER" = '0L'
  AND d."COMPANY" = '0010'
  AND d."FISCAL_YEAR" = '2026'
  AND d."POSTING_DATE" >= '2026-11-01'
  AND d."POSTING_DATE" < '2026-12-01'
```

Trong fixture, CUSTOMER thuộc khóa master không NULL, nên kiểm `c.CUSTOMER IS NULL` sau Left Join nhận diện không match. Nếu hệ thống thật có khóa hoặc cột hiện diện khác, phải chọn dấu hiện diện đúng hợp đồng; không mặc định bất kỳ thuộc tính nullable nào cũng dùng được.

Không dùng `ORDER BY` như điều kiện tương đương. SQL relation không có thứ tự nghiệp vụ mặc định; so dòng thứ ba của hai bảng là cách dễ tạo báo động giả. Bài cũng không áp `LIMIT` lên tập dùng để chứng nhận đầy đủ. SAP Datasphere SQL view hỗ trợ tập con cú pháp HANA và phân biệt SQL Standard Query với SQLScript; ví dụ ở đây là SELECT chỉ đọc, chưa kiểm khả năng dùng trên một tenant cụ thể. [SAP: Creating an SQL View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/creating-an-sql-view-81920e4.md)

### 4.3 Cổng cấu trúc và khóa trước khi FULL OUTER JOIN

So hai phía bằng khóa chỉ đúng khi khóa thật sự duy nhất ở cả hai. Nếu actual có hai bản của cùng khóa, một join đối chiếu có thể nhân tiếp dòng và làm số lỗi khó diễn giải. Cần các cổng:

1. Cột, kiểu dữ liệu, currency và đơn vị đã khớp hợp đồng.
2. Không NULL/rỗng trong bảy thành phần khóa.
3. Không NULL amount, không amount sai scale hoặc không biểu diễn được trong kiểu tiền thống nhất.
4. Khóa master duy nhất theo predicate; fact duy nhất theo grain nguồn.
5. Actual và expected có một dòng mỗi khóa trước phép so payload một-một.

Ví dụ truy vấn duplicate trên actual; lặp lại cho oracle và riêng bốn cột khóa master khi chuẩn bị nguồn:

```sql
SELECT
    "SYSTEM", "CLIENT", "LEDGER", "COMPANY", "FISCAL_YEAR",
    "DOCUMENT", "ITEM", COUNT(*) AS "COPIES"
FROM "LAB_GV_OUTPUT_M17"
GROUP BY
    "SYSTEM", "CLIENT", "LEDGER", "COMPANY", "FISCAL_YEAR",
    "DOCUMENT", "ITEM"
HAVING COUNT(*) <> 1
```

`COUNT(*)` đếm cả dòng có NULL; `COUNT(column)` không đếm giá trị NULL của biểu thức. Vì thế, nếu cần số dòng và số amount có mặt thì báo hai chỉ tiêu riêng, không thay cái này bằng cái kia. `COUNT(DISTINCT amount)` càng không phải số chứng từ duy nhất. [SAP HANA Cloud: COUNT Function](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-sql-reference-guide/count-function-aggregate)

Một khóa composite nên so theo từng cột. Ghép chuỗi bằng dấu `|` mà không escape có thể tạo va chạm: các thành phần chứa delimiter hoặc NULL bị chuẩn hóa sai. Trong oracle JS, JSON của một tuple có kiểu và null rõ ràng được dùng cho fixture; đây không phải chỉ dẫn đổi khóa vật lý trong SAP.

### 4.4 Thiếu, thừa và sai payload với NULL tường minh

Giả sử hai quan hệ LAB_EXPECTED_M17 và LAB_GV_OUTPUT_M17 có output đúng cấu trúc. Truy vấn dưới là mẫu thiết kế kiểm payload sau khi các cổng khóa/duplicate đã đạt. Hai cột PRESENT là hằng 1 cho phép phân biệt không có dòng với một payload có NULL. Không dùng một cột REGION để quyết định phía nào vắng.

```sql
SELECT
    e."DOCUMENT" AS "EXPECTED_DOC", a."DOCUMENT" AS "ACTUAL_DOC",
    CASE
      WHEN e."PRESENT" IS NULL THEN 'EXTRA_KEY'
      WHEN a."PRESENT" IS NULL THEN 'MISSING_KEY'
      ELSE 'CHANGED_PAYLOAD'
    END AS "DIFF_KIND"
FROM
  (SELECT x.*, 1 AS "PRESENT" FROM "LAB_EXPECTED_M17" x) e
FULL OUTER JOIN
  (SELECT x.*, 1 AS "PRESENT" FROM "LAB_GV_OUTPUT_M17" x) a
ON  e."SYSTEM" = a."SYSTEM"
AND e."CLIENT" = a."CLIENT"
AND e."LEDGER" = a."LEDGER"
AND e."COMPANY" = a."COMPANY"
AND e."FISCAL_YEAR" = a."FISCAL_YEAR"
AND e."DOCUMENT" = a."DOCUMENT"
AND e."ITEM" = a."ITEM"
WHERE e."PRESENT" IS NULL OR a."PRESENT" IS NULL
   OR CASE
        WHEN e."POSTING_DATE" IS NULL AND a."POSTING_DATE" IS NULL THEN 0
        WHEN e."POSTING_DATE" IS NULL OR a."POSTING_DATE" IS NULL THEN 1
        WHEN e."POSTING_DATE" = a."POSTING_DATE" THEN 0
        ELSE 1
      END = 1
   OR CASE
        WHEN e."CUSTOMER_SOURCE" IS NULL AND a."CUSTOMER_SOURCE" IS NULL THEN 0
        WHEN e."CUSTOMER_SOURCE" IS NULL OR a."CUSTOMER_SOURCE" IS NULL THEN 1
        WHEN e."CUSTOMER_SOURCE" = a."CUSTOMER_SOURCE" THEN 0
        ELSE 1
      END = 1
   OR CASE
        WHEN e."CUSTOMER_MATCHED" IS NULL AND a."CUSTOMER_MATCHED" IS NULL THEN 0
        WHEN e."CUSTOMER_MATCHED" IS NULL OR a."CUSTOMER_MATCHED" IS NULL THEN 1
        WHEN e."CUSTOMER_MATCHED" = a."CUSTOMER_MATCHED" THEN 0
        ELSE 1
      END = 1
   OR CASE
        WHEN e."REGION" IS NULL AND a."REGION" IS NULL THEN 0
        WHEN e."REGION" IS NULL OR a."REGION" IS NULL THEN 1
        WHEN e."REGION" = a."REGION" THEN 0
        ELSE 1
      END = 1
   OR CASE
        WHEN e."ENRICHMENT_STATUS" IS NULL AND a."ENRICHMENT_STATUS" IS NULL THEN 0
        WHEN e."ENRICHMENT_STATUS" IS NULL OR a."ENRICHMENT_STATUS" IS NULL THEN 1
        WHEN e."ENRICHMENT_STATUS" = a."ENRICHMENT_STATUS" THEN 0
        ELSE 1
      END = 1
   OR CASE
        WHEN e."CURRENCY" IS NULL AND a."CURRENCY" IS NULL THEN 0
        WHEN e."CURRENCY" IS NULL OR a."CURRENCY" IS NULL THEN 1
        WHEN e."CURRENCY" = a."CURRENCY" THEN 0
        ELSE 1
      END = 1
   OR CASE
        WHEN e."SIGNED_MINOR" IS NULL AND a."SIGNED_MINOR" IS NULL THEN 0
        WHEN e."SIGNED_MINOR" IS NULL OR a."SIGNED_MINOR" IS NULL THEN 1
        WHEN e."SIGNED_MINOR" = a."SIGNED_MINOR" THEN 0
        ELSE 1
      END = 1
```

Mỗi CASE đều trả số 0 hoặc 1, kể cả khi một phía NULL, nên cổng WHERE không bỏ sót lỗi vì UNKNOWN. Không chỉ viết `expected.region <> actual.region`: so sánh với NULL có thể không trả TRUE. Một bẫy khác là `NOT ((x=y) OR (x IS NULL AND y IS NULL))`; thêm nhánh cả hai NULL vẫn chưa xử lý trường hợp chỉ một phía NULL. Mẫu CASE ở trên phải được áp cho mọi payload đang so, không chỉ REGION.

Không dùng `COALESCE(region,'#NULL#')` để kiểm tương đương: dữ liệu thật có thể chứa đúng chuỗi sentinel, khiến hai giá trị khác nhau bị coi là bằng nhau. Sau cổng duplicate, có thể bổ sung các alias riêng như REGION_DIFF, CUSTOMER_DIFF, AMOUNT_DIFF trong một SELECT bên trong rồi lọc ở SELECT ngoài. Khi báo cáo lỗi, mang theo đủ bảy thành phần khóa và tên cột sai; hai cột document trong ví dụ chỉ là nhãn đọc ngắn, không thay khóa.

SAP SQL Reference liệt kê các predicate/biểu thức được hỗ trợ; cần kiểm cú pháp đúng editor thay vì lấy toán tử null-safe của một hệ quản trị khác rồi mặc định HANA hỗ trợ. Toàn bộ SQL trong bài là thiết kế chưa thực thi; cổng NULL này chỉ làm rõ logic cần có, chưa xác nhận query đã chạy trên một tenant. [SAP: SQL Reference](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/sql-reference-6a37cc5.md)

### 4.5 Không chỉ so tập hợp DISTINCT

Có hai câu hỏi khác nhau:

- **Set equality:** những bộ giá trị phân biệt có xuất hiện ở cả hai không?
- **Bag/multiset equality:** mỗi bộ giá trị xuất hiện **bao nhiêu lần** ở mỗi phía?

Nếu expected có một bản của F04 và actual có hai bản giống hệt F04, phép so bỏ trùng có thể coi chúng như nhau. Vì vậy cần lưu multiplicity. Một cách thiết kế SQL độc lập là GROUP BY toàn bộ cột so sánh ở mỗi phía để lấy COPIES; sau đó so tuple đầy đủ bằng NULL policy đã nêu, và so số COPIES. Cách này dùng được cho một output vốn có dòng lặp hợp lệ theo grain đã thỏa thuận. Với M17, yêu cầu một khóa một dòng nên cổng duplicate còn giữ vai trò fail sớm.

Không giả định mọi biến thể `EXCEPT ALL` của một hệ khác có trong SQL view Datasphere. Cũng không nhầm MULTISET của Property Graph Engine với cú pháp truy vấn quan hệ ở đây. Bài chọn kiểm tần suất tường minh để người học thấy bản sao dư, thay vì dựa vào một set operator chưa xác minh. Phép trừ hai tập DISTINCT chỉ là tín hiệu bổ sung; kết quả rỗng không đủ chứng nhận multiplicity.

## 5. Bộ kiểm trong bộ nhớ: expected không được tạo từ actual

Đoạn JavaScript sau chứa fixture, cách tính mô phỏng một graphical view, expected độc lập và các ca âm. Chạy mã chỉ chứng minh logic tổng hợp trong bộ nhớ. Nó không thực thi SQL phía trên, không mô phỏng toàn bộ ba giá trị logic của SQL và không xác nhận optimizer, transaction isolation, snapshot hoặc phân quyền SAP. Chính vì vậy phần so NULL dùng quy tắc rõ ràng, không ép null thành số 0 hoặc chuỗi rỗng.

```javascript
'use strict';
const assert = (ok, label) => { if (!ok) throw new Error(label); };
const same = (a,b) => JSON.stringify(a) === JSON.stringify(b);
const clone = x => structuredClone(x);
const KEY = ['system','client','ledger','company','year','doc','item'];
const PAY = ['date','customer','matched','region','status','cur','minor'];
const COLS = [...KEY,...PAY];
const common = {system:'S4LAB',client:'100',ledger:'0L',year:'2026',item:'001'};
const rawRow = (id,company,doc,date,customer,cur,minor) =>
  ({id,...common,company,doc,date,customer,cur,minor});
const raw = [
 rawRow('F01','0010','D001','2026-11-01','C01','VND',1000000),
 rawRow('F02','0010','D002','2026-11-02','C01','VND',-200000),
 rawRow('F03','0010','D003','2026-11-03','C99','VND',0),
 rawRow('F04','0010','D004','2026-11-04','C02','VND',300000),
 rawRow('F05','0010','U001','2026-11-05','C01','USD',12345),
 rawRow('F06','0010','U002','2026-11-06','C04','USD',-345),
 rawRow('F07','0010','D005','2026-11-07','C03','VND',300000),
 rawRow('F08','0010','U003','2026-11-08',null,'USD',0),
 rawRow('F09','0020','D001','2026-11-01','C01','VND',400000),
 rawRow('F10','0010','D010','2026-12-01','C01','VND',50000)
];
const master = [
 ['0010','C01','NORTH'],['0010','C02',null],
 ['0010','C03','SOUTH'],['0010','C04','EAST'],['0020','C01','WEST']
].map(([company,customer,region]) =>
 ({system:'S4LAB',client:'100',company,customer,region}));
const manifest = {id:'LAB_COMPARE_M17',snapshot:'S0',
  audience:'U_COMPARE_0010',scope:'0010/2026-11',grain:'SOURCE_ITEM',
  amount:'SIGNED_MINOR_BY_CURRENCY',rules:'M17_V1'};
function checkContext(actualContext,expectedContext) {
  for(const f of Object.keys(expectedContext))
    assert(actualContext[f]===expectedContext[f],'CONTEXT_'+f);
  assert(Object.keys(actualContext).length===Object.keys(expectedContext).length,
    'CONTEXT_FIELDS');
}
const key = r => JSON.stringify(KEY.map(c=>r[c]));
const tuple = r => JSON.stringify(COLS.map(c=>r[c]));
function validate(rows,label) {
  for(const r of rows) {
    assert(same(Object.keys(r).sort(),[...COLS].sort()),label+'_SCHEMA');
    for(const c of KEY) assert(typeof r[c]==='string' && r[c].length>0,label+'_KEY');
    assert(typeof r.date==='string' && /^\d{4}-\d{2}-\d{2}$/.test(r.date),label+'_DATE');
    for(const c of ['customer','matched','region'])
      assert(r[c]===null || typeof r[c]==='string',label+'_NULLABLE_TEXT');
    assert(['OK','NO_MASTER','NULL_REGION','MISSING_KEY'].includes(r.status),label+'_STATUS');
    assert(['VND','USD'].includes(r.cur),label+'_CURRENCY');
    assert(Number.isSafeInteger(r.minor),label+'_AMOUNT');
  }
}
function counts(rows,signature) {
  const m = new Map();
  for(const r of rows) { const k=signature(r); m.set(k,(m.get(k)||0)+1); }
  return m;
}
function totals(rows) {
  const out={VND:0n,USD:0n};
  for(const r of rows) out[r.cur]+=BigInt(r.minor);
  return {VND:out.VND.toString(),USD:out.USD.toString()};
}
function compare(actual,expected,ac=manifest,ec=manifest) {
  checkContext(ac,ec); validate(actual,'ACTUAL'); validate(expected,'EXPECTED');
  const ak=counts(actual,key), ek=counts(expected,key);
  const at=counts(actual,tuple), et=counts(expected,tuple);
  let missingKeys=0,extraKeys=0,deficitCopies=0,excessCopies=0;
  for(const k of new Set([...ek.keys(),...ak.keys()])) {
    const e=ek.get(k)||0,a=ak.get(k)||0;
    missingKeys+=Number(e>0 && a===0); extraKeys+=Number(a>0 && e===0);
    deficitCopies+=Math.max(e-a,0); excessCopies+=Math.max(a-e,0);
  }
  let bagMissing=0,bagExtra=0;
  for(const t of new Set([...et.keys(),...at.keys()])) {
    bagMissing+=Math.max((et.get(t)||0)-(at.get(t)||0),0);
    bagExtra+=Math.max((at.get(t)||0)-(et.get(t)||0),0);
  }
  const am=new Map(actual.map(r=>[key(r),r]));
  const em=new Map(expected.map(r=>[key(r),r]));
  const changes=[];
  for(const [k,e] of em) {
    if(ek.get(k)===1 && ak.get(k)===1) {
      const a=am.get(k), fields=PAY.filter(c=>!Object.is(e[c],a[c]));
      if(fields.length) changes.push({doc:e.doc,fields});
    }
  }
  const duplicateCopies=actual.length-ak.size;
  const expectedDuplicateCopies=expected.length-ek.size;
  const pass=bagMissing===0 && bagExtra===0 && duplicateCopies===0 && expectedDuplicateCopies===0;
  return {rows:actual.length,keys:ak.size,missingKeys,extraKeys,deficitCopies,
    excessCopies,duplicateCopies,expectedDuplicateCopies,changedKeys:changes.length,
    bagMissing,bagExtra,totals:totals(actual),changes,pass};
}
function simulateGraphical(docs,customers) {
  const seen=new Set();
  for(const c of customers) {
    const k=JSON.stringify([c.system,c.client,c.company,c.customer]);
    assert(!seen.has(k),'DUPLICATE_MASTER'); seen.add(k);
  }
  return docs.filter(d=>d.system==='S4LAB' && d.client==='100' && d.ledger==='0L'
    && d.company==='0010' && d.year==='2026'
    && d.date>='2026-11-01' && d.date<'2026-12-01')
  .map(d=>{
    const c=d.customer===null?undefined:customers.find(c=>
      c.system===d.system && c.client===d.client && c.company===d.company && c.customer===d.customer);
    const status=d.customer===null?'MISSING_KEY':!c?'NO_MASTER':c.region===null?'NULL_REGION':'OK';
    const r={}; for(const f of KEY) r[f]=d[f];
    return {...r,date:d.date,customer:d.customer,matched:c?c.customer:null,
      region:c?c.region:null,status,cur:d.cur,minor:d.minor};
  });
}
// Expected nhập từ bảng kiểm độc lập, không gọi simulateGraphical.
function exp(doc,date,customer,matched,region,status,cur,minor) {
 return {...common,company:'0010',doc,date,customer,matched,region,status,cur,minor};
}
const expected = [
 exp('D001','2026-11-01','C01','C01','NORTH','OK','VND',1000000),
 exp('D002','2026-11-02','C01','C01','NORTH','OK','VND',-200000),
 exp('D003','2026-11-03','C99',null,null,'NO_MASTER','VND',0),
 exp('D004','2026-11-04','C02','C02',null,'NULL_REGION','VND',300000),
 exp('U001','2026-11-05','C01','C01','NORTH','OK','USD',12345),
 exp('U002','2026-11-06','C04','C04','EAST','OK','USD',-345),
 exp('D005','2026-11-07','C03','C03','SOUTH','OK','VND',300000),
 exp('U003','2026-11-08',null,null,null,'MISSING_KEY','USD',0)
];
const actual=simulateGraphical(raw,master);
const cases={};
const check=(name,rows) => (cases[name]=compare(rows,expected));
check('A',actual);
check('B',actual.filter(r=>r.doc!=='D003'));
const C=clone(actual).filter(r=>r.doc!=='D005'); C.push(clone(actual.find(r=>r.doc==='D004')));check('C',C);
const D=clone(actual);D.find(r=>r.doc==='D001').region='SOUTH';check('D',D);
const E=clone(actual);E.find(r=>r.doc==='D001').minor+=100000;E.find(r=>r.doc==='D002').minor-=100000;check('E',E);
const F=clone(actual);F.find(r=>r.doc==='D004').region='';check('F',F);
const G=clone(actual);Object.assign(G.find(r=>r.doc==='D004'),{matched:null,status:'NO_MASTER'});check('G',G);
const H=clone(actual);H.find(r=>r.doc==='U002').minor=345;check('H',H);
const I=clone(actual);I.find(r=>r.doc==='D005').doc='D099';check('I',I);
const J=clone(actual);J.push({...clone(actual[0]),company:'0020',minor:400000});check('J',J);
const O=clone(actual);O.push(clone(actual.find(r=>r.doc==='D003')));check('O',O);
assert(cases.A.pass && cases.A.rows===8 && cases.A.keys===8,'BASELINE');
assert(same(cases.A.totals,{VND:'1400000',USD:'12000'}),'BASELINE_TOTALS');
assert(cases.B.missingKeys===1 && cases.B.bagMissing===1 && same(cases.B.totals,cases.A.totals),'ZERO_LOSS');
assert(cases.C.rows===8 && cases.C.keys===7 && cases.C.missingKeys===1
 && cases.C.duplicateCopies===1 && cases.C.excessCopies===1 && same(cases.C.totals,cases.A.totals),'COUNT_COMPENSATION');
assert(cases.D.changedKeys===1 && cases.E.changedKeys===2 && same(cases.E.totals,cases.A.totals),'PAYLOAD_AND_COMPENSATING_AMOUNTS');
assert(cases.F.changedKeys===1 && cases.G.changedKeys===1,'NULL_AND_PRESENCE');
assert(cases.H.totals.USD==='12690' && cases.H.changedKeys===1,'NEGATIVE_SIGN');
assert(cases.I.missingKeys===1 && cases.I.extraKeys===1 && same(cases.I.totals,cases.A.totals),'KEY_REPLACED');
assert(cases.J.extraKeys===1 && cases.J.totals.VND==='1800000','SCOPE_LEAK');
assert(cases.O.rows===9 && cases.O.duplicateCopies===1 && same(cases.O.totals,cases.A.totals),'ZERO_DUPLICATE');
// Set equality đơn thuần không thấy O; tuple tần suất thấy một bản dư.
const setEqual=(a,b)=>same([...new Set(a.map(tuple))].sort(),[...new Set(b.map(tuple))].sort());
assert(setEqual(O,expected) && !cases.O.pass && cases.O.bagExtra===1,'SET_IS_NOT_BAG');
const wrongInner=actual.filter(r=>r.matched!==null);
assert(compare(wrongInner,wrongInner).pass,'COMMON_MODE_AGREEMENT');
const L=compare(wrongInner,expected);assert(L.missingKeys===2 && same(L.totals,cases.A.totals),'INDEPENDENT_EXPECTED_CATCHES');
// Thay mốc là thay câu hỏi; comparator phải từ chối trước khi đếm.
const s1=clone(actual).filter(r=>r.doc!=='U002');
s1.find(r=>r.doc==='D001').minor=1050000;
s1.push(exp('U004','2026-11-09','C04','C04','EAST','OK','USD',-500));
assert(same(totals(s1),{VND:'1450000',USD:'11845'}),'S1_TOTALS');
function throws(fn,label){let threw=false;try{fn();}catch(e){threw=true;}assert(threw,label);}
throws(()=>compare(s1,expected,{...manifest,snapshot:'S1'},manifest),'SNAPSHOT_GATE');
throws(()=>compare(actual,expected,{...manifest,audience:'U_WIDER'},manifest),'AUDIENCE_GATE');
throws(()=>simulateGraphical(raw,[...master,clone(master[0])]),'MASTER_GATE');
const badNull=clone(actual);badNull[0].minor=null;
throws(()=>compare(badNull,expected),'NULL_AMOUNT_GATE');
const badKey=clone(actual);badKey[0].item=null;
throws(()=>compare(badKey,expected),'NULL_KEY_GATE');
const P=clone(expected);P.push(clone(expected[0]));
assert(!compare(P,P).pass,'DUPLICATED_EXPECTED_CANNOT_PASS');
for(const [name,r] of Object.entries(cases)) {
 console.log(name,JSON.stringify({rows:r.rows,keys:r.keys,missing:r.missingKeys,
  extra:r.extraKeys,duplicates:r.duplicateCopies,changed:r.changedKeys,
  bagMissing:r.bagMissing,bagExtra:r.bagExtra,totals:r.totals,pass:r.pass}));
}
console.log('L',JSON.stringify({rows:L.rows,missing:L.missingKeys,totals:L.totals,pass:L.pass}));
console.log('ALL_SYNTHETIC_COMPARE_ASSERTIONS_PASSED');
```

### 5.1 Bảng đọc kết quả

Các ca B–J và O đều bắt đầu độc lập từ A; không áp lỗi của ca trước lên ca sau. `Changed` chỉ đếm payload khi khóa có đúng một dòng ở cả hai phía. Với C có duplicate, không tự chọn bản đầu/cuối để so; cổng multiplicity đã không đạt.

| Ca | Rows / keys actual | Missing / extra keys | Duplicate copies | Changed keys | VND minor | USD minor | Kết luận |
|---|---|---|---:|---:|---:|---:|---|
| A | 8 / 8 | 0 / 0 | 0 | 0 | 1400000 | 12000 | PASS logic fixture |
| B | 7 / 7 | 1 / 0 | 0 | 0 | 1400000 | 12000 | HOLD: mất dòng 0 D003 |
| C | 8 / 7 | 1 / 0 | 1 | 0 | 1400000 | 12000 | HOLD: D005 thiếu, D004 lặp |
| D | 8 / 8 | 0 / 0 | 0 | 1 | 1400000 | 12000 | HOLD: region F01 sai |
| E | 8 / 8 | 0 / 0 | 0 | 2 | 1400000 | 12000 | HOLD: hai amount sai bù nhau |
| F | 8 / 8 | 0 / 0 | 0 | 1 | 1400000 | 12000 | HOLD: NULL đổi thành rỗng |
| G | 8 / 8 | 0 / 0 | 0 | 1 | 1400000 | 12000 | HOLD: mất bằng chứng master C02 |
| H | 8 / 8 | 0 / 0 | 0 | 1 | 1400000 | 12690 | HOLD: đảo dấu khoản âm |
| I | 8 / 8 | 1 / 1 | 0 | 0 | 1400000 | 12000 | HOLD: D005 bị đổi thành D099 |
| J | 9 / 9 | 0 / 1 | 0 | 0 | 1800000 | 12000 | HOLD: ngoài phạm vi company |
| O | 9 / 8 | 0 / 0 | 1 | 0 | 1400000 | 12000 | HOLD: thêm bản sao dòng 0 |
| L | 6 / 6 | 2 / 0 | 0 | 0 | 1400000 | 12000 | HOLD: cả hai đường cùng Inner sai |

Trong O, set các tuple phân biệt vẫn bằng expected. Hai phép so DISTINCT có thể đều không ra sai khác; bag comparator thấy một bản dư. Trong L, so wrongInner với chính wrongInner trả PASS về equality nhưng so với expected độc lập thấy thiếu D003 và U003. Bảng expected không phải trang trí: nó là lớp kiểm common-mode failure của chính công cụ kiểm.

### 5.2 Tổng tiền không thay kiểm payload

Ca E có D001 tăng 100000 và D002 giảm 100000; tổng VND vẫn 1400000. Cả count, distinct key count và tổng currency đều đúng. Nhưng hai khóa có payload sai nên không thể nghiệm thu. Một dashboard chỉ nhìn tổng có thể bỏ qua việc hai chứng từ bị gán tiền sai.

Ca H đổi -345 thành +345: chênh lệch không phải 345 mà là 690 minor USD. Tính từ chuẩn: `12345 + 345 + 0 = 12690`, cao hơn `12000` là `690`, tức 6,90 USD theo fixture. Không cộng chênh lệch đó vào VND, không tự dùng tỷ giá hiện tại để làm hai tổng “dễ nhìn”.

Ca F cho thấy NULL và `''` có thể đều nhìn trống trên UI nhưng không cùng trạng thái dữ liệu. Chính sách trình bày có thể hiển thị nhãn giống nhau, nhưng lớp kiểm chứng phải giữ raw null và chuỗi thật. Nếu hợp đồng đích thật sự cho phép chuẩn hóa rỗng thành NULL, phải ghi phép chuẩn hóa và áp đối xứng trước so; không thêm nó sau khi thấy lỗi để làm pass.

### 5.3 Những gì bộ kiểm chưa chứng minh

- Oracle JS không chạy một query HANA và không chứng minh mẫu SQL đang được editor chấp nhận.
- Kiểm định dạng ngày chỉ kiểm mẫu chuỗi trong fixture, không phải bộ kiểm lịch/ngày tổng quát.
- Number trong mã chỉ nhận số nguyên an toàn; số lớn phải có hợp đồng DECIMAL và cách đưa vào oracle không mất chữ số, không chuyển tùy tiện sang floating point.
- BigInt ở phép cộng giữ nguyên số nguyên của fixture, không kiểm scale, rounding, conversion hay ngữ nghĩa amount của một CDS thực.
- Context gate so các nhãn manifest, không xác thực thật rằng S0 là một snapshot nhất quán hay audience đúng quyền.
- Dữ liệu tổng hợp nhỏ không chứng minh không có lỗi hiếm ở mọi dữ liệu tương lai, không chứng minh tốc độ hoặc chi phí truy vấn.
- PASS equality của A không giải quyết ngoại lệ region. Cổng chất lượng consumer và cổng vận hành phải được đánh giá riêng.

## 6. Quy trình thu bằng chứng trên giấy trước một phép kiểm thật

### 6.1 Nhận diện output cần so

Ghi tên kỹ thuật, node, bản định nghĩa và đường đọc cần chứng nhận. Đang kiểm output chi tiết cuối cùng hay một join node trung gian? Đang xem draft hay runtime? Có persistence hoặc lớp báo cáo lưu cache ở phía sau không? Những câu hỏi này phải có câu trả lời trước khi chụp số tám dòng.

Tài liệu Data Viewer nêu các điều kiện khác nhau khi xem persisted view; do vậy “vừa refresh màn hình” không tự đồng nghĩa “đã đọc lại nguồn mới nhất”. Trong hồ sơ, chỉ ghi mốc dữ liệu đã có bằng chứng; không suy timestamp cập nhật UI thành cutoff nguồn. Nếu chưa phân biệt được lớp đọc, giữ UNKNOWN thay vì đề xuất refresh/deploy như một cách thử.

### 6.2 Kiểm đủ tập thay vì tin phần preview

Kết quả hiển thị có thể bị giới hạn, lọc hoặc chỉ là node đang chọn. Với quy mô lớn, thiết kế truy vấn chỉ đọc lấy thống kê đầy đủ và tập sai khác có giới hạn rõ ràng để điều tra. Nếu chỉ lấy 20 lỗi đầu, phải tách **tổng số lỗi** khỏi **mẫu lỗi đang hiển thị**. Dòng thông báo “20 rows” ở một bảng top-N không có nghĩa toàn bộ dữ liệu chỉ có 20 lỗi.

Đối chiếu theo partition nghiệp vụ được phép có thể giảm lượng dữ liệu cần trao đổi, nhưng phải chứng minh partition bao phủ toàn bộ phạm vi và không chồng. Ví dụ tách theo company/currency/day thì ngày ngoài phạm vi, currency NULL hoặc giá trị không thuộc danh sách phải có cổng riêng, không bị biến mất vì không vào nhóm nào.

Không cần xuất toàn bộ dữ liệu nhạy cảm để chứng nhận. Có thể giữ bằng chứng tại nơi dữ liệu được quản lý, chỉ đưa ra số lỗi, khóa đã được phép chia sẻ và đường dẫn bằng chứng nội bộ thích hợp cho audience. Bài này không thực hiện một lần xuất nào và không yêu cầu người học tải chứng từ thật vào công cụ bên ngoài.

### 6.3 Phân loại sai khác trước khi sửa

| Tín hiệu | Câu hỏi cần kiểm | Kết luận không nên vội đưa ra |
|---|---|---|
| Keys thiếu nhưng tổng đúng | Dòng 0? Inner Join? Filter sau join? | Nguồn chắc chắn bị mất dữ liệu |
| Rows đúng nhưng distinct keys thấp | Có fan-out hoặc bản sao bù dòng thiếu? | Dùng DISTINCT là xong |
| Keys đúng, payload region sai | Predicate đủ company/client? Master cùng phiên bản? | Dữ liệu tiền đúng nên chấp nhận |
| NULL và rỗng khác | UI che trạng thái? Có chuẩn hóa ngoài hợp đồng? | Thay cả hai bằng UNKNOWN |
| Totals lệch nhưng keys đúng | Dấu, currency, scale, rounding hay amount sai? | Thêm tỷ lệ bù để khớp báo cáo |
| Chỉ audience A khác | Context quyền hay đường đọc khác? | Tạm bỏ DAC để so |
| SQL và đồ họa cùng sai với expected | Có lỗi chung do copy SQL hoặc hiểu sai hợp đồng? | Hai công cụ đồng ý nên expected chắc sai |
| Tất cả tuple đúng ở mốc cũ | Chuẩn và actual có đang cùng cut yêu cầu? | PASS mới nhất chỉ vì phép so rỗng |

### 6.4 Chỉ sửa đúng lớp lỗi và giữ lịch sử

Nếu G là lỗi mất matched key trong projection, sửa thiết kế projection theo quy trình được phép rồi kiểm lại G, F và A; không tự điền matched từ customer nguồn trong bảng kết quả để xóa dấu lỗi. Nếu nguyên nhân là master thật chưa có region, owner dữ liệu chủ xử lý theo trách nhiệm; người kiểm không tự gán NORTH cho một khách hàng chưa rõ.

Mỗi lần kiểm lại có mã hồ sơ riêng, liên kết bản cũ và giải thích điều thay đổi. Nếu snapshot chuyển S0→S1, lập expected mới và ghi đây là phép kiểm ở mốc mới, không đổi biên bản S0 thành thành công bằng cách ghi đè. Thiếu bằng chứng runtime không thể giải quyết bằng việc hạ yêu cầu từ “đã nghiệm thu SAP” xuống “mô phỏng đã pass” mà không nói rõ.

## 7. Sản phẩm mẫu: hồ sơ so sánh LAB_COMPARE_M17

### 7.1 Đầu vào, phương án và đầu ra

Nhóm dữ liệu cần bàn giao một danh sách chi tiết để downstream phân tích số liệu theo vùng. Đầu vào là hai bảng S0 ở mục 3, manifest M17 và thiết kế graphical dự kiến. Người kiểm tạo bảng expected độc lập, tính tám khóa và tổng tiền trước, sau đó mới đọc kết quả mô phỏng của đường graphical. SQL oracle là thiết kế đối chứng phục vụ lần kiểm thật sau này, chưa được thực thi trong bài.

Hồ sơ giao gồm:

1. Manifest ràng buộc scope, snapshot, rules, audience và grain.
2. Bảng expected tám dòng, các tổng và ba ngoại lệ enrichment.
3. Kết quả so A và ma trận B–J/O/L, kèm giới hạn của oracle.
4. Danh sách cột sai theo khóa, không chỉ một cờ tổng FAIL.
5. Kết luận PASS logic fixture, HOLD chất lượng region và SAP runtime NOT_EXECUTED.
6. Điều kiện kiểm lại: đóng hoặc chấp nhận đúng ngoại lệ theo hợp đồng, có bằng chứng nguồn/runtime/audience, kiểm đầy đủ tập và được người có trách nhiệm xác nhận.

### 7.2 Lý do thiết kế

| Quyết định | Vì sao chọn | Bằng chứng có thể xem lại |
|---|---|---|
| Expected nhập độc lập từ bảng nguồn | Copy SQL của view có thể mang cùng lỗi Inner Join | L phát hiện hai khóa 0 bị mất dù hai đường sai đồng ý |
| Giữ đủ bảy khóa và payload null | Một tổng đúng không chỉ ra sai khách hàng hoặc nhầm trạng thái master | C/I bắt khóa sai; F/G bắt khác biệt NULL và hiện diện |
| Kiểm multiplicity trước payload một-một | Join đối chiếu trên khóa lặp có thể tự nhân dòng | C/O và cổng expected duplicate P |
| Tách equality khỏi chất lượng và runtime | Bảo toàn chính xác ngoại lệ không làm ngoại lệ tự biến mất | A PASS logic nhưng region HOLD, SAP chưa chạy |

**Ngoại lệ phải giữ lại:** Nếu snapshot hoặc audience không khớp manifest, dừng phép so ở cổng context. Nếu key NULL hoặc amount không đúng kiểu, báo cổng schema/data không đạt, không cố chạy số tổng. Nếu master trùng, giữ bằng chứng nhóm trùng và không tự lấy dòng đầu. Nếu chỉ có preview bị giới hạn, ghi chưa chứng minh đầy đủ. Từng nhánh đều có chủ xác minh, không biến UNKNOWN thành PASS.

### 7.3 Phiếu kết luận mẫu

```text
Evidence: LAB_COMPARE_M17 / SYNTHETIC_IN_MEMORY
Scope: S4LAB, client100, ledger0L, company0010, fiscalYear2026
Period: [2026-11-01, 2026-12-01)
Source cuts: S0_DOC + S0_CUSTOMER, fixture constants only
Rules: M17_V1; persona U_COMPARE_0010; output grain SOURCE_ITEM
Key: system+client+ledger+company+year+document+item
Actual case: A, simulated graphical path
Rows / distinct keys: 8 / 8
Missing keys / extra keys / duplicate copies: 0 / 0 / 0
Changed payload keys: 0
Bag missing / extra tuple copies: 0 / 0
Controls: VND 1400000 minor; USD 12000 minor
Enrichment: OK 5; NO_MASTER 1; NULL_REGION 1; MISSING_KEY 1
Decision: PASS equality for this fixture at S0
Region-complete downstream: HOLD pending owner decision on F03/F04/F08
SAP/HANA runtime, SQL validation, access-control validation: NOT_EXECUTED
Next evidence: authorized version/cut/audience/readback and explicit quality decision
```

Không ghi “báo cáo đã sẵn sàng” từ phiếu này. Nếu consumer chỉ cần đối chiếu tổng và chấp nhận nhóm chưa phân vùng, đó là hợp đồng consumer khác cần được người chịu trách nhiệm xác nhận. Khi được phép, có thể bàn giao với cờ ngoại lệ rõ; không âm thầm đổi NO_MASTER thành một vùng hợp lệ để mọi dòng đi vào báo cáo.

### 7.4 Tiêu chí nghiệm thu khép kín cho bộ hồ sơ

Luồng đầu-cuối của sản phẩm mẫu là: chốt M17 và S0 → tính bảng expected mục 3.3 → mô phỏng graphical → chạy comparator và các ca âm → lập phiếu mục 7.3 → giữ HOLD ở cổng downstream khi ngoại lệ chưa được quyết định. SQL mục 4 là đầu ra thiết kế đi kèm, không phải bằng chứng SQL đã chạy. Các tiêu chí sau kiểm được trên chính fixture; cột Then không cấp quyền thực hiện thay đổi tenant.

| Given — Dữ kiện | When — Phép kiểm | Then — Kết luận đúng phạm vi |
|---|---|---|
| Hai bảng S0 và manifest M17 đúng điều kiện | Dựng expected độc lập, tính khóa và tổng trước mô phỏng | Tám khóa; VND1400000/USD12000 minor; hai dòng 0 và ba ngoại lệ enrichment được giữ |
| Actual A đúng schema và khóa duy nhất | So đủ tuple/payload và currency với expected | Missing/extra/duplicates/changed và bag missing/extra đều 0; PASS equality fixture tại S0 |
| C và O là hai ca độc lập | Đếm khóa cùng tần suất thay vì bỏ trùng | C thiếu D005/lặp D004; O dư một D003; đều HOLD dù tổng không đổi |
| Dữ liệu F/G có cùng count và tiền với A | So NULL, cờ hiện diện và từng payload | Mỗi ca một changed key; G sai hai cột, không suy match từ REGION |
| Hai đường cùng sai dùng Inner Join ở L | So lại với expected viết từ hợp đồng | Thiếu D003/U003; agreement giữa hai đường không được ghi PASS nghiệp vụ |
| Snapshot/audience thiếu hoặc khác; hoặc chỉ có preview giới hạn | Kiểm context và phạm vi bằng chứng trước chứng nhận | UNKNOWN/HOLD phần chưa chứng minh; không đổi expected, bỏ DAC hay deploy để thử |

## Lỗi thường gặp và cách sửa

| Cách làm sai / biểu hiện | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chép Preview SQL rồi gọi đó là oracle độc lập | Hai phía mang chung predicate sai; L cùng mất hai dòng 0 | Viết expected từ hợp đồng và bảng nguồn; thử ca L để chứng minh lớp kiểm bắt common-mode |
| Thấy cùng tám dòng và hai tổng nên PASS | C/E/I giữ count hoặc tổng nhưng sai khóa/payload | So schema, khóa, multiplicity và từng payload trước; dùng tổng làm lớp kiểm bổ sung |
| Bỏ trùng trước khi so | O bị che vì tập DISTINCT không đổi | Giữ raw multiplicity; so COPIES của tuple, báo duplicate trước payload một-một |
| FULL OUTER JOIN để kiểm trong khi key đang lặp | Phép đối chiếu tự nhân dòng, không còn diễn giải được một changed key | Chạy cổng khóa NULL/rỗng và GROUP BY key ở cả expected/actual; có trùng thì giữ HOLD |
| Dùng REGION để nhận diện có master hay không | C02 đã match nhưng region NULL bị gán NO_MASTER | Giữ matched key hoặc PRESENT đáng tin; so riêng matched, region và status như G |
| Chỉ dùng phép khác nhau trên hai cột nullable | Một NULL tạo UNKNOWN nên điều kiện lọc bỏ sót F/G | Dùng CASE đủ bốn nhánh cho mọi payload; thử NULL, rỗng và giá trị thật độc lập |
| So dòng theo số thứ tự UI hoặc chỉ phần hiển thị | Thứ tự khác tạo lỗi giả; giới hạn preview có thể che lỗi thật | So bằng khóa/tuple không phụ thuộc thứ tự; tách count đầy đủ với mẫu lỗi top-N |
| So snapshot hoặc audience khác rồi sửa view ngay | Chưa phân biệt thay đổi nguồn/quyền với lỗi biến đổi | Dừng context gate; nhờ owner xác minh cùng cut và đường đọc được phép, lập hồ sơ mới |
| Cộng VND với USD hoặc đảo dấu khoản âm cho đẹp | Trộn đơn vị hoặc đổi dấu hai lần gây kết luận tiền sai | So riêng signed minor theo currency; H lệch 690 minor USD, không phải 345 |
| Equality A đạt nên tuyên bố sản phẩm đã sẵn sàng | Bảo toàn ngoại lệ không giải quyết chất lượng; oracle chưa chạy SAP | Ghi PASS logic fixture, HOLD region và runtime NOT_EXECUTED ở ba cổng riêng |
| Tự gán nhãn vùng hoặc tắt DAC để làm hai tập khớp | Thay câu hỏi và phá phạm vi bảo vệ dữ liệu | Giữ ngoại lệ/cổng quyền, giao owner xử lý; chỉ kiểm lại sau quyết định hợp lệ, không bịa dữ liệu |
| Ghi đè S0 bằng kết quả S1 hoặc đổi expected sau khi thấy lỗi | Mất dấu mốc từng không đạt và làm oracle phụ thuộc actual | Giữ hồ sơ S0, tạo manifest/expected S1 riêng với lý do thay đổi và phép so mới |

## Bài thực hành

Các bài độc lập. Chỉ dùng giấy hoặc mảng tổng hợp; không chạy SQL trên SAP và không thay cấu hình. Đọc yêu cầu trước khi mở đáp án.

### Bài 1. Viết hợp đồng đủ để hai người cùng kiểm

**Đầu vào:** Hai bảng mục 3 và yêu cầu “giữ mọi dòng chứng từ company 0010 tháng 11, làm giàu region”. Người A xem node join ở draft, người B đọc output runtime của một persisted view và chỉ nói “tôi cũng thấy tám dòng”.

**Đầu ra:** Liệt kê ít nhất tám mục cần làm rõ trước khi kết luận hai kết quả tương đương. Ghi bảy khóa, các payload nullable và hai kết luận không được ghép thành một. Không tự giả định draft/runtime hoặc mốc nguồn giống nhau.

### Bài 2. Count và tổng đều đúng

**Đầu vào:** Ca C lấy A, bỏ D005 rồi thêm một bản D004 giống hệt. Ca E độc lập tăng D001 thêm 100000 và giảm D002 thêm 100000.

**Đầu ra:** Tính rows, distinct keys, missing/extra keys, duplicate copies, changed keys theo định nghĩa của comparator; VND/USD cho mỗi ca. Nêu cổng nào phát hiện lỗi và vì sao chỉ GROUP BY currency không đủ.

### Bài 3. NULL không phải một loại chuỗi trống

**Đầu vào:** F04 có source C02, matched C02 và region NULL. Một bản output đổi region thành chuỗi rỗng; bản khác độc lập đổi matched thành NULL và status thành NO_MASTER. Một kiểm tra SQL dùng `WHERE expected.region <> actual.region`.

**Đầu ra:** Nêu từng payload sai, expected đúng và lý do phép `<>` không đủ. Viết cờ CASE mismatch cho REGION, bao phủ cả hai NULL, một NULL, cùng giá trị và khác giá trị. Không dùng sentinel hoặc COALESCE chữa lỗi.

### Bài 4. Hai kiểu mất dấu vết mà tổng không thấy

**Đầu vào:** Ca O thêm một bản D003 bằng 0 vào A. Ca L giữ đúng các dòng matched của A ở cả đường graphical và SQL sao chép từ nó.

**Đầu ra:** Tính số dòng, khóa và tổng tiền; cho biết so tuple DISTINCT hay so tần suất sẽ phát hiện gì. Với L, hãy nêu vì sao hai tập sai bằng nhau vẫn không đáp ứng hợp đồng và chỉ ra expected độc lập phải kiểm hai document nào.

### Bài 5. Không cùng mốc không phải lỗi đã được khoanh vùng

**Đầu vào:** Snapshot S1 thay D001 thành 1050000 VND, bỏ U002 và thêm U004=-500 USD, còn các dòng khác như A. Actual được gắn S1, expected vẫn S0; audience của actual cũng chưa được xác minh. Chưa có kết quả HANA thật.

**Đầu ra:** Tính tổng và số khóa S1. Viết kết luận ngắn có phạm vi, hai cổng còn thiếu và bước tiếp theo chỉ đọc được phép. Không tuyên bố view lỗi, không tự sửa expected S0 tại chỗ và không tự triển khai lại.

### Bài 6. Lập một ca âm độc lập mới

**Đầu vào:** A đúng. Chỉ thay customer matched của F01 từ C01 thành C03, đồng thời đổi region từ NORTH sang SOUTH nhưng giữ nguyên các khóa và amount.

**Đầu ra:** Dự đoán count, distinct keys, missing/extra, changed keys, các cột sai và tổng currency. Viết một tiêu chí nghiệm thu theo dạng điều kiện → phép kiểm → kết luận, trong đó equality, chất lượng region và runtime được tách riêng.

<details>
<summary>Đáp án gợi ý cho sáu bài</summary>

**Bài 1.** Cần biết source/snapshot của hai bảng, phạm vi/ngày biên, grain, khóa, payload/kiểu/đơn vị, quy tắc join và NULL, node/output đang đọc, bản draft/runtime, persistence và mốc phục vụ, audience/đường quyền, tham số/filter UI, có bị giới hạn hiển thị không, expected độc lập và cách so multiplicity. Bảy khóa là SYSTEM/CLIENT/LEDGER/COMPANY/FISCAL_YEAR/DOCUMENT/ITEM. CUSTOMER_SOURCE, CUSTOMER_MATCHED và REGION nullable theo M17. Tách PASS equality với chất lượng region; cả hai lại tách khỏi việc đã kiểm runtime. Chỉ thấy tám dòng chưa đủ.

**Bài 2.** C: rows8, keys7, missing1(D005), extra0, duplicateCopies1(D004), changedKeys0 theo quy ước chỉ so payload khóa duy nhất; VND1400000, USD12000. DeficitCopies1 và excessCopies1. E: rows8, keys8, missing0, extra0, duplicate0, changed2(D001/D002), các tổng không đổi. C bị cổng multiplicity/coverage bắt; E bị payload bắt. GROUP BY currency chỉ thấy hai tổng bằng nhau nên bỏ qua cả hai lỗi.

**Bài 3.** Ca F sai REGION NULL→rỗng, còn C02 vẫn matched; ca G sai CUSTOMER_MATCHED C02→NULL và status NULL_REGION→NO_MASTER, REGION vẫn NULL. Mỗi ca có một changed key nhưng G có hai cột sai. `NULL <> ''` không trả TRUE, nên WHERE có thể bỏ sót. CASE đúng: cả hai NULL→0; một NULL→1; bằng nhau→0; còn lại→1. Chuỗi rỗng là giá trị hiện diện, không bị ép thành NULL ngoài hợp đồng.

**Bài 4.** O: rows9, keys8, duplicate1, các tổng VND1400000/USD12000 không đổi. Set tuple DISTINCT bằng expected nhưng tần suất thấy một bản D003 dư. L: rows6, keys6, thiếu D003/U003; hai tổng không đổi vì cả hai dòng mất bằng 0. Hai đường cùng lỗi Inner chỉ chứng minh agreement giữa hai tập sai; expected độc lập yêu cầu đủ tám khóa và bắt missing2.

**Bài 5.** S1 có tám khóa: mất U002, có U004 mới, D001 vẫn cùng khóa nhưng tăng tiền. VND1450000; USD12345+0-500=11845 minor. Không cùng snapshot nên dừng cổng context; audience chưa được xác minh là cổng thứ hai. Biên bản có thể ghi: “Chưa kết luận tương đương hoặc lỗi graphical view; actual nhãn S1, chuẩn S0, audience chưa xác nhận; SAP/HANA chưa chạy. Cần chủ nguồn cung cấp bằng chứng cut và người có quyền xác nhận cùng đường đọc, sau đó lập hồ sơ expected S1 mới và đối chiếu độc lập.” Không ghi đè lịch sử S0.

**Bài 6.** rows8, keys8, missing/extra0/0, duplicate0, changedKeys1; sai matched và region của D001, tổng VND1400000/USD12000 không đổi. Tiêu chí: với nguồn S0, M17 và audience cùng phạm vi, khi so đủ khóa/payload/tần suất với expected độc lập, thì ca này HOLD equality do hai cột sai tại D001; việc region có giá trị không có nghĩa region đúng, còn runtime SAP chưa được chứng minh. Sửa logic có thể làm equality pass, nhưng ba ngoại lệ enrichment gốc vẫn cần quyết định riêng.

</details>

## Câu hỏi tự kiểm tra

Tự trả lời nhanh trước khi mở gợi ý; đây là câu hỏi về ranh giới của phép kiểm, không thay sáu bài thực hành tính toán ở trên.

1. Vì sao một output tám dòng đúng cấu trúc vẫn chưa được đem thẳng vào phép so payload một-một theo key? Cần kiểm gì ở cả expected?
2. Phân biệt ba điều: không có master, có master nhưng region NULL, và region là chuỗi rỗng. Vì sao sentinel có thể làm cổng so sai?
3. Nếu actual đổi thứ tự tất cả dòng nhưng giữ nguyên từng tuple và số bản sao, kết luận equality có nên thay đổi không? Vì sao?
4. Oracle JS đã chạy PASS có xác nhận SQL mục 4 hợp lệ với editor và quyền thực tế không? Nêu hai lớp bằng chứng vẫn còn thiếu.
5. Nếu expected có khóa trùng và actual sao chép đúng cả bản trùng ấy, tuple equality đủ cho PASS M17 không? Quy tắc nào đang được kiểm thêm?
6. Một báo cáo lỗi hiển thị 20 dòng đầu. Cần thêm đại lượng nào để biết đây là toàn bộ lỗi hay chỉ mẫu? Điều gì xảy ra nếu partition không bao phủ currency NULL?
7. Có thể giữ PASS equality ở S0 đồng thời HOLD sản phẩm phân tích vùng không? Ai cần quyết định để xem xét bàn giao và điều đó có biến runtime thành đã kiểm không?

<details>
<summary>Đáp án gợi ý cho bảy câu hỏi tự kiểm tra</summary>

**Câu 1.** Cần key đầy đủ, không NULL/rỗng và duy nhất ở cả hai phía, đồng thời đúng grain/kiểu/đơn vị. Tám dòng có thể chỉ có bảy key như C; join so sánh trên key lặp tự nhân kết quả. Expected cũng phải qua cùng cổng, không được miễn kiểm vì mang tên chuẩn.

**Câu 2.** NO_MASTER là thiếu đối tác; NULL_REGION là đối tác C02 có mặt nhưng thuộc tính thiếu; chuỗi rỗng là một giá trị text hiện diện khác NULL theo M17. Sentinel có thể trùng dữ liệu thật, nên ép cả hai sang sentinel che khác biệt. Giữ matched/PRESENT và so NULL tường minh theo từng cột.

**Câu 3.** Không. M17 định nghĩa tuple và multiplicity, không định nghĩa thứ tự trình bày. Bộ đếm tần suất so cùng nội dung sau đảo thứ tự phải cho cùng kết luận; nếu sản phẩm thật có thứ tự nghiệp vụ thì phải quy định nó riêng, không suy từ vị trí UI.

**Câu 4.** Không. JS chưa thực thi SQL/HANA hoặc xác minh context thật. Vẫn cần kiểm cú pháp/chức năng theo editor và phiên bản; bằng chứng runtime đúng object/version/cut cùng đường quyền được phép cũng chưa có. PASS in-memory không cung cấp các bằng chứng ấy.

**Câu 5.** Không. Hai bag có thể bằng nhau mà đều vi phạm grain một key một dòng. Comparator M17 yêu cầu duplicateCopies của cả actual và expected bằng 0; ca P chứng minh bản chuẩn lỗi không được tự chứng nhận bằng cách so với chính nó.

**Câu 6.** Cần tổng số lỗi trên toàn scope bên cạnh số mẫu đang hiển thị và điều kiện LIMIT/filter của mẫu. Partition phải rời nhau và phủ đủ scope, có cổng cho giá trị NULL/ngoài danh sách; nếu bỏ currency NULL thì phạm vi chưa được kiểm đầy đủ dù các partition còn lại đều không có lỗi.

**Câu 7.** Có. A bảo toàn đúng cả ba ngoại lệ F03/F04/F08 nên equality đạt, nhưng hợp đồng region-complete vẫn chưa đạt. Chủ dữ liệu và người chịu trách nhiệm consumer phải xác nhận xử lý hoặc chấp nhận ngoại lệ đúng phạm vi; quyết định đó không tự chứng minh quyền hoặc SQL/SAP runtime đã được kiểm.

</details>

## Checklist nghiệm thu

- [ ] Manifest có snapshot từng nguồn, scope/ngày biên, grain, rules và audience; không lấy hai SELECT gần nhau làm bằng chứng cùng cut.
- [ ] Phân biệt SQL sinh cho node, oracle viết độc lập và runtime readback; ghi đúng object/node và bản draft/runtime đang xét.
- [ ] Bảy thành phần key giữ dạng chuỗi và số 0 đầu; key không NULL/rỗng, duy nhất ở cả actual lẫn expected.
- [ ] Schema, payload, signed minor và currency có hợp đồng; amount NULL hoặc không biểu diễn chính xác bị chặn trước tính tổng.
- [ ] Expected nhập độc lập từ nguồn; tám key, VND1400000/USD12000 minor và hai dòng 0 được tính lại.
- [ ] So tuple theo tần suất, không chỉ DISTINCT hay vị trí dòng; ca C/O phát hiện bản sao và key thiếu dù tổng khớp.
- [ ] So từng payload với NULL policy rõ; giữ khác biệt thiếu master, NULL_REGION và chuỗi rỗng, có cột hiện diện đúng nghĩa.
- [ ] Ca E phát hiện hai amount sai bù tổng; H giữ khoản âm và giải thích chênh lệch 690 minor USD, không trộn currency.
- [ ] Ca L thách thức agreement chung lỗi; expected trùng và context snapshot/audience sai không được PASS.
- [ ] Bằng chứng phủ đầy đủ scope; preview/top-N là mẫu, partition phải phủ cả giá trị thiếu/ngoài danh sách theo chính sách.
- [ ] Phiếu kết luận tách equality fixture, chất lượng enrichment và runtime; giữ lịch sử S0/S1 và owner/điều kiện kiểm lại.
- [ ] Chỉ dùng dữ liệu tổng hợp và quyền hợp lệ; không lấy dữ liệu thật, bỏ DAC, deploy hoặc tuyên bố đã chạy SQL/SAP để hoàn tất bài.

## 8. Ghi nhớ khi dùng kết quả

Một hồ sơ kiểm chứng đáng tin phải trả lời được **hai phía là gì, ở mốc nào, cho ai, theo hợp đồng nào và sai tại khóa/cột nào**. Count và tổng tiền là kiểm soát hữu ích nhưng yếu khi đứng riêng. Kiểm khóa bắt mất dòng 0; kiểm multiplicity bắt bản sao; kiểm payload bắt lỗi bù tổng; NULL policy giữ đúng khác biệt giữa vắng bản chủ, thiếu thuộc tính và chuỗi rỗng.

SQL sinh từ view giúp giải thích triển khai. SQL viết độc lập giúp thách thức triển khai. Expected có thể tính lại giúp thách thức cả hai. Không lớp nào cho phép bỏ cổng snapshot, quyền, chất lượng hoặc biến một kết quả mô phỏng thành chứng nhận SAP thật.

## Tài liệu tham khảo

Nguồn SAP chính thức được mở/đối chiếu ngày **17/12/2026**. Fixture, manifest, oracle, nhãn PASS/HOLD và các con số trong bài là thiết kế học tập. Khi áp dụng, xác minh lại release, loại space, editor, quyền và đường consumer; bài không cho phép thực hiện thay đổi trên tenant.

1. [Viewing Object Data](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/viewing-object-data-b338e4a.md): preview theo node, SQL sinh, giới hạn hiển thị và điều kiện nguồn dữ liệu đang được xem.
2. [Creating an SQL View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/creating-an-sql-view-81920e4.md): Standard Query/SQLScript và phạm vi editor.
3. [Create a Join in a Graphical View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/create-a-join-in-a-graphical-view-947d6d8.md): join type, mappings, Distinct Values và cardinality.
4. [Saving and Deploying Objects](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/saving-and-deploying-objects-7c0b560.md): tách định nghĩa design-time khỏi phiên bản runtime.
5. [SQL Reference](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/sql-reference-6a37cc5.md): SQL subset, predicates và biểu thức Datasphere.
6. [COUNT Function, SAP HANA Cloud SQL Reference](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-sql-reference-guide/count-function-aggregate): khác biệt đếm dòng, biểu thức có giá trị và DISTINCT.
7. [Securing Data with Data Access Controls](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Access-Control/securing-data-with-data-access-controls-a032e51.md): phạm vi bảo vệ theo object và đường dùng khi xác định audience đối chiếu.
