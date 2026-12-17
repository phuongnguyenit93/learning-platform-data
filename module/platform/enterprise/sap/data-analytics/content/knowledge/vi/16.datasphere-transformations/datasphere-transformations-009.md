# Kiểm tra tác động của thứ tự lọc, ghép và tổng hợp

> **Trọng tâm bài học:** Đổi thứ tự lọc, ghép và tổng hợp chỉ là tối ưu tương đương khi vẫn giữ đúng hợp đồng của sản phẩm cần giao; cùng count hoặc grand total chưa đủ chứng minh điều đó. **Nguyên tắc cốt lõi:** Chốt grain, lát đối tác, chính sách NULL và tính cộng được trước khi đổi biểu thức, rồi đối chiếu khóa/payload và từng nhóm tiền tệ với chuẩn độc lập.

## Mục tiêu học tập

- Phân biệt thứ tự logic của biểu thức với thứ tự thực thi do optimizer chọn.
- Dự đoán tập fact được giữ khi đặt điều kiện master trong nhánh nguồn, ON hoặc WHERE sau Left Join.
- Thiết kế tổng hợp sớm còn đủ khóa join, currency và trạng thái tổng/count cho chỉ tiêu cần dùng.
- Tính lại count chi tiết, nhóm, SourceRows, tổng có dấu và trung bình có trọng số trên cùng manifest.
- Kiểm chứng các lỗi fan-out, mất dòng 0 và sai bucket dù một số chỉ tiêu tổng vẫn khớp.
- Viết hồ sơ lựa chọn có PASS/HOLD đúng phạm vi, nhánh ngoại lệ và giới hạn chưa kiểm SAP runtime.

Một báo cáo có thể trả về cùng số dòng và cùng tổng tiền sau khi đổi thứ tự các nút, nhưng đã phân tiền sang sai vùng hoặc đánh mất chứng từ bằng 0. Vì vậy, câu hỏi trước khi chuyển một Filter lên trên Join không phải chỉ là “có nhanh hơn không?”, mà là **phép đổi này có giữ đúng hợp đồng đầu ra không, và bằng chứng nào chứng minh điều đó?**

Bài thuộc chương **Biến đổi Datasphere** của module **SAP_DATA_ANALYTICS**. Mạch thực hành là từ chứng từ nguồn, qua ghép dữ liệu chủ, đến số đo phục vụ báo cáo; kiểm cả dòng chi tiết và nhóm tổng hợp. Người học sẽ so sánh các cách thiết kế graphical view/SQL view bằng một bộ dữ liệu tự chứa, sau đó lập hồ sơ lựa chọn thứ tự xử lý.

**Ranh giới thực hành:** Mọi tên hệ thống, chứng từ, mốc dữ liệu, số tiền và nhãn kết luận dưới đây là tổng hợp. JavaScript chỉ xử lý mảng trong bộ nhớ; các câu SQL chỉ minh họa phép đọc. Bài không kết nối SAP, không tạo object, không import, deploy, chạy flow, phát tải, thay quyền hoặc công bố dữ liệu thật. Kết quả oracle không phải bằng chứng SAP HANA đã chạy một execution plan cụ thể.

## 1. Tách thứ tự logic khỏi thứ tự thực thi

### 1.1 Ba câu hỏi khác nhau

| Câu hỏi | Đầu ra cần có | Không được thay bằng |
|---|---|---|
| Dữ liệu nào được chọn, ghép và nhóm? | Hợp đồng logic: phạm vi, khóa, predicate, grain, measure | Vị trí hình vẽ đẹp hoặc ít nút |
| Hai biểu thức có cùng kết quả theo hợp đồng không? | Đối chiếu đa tập dòng/nhóm, khóa, payload, số dòng nguồn đóng góp | Chỉ một tổng tiền hoặc chỉ vài dòng preview |
| Cách nào thực thi tốt hơn trên môi trường được phép? | Bằng chứng runtime đúng phiên bản, cùng input và cùng quyền | Đếm số dòng của fixture rồi suy ra thời gian SAP |

Thứ tự logic là cách giải thích kết quả của một biểu thức. Optimizer có thể chọn phương án vật lý khác mà vẫn phải bảo toàn ngữ nghĩa trong điều kiện được hỗ trợ. Ngược lại, khi người thiết kế tự chuyển một filter qua outer join hoặc bỏ một cột trước aggregation, họ có thể đã viết **một yêu cầu dữ liệu khác**, không còn là tối ưu tương đương.

Trong bài, chữ “sớm” hoặc “muộn” nói về vị trí trong biểu thức logic. Không dùng chúng để khẳng định SAP chắc chắn đọc một bảng trước bảng khác. Cũng không coi cardinality khai báo là thao tác sửa dữ liệu trùng hay buộc optimizer làm theo thứ tự mong muốn.

### 1.2 Hợp đồng đầu ra quyết định phép đổi có hợp lệ hay không

Có hai sản phẩm tách biệt:

1. **Chi tiết làm giàu:** mỗi dòng chứng từ trong phạm vi còn đúng một lần; giữ khóa nguồn, tiền tệ, số tiền có dấu, khách hàng và cờ chất lượng.
2. **Báo cáo cộng được:** nhóm theo công ty, bucket vùng và currency; có tổng `signedMinor` và số **dòng nguồn đóng góp**.

Nếu một phương án tổng hợp sớm từ 10 dòng xuống 8 nhóm khách hàng rồi vẫn tạo đúng báo cáo, nó có thể tương đương cho sản phẩm thứ hai. Nó không còn là bảng chi tiết 10 khóa của sản phẩm thứ nhất. Không ghi “bảo toàn grain” chỉ vì tổng cuối khớp: phải nói rõ grain nào đang được bảo toàn.

Các phép `SUM`, đếm dòng, `AVG`, distinct count và các tỷ lệ không có cùng quy tắc chia nhỏ–gộp lại. Một bước tổng hợp sớm hợp lệ cho tổng tiền chưa chắc đủ thông tin để tính số khách hàng duy nhất hoặc kiểm từng chứng từ ở lớp sau.

### 1.3 Sơ đồ cổng kiểm trước khi chấp nhận phép đổi

```mermaid
flowchart TD
    A["Chốt manifest, audience và sản phẩm cần giao"] --> B["Ghi grain, predicate, NULL và measure mỗi tầng"]
    B --> C["Xác định cột còn cần sau filter hoặc aggregation"]
    C --> D{"Còn đủ thông tin và điều kiện tương đương?"}
    D -- Chưa --> H["HOLD: giữ thiết kế cũ và làm rõ hợp đồng"]
    D -- Có --> E["Lập candidate cùng ảnh nguồn và master"]
    E --> F["So đa tập chi tiết nếu cần bảo toàn chứng từ"]
    E --> G["So group key, measure và SourceRows của báo cáo"]
    F --> I{"Các cổng của đúng sản phẩm đều đạt?"}
    G --> I
    I -- Không --> J["Giữ phản ví dụ: khóa, bucket hoặc denominator sai"]
    J --> H
    I -- Có --> K["Ghi PASS riêng cho logic và fixture đã kiểm"]
    K --> L["Tách cổng chất lượng và bằng chứng runtime"]
    L --> M["Chỉ xem hiệu năng bằng kế hoạch riêng được duyệt"]
```

Sơ đồ là luồng quyết định của người rà soát, không mô tả execution plan hay phát lệnh lên SAP. Một candidate có thể đạt nhánh báo cáo nhưng không cung cấp nhánh chi tiết; phải ghi rõ giới hạn đó thay vì coi mọi sản phẩm đều đạt.

## 2. Những điểm công cụ SAP cần kiểm chứng

Trong graphical view, một Filter node chứa biểu thức SQL; có thể kiểm syntax và xem dữ liệu tại node. Đây là công cụ biểu đạt điều kiện, không tự chứng minh điều kiện được đặt đúng ranh giới nghiệp vụ. [SAP: Filter Data in a Graphical View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/filter-data-in-a-graphical-view-6f6fa18.md).

Khi tạo Join, cần kiểm Join Type và mapping. Tài liệu SAP nêu Inner là mặc định; Left giữ dòng bên trái kể cả không tìm được đối tác. Cardinality xuất hiện trong SQL preview. Vì thế, phải kiểm lựa chọn thực tế thay vì suy loại join từ hướng kéo nối hoặc tên hai bảng. [SAP: Create a Join in a Graphical View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/create-a-join-in-a-graphical-view-947d6d8.md).

Aggregation node nhóm theo các cột không được gán hàm tổng hợp và có phần Having. Tài liệu của node mô tả `COUNT` là đếm giá trị phân biệt. Không mặc định lựa chọn đó tương đương SQL `COUNT(*)`; trong fixture này dùng cột số `SourceRows=1` rồi `SUM(SourceRows)` để biểu đạt số dòng nguồn. [SAP: Aggregate Data in a Graphical View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/aggregate-data-in-a-graphical-view-7733250.md).

SQL view có thể diễn đạt cùng logic bằng SELECT và các phép ghép. Bài chỉ dùng truy vấn đọc để giải thích, không khẳng định các object minh họa đã tồn tại hay câu lệnh đã được SAP HANA validate. [SAP: Creating an SQL View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/creating-an-sql-view-81920e4.md).

**Lưu ý khi dùng nguồn:** Các nhận định về tính tương đương, ca sai và số liệu ở những mục tiếp theo là phân tích của bài trên hợp đồng tổng hợp. Chúng không phải dữ liệu kiểm thử chuẩn hay cam kết hiệu năng do các trang SAP cung cấp.

## 3. Dữ liệu và hợp đồng của LAB_ORDER_C17

### 3.1 Phạm vi, định danh và đơn vị

| Thuộc tính | Quy ước của bài |
|---|---|
| Manifest | `LAB_ORDER_C17`, một ảnh dữ liệu bất biến cho tất cả phép so sánh chính |
| Hệ thống / client / ledger | `SYN_S4` / `100` / `0L` |
| Năm tài chính | `2026`, được giữ dạng chuỗi trong khóa |
| Công ty cần báo cáo | `VN10` |
| Khoảng ngày chứng từ | Từ `2026-11-01` đến trước `2026-12-01` |
| Grain nguồn | Một dòng chứng từ, không phải một khách hàng |
| Khóa nguồn | system + client + ledger + company + fiscalYear + document + item |
| Khóa master | system + client + company + customer; thêm `status='ACTIVE'` cho lát tham chiếu bài cần |
| Ngữ nghĩa tiền | `signedMinor` đã có dấu; không nhân dấu theo một cột khác |
| Đơn vị | VND minor bằng 1 VND; USD minor bằng 0,01 USD, theo giả định đã chốt |
| Grain báo cáo | company + bucket + currency |
| Thiếu đối tác | Giữ dòng fact, đặt `NO_ACTIVE_MASTER` |
| Có đối tác nhưng thiếu region | Giữ dòng, đặt `MISSING_REGION`; không gộp với thiếu đối tác |

Các mã có số 0 đầu là chuỗi. Tên cột và khóa của fixture không phải lời khẳng định rằng mọi CDS hoặc bảng chuẩn SAP có cùng khóa. Không cộng số VND với số USD chỉ vì cả hai cùng lưu bằng số nguyên.

Hai dòng khác khóa nhưng cùng ngày/khách hàng/giá trị vẫn có thể là hai nghiệp vụ hợp lệ. Không được bỏ khóa rồi dùng DISTINCT để làm cho số dòng “đẹp hơn”. Ngược lại, cùng khóa master có hai bản ACTIVE là vi phạm điều kiện ghép của lab, không phải cơ hội khai báo `MANY TO ONE` để che fan-out.

### 3.2 Bảng chứng từ đầy đủ

Tất cả dòng có system/client/ledger/năm như hợp đồng; item=`001`. Nhãn F chỉ để đối chiếu trong bài, không thay khóa nghiệp vụ.

| Nhãn | Company | Document | Ngày | Customer | Currency | signedMinor | Trong phạm vi? |
|---|---|---|---|---|---|---:|---|
| F01 | VN10 | 1900001 | 2026-11-02 | C01 | VND | 600000 | Có |
| F02 | VN10 | 1900002 | 2026-11-03 | C01 | VND | -100000 | Có |
| F03 | VN10 | 1900003 | 2026-11-04 | C02 | VND | 300000 | Có |
| F04 | VN10 | 1900004 | 2026-11-05 | C03 | VND | 0 | Có |
| F05 | VN10 | 1900005 | 2026-11-06 | C04 | VND | 200000 | Có |
| F06 | VN10 | 1900006 | 2026-11-07 | C05 | USD | 12345 | Có |
| F07 | VN10 | 1900007 | 2026-11-08 | C05 | USD | -345 | Có |
| F08 | VN10 | 1900008 | 2026-11-09 | C06 | USD | 5000 | Có |
| F09 | VN10 | 1900009 | 2026-11-10 | C07 | VND | 50000 | Có |
| F10 | VN10 | 1900010 | 2026-11-11 | C08 | VND | 50000 | Có |
| F11 | VN10 | 1900011 | 2026-10-31 | C01 | VND | 900000 | Không: ngày |
| F12 | VN20 | 1900012 | 2026-11-12 | C01 | VND | 700000 | Không: company |

Phép cộng độc lập cho 10 dòng được chọn:

- VND: `600000 - 100000 + 300000 + 0 + 200000 + 50000 + 50000 = 1100000`, có 7 dòng.
- USD: `12345 - 345 + 5000 = 17000` minor, tức 170,00 USD, có 3 dòng.
- Count toàn nguồn=12, count trong phạm vi=10; hai số này không được dùng thay thế nhau.

### 3.3 Bảng master đầy đủ

Master cũng có system=`SYN_S4`, client=`100`. `NULL` dưới đây là giá trị thiếu thực sự, không phải chuỗi bốn ký tự.

| Company | Customer | Status | Region | Ghi chú |
|---|---|---|---|---|
| VN10 | C01 | ACTIVE | NORTH | Ghép F01/F02 |
| VN10 | C02 | INACTIVE | SOUTH | Không thuộc lát master ACTIVE |
| VN10 | C03 | ACTIVE | NORTH | Ghép dòng 0 F04 |
| VN10 | C04 | ACTIVE | NULL | Có master, thiếu thuộc tính |
| VN10 | C05 | ACTIVE | EXPORT | Ghép F06/F07 |
| VN10 | C06 | INACTIVE | EXPORT | Không thuộc lát master ACTIVE |
| VN10 | C08 | ACTIVE | SOUTH | Ghép F10 |
| VN20 | C01 | ACTIVE | WEST | Không phải đối tác của VN10/C01 |

C07 không xuất hiện trong master. Sự khác biệt giữa C02/C06 và C07 quan trọng khi so hai cách đặt filter: C02/C06 có bản master nhưng không ACTIVE; C07 không có bản nào. Sau khi hợp đồng đã chọn **chỉ dùng master ACTIVE**, cả ba đều không có đối tác hợp lệ cho việc làm giàu, nhưng lịch sử điều tra nguyên nhân vẫn khác nhau.

### 3.4 Chuẩn đầu ra được viết độc lập

| Fact | Bucket | Quality | Currency | signedMinor |
|---|---|---|---|---:|
| F01 | NORTH | OK | VND | 600000 |
| F02 | NORTH | OK | VND | -100000 |
| F03 | NO_ACTIVE_MASTER | NO_ACTIVE_MASTER | VND | 300000 |
| F04 | NORTH | OK | VND | 0 |
| F05 | MISSING_REGION | MISSING_REGION | VND | 200000 |
| F06 | EXPORT | OK | USD | 12345 |
| F07 | EXPORT | OK | USD | -345 |
| F08 | NO_ACTIVE_MASTER | NO_ACTIVE_MASTER | USD | 5000 |
| F09 | NO_ACTIVE_MASTER | NO_ACTIVE_MASTER | VND | 50000 |
| F10 | SOUTH | OK | VND | 50000 |

Báo cáo nhóm kỳ vọng:

| Company | Bucket | Currency | signedMinorSum | SourceRows |
|---|---|---|---:|---:|
| VN10 | NORTH | VND | 500000 | 3 |
| VN10 | SOUTH | VND | 50000 | 1 |
| VN10 | MISSING_REGION | VND | 200000 | 1 |
| VN10 | NO_ACTIVE_MASTER | VND | 350000 | 2 |
| VN10 | NO_ACTIVE_MASTER | USD | 5000 | 1 |
| VN10 | EXPORT | USD | 12000 | 2 |

Có sáu dòng báo cáo, nhưng tổng `SourceRows=10`. Count dòng báo cáo=6 không phải số dòng chứng từ=10, cũng không phải số khách hàng=8. Một phiếu kiểm soát cần ghi rõ đơn vị đếm ngay cạnh giá trị.

## 4. Đặt filter ở đâu quanh Left Join?

### 4.1 Thiết kế bảo toàn chứng từ

Chuỗi logic được chọn làm chuẩn:

1. Lọc fact theo company và ngày.
2. Chọn lát master `status='ACTIVE'`.
3. Left join fact với lát master, đủ system/client/company/customer.
4. Dựa vào **matched key**, phân biệt thiếu đối tác với region null.
5. Đối chiếu chi tiết rồi mới tổng hợp theo company/bucket/currency.

Biểu thức đọc minh họa cho lớp chi tiết:

```sql
SELECT
  f."System", f."Client", f."Ledger", f."Company", f."FiscalYear",
  f."Document", f."Item", f."PostingDate", f."Customer",
  f."Currency", f."SignedMinor",
  CASE
    WHEN m."Customer" IS NULL THEN 'NO_ACTIVE_MASTER'
    WHEN m."Region" IS NULL THEN 'MISSING_REGION'
    ELSE m."Region"
  END AS "Bucket",
  CASE
    WHEN m."Customer" IS NULL THEN 'NO_ACTIVE_MASTER'
    WHEN m."Region" IS NULL THEN 'MISSING_REGION'
    ELSE 'OK'
  END AS "Quality",
  1 AS "SourceRows"
FROM "LAB_DOC_ITEM" AS f
LEFT JOIN "LAB_CUSTOMER" AS m
  ON  f."System" = m."System"
  AND f."Client" = m."Client"
  AND f."Company" = m."Company"
  AND f."Customer" = m."Customer"
  AND m."Status" = 'ACTIVE'
WHERE f."Company" = 'VN10'
  AND f."PostingDate" >= '2026-11-01'
  AND f."PostingDate" <  '2026-12-01'
```

Đặt `m.Status='ACTIVE'` trong ON ở biểu thức này có cùng mục tiêu với lọc nhánh master trước Left Join: chỉ những master ACTIVE mới được coi là đối tác; không tìm được thì fact vẫn được giữ. Không dùng region để nhận biết có match, vì F05 có master thật nhưng region null.

Trong graphical view, thiết kế tương ứng là hai nhánh nguồn, Filter cho fact, Filter cho master, Left Join đủ mapping, rồi calculated columns/projection và aggregation. Tên node nên bộc lộ hợp đồng, chẳng hạn `F_FACT_NOV_VN10`, `F_MASTER_ACTIVE`, `J_KEEP_DOCS`, `A_REGION_CCY`; tên đẹp không thay cho kiểm predicate.

### 4.2 Sai lầm: ghép cả master rồi WHERE ACTIVE

Biến thể A đổi ON thành chỉ bốn khóa, sau đó thêm `WHERE m.Status='ACTIVE'` ở phía sau join. Một dòng được null-extend do không match có status null, không thỏa điều kiện bằng ACTIVE; một dòng match bản INACTIVE cũng không thỏa. Kết quả mất F03, F08, F09.

| Phép kiểm | Chuẩn | A: lọc ACTIVE sau join |
|---|---:|---:|
| Số dòng chi tiết | 10 | 7 |
| Thiếu khóa | 0 | 3 |
| VND minor | 1100000 | 750000 |
| USD minor | 17000 | 12000 |
| Số nhóm báo cáo | 6 | 4 |

Đây không phải lỗi engine; biểu thức đã yêu cầu loại các dòng đó. Nếu mục tiêu thực sự là **chỉ báo cáo chứng từ của khách hàng hiện ACTIVE**, A có thể phù hợp với một hợp đồng khác. Không sửa kết quả của A thành “đạt” bằng cách đổi tên chuẩn sau khi thấy chênh lệch; phải chốt lại sản phẩm và người duyệt phạm vi.

### 4.3 Vì sao thêm OR IS NULL chưa sửa được?

Một đề xuất thường gặp là `WHERE m.Status='ACTIVE' OR m.Status IS NULL`. Nó giữ F09, vì C07 không có master nên có dòng null-extended. Nó **không** giữ F03/F08: hai fact này đã match một bản INACTIVE, không có thêm một dòng null-extended để điều kiện OR lựa chọn.

Biến thể A2 có 8 dòng, VND=800000, USD=12000. Nó vẫn không bằng chuẩn 10 dòng. “Giữ dòng có NULL” không đồng nghĩa “giữ mọi fact không có master thuộc lát ACTIVE”. Cần đặt điều kiện tạo đối tác ở đúng nhánh/ON, không vá điều kiện sau join bằng suy đoán.

### 4.4 Filter chỉ trên fact có thể dịch chuyển có điều kiện

Trong phạm vi fixture, predicate company/ngày chỉ tham chiếu fact bên trái, không làm biến đổi giá trị và không phụ thuộc kết quả ghép. Khi dùng cùng predicate Left Join ACTIVE, lọc fact trước join và lọc fact sau join cho cùng đa tập chi tiết. Oracle kiểm được điều này.

Điều kiện này không cho phép đổi mọi filter qua mọi join. Nếu dùng Full/Right, kiểm cột sinh ra từ join, điều kiện phụ thuộc nhiều nhánh, biểu thức không ổn định hoặc thay đổi chính sách NULL, cần phân tích lại. Phép thử đúng trên LAB_ORDER_C17 chỉ là một bằng chứng dữ liệu; lý do tương đương và điều kiện của nó vẫn phải được ghi riêng.

Về chi phí, lọc fact sớm tạo đầu vào logic 10 thay vì 12 dòng trong fixture. Đây chỉ là kích thước quan hệ trung gian theo mô hình; không phải đo I/O, CPU hay thời gian SAP. Optimizer, nguồn remote, quyền và khả năng pushdown thực tế cần bằng chứng riêng.

## 5. Tổng hợp trước khi ghép: giữ gì và mất gì?

### 5.1 Một cách tổng hợp sớm hợp lệ cho báo cáo cộng được

Đã lọc phạm vi trước, có thể nhóm fact theo các trường định danh nguồn cần giữ cho join/phân vùng cùng `customer,currency`, tính:

- `SignedMinorSum = SUM(signedMinor)`;
- `SourceRows = SUM(1)`.

Với phạm vi cố định này, các trường system/client/ledger/company/fiscalYear cùng customer/currency tạo tám nhóm. C01/VND đóng góp hai dòng, tổng 500000; C05/USD hai dòng, tổng 12000; sáu khách hàng còn lại mỗi người một dòng. Sau đó ghép từng nhóm với master ACTIVE duy nhất và gộp lên company/bucket/currency.

| Trạng thái logic | Phương án chi tiết trước | Phương án tổng hợp sớm |
|---|---:|---:|
| Fact trong phạm vi | 10 | 10 |
| Đơn vị đi vào join | 10 dòng chứng từ | 8 nhóm khách hàng/currency |
| Dòng sau join ở ca master hợp lệ | 10 | 8 |
| Dòng báo cáo cuối | 6 | 6 |
| Tổng SourceRows cuối | 10 | 10 |
| Còn đủ khóa để drill từng chứng từ tại chính lớp join? | Có | Không |

Điều kiện hợp lệ ở đây gồm: cùng ảnh master; mỗi khóa join có tối đa một master ACTIVE; region là thuộc tính cố định của khóa đó trong manifest; filter đã chốt không cần cột bị mất; chỉ tiêu cộng được và currency còn trong grain; `SourceRows` được cộng lại chứ không đếm số nhóm trung gian. Nếu thuộc tính theo ngày hiệu lực, theo item hoặc theo dòng nguồn, nhóm sớm phải giữ thêm khóa/điểm thời gian cần thiết hoặc không thực hiện.

### 5.2 Sai lầm: bỏ customer trước khi còn cần join

Biến thể B nhóm sớm chỉ theo company/currency, còn hai dòng tiền: VND=1100000 và USD=17000. Vì customer đã biến mất, người thiết kế ghép lại với master ACTIVE chỉ theo company. VN10 có năm bản ACTIVE; mỗi dòng tổng được ghép năm lần.

Kết quả có **10 dòng**, trùng với count chi tiết chuẩn, nhưng VND=5500000, USD=85000 và tổng `SourceRows=50`. Đây là ví dụ cho thấy cùng count đầu ra không bảo đảm cùng grain hoặc cùng đóng góp.

Không khắc phục bằng cách bỏ bớt master bất kỳ hoặc đổi cardinality thành MANY TO ONE. Thông tin customer đã bị loại trước khi sử dụng, nên phải khôi phục thiết kế ở trước aggregation. Một filter khác ở cuối không biết phần nào của tổng thuộc khách hàng nào.

### 5.3 Tổng tiền khớp nhưng phân vùng vẫn sai

Biến thể B2 giữ `MIN(customer)` khi nhóm company/currency rồi dùng customer đó để ghép. Dòng VND chọn C01, còn dòng USD chọn C05; vì vậy toàn bộ VND bị đưa sang NORTH và toàn bộ USD sang EXPORT. Tổng theo currency vẫn là 1100000 và 17000; số nhóm cuối chỉ còn hai thay vì sáu.

MIN ở đây là quy tắc chọn một mã theo thứ tự, không phải phép chứng minh rằng mọi fact thuộc cùng customer. Nếu nhóm có nhiều customer, cột đại diện không còn có chức năng xác định region cho cả nhóm. Kiểm soát phải so cả key nhóm và số tiền mỗi nhóm, không chỉ grand total.

### 5.4 Không mang currency qua aggregation là mất đơn vị

Nếu bỏ currency khỏi grain, phép cộng thô tạo `1100000 + 17000 = 1117000`. Con số 1117000 không có đơn vị tiền hợp lệ. Gắn lại VND bằng MIN/MAX currency sau đó không làm nó trở thành VND; gắn tên “amount tổng” cũng không giải quyết được.

Một phương án quy đổi cần hợp đồng tỷ giá, ngày, loại tỷ giá, đơn vị, làm tròn và kiểm soát nguyên tệ riêng. Bài không có dữ kiện đó và không tự thêm quy đổi. Kết luận phù hợp là thiếu điều kiện để tạo chỉ tiêu chung, không đoán tỷ giá để tiếp tục.

## 6. Filter dòng và Having nhóm không thay thế nhau

### 6.1 Giữ giao dịch âm trước khi tính số thuần

Ở chuẩn, toàn bộ dòng có dấu được cộng theo bucket/currency. Nếu muốn **chỉ hiển thị những nhóm có tổng dương**, điều kiện xét sau phép SUM. Nếu thay bằng filter `signedMinor>0` trước khi tổng hợp, F02/F07 bị loại, đồng thời dòng 0 F04 cũng mất.

| Phép kiểm | Chuẩn có đủ dòng | Chỉ lấy dòng tiền dương |
|---|---:|---:|
| Dòng nguồn còn đóng góp | 10 | 7 |
| VND minor | 1100000 | 1200000 |
| USD minor | 17000 | 17345 |
| NORTH/VND | 500000 | 600000 |
| EXPORT/USD | 12000 | 12345 |

Cả sáu nhóm chuẩn hiện đều có tổng dương, nên Having tổng dương trên **chuẩn** vẫn giữ sáu nhóm và các số tiền ban đầu. Phép filter tiền dương trước SUM không còn tính số thuần, mà tính phần phát sinh dương; nếu nghiệp vụ cần chỉ tiêu đó, hãy đặt tên khác và giữ cả số âm phục vụ đối chiếu.

### 6.2 Ngưỡng nhóm có thể giữ cùng một nhãn nhưng khác số

Xét riêng VND và tiêu chí `SUM(signedMinor)>400000`. Chuẩn chỉ giữ NORTH với 500000. Nếu thay bằng `signedMinor>400000` trước SUM, chỉ F01 còn lại, vẫn mang nhãn NORTH nhưng giá trị là 600000. Cùng một dòng báo cáo, cùng nhãn, khác phép đo.

Một predicate chỉ phụ thuộc vào **khóa nhóm** có thể dịch qua aggregation khi biểu thức và chính sách NULL không đổi; chẳng hạn chọn `company='VN10'` khi company vẫn là cột nhóm. Predicate phụ thuộc SUM/AVG/count không tự chuyển thành predicate trên từng dòng. Phải phân tích điều kiện cụ thể, không áp dụng khẩu hiệu “lọc càng sớm càng tốt”.

### 6.3 Đừng tính trung bình của các trung bình thiếu trọng số

Đối với VND, trung bình mỗi dòng nguồn là `1100000/7`. Sau nhóm khách hàng, lấy trung bình sáu giá trị trung bình khách hàng lại cho `850000/6`; hai tỷ số khác nhau vì C01 có hai dòng còn các khách hàng khác chỉ có một.

Đối với USD, trung bình dòng là `17000/3`; trung bình hai trung bình khách hàng là `(6000+5000)/2=5500`. Muốn dựng lại trung bình dòng sau tổng hợp sớm, cần mang **tổng và số dòng hợp lệ theo đúng định nghĩa denominator**, rồi chia ở mức cuối; không chia sớm rồi cộng/trung bình tiếp.

Trong bài, amount không null và số dòng đóng góp đã được định nghĩa. Nếu dữ liệu thật có amount null, `COUNT(*)`, `COUNT(amount)` và `SUM(SourceRows)` có thể có denominator khác nhau. Chính sách loại lỗi/quarantine và định nghĩa chỉ tiêu phải đi cùng phép đổi thứ tự; không ngầm đổi denominator để làm số khớp.

## 7. Oracle trong bộ nhớ: tái lập các phép kiểm

Mã dưới không mô phỏng đầy đủ SQL optimizer hay kiểu DECIMAL của HANA. Nó thực hiện phép ghép theo NULL không bằng NULL, nhóm theo khóa JSON và cộng số nguyên an toàn của fixture. `expectedDetail` và `expectedGroups` được viết trực tiếp, không lấy từ kết quả candidate. Oracle dùng assertion thất bại khi số liệu hoặc điều kiện bắt buộc bị phá.

Có thể chạy mã trong môi trường JavaScript được phép để tự học. Mã không đọc file, gọi mạng, kết nối cơ sở dữ liệu hoặc ghi bất cứ nơi nào.

```javascript
'use strict';
const assert=(b,m)=>{if(!b)throw new Error(m);};
const stable=x=>JSON.stringify(x);
const same=(a,b)=>stable(a)===stable(b);
const sorted=a=>a.map(stable).sort();
const bagEq=(a,b)=>same(sorted(a),sorted(b));
const common={system:'SYN_S4',client:'100',ledger:'0L',year:'2026'};
const raw=[
 ['F01','VN10','2026-11-02','C01','VND',600000],
 ['F02','VN10','2026-11-03','C01','VND',-100000],
 ['F03','VN10','2026-11-04','C02','VND',300000],
 ['F04','VN10','2026-11-05','C03','VND',0],
 ['F05','VN10','2026-11-06','C04','VND',200000],
 ['F06','VN10','2026-11-07','C05','USD',12345],
 ['F07','VN10','2026-11-08','C05','USD',-345],
 ['F08','VN10','2026-11-09','C06','USD',5000],
 ['F09','VN10','2026-11-10','C07','VND',50000],
 ['F10','VN10','2026-11-11','C08','VND',50000],
 ['F11','VN10','2026-10-31','C01','VND',900000],
 ['F12','VN20','2026-11-12','C01','VND',700000]
].map(([id,company,date,customer,currency,amount],i)=>({
 ...common,id,company,date,customer,currency,amount,
 document:String(1900001+i),item:'001',sourceRows:1
}));
const masters=[
 ['VN10','C01','ACTIVE','NORTH'],
 ['VN10','C02','INACTIVE','SOUTH'],
 ['VN10','C03','ACTIVE','NORTH'],
 ['VN10','C04','ACTIVE',null],
 ['VN10','C05','ACTIVE','EXPORT'],
 ['VN10','C06','INACTIVE','EXPORT'],
 ['VN10','C08','ACTIVE','SOUTH'],
 ['VN20','C01','ACTIVE','WEST']
].map(([company,customer,status,region])=>({
 system:'SYN_S4',client:'100',company,customer,status,region
}));
const sourceKey=r=>stable([
 r.system,r.client,r.ledger,r.company,r.year,r.document,r.item
]);
const masterKey=r=>stable([r.system,r.client,r.company,r.customer]);
const inScope=r=>r.company==='VN10'&&
 r.date>='2026-11-01'&&r.date<'2026-12-01';
const selected=raw.filter(inScope);
const active=masters.filter(r=>r.status==='ACTIVE');
function unique(rows,key,label){
 const seen=new Set();
 for(const r of rows){const k=key(r);assert(!seen.has(k),label);seen.add(k);}
}
function validateFacts(rows){
 for(const r of rows){
  for(const c of ['system','client','ledger','company','year','document','item'])
   assert(typeof r[c]==='string'&&r[c].length>0,'INVALID_SOURCE_KEY');
  assert(['VND','USD'].includes(r.currency),'INVALID_CURRENCY');
  assert(Number.isSafeInteger(r.amount),'INVALID_AMOUNT');
  assert(r.sourceRows===1,'RAW_SOURCE_ROWS');
 }
 unique(rows,sourceKey,'DUP_FACT');
}
function validateActive(rows){
 for(const r of rows)
  for(const c of ['system','client','company','customer'])
   assert(typeof r[c]==='string'&&r[c].length>0,'INVALID_MASTER_KEY');
 unique(rows,masterKey,'DUP_ACTIVE_MASTER');
}
const sqlEq=(a,b)=>a!==null&&b!==null&&a===b;
const matches=(f,m)=>['system','client','company','customer']
 .every(c=>sqlEq(f[c],m[c]));
function leftJoin(fs,ms,predicate=matches){
 return fs.flatMap(f=>{
  const hit=ms.filter(m=>predicate(f,m));
  return hit.length?hit.map(m=>({f,m})):[{f,m:null}];
 });
}
function enrich(pair){
 const {f,m}=pair;
 const bucket=!m?'NO_ACTIVE_MASTER':
  m.region===null?'MISSING_REGION':m.region;
 return {...f,bucket,quality:!m?'NO_ACTIVE_MASTER':
  m.region===null?'MISSING_REGION':'OK'};
}
function totals(rows){
 const t={VND:0,USD:0};
 for(const r of rows){assert(r.currency in t,'MIXED_UNIT');t[r.currency]+=r.amount;}
 return t;
}
function group(rows,fields){
 const g=new Map();
 for(const r of rows){
  const values=fields.map(c=>r[c]);const k=stable(values);
  if(!g.has(k))g.set(k,{
   ...Object.fromEntries(fields.map((c,i)=>[c,values[i]])),amount:0,sourceRows:0
  });
  const o=g.get(k);o.amount+=r.amount;o.sourceRows+=r.sourceRows;
  assert(Number.isSafeInteger(o.amount),'SUM_OVERFLOW');
 }
 return [...g.values()];
}
const groupFields=['company','bucket','currency'];
const report=rows=>group(rows,groupFields);
const reportTuple=r=>[r.company,r.bucket,r.currency,r.amount,r.sourceRows];
const reportBag=rows=>rows.map(reportTuple);
const detailTuple=r=>[
 sourceKey(r),r.date,r.customer,r.currency,r.amount,r.bucket,r.quality,r.sourceRows
];
const expectedDetail=[
 ['1900001','2026-11-02','C01','VND',600000,'NORTH','OK'],
 ['1900002','2026-11-03','C01','VND',-100000,'NORTH','OK'],
 ['1900003','2026-11-04','C02','VND',300000,'NO_ACTIVE_MASTER','NO_ACTIVE_MASTER'],
 ['1900004','2026-11-05','C03','VND',0,'NORTH','OK'],
 ['1900005','2026-11-06','C04','VND',200000,'MISSING_REGION','MISSING_REGION'],
 ['1900006','2026-11-07','C05','USD',12345,'EXPORT','OK'],
 ['1900007','2026-11-08','C05','USD',-345,'EXPORT','OK'],
 ['1900008','2026-11-09','C06','USD',5000,'NO_ACTIVE_MASTER','NO_ACTIVE_MASTER'],
 ['1900009','2026-11-10','C07','VND',50000,'NO_ACTIVE_MASTER','NO_ACTIVE_MASTER'],
 ['1900010','2026-11-11','C08','VND',50000,'SOUTH','OK']
].map(([doc,date,customer,currency,amount,bucket,quality])=>[
 stable(['SYN_S4','100','0L','VN10','2026',doc,'001']),
 date,customer,currency,amount,bucket,quality,1
]);
const expectedGroups=[
 ['VN10','NORTH','VND',500000,3],
 ['VN10','SOUTH','VND',50000,1],
 ['VN10','MISSING_REGION','VND',200000,1],
 ['VN10','NO_ACTIVE_MASTER','VND',350000,2],
 ['VN10','NO_ACTIVE_MASTER','USD',5000,1],
 ['VN10','EXPORT','USD',12000,2]
];
validateFacts(raw);validateActive(active);
assert(raw.length===12&&selected.length===10,'SCOPE_COUNTS');
assert(same(totals(selected),{VND:1100000,USD:17000}),'SOURCE_TOTALS');
const detail=leftJoin(selected,active).map(enrich);
assert(bagEq(detail.map(detailTuple),expectedDetail),'DETAIL_ORACLE');
const baseline=report(detail);
assert(bagEq(reportBag(baseline),expectedGroups),'GROUP_ORACLE');
assert(baseline.length===6,'SIX_GROUPS');
assert(baseline.reduce((s,r)=>s+r.sourceRows,0)===10,'TEN_SOURCE_ROWS');
// Predicate tren fact ben trai: ca nay giu nguyen ket qua chi tiet.
const lateFactFilter=leftJoin(raw,active).filter(x=>inScope(x.f)).map(enrich);
assert(bagEq(lateFactFilter.map(detailTuple),expectedDetail),'LEFT_FILTER_EQ');
// Loc master truoc join tuong duong them dieu kien ACTIVE vao ON.
const onActive=leftJoin(selected,masters,(f,m)=>matches(f,m)&&m.status==='ACTIVE')
 .map(enrich);
assert(bagEq(onActive.map(detailTuple),expectedDetail),'ACTIVE_ON_EQ');
// A: WHERE ben phai loai fact co master inactive va fact khong match.
const allMasterPairs=leftJoin(selected,masters);
const a=allMasterPairs.filter(x=>x.m!==null&&x.m.status==='ACTIVE').map(enrich);
assert(a.length===7&&same(totals(a),{VND:750000,USD:12000}),'A_POST_ACTIVE');
const a2=allMasterPairs.filter(x=>x.m===null||x.m.status==='ACTIVE').map(enrich);
assert(a2.length===8&&same(totals(a2),{VND:800000,USD:12000}),'A2_OR_NULL');
// Tong hop som: giu du khoa join, currency va trong so so dong.
const preFields=['system','client','ledger','company','year','customer','currency'];
const pre=group(selected,preFields);
assert(pre.length===8,'PRE_EIGHT_GROUPS');
const preJoined=leftJoin(pre,active).map(enrich);
const preReport=report(preJoined);
assert(bagEq(reportBag(preReport),expectedGroups),'SAFE_PREAGG_REPORT');
assert(preJoined.length===8,'PRE_NOT_DETAIL_GRAIN');
// B: customer bi loai, ghep company lam nhan nam ban master ACTIVE.
const coarse=group(selected,['system','client','company','currency']);
const b=leftJoin(coarse,active,(f,m)=>
 ['system','client','company'].every(c=>sqlEq(f[c],m[c])))
 .map(enrich);
assert(coarse.length===2&&b.length===10,'B_MISLEADING_ROWCOUNT');
assert(same(totals(b),{VND:5500000,USD:85000}),'B_FANOUT_TOTALS');
assert(b.reduce((s,r)=>s+r.sourceRows,0)===50,'B_SOURCE_ROWS_50');
// B2: chon mot customer dai dien khong chung minh dependency.
const minCustomer=coarse.map(r=>({...r,customer:selected.filter(f=>
 ['system','client','company','currency'].every(c=>f[c]===r[c]))
 .map(f=>f.customer).sort()[0]}));
assert(minCustomer.find(r=>r.currency==='VND').customer==='C01','B2_MIN_VND');
assert(minCustomer.find(r=>r.currency==='USD').customer==='C05','B2_MIN_USD');
const b2=leftJoin(minCustomer,active).map(enrich);
assert(same(totals(b2),{VND:1100000,USD:17000}),'B2_GRAND_TOTAL_MATCHES');
assert(report(b2).length===2,'B2_TWO_WRONG_GROUPS');
assert(!bagEq(reportBag(report(b2)),expectedGroups),'B2_GROUP_MISMATCH');
// C: lay dong duong khac voi HAVING tong duong.
const positive=detail.filter(r=>r.amount>0);
assert(positive.length===7,'C_POSITIVE_ROWS');
assert(same(totals(positive),{VND:1200000,USD:17345}),'C_POSITIVE_TOTALS');
const havingPositive=baseline.filter(r=>r.amount>0);
assert(bagEq(reportBag(havingPositive),expectedGroups),'HAVING_POSITIVE_SIX');
const having400=baseline.filter(r=>r.currency==='VND'&&r.amount>400000);
assert(having400.length===1&&having400[0].amount===500000,'HAVING_400K');
const where400=report(detail.filter(r=>r.currency==='VND'&&r.amount>400000));
assert(where400.length===1&&where400[0].amount===600000,'WHERE_400K');
// Khong cong don vi tien: gia tri nay chi la minh hoa phep cong vo nghia.
assert(selected.reduce((s,r)=>s+r.amount,0)===1117000,'UNITLESS_NOT_MONEY');
// Trung binh cac trung binh khong trong so khac trung binh dong.
const preVnd=pre.filter(r=>r.currency==='VND');
const preUsd=pre.filter(r=>r.currency==='USD');
const vndMeanSum=preVnd.reduce((s,r)=>s+r.amount/r.sourceRows,0);
const usdMeanSum=preUsd.reduce((s,r)=>s+r.amount/r.sourceRows,0);
assert(preVnd.length===6&&vndMeanSum===850000,'VND_MEANS');
assert(preUsd.length===2&&usdMeanSum===11000,'USD_MEANS');
assert(850000*7!==1100000*6,'AVG_OF_AVG_VND_DIFFERS');
assert(11000*3!==17000*2,'AVG_OF_AVG_USD_DIFFERS');
// Truong hop am doc lap: moi ca bat dau tu baseline, khong cong don.
function expectThrow(fn,text){
 let caught=false;try{fn();}catch(e){caught=String(e.message).includes(text);}
 assert(caught,'EXPECTED_THROW_'+text);
}
const dupActive=[...active,{...active.find(r=>r.company==='VN10'&&r.customer==='C01')}];
expectThrow(()=>validateActive(dupActive),'DUP_ACTIVE_MASTER');
const dupOutput=leftJoin(selected,dupActive).map(enrich);
assert(dupOutput.length===12&&same(totals(dupOutput),{VND:1600000,USD:17000}),
 'DUP_MASTER_EFFECT');
const keySwap=detail.map(r=>r.id==='F04'?{...r,document:'ZZ0000'}:{...r});
assert(keySwap.length===10&&same(totals(keySwap),totals(detail)),'ZERO_KEY_HIDDEN');
assert(!bagEq(keySwap.map(detailTuple),expectedDetail),'ZERO_KEY_DETECTED');
const wrongRegion=detail.map(r=>r.id==='F10'?{...r,bucket:'NORTH'}:{...r});
assert(same(totals(wrongRegion),totals(detail)),'WRONG_REGION_TOTAL_MATCH');
assert(!bagEq(reportBag(report(wrongRegion)),expectedGroups),'WRONG_REGION_DETECTED');
expectThrow(()=>validateFacts([...raw,{...raw[0]}]),'DUP_FACT');
expectThrow(()=>validateFacts(raw.map((r,i)=>i? r:{...r,currency:null})),
 'INVALID_CURRENCY');
expectThrow(()=>validateFacts(raw.map((r,i)=>i? r:{...r,amount:null})),
 'INVALID_AMOUNT');
expectThrow(()=>validateFacts(raw.map((r,i)=>i? r:{...r,item:null})),
 'INVALID_SOURCE_KEY');
// Z: chi hai dong doc lap de so WHERE amount>0 voi HAVING SUM>0.
const z=[
 {...selected[9],document:'Z01',amount:200000},
 {...selected[9],document:'Z02',amount:-200000}
];
const zd=leftJoin(z,active).map(enrich);
assert(report(zd).length===1&&report(zd)[0].amount===0,'Z_NET_ZERO');
assert(report(zd).filter(r=>r.amount>0).length===0,'Z_HAVING_NONE');
assert(report(zd.filter(r=>r.amount>0))[0].amount===200000,'Z_WHERE_200K');
console.log('BASELINE',detail.length,totals(detail),'groups',baseline.length);
console.log('SAFE_PREAGG',preJoined.length,'sourceRows',
 preReport.reduce((s,r)=>s+r.sourceRows,0),'groups',preReport.length);
console.log('A_POST_ACTIVE',a.length,totals(a));
console.log('A2_OR_NULL',a2.length,totals(a2));
console.log('B_COARSE_JOIN',b.length,totals(b),'sourceRows',50);
console.log('B2_MIN_CUSTOMER',b2.length,totals(b2),'groups',report(b2).length);
console.log('C_POSITIVE_ONLY',positive.length,totals(positive));
console.log('ALL_SYNTHETIC_ORDER_ASSERTIONS_PASSED');
```

Kết quả chính cần đọc được:

```text
BASELINE 10 { VND: 1100000, USD: 17000 } groups 6
SAFE_PREAGG 8 sourceRows 10 groups 6
A_POST_ACTIVE 7 { VND: 750000, USD: 12000 }
A2_OR_NULL 8 { VND: 800000, USD: 12000 }
B_COARSE_JOIN 10 { VND: 5500000, USD: 85000 } sourceRows 50
B2_MIN_CUSTOMER 2 { VND: 1100000, USD: 17000 } groups 2
C_POSITIVE_ONLY 7 { VND: 1200000, USD: 17345 }
ALL_SYNTHETIC_ORDER_ASSERTIONS_PASSED
```

### 7.1 Oracle chứng minh và chưa chứng minh điều gì?

Nó chứng minh các quan hệ được tính từ đúng hằng số, theo các hàm và giả định đã nêu; các ca A/B/C bị phân biệt với chuẩn, không chỉ được ghi “FAIL” bằng chú thích. Nó còn kiểm phép đổi hợp lệ cho báo cáo và cổng bắt trùng master/khóa fact.

Nó chưa chứng minh SQL minh họa đã được parser HANA chấp nhận; quyền người dùng cuối đúng; nguồn remote hỗ trợ pushdown; ảnh nhiều nguồn nhất quán; runtime dùng đúng định nghĩa; thời gian/bộ nhớ tốt hơn; dữ liệu lớn không overflow hoặc có cùng cardinality. JavaScript `Number` chỉ an toàn trong miền số nguyên đã kiểm ở đây, không thay DECIMAL cho các nghiệp vụ tài chính thực tế.

Chỉ `SUM` trong hàm group có cổng safe-integer sau phép cộng; các hàm và ca âm không phải bộ kiểm chất lượng tổng quát cho mọi schema. `date` dùng chuỗi ISO ngày đồng nhất để lọc; mã không parse ngày tùy định dạng, timezone hay timestamp. Muốn mở rộng hợp đồng phải bổ sung validation và oracle tương ứng, không suy rộng từ assertion xanh.

## 8. Sản phẩm mẫu: hồ sơ lựa chọn thứ tự xử lý

### 8.1 Bài toán và quyết định

Nhóm dữ liệu cần giao báo cáo VN10 tháng 11 theo vùng và currency, đồng thời giữ một lớp chi tiết truy nguyên. Đầu vào là manifest C17 gồm 12 fact và 8 master. Yêu cầu là bảo toàn 10 chứng từ thuộc phạm vi, không giấu ba trường hợp không có master ACTIVE và một trường hợp thiếu region.

Hồ sơ đề xuất hai nhánh rõ ràng:

- Nhánh chi tiết: lọc phạm vi fact → lọc lát ACTIVE ở master → Left Join đủ khóa → ghi bucket/quality → đối chiếu 10 khóa/payload.
- Nhánh báo cáo: có thể nhóm sớm theo đầy đủ khóa phân vùng/join/currency, mang SUM và SourceRows, rồi ghép master duy nhất và gộp cuối. Giữ lớp chi tiết riêng cho drill và kiểm chứng.

Chỉ chấp nhận tương đương của nhánh nhóm sớm cho sáu nhóm báo cáo trong điều kiện đã chốt; chưa chọn nó vì lý do hiệu năng. Không lấy tám nhóm trung gian để thay giao diện chi tiết mười chứng từ, không lấy GRAND TOTAL khớp của B2 để chấp nhận phân bổ vùng.

### 8.2 Vì sao thiết kế như vậy?

| Quyết định | Lý do | Bằng chứng trong fixture |
|---|---|---|
| Chốt lát fact trước, giữ ID nguồn đến lớp kiểm | Không để ngày/company ngoài hợp đồng tham gia rồi mất khả năng loại đúng | F11/F12 không nằm trong 10 khóa chuẩn |
| Đặt ACTIVE ở nhánh tạo đối tác, giữ Left Join | Cần giữ cả fact chưa có đối tác hợp lệ | F03/F08/F09 vẫn có mặt và có quality riêng |
| Giữ customer và currency trước khi nhóm sớm | Đây là thông tin còn cần cho join và đơn vị measure | Phương án hợp lệ có 8 nhóm; B fan-out và B2 sai vùng |
| Mang SourceRows rồi SUM lại | Đếm nhóm không trả lại số dòng đóng góp; trung bình cần trọng số | Báo cáo có 6 dòng nhưng SourceRows=10 |
| So chi tiết và nhóm thay vì chỉ grand total | Dòng 0 và sai bucket có thể không đổi tổng | Đổi khóa F04 hoặc vùng F10 đều bị bắt |

Nếu master ACTIVE không duy nhất, dừng ở cổng dữ liệu; không chọn ngẫu nhiên một bản. Nếu nguồn có hiệu lực theo thời gian, thêm hợp đồng ngày hiệu lực và kiểm không overlap trước khi xét nhóm sớm. Nếu chưa có ảnh nguồn cùng mốc hoặc không đọc được bằng quyền được cấp, ghi chưa đủ bằng chứng; không xin mở rộng quyền chỉ để làm phiếu xanh.

### 8.3 Biên bản tổng hợp có giới hạn

```text
Artifact: LAB_ORDER_C17 / DESIGN_AND_SYNTHETIC_CHECK_ONLY
Inputs: 12 fact rows, 8 master rows, fixed manifest C17
Scope: SYN_S4 / client100 / ledger0L / VN10 / FY2026 / 2026-11
Fact key: system+client+ledger+company+year+document+item
Master slice: ACTIVE, unique by system+client+company+customer
Detailed output: 10 rows, 10 keys; all expected payloads match
Controls: VND=1100000; USD=17000 minor
Quality: NO_ACTIVE_MASTER=3 facts; MISSING_REGION=1 fact
Report: 6 groups; SUM(SourceRows)=10
Safe preaggregation: 8 intermediate customer/currency groups
Equivalence: PASS for the defined additive report only
Detailed drill from preaggregation alone: NOT PROVIDED
Data-quality completion: HOLD for unresolved enrichment requirements
SAP SQL validation/runtime/performance: NOT EXECUTED
Next gate: authorized review of data contract, versions and actual readback
```

PASS ở đây nói về bảo toàn dữ liệu theo hợp đồng của fixture. Nếu yêu cầu báo cáo bắt buộc mọi chứng từ đều có vùng hợp lệ, dữ liệu vẫn HOLD chất lượng vì bốn fact chưa đủ thông tin phân vùng. Đúng tổng và đúng logic bảo toàn không tự sửa master.

Không tự tạo một biên bản “đã deploy thành công”. SAP phân biệt định nghĩa lưu ở design-time và phiên bản runtime; khi kiểm thật cần nối kết luận với đúng bản được dùng. [SAP: Saving and Deploying Objects](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/saving-and-deploying-objects-7c0b560.md).

### 8.4 Tiêu chí chấp nhận nối từ đầu vào đến biên bản

Chuỗi giao nhận của case là: chốt hai sản phẩm → dựng expected từ C17 → kiểm thiết kế chi tiết → thử candidate nhóm sớm → chạy các phản ví dụ độc lập → ghi biên bản mục 8.3 và giữ cổng chất lượng/runtime chưa đạt. Bộ sản phẩm hoàn chỉnh gồm biểu thức SQL mục 4.1, expected chi tiết/nhóm mục 3.4, oracle mục 7 và biên bản; không chỉ là một ảnh chụp tổng tiền.

| Given — Dữ kiện | When — Phép kiểm trên fixture | Then — Kết luận đúng phạm vi |
|---|---|---|
| C17 bất biến, fact và lát master ACTIVE đúng hợp đồng | Left Join đủ khóa, đối chiếu chi tiết với expected độc lập | 10 dòng/10 khóa; không thiếu/thừa/lặp/sai payload; VND1100000/USD17000 minor; PASS bảo toàn chi tiết |
| Cùng C17 và master ACTIVE duy nhất; cần báo cáo cộng được | Giữ đủ preFields, SUM amount và SourceRows rồi join/gộp cuối | 8 nhóm trung gian, 6 nhóm cuối, SourceRows10 và từng group key/measure khớp; PASS tương đương báo cáo, không cung cấp drill 10 khóa tại lớp nhóm |
| A hoặc A2 dịch ACTIVE ra WHERE sau phép ghép toàn master | So lại fact được giữ, không đổi chuẩn theo candidate | A còn7, A2 còn8; HOLD cho hợp đồng giữ10, không tự sửa dữ liệu master |
| B2 chọn MIN customer, hoặc ca R đổi bucket F10 | So nhóm và payload thay vì chỉ grand total | Tổng theo currency có thể khớp nhưng phân vùng sai; HOLD cho báo cáo vùng |
| Master ACTIVE có hai bản cùng khóa, thiếu ảnh cùng mốc hoặc quyền đọc cần thiết | Kiểm tiền điều kiện trước nhận xét hiệu năng | Giữ HOLD/UNKNOWN và ghi phần thiếu; không chọn ngẫu nhiên, dùng DISTINCT hay mở quyền để vượt cổng |
| Logic bảo toàn đạt nhưng ba fact thiếu đối tác và một fact thiếu region | Tách biên bản logic, chất lượng và runtime | PASS fixture theo phạm vi đã kiểm; HOLD nếu yêu cầu vùng đầy đủ; SQL validation/runtime/performance vẫn NOT EXECUTED |

## 9. Kế hoạch kiểm chứng trên một view được giao hợp lệ

Phần này là kế hoạch quan sát và rà soát, không phải lệnh thực hiện lên tenant. Chỉ áp dụng khi người phụ trách đã giao rõ object, phạm vi đọc và mục đích. Không bỏ Data Access Control, đổi vai trò, expose/share object nội bộ hay kéo thêm dữ liệu nhạy cảm để hoàn thành phép kiểm.

1. Ghi tên định nghĩa, phiên bản và đường consumer đang cần kiểm. Xác định đây là draft, runtime hay lớp dữ liệu đã persist; không trộn chúng trong một bảng kết quả.
2. Chốt phạm vi fact, ảnh master, grain, khóa, semantics tiền và quality. Liệt kê cột nào bị loại ở mỗi projection/aggregation.
3. Đặt kỳ vọng cho từng ranh giới: nguồn trong phạm vi; sau join; trước aggregation; báo cáo. Phân biệt row count, key count, source contribution count và group count.
4. Rà predicate của mỗi Filter, ON và Having. Đánh dấu điều kiện chỉ thuộc fact, chỉ thuộc master hoặc phụ thuộc kết quả tổng hợp. Với outer join, viết ví dụ một dòng không match và một dòng match nhưng không đạt điều kiện.
5. Rà khóa join còn tồn tại ở thời điểm ghép; kiểm dữ liệu có thỏa tính duy nhất của nhánh master không. Mọi thiếu/null/trùng phải có cách xử lý đã được duyệt.
6. So đa tập ở grain cần nghiệm thu. Với báo cáo, so đủ group key và measure; với chi tiết, so hai phía theo khóa và payload. Không chấp nhận chỉ grand total khi hợp đồng gồm phân vùng hoặc truy nguyên.
7. Giữ phép thử âm độc lập: mất dòng 0, bản master trùng, sai bucket cùng tổng, bỏ một thành phần khóa, đổi vị trí filter. Phép kiểm phải thất bại vì kiểm được điều kiện, không do hard-code nhãn FAIL.
8. Chỉ sau khi ngữ nghĩa đạt mới xem xét đo hiệu năng trong kế hoạch riêng có chủ nguồn, budget, cửa dừng và quyền phù hợp. Không biến kích thước fixture thành kết luận về tải nguồn.

SAP cho phép xem đầu ra node trong graphical view và có SQL preview; Data Viewer giới hạn số dòng hiển thị. Vì vậy, preview hữu ích để tìm ví dụ và hiểu biểu thức, nhưng không tự là kiểm chứng đầy đủ toàn bộ dữ liệu. Phải ghi bộ lọc hiển thị và phạm vi quan sát. [SAP: Viewing Object Data](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/viewing-object-data-b338e4a.md).

Một kết quả “không thấy dòng lỗi trong preview” cần được viết đúng như vậy. Nó không đồng nghĩa không có lỗi ở phần chưa hiển thị. Nếu không có cách đối chiếu đầy đủ trong phạm vi được phép, kết luận khả năng bảo toàn toàn tập là UNKNOWN, không làm nhỏ chuẩn để vừa màn hình.

## Lỗi thường gặp và cách sửa

| Cách làm hoặc biểu hiện | Sai lệch thấy trong bài | Kiểm nào bắt được? | Cách sửa thiết kế |
|---|---|---|---|
| Chuyển ACTIVE sang WHERE sau Left Join | Mất F03/F08/F09; VND750000/USD12000 | Anti-join khóa và tổng theo currency | Đưa điều kiện vào lát đối tác/ON nếu hợp đồng phải giữ fact |
| Vá bằng OR status IS NULL | Chỉ cứu F09, vẫn thiếu F03/F08 | So 10 khóa chuẩn và lý giải null-extension | Kiểm cả ca không có master và có bản INACTIVE |
| Nhóm theo company/currency rồi join company | 10 dòng nhưng tiền nhân 5 | SourceRows=50, multiplicity và tổng | Giữ customer hoặc ghép trước khi mất thông tin |
| Chọn MIN(customer) để ghép sau nhóm | Grand total đúng, VND sang NORTH và USD sang EXPORT | So đủ sáu group key và payload | Không dùng giá trị đại diện nếu chưa có functional dependency |
| Filter amount>0 để thay Having SUM>0 | VND1200000/USD17345 | Bridge dòng bị loại và tổng có dấu | Giữ các phát sinh trước khi tính số thuần |
| Đếm dòng sau nhóm sớm | Báo 8 thay vì 10 | Đối chiếu đơn vị đếm | Mang SourceRows, SUM lên mức cuối |
| Lấy AVG của AVG khách hàng | Denominator khác nhau | Kiểm tổng và số dòng đóng góp | Mang numerator/denominator; chia ở lớp yêu cầu |
| Bỏ currency rồi gắn lại nhãn | 1117000 không có đơn vị hợp lệ | Kiểm grain đơn vị | Giữ currency hoặc có hợp đồng quy đổi riêng |
| Thấy region null là kết luận không match | Gộp F05 với thiếu đối tác | So matched key và quality | Tách match flag khỏi thuộc tính có thể null |
| Thêm DISTINCT sau fan-out | Có thể làm mất giao dịch hợp lệ | So khóa gốc và multiplicity | Sửa khóa/uniqueness của nhánh join, không che triệu chứng |
| Chỉ kiểm grand total | B2 hoặc sai bucket F10 có thể qua | Group-level/key-level reconciliation | Chốt nhiều tầng kiểm ngay từ đầu |
| Tuyên bố lọc sớm chắc chắn nhanh hơn | Chưa có bằng chứng runtime | Tách số dòng logic khỏi metric thực thi | Đo riêng trong phạm vi được duyệt, sau kiểm đúng |

Một số cách làm trên có thể đúng cho **một chỉ tiêu khác**. Ví dụ, tổng phát sinh dương hay chỉ khách hàng ACTIVE là các yêu cầu có thể hợp lệ. Điều sai là đổi yêu cầu ngầm rồi tiếp tục so/ghi nhãn như đang bảo toàn chỉ tiêu ban đầu.

## Bài thực hành

Các bài dùng dữ liệu tổng hợp, tính trên giấy hoặc chạy oracle trong bộ nhớ. Mỗi biến thể độc lập, bắt đầu lại từ manifest C17, không cộng dồn các lỗi. Không cần tài khoản SAP hay dữ liệu thật.

### Bài 1. Viết hợp đồng của hai Filter

**Đầu vào:** Fact và master ở mục 3. Nhóm A muốn giữ toàn bộ chứng từ tháng 11 của VN10; nhóm B chỉ muốn giữ chứng từ có master ACTIVE.

**Đầu ra:** Hai câu mô tả phạm vi khác nhau, vị trí điều kiện ACTIVE tương ứng, tập nhãn mất/giữ và tổng theo currency. Giải thích có nên gọi hai phương án là tương đương hay không.

### Bài 2. Điều tra một bản sửa OR NULL

**Đầu vào:** Ghép toàn bộ master bằng Left Join rồi dùng `status='ACTIVE' OR status IS NULL`.

**Đầu ra:** Count, khóa thiếu, VND/USD; diễn giải riêng F03, F08, F09. Nêu một sửa thiết kế giữ đúng hợp đồng ban đầu mà không tự bịa master.

### Bài 3. Tổng hợp sớm nhưng còn cần ghép

**Đầu vào:** So sánh nhóm theo đầy đủ trường phân vùng/customer/currency với nhóm chỉ theo company/currency. Master ACTIVE VN10 có năm dòng.

**Đầu ra:** Số đơn vị trước/sau join, số dòng nguồn đóng góp, tổng tiền và group count. Với phương án hợp lệ, nói rõ sản phẩm nào tương đương, sản phẩm nào không còn cung cấp được.

### Bài 4. Ngưỡng trên nhóm

**Đầu vào:** Phạm vi VND của C17 và ngưỡng báo cáo 400000. Ca Z độc lập chỉ có hai chứng từ Z01=200000 và Z02=-200000 của VN10/C08/VND.

**Đầu ra:** Tính Having tổng trên 400000 so với filter từng dòng trên 400000 trong C17. Với Z, so Having tổng dương và filter từng dòng dương; không trộn Z vào số liệu C17.

### Bài 5. Count và trung bình

**Đầu vào:** Tám nhóm khách hàng/currency của phương án tổng hợp sớm. C01/VND có hai dòng, C05/USD có hai dòng; các nhóm khác mỗi nhóm một dòng.

**Đầu ra:** Nêu số dòng báo cáo, số dòng nguồn, số khách hàng; tính tỷ số trung bình dòng VND/USD và trung bình không trọng số của các trung bình khách hàng. Đề xuất cặp trạng thái trung gian đủ để tính lại trung bình dòng theo đúng hợp đồng này.

### Bài 6. Một lỗi không đổi count và tiền

**Đầu vào:** Ca K thay document của F04 thành ZZ0000 nhưng giữ nguyên amount=0. Ca R độc lập chuyển bucket F10 từ SOUTH sang NORTH.

**Đầu ra:** Những cổng nào vẫn có thể xanh; cổng nào buộc thất bại; số nhóm và chênh lệch vùng trong R. Viết kết luận ngắn, không tuyên bố đã kiểm SAP runtime.

<details>
<summary>Đáp án gợi ý cho sáu bài thực hành</summary>

**Bài 1.** Nhóm A chốt 10 fact trong phạm vi, dùng ACTIVE để chọn đối tác rồi Left Join; VND1100000/USD17000, F03/F08/F09 được giữ dưới NO_ACTIVE_MASTER. Nhóm B chốt điều kiện chỉ lấy fact có master ACTIVE, có thể dùng Inner với lát ACTIVE hoặc filter ACTIVE sau phép ghép phù hợp; còn 7 fact, VND750000/USD12000. Hai phương án có mục tiêu khác nhau, không tương đương cho cùng hợp đồng bảo toàn.

**Bài 2.** Còn 8 dòng; thiếu F03/F08; VND800000/USD12000. F03/F08 đã match bản INACTIVE nên không có dòng status null được cứu. F09 không match nên có dòng null-extended, thỏa nhánh IS NULL. Lọc master ACTIVE trước Left Join hoặc đưa ACTIVE vào ON, giữ quality; không tự đổi status của C02/C06.

**Bài 3.** Phương án đủ khóa: 10 fact → 8 nhóm → 8 dòng join → 6 nhóm báo cáo, SourceRows10, VND1100000/USD17000. Nó tương đương về báo cáo cộng được đã chốt, không tự cung cấp bảng 10 khóa nguồn để drill. Phương án coarse: 2 nhóm → 10 dòng join, SourceRows50, VND5500000/USD85000; báo cáo sau nhóm theo bucket có 8 nhóm vì NORTH, SOUTH, MISSING_REGION, EXPORT đều nhận cả hai currency. Không lấy count10 làm bằng chứng grain đúng.

**Bài 4.** C17/VND: Having giữ NORTH500000; WHERE trên dòng chỉ giữ F01, nhóm NORTH600000. Z: tổng bằng0 nên Having tổng dương không có dòng; lọc từng dòng dương giữ Z01, tổng200000. Hai chỉ tiêu khác nhau, không phải hai cách tối ưu tương đương.

**Bài 5.** Báo cáo6 nhóm, nguồn10 dòng, khách hàng8. Trung bình dòng VND=1100000/7; trung bình sáu trung bình VND=850000/6. USD tương ứng17000/3 và11000/2=5500. Mang tổng amount cùng count đóng góp theo đúng null/eligibility policy, rồi SUM mỗi phần và chia cuối. Không coi count8 nhóm là denominator10 dòng.

**Bài 6.** K vẫn có10 dòng và các tổng theo nhóm/currency không đổi, nhưng khóa F04 thiếu và khóa ZZ0000 thừa; đối chiếu chi tiết thất bại. R giữ10 dòng và grand total VND1100000/USD17000, nhưng NORTH550000 thay vì500000, SOUTH mất50000; còn5 nhóm thay vì6. Kết luận HOLD cho tính đúng dữ liệu của biến thể, oracle phát hiện lệch; SAP runtime chưa thực hiện.

</details>

## Câu hỏi tự kiểm tra

Trước khi đồng ý một bản refactor, người thiết kế cần trả lời được các điểm sau bằng dữ liệu và lập luận:

1. Điều kiện lọc đang chọn fact, chọn đối tác hay chọn nhóm? Nó tham chiếu cột của bên nào, có xét NULL không?
2. Sau bước aggregation, còn tất cả cột cần cho join, filter, quyền và tính measure tiếp theo không? Nếu mất, thông tin có thể khôi phục thật sự hay chỉ đang chọn một đại diện?
3. Một dòng ở mỗi tầng là chứng từ, nhóm khách hàng hay dòng báo cáo? Count đang đếm thực thể gì?
4. Lát master có duy nhất và cùng ảnh với fact không? Quan hệ nhiều bản do ngôn ngữ, thời gian hay role đã được đưa vào khóa/predicate chưa?
5. Tổng theo currency có giữ nguyên dấu và đơn vị? Nếu tổng đúng mà bucket hoặc khóa sai, phép kiểm nào phát hiện?
6. SUM, count, distinct count, AVG, ratio và rounding có hợp đồng chia–gộp tương thích không? Có đang làm tròn giữa chừng rồi tổng lại không?
7. Nhãn PASS áp cho fixture, design review, SQL validation hay runtime? Đủ bằng chứng ở tầng nào, còn thiếu ở tầng nào?

Một câu trả lời tốt không cần hứa phép đổi luôn đúng. Nó cần chỉ rõ điều kiện, ví dụ phản chứng khi điều kiện bị phá, phạm vi đã thử và điểm phải dừng khi không đủ bằng chứng. Trong phân tích dữ liệu SAP, khả năng giữ lại một dòng chưa làm giàu được và giải thích giới hạn của nó thường quan trọng hơn việc làm cho mọi ô chất lượng trông sạch.

<details>
<summary>Đáp án gợi ý cho bảy câu hỏi tự kiểm tra</summary>

**Câu 1.** Điều kiện trên fact chọn chứng từ, trên nhánh master hoặc ON chọn đối tác, còn Having xét nhóm sau tổng hợp. Với outer join, WHERE phía master có thể loại dòng null-extended; phải xét riêng trường hợp không match và match bản không đạt điều kiện, như C07 khác C02/C06.

**Câu 2.** Cần giữ mọi cột còn quyết định join, phạm vi, quyền hoặc measure ở bước sau. Customer và currency không thể bị bỏ rồi khôi phục bằng MIN; mã đại diện không chứng minh cả nhóm cùng vùng. Nếu thời gian hiệu lực hoặc quyền phụ thuộc chi tiết đã mất, ngừng phép đổi hoặc giữ thêm thông tin đúng hợp đồng.

**Câu 3.** Mỗi tầng có grain riêng: C17 là10 dòng chứng từ, sau nhóm sớm là8 nhóm customer/currency và báo cáo là6 nhóm company/bucket/currency. SourceRows được SUM lại bằng10; đếm dòng ở tầng8 hoặc6 không khôi phục số chứng từ. Khóa và đơn vị đếm phải được ghi cạnh số đo.

**Câu 4.** Phải kiểm uniqueness của đúng lát master theo đủ namespace và cùng manifest, không suy từ cardinality khai báo. Nhiều ngôn ngữ, thời điểm hoặc role có thể tạo nhiều bản hợp lệ cho cùng mã ngắn; cần thêm predicate/khóa tương ứng và kiểm overlap trước khi nhận rằng một nhóm chỉ có một đối tác.

**Câu 5.** Cần giữ signedMinor và currency theo hợp đồng, so khóa/payload ở chi tiết và group key/measure ở báo cáo. Dòng0 có thể mất mà tiền không đổi; đổi vùng F10 hoặc B2 không đổi grand total nhưng làm sai báo cáo. Vì vậy phải có nhiều cổng chứ không chỉ tổng tiền.

**Câu 6.** SUM của các phần có thể gộp nếu không trùng/mất đóng góp; AVG cần numerator và denominator đúng eligibility/NULL policy. Distinct count cần kiểm phần giao của tập, không cộng tùy ý các số đếm; ratio phải giữ các thành phần phù hợp. Làm tròn ở giữa có thể làm đổi kết quả, nên phải chốt chính sách và kiểm riêng thay vì suy từ SUM.

**Câu 7.** PASS của oracle chỉ xác nhận hằng số và quy tắc của fixture, không xác nhận HANA parser, optimizer, quyền consumer hay tốc độ. Biên bản phải nêu rõ tầng nào đã kiểm và runtime NOT EXECUTED; cổng thiếu dữ liệu/cùng mốc/quyền thì UNKNOWN hoặc HOLD, không tự bịa bằng chứng triển khai.

</details>

## Checklist nghiệm thu

- [ ] Hai sản phẩm chi tiết và báo cáo có grain/khóa/measure riêng; không dùng tương đương báo cáo để nhận đã giữ drill từng chứng từ.
- [ ] Manifest, snapshot master, phạm vi nguồn và audience được chốt cùng lần đối chiếu; chưa có bằng chứng ghi UNKNOWN.
- [ ] Fact lọc đúng VN10/tháng11, còn10 trong12 dòng; đủ bảy thành phần khóa, mã giữ dạng chuỗi và số0 đầu.
- [ ] ACTIVE được đặt ở đúng lớp chọn đối tác khi cần giữ fact; đã thử cả master INACTIVE và không có master.
- [ ] Mapping đủ system/client/company/customer; lát master duy nhất, không lấy cardinality hoặc DISTINCT để che fan-out.
- [ ] Quality phân biệt NO_ACTIVE_MASTER với MISSING_REGION bằng matched key, không suy từ riêng region NULL.
- [ ] Chi tiết so đủ khóa/payload/multiplicity và dòng0; các tổng VND1100000/USD17000 minor được kiểm riêng.
- [ ] Báo cáo có sáu group key đúng, SUM(SourceRows)=10; count nhóm, count fact và số khách hàng không bị trộn.
- [ ] Nhóm sớm giữ đủ cột cho join/filter/quyền và currency; tám nhóm trung gian chỉ được dùng trong điều kiện cộng được đã chứng minh.
- [ ] Predicate dòng và Having được kiểm riêng; AVG mang tổng/count hợp lệ, không lấy trung bình không trọng số hoặc làm tròn sớm.
- [ ] Các phản ví dụ A/A2/B/B2, đổi khóa0 và sai bucket được thử độc lập; HOLD không bị sửa bằng đổi chuẩn hay chọn master tùy ý.
- [ ] Biên bản tách PASS logic, HOLD chất lượng và runtime chưa kiểm; không lộ dữ liệu thật, đổi quyền, deploy hoặc phát tải để hoàn tất bài.

## Tài liệu tham khảo

Nguồn chính thức được mở và đối chiếu ngày **17/12/2026**. Khi áp dụng thật, kiểm lại phiên bản, loại space, object và quyền được giao. Fixture C17, các bucket chất lượng, oracle và số liệu đều là thiết kế học tập của bài.

1. [SAP Datasphere — Filter Data in a Graphical View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/filter-data-in-a-graphical-view-6f6fa18.md): Filter node và biểu thức.
2. [SAP Datasphere — Create a Join in a Graphical View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/create-a-join-in-a-graphical-view-947d6d8.md): Join Type, mapping và cardinality.
3. [SAP Datasphere — Aggregate Data in a Graphical View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/aggregate-data-in-a-graphical-view-7733250.md): group columns, phép tổng hợp và Having.
4. [SAP Datasphere — Creating an SQL View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/creating-an-sql-view-81920e4.md): cách biểu đạt truy vấn đọc bằng SQL view.
5. [SAP Datasphere — Viewing Object Data](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/viewing-object-data-b338e4a.md): đầu ra node, SQL preview và giới hạn quan sát.
6. [SAP Datasphere — Saving and Deploying Objects](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/saving-and-deploying-objects-7c0b560.md): tách design-time và runtime.
