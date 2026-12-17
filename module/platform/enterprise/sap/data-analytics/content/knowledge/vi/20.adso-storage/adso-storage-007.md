# Kiểm tra bản ghi mới, cập nhật và xóa sau nạp

> **Trọng tâm bài học:** Kiểm chứng bản ghi mới, cập nhật và xóa sau nạp bằng khóa đầy đủ, payload và điểm cắt được định nghĩa rõ. **Nguyên tắc cốt lõi:** Tách sự kiện đã nhận khỏi trạng thái hiện tại và phép so hai snapshot; tổng đúng không thay thế bằng chứng đúng từng dòng, còn thiếu dữ liệu không tự trở thành bằng chứng xóa.

## Mục tiêu học tập

- Phân biệt K nghiệp vụ, phiên bản, sự kiện và lần giao nhận bằng các va chạm cụ thể trong fixture.
- Tính trạng thái tại cut103, cut107, cut109 cùng tổng riêng VND và USD-cent.
- Phân loại mới, mất, đổi payload và không đổi giữa hai snapshot, tách khỏi số sự kiện AFTER/DELETE.
- Kiểm chứng từng đóng góp loại/thêm, chuyển costCenter, dòng zero, tái tạo và no-op phiên bản.
- Phát hiện replay xung đột, sai bù trừ, thay khóa và suy xóa từ FULL thiếu partition.
- Lập hồ sơ nghiệm thu có tiêu chí PASS, FAIL, HOLD và nêu rõ quyền, tính đầy đủ nguồn cùng runtime SAP chưa kiểm.

Một request tải thành công không trả lời đủ ba câu hỏi: dòng nghiệp vụ nào mới xuất hiện, dòng cũ nào đã đổi, và dòng nào thực sự bị xóa. Hai lần đọc có cùng số dòng và tổng tiền vẫn có thể chứa tập chứng từ khác nhau. Ngược lại, nhiều lần nhận cùng một sự kiện có thể làm số dòng kỹ thuật tăng trong khi trạng thái nghiệp vụ không đổi.

Bài này thuộc chương **Lưu dữ liệu bằng aDSO** của module **SAP Data Analytics**. Đích đến là một gói kiểm chứng từ dòng chứng từ đến trạng thái hiện tại và các nhóm báo cáo. Gói đó phải giải thích được từng thay đổi bằng khóa đầy đủ, payload, điểm cắt dữ liệu và hợp đồng ảnh nguồn; không chỉ đưa một ảnh chụp có tổng tiền khớp.

**Phạm vi thực hành:** tất cả hệ nguồn, client, chứng từ, sự kiện và mã request dưới đây là giả lập. JavaScript chỉ tính toán trong bộ nhớ; không kết nối SAP, không gọi API, không thực hiện truy vấn, DTP, activation, cấu hình, xóa hay triển khai. Các ký hiệu AFTER, DELETE, seq và rev là hợp đồng riêng của lab, không phải khẳng định rằng mọi DataSource SAP phát ra đúng envelope này.

## 1. Chọn đúng đối tượng để so sánh

### 1.1. “Mới” so với mốc nào?

Cần ghi cả mốc trước và sau. Một khóa không có ở baseline nhưng có ở trạng thái cuối là mới đối với phép so sánh đó. Nó vẫn có thể từng tồn tại ở một lịch sử xa hơn. Một khóa có mặt ở cả hai mốc có thể đã bị xóa rồi tái tạo ở giữa; nếu chỉ đọc hai snapshot thì không thấy đầy đủ chuỗi sự kiện.

Bốn danh tính không được nhập làm một:

| Danh tính | Trả lời câu hỏi | Ví dụ trong lab | Không dùng thay cho |
|---|---|---|---|
| Khóa nghiệp vụ K | Đây là dòng chứng từ nào? | nguồn/client/công ty/năm/ledger/chứng từ/item | Event ID hoặc số lần nhận |
| Phiên bản rev | Đây là phiên bản nào của K theo hợp đồng lab? | A rev1 → rev2 → rev3 | Thời điểm request đến |
| Event ID | Đây là lần thay đổi nguồn nào? | e101 | Danh tính dòng hiện tại |
| Lần nhận | Sự kiện được giao bao nhiêu lần? | e101 được giao hai lần | Số nghiệp vụ phát sinh |

Một sự kiện mới có cùng payload với bản hiện tại không tự trở thành replay. Một event ID cũ với payload khác cũng không được coi là cập nhật bình thường. Trường hợp đầu cần giữ bằng chứng phiên bản theo hợp đồng; trường hợp sau là xung đột phải từ chối.

### 1.2. Đọc trạng thái đúng tầng

Trong ví dụ Standard aDSO được SAP mô tả, dữ liệu đi vào inbound trước; sau activation, active data giữ trạng thái phục vụ báo cáo và change log ghi thay đổi theo cấu hình. Vì vậy, so số nhận vào request với số dòng báo cáo mà không ghi mốc activation là so hai đối tượng khác nhau. Hành vi cập nhật key figure còn phụ thuộc Overwrite, Add hay Not Update, không thể suy từ tên trường Amount. [SAP Learning: Using the Standard DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-the-standard-datastore-object_bfe43684-098b-40fb-ac6f-f9c537d337b1)

Trong bài, từ “trạng thái sau nạp” chỉ trạng thái logic đã áp dụng hợp đồng lab. Nó không phải bằng chứng rằng một request thật đã activation. Hồ sơ triển khai thật cần nêu biến thể aDSO, cài đặt liên quan và bằng chứng của đúng mốc đang kiểm tra.

Không dùng tên hoặc hậu tố bảng sinh tự động như một cam kết tích hợp. SAP phân biệt các vùng lưu và giao diện đọc được hỗ trợ; truy cập trực tiếp ba bảng lưu aDSO không phải giao diện được SAP hỗ trợ trong tài liệu được dẫn. Bài chỉ dùng các mảng giả lập và các artifact đọc được cấp hợp lệ. [SAP Learning: Use Different Types of DataStore Objects (advanced)](https://learning.sap.com/courses/implementing-modeling-scenarios-in-sap-bw-4hana/use-different-types-of-datastore-objects-advanced_b1e85c00-78c4-482a-b199-d8a5fd350803)

### 1.3. Ba lớp kết quả cần báo cáo riêng

1. **Đã nhận:** số delivery, số sự kiện phân biệt, xung đột hoặc replay.
2. **Đã áp dụng:** trạng thái theo K, phiên bản cuối, xóa/tái tạo và đóng góp thay đổi.
3. **Đã đối chiếu:** tập K, payload, nhóm báo cáo và tổng riêng từng đơn vị tại cùng cut.

Một lớp PASS không bao hàm lớp tiếp theo. Đặc biệt, không biến “không thấy lỗi tải” thành “không có chứng từ thiếu”, cũng không biến oracle ngoại tuyến PASS thành chấp thuận vận hành SAP.

Sơ đồ sau mô tả việc kiểm **artifact giả lập**, không phải các thao tác chạy trên SAP:

```mermaid
flowchart TD
  A["Contract R007-v1 và baseline100"] --> B{"Loại bằng chứng nguồn?"}
  B -->|Delta| C["Event manifest 101-109 và 11 deliveries"]
  C --> D["Kiểm K, schema, thứ tự, rev và replay"]
  D -->|Hợp lệ| E["Current109 và ledger logic 14 đóng góp"]
  D -->|Xung đột| F["FAIL contract; giữ input và hai envelope"]
  B -->|FULL độc lập| G["Đối chiếu scope, cut và partition manifest"]
  G -->|Thiếu hoặc khác scope| H["HOLD completeness; không suy delete"]
  G -->|Đủ nhất quán| I["Snapshot FULL đủ điều kiện so K"]
  E --> J["So K, occurrence, payload và nhóm độc lập"]
  I --> J
  J -->|Có sai khác| K["FAIL đối chiếu; lưu expected và actual"]
  J -->|Khớp trong lab| L["PASS logic; SAP runtime chưa kiểm"]
```

Hai nhánh delta và FULL không trộn dữ liệu với nhau. Chúng chỉ gặp nhau ở nguyên tắc kiểm bằng chứng trước khi kết luận; trong nhánh delta, G/H không có sự kiện vẫn còn, còn nhánh FULL cần bằng chứng đủ phạm vi trước khi dùng sự vắng mặt của B.

## 2. Lập hợp đồng trước khi phân loại thay đổi

### 2.1. Hợp đồng R007-v1

| Thành phần | Quy ước lab | Nếu chưa có bằng chứng tương đương ở hệ thật |
|---|---|---|
| Grain | Một trạng thái hiện tại của một dòng chứng từ | Giữ CHƯA XÁC MINH grain; chưa chốt phép đếm |
| K | [source, client, company, fiscalYear, ledger, document, item] | Không bỏ namespace chỉ vì dữ liệu mẫu chưa va chạm |
| Payload | currency, amountMinor, costCenter | Không lấy tổng thay cho đối chiếu thuộc tính |
| AFTER | Ảnh đầy đủ thay thế payload hiện tại, không cộng vào ảnh cũ | Xác minh mode nguồn và mapping cập nhật |
| DELETE | Xóa K hiện tại; không chứa amount hoặc payload giả bằng không | Xác minh delete được nguồn cung cấp và đích diễn giải đúng |
| seq | Số toàn cục liên tục 101–109 trong batch lab | Không giả định mọi provider có dãy số như vậy |
| rev | K mới bắt đầu 1; thay đổi tiếp theo tăng đúng 1 kể cả sau xóa | Không dùng giờ nhận để đoán ảnh mới hơn |
| Replay | Cùng event ID và chữ ký envelope; không đổi trạng thái | Tách retry giao nhận khỏi nghiệp vụ mới |
| Xung đột | Cùng event ID nhưng envelope khác; hoặc rev sai | Từ chối, không chọn bản đến cuối |
| Tiền | Chuỗi số nguyên có dấu theo đơn vị nhỏ nhất đã chốt; currency không đổi khi cập nhật K đang hiện hữu | Xác minh kiểu, scale và overflow vật lý riêng |

Các mã nguồn S4A/S4B và client 100/200 chỉ là namespace tổng hợp. Không có hostname, thông tin xác thực hay đối tượng SAP thật trong fixture.

**Giả định về tính đầy đủ:** baseline và danh sách e101–e109 là bộ dữ liệu được đề bài cấp đầy đủ. Điều đó giúp kiểm logic. Nó không chứng minh rằng một extractor thật đã phát đủ mọi thay đổi hoặc rằng một cửa sổ delta còn khả dụng.

### 2.2. Ảnh sau không phải lượng tăng thêm

Nếu A từ 100000 thành 120000 VND thì AFTER mang 120000. Kết quả hiện tại là 120000, không phải 220000. Lượng thay đổi để hòa giải tổng là +20000, được tính từ ảnh cũ và mới.

SAP phân biệt after image với additive image và yêu cầu cách cập nhật đích phù hợp; tài liệu cũng nêu giới hạn xử lý delete image giữa các loại aDSO. Không dùng thành công của thuật toán AFTER trong lab để suy rằng Data Mart hoặc mọi luồng nguồn có thể xử lý DELETE cùng cách. [SAP Learning: Identifying Delta Process Properties](https://learning.sap.com/courses/implementing-data-provisioning-in-sap-bw-4hana/identifying-delta-process-properties)

Có hai dấu khác nhau:

- **Dấu nghiệp vụ:** một khoản -20000 vẫn là một dòng có giá trị âm.
- **Dấu đóng góp:** loại dòng -20000 khỏi trạng thái nghĩa là đóng góp +20000 vào phép hòa giải.

Không áp quy tắc “xóa luôn làm tổng giảm”. Xóa khoản âm có thể làm tổng tăng.

### 2.3. Thay khóa khác với sửa thuộc tính

Trong R007-v1, costCenter không thuộc K. B từ CC_A sang CC_C vẫn là một K, nhưng nhóm báo cáo đổi. Nếu mô hình thật đặt costCenter trong khóa thì đó là hợp đồng khác; một phép overwrite theo khóa cũ không đủ diễn đạt ý nghĩa mong muốn.

Bài không tự hỗ trợ đổi K tại chỗ. Nếu nghiệp vụ thay một thành phần K, cần hợp đồng rõ về việc loại K cũ và thêm K mới, hay về một định danh bất biến khác. Không âm thầm gộp hai K vì document giống nhau.

## 3. Bộ dữ liệu có thể tự tính trước khi chạy

### 3.1. Từ điển khóa đầy đủ

Thứ tự bảy thành phần của K là cố định. Mã client và item giữ dạng chuỗi, kể cả số không đầu.

| Ref | source | client | company | fiscalYear | ledger | document | item |
|---|---|---|---|---|---|---|---|
| A | S4A | 100 | 1000 | 2026 | 0L | 9001 | 001 |
| B | S4A | 100 | 1000 | 2026 | 0L | 9001 | 002 |
| C | S4A | 100 | 1000 | 2026 | 0L | 9002 | 001 |
| D | S4A | 100 | 1000 | 2026 | 0L | 9003 | 001 |
| E | S4A | 100 | 1000 | 2026 | 0L | 9004 | 001 |
| F | S4A | 100 | 2000 | 2026 | 0L | 9001 | 001 |
| G | S4B | 100 | 1000 | 2026 | 0L | 9001 | 001 |
| H | S4A | 200 | 1000 | 2026 | 0L | 9001 | 001 |
| I | S4A | 100 | 1000 | 2026 | 0L | 9005 | 001 |

A/F/G/H chỉ khác một phần namespace nhưng là bốn dòng độc lập. A và B khác item. Dòng G không được coi là replay của A dù phần chứng từ giống nhau.

### 3.2. Baseline tại cut100

VND dùng đồng trong lab; USD dùng cent. Số 10000 của E có nghĩa 100,00 USD. Không cộng VND-minor và USD-minor thành một tổng.

| Ref | rev | currency | amountMinor | costCenter |
|---|---:|---|---:|---|
| A | 1 | VND | 100000 | CC_A |
| B | 1 | VND | 50000 | CC_A |
| C | 1 | VND | -20000 | CC_B |
| D | 1 | VND | 0 | CC_A |
| E | 1 | USD | 10000 | CC_US |
| F | 1 | VND | 30000 | CC_B |
| G | 1 | VND | 40000 | CC_A |
| H | 1 | USD | -2000 | CC_US |

Có 8 K. VND = 100000 + 50000 - 20000 + 0 + 30000 + 40000 = **200000**; USD = 10000 - 2000 = **8000 cent**.

D tồn tại dù amount bằng không. H có cùng document/item với A nhưng khác client và tiền tệ. Không dùng document/item đơn lẻ để gộp hoặc chống trùng.

### 3.3. Chín sự kiện nguồn phân biệt

DELETE không có payload. Dấu “—” trong bảng là không có trường đó, không phải NULL hoặc số không.

| Event | seq | kind | Ref | rev mới | currency | amountMinor | costCenter |
|---|---:|---|---|---:|---|---:|---|
| e101 | 101 | AFTER | A | 2 | VND | 120000 | CC_A |
| e102 | 102 | AFTER | I | 1 | VND | 25000 | CC_B |
| e103 | 103 | DELETE | C | 2 | — | — | — |
| e104 | 104 | AFTER | B | 2 | VND | 50000 | CC_C |
| e105 | 105 | AFTER | E | 2 | USD | 8000 | CC_US |
| e106 | 106 | AFTER | D | 2 | VND | 10000 | CC_A |
| e107 | 107 | DELETE | F | 2 | — | — | — |
| e108 | 108 | AFTER | C | 3 | VND | 0 | CC_B |
| e109 | 109 | AFTER | A | 3 | VND | 120000 | CC_A |

Lần giao nhận có thứ tự:

`e101, e102, e101, e103, e104, e105, e106, e107, e103, e108, e109`.

Đây là 11 deliveries nhưng chỉ 9 event ID phân biệt. Hai delivery nhận lại là e101 và e103. e109 có payload nghiệp vụ bằng A rev2 nhưng event ID và rev mới; nó không phải replay.

### 3.4. Bài toán trước khi xem kết quả

Hãy tự tính:

1. Sau e103, còn bao nhiêu K và tổng VND có tăng vì xóa C hay không?
2. e104 thay đổi những nhóm nào trong khi tổng tiền không đổi?
3. Sau e107, F còn bao nhiêu dấu vết cần giữ để chống ảnh cũ?
4. C ở cuối là absent hay là một dòng zero? Hai trường hợp khác nhau thế nào?
5. Có thể dùng 8 dòng cuối để suy ra trong batch không hề có tạo hoặc xóa không?

Không đọc “mới/cập nhật/xóa” từ dấu tiền. Phải dựa vào K trước và sau sự kiện hoặc hai cut được chỉ rõ.

## 4. Đáp án độc lập theo từng khóa và từng mốc

### 4.1. Snapshot cuối cut109

| Ref | rev | currency | amountMinor | costCenter |
|---|---:|---|---:|---|
| A | 3 | VND | 120000 | CC_A |
| B | 2 | VND | 50000 | CC_C |
| C | 3 | VND | 0 | CC_B |
| D | 2 | VND | 10000 | CC_A |
| E | 2 | USD | 8000 | CC_US |
| G | 1 | VND | 40000 | CC_A |
| H | 1 | USD | -2000 | CC_US |
| I | 1 | VND | 25000 | CC_B |

F không có dòng hiện tại. Bản ghi phiên bản cuối của F vẫn là rev2 trong mô hình lab để ngăn một ảnh rev1 quay lại. C đã được tái tạo ở rev3 với số không; không bỏ nó khỏi snapshot.

| Cut | K hiện tại | VND minor | USD cent |
|---|---:|---:|---:|
| 100 | 8 | 200000 | 8000 |
| 103 | 8 | 265000 | 8000 |
| 107 | 7 | 245000 | 6000 |
| 109 | 8 | 245000 | 6000 |

Tại cut103: +20000 do A, +25000 do I, +20000 do xóa C âm; VND thành 265000. Sau đó e106 thêm 10000 và e107 loại 30000, còn245000. USD giảm 2000 tại e105.

e108 thêm dòng C zero nên count tăng từ 7 lên 8 nhưng tổng giữ nguyên. e109 chỉ đổi rev nên count và payload hiện tại không đổi. Đây là hai minh họa khác nhau cho việc “tổng không đổi” không đồng nghĩa “không có thay đổi”.

### 4.2. Phân loại giữa cut100 và cut109

Đây là phép so hai snapshot, **không phải** đếm sự kiện trong batch.

| Phân loại snapshot | Ref | Số K |
|---|---|---:|
| Chỉ có ở sau | I | 1 |
| Chỉ có ở trước | F | 1 |
| Chung K, payload khác | A, B, C, D, E | 5 |
| Chung K, payload không đổi | G, H | 2 |

Phép cân bằng số K: 8 trước +1 mới -1 mất =8 sau. Năm K cập nhật không làm thay đổi số K. C thuộc nhóm “chung K, payload khác” dù giữa hai cut nó đã trải qua DELETE và AFTER tái tạo.

Nếu đếm sự kiện thì có 2 AFTER vào K đang vắng (I, C), 5 AFTER vào K đang có (A, B, E, D, A), 2 DELETE. Trong 5 AFTER vào K đang có, e109 là no-op về payload. Hai cách đếm trả lời hai câu hỏi khác nhau và đều phải ghi rõ định nghĩa.

### 4.3. Nhóm báo cáo

Grain của nhóm ở đây là [company, currency, costCenter]. Nó cố ý cộng các nguồn/client trong phạm vi được đề bài cấp; chi tiết vẫn giữ K đầy đủ để drill-back. Không lấy quyền thấy nhóm làm quyền xem mọi dòng góp vào nhóm ở một hệ thống thật.

| Cut | company | currency | costCenter | count | sumMinor |
|---|---|---|---|---:|---:|
| 100 | 1000 | VND | CC_A | 4 | 190000 |
| 100 | 1000 | VND | CC_B | 1 | -20000 |
| 100 | 1000 | USD | CC_US | 2 | 8000 |
| 100 | 2000 | VND | CC_B | 1 | 30000 |
| 109 | 1000 | VND | CC_A | 3 | 170000 |
| 109 | 1000 | VND | CC_B | 2 | 25000 |
| 109 | 1000 | VND | CC_C | 1 | 50000 |
| 109 | 1000 | USD | CC_US | 2 | 6000 |

e104 loại B khỏi CC_A và thêm vào CC_C. Nếu chỉ so tổng theo currency thì lỗi không đổi costCenter sẽ lọt. Nếu chỉ so SUM mà không so count, bỏ C zero cũng lọt.

## 5. Hòa giải thay đổi bằng một manifest đóng góp

Manifest sau là **ledger logic của lab**, không khẳng định số dòng change log SAP luôn bằng số dòng trong bảng này. R007-v1 cố ý ghi cả loại/thêm khi payload không đổi để kiểm nguồn gốc từng sự kiện. Một runtime hoặc kịch bản snapshot SAP có thể tối ưu và không tạo cặp cho dòng không đổi.

| Event | side | Ref | sourceRev | currency | deltaMinor | costCenter |
|---|---|---|---:|---|---:|---|
| e101 | REMOVE | A | 1 | VND | -100000 | CC_A |
| e101 | ADD | A | 2 | VND | 120000 | CC_A |
| e102 | ADD | I | 1 | VND | 25000 | CC_B |
| e103 | REMOVE | C | 1 | VND | 20000 | CC_B |
| e104 | REMOVE | B | 1 | VND | -50000 | CC_A |
| e104 | ADD | B | 2 | VND | 50000 | CC_C |
| e105 | REMOVE | E | 1 | USD | -10000 | CC_US |
| e105 | ADD | E | 2 | USD | 8000 | CC_US |
| e106 | REMOVE | D | 1 | VND | 0 | CC_A |
| e106 | ADD | D | 2 | VND | 10000 | CC_A |
| e107 | REMOVE | F | 1 | VND | -30000 | CC_B |
| e108 | ADD | C | 3 | VND | 0 | CC_B |
| e109 | REMOVE | A | 2 | VND | -120000 | CC_A |
| e109 | ADD | A | 3 | VND | 120000 | CC_A |

Có 14 đóng góp, không phải 14 dòng nghiệp vụ cuối. VND net +45000, USD net -2000 cent. Baseline cộng đóng góp phải bằng snapshot cuối **cả theo từng nhóm**, không chỉ theo currency.

Trong ví dụ cập nhật Standard aDSO của SAP, activation phân biệt khóa đã tồn tại, áp quy tắc overwrite và tạo bằng chứng before/after tương ứng. Đây là cơ sở để hỏi đúng về ảnh cũ và ảnh mới; không phải căn cứ gán nguyên các ký hiệu ledger của bài vào mọi bảng SAP. [SAP Learning: Updating Transactional Data in a Standard DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/updating-transactional-data-in-a-standard-datastore-object_dfc01b66-d50d-4c7c-806f-bf5832213497)

Nếu người nhận chỉ giữ +50000 ở CC_C mà bỏ -50000 ở CC_A của e104 thì tổng VND bị tăng giả. Nếu giữ số tiền âm nhưng dùng costCenter mới cho cả phần loại, tổng currency có thể đúng mà phân bổ vẫn sai. Manifest phải mang thuộc tính của đúng phiên bản mà nó loại hoặc thêm.

## 6. Oracle tự chứa, chỉ chạy trong bộ nhớ

Mã dưới đây dùng Node.js và module assert có sẵn. Nó không đọc/ghi file, không dùng mạng, không gọi SAP. Có thể đọc mã và tính bảng bằng tay mà không cần thực thi.

Kiểu amountMinor là chuỗi số nguyên để BigInt kiểm phép toán chính xác. rev/seq là số nguyên an toàn trong miền lab. Các guard dưới đây phục vụ schema nhỏ của bài, không phải bộ xác thực mọi kiểu dữ liệu SAP.

```javascript
"use strict";
const assert = require("node:assert/strict");
let checks = 0;
const test = (condition, label) => {
  checks++;
  assert.ok(condition, label);
};
const eq = (actual, expected, label) => {
  checks++;
  assert.deepEqual(actual, expected, label);
};
const fail = code => { throw new Error(code); };
const clone = value => structuredClone(value);
const canon = value => JSON.stringify(value);
const own = (o, k) => Object.prototype.hasOwnProperty.call(o, k);
const objectFields = (o, fields) =>
  o !== null && typeof o === "object" && !Array.isArray(o) &&
  canon(Object.keys(o).sort()) === canon([...fields].sort());
const K = {
  A:["S4A","100","1000","2026","0L","9001","001"],
  B:["S4A","100","1000","2026","0L","9001","002"],
  C:["S4A","100","1000","2026","0L","9002","001"],
  D:["S4A","100","1000","2026","0L","9003","001"],
  E:["S4A","100","1000","2026","0L","9004","001"],
  F:["S4A","100","2000","2026","0L","9001","001"],
  G:["S4B","100","1000","2026","0L","9001","001"],
  H:["S4A","200","1000","2026","0L","9001","001"],
  I:["S4A","100","1000","2026","0L","9005","001"]
};
const keyId = key => canon(key);
function validKey(k) {
  const patterns = [
    /^S4[AB]$/, /^(100|200)$/, /^(1000|2000)$/,
    /^2026$/, /^0L$/, /^[0-9]{4}$/, /^[0-9]{3}$/
  ];
  return Array.isArray(k) && k.length === 7 &&
    patterns.every((re,i) => own(k,i) &&
      typeof k[i] === "string" && re.test(k[i]));
}
function validPayload(p) {
  return objectFields(p,["currency","amountMinor","costCenter"]) &&
    typeof p.currency === "string" &&
    ["VND","USD"].includes(p.currency) &&
    typeof p.amountMinor === "string" &&
    /^-?(0|[1-9][0-9]*)$/.test(p.amountMinor) &&
    p.amountMinor !== "-0" &&
    BigInt(p.amountMinor) >= -1000000000000000n &&
    BigInt(p.amountMinor) <= 1000000000000000n &&
    typeof p.costCenter === "string" &&
    ["CC_A","CC_B","CC_C","CC_US"].includes(p.costCenter);
}
const row = (ref,rev,currency,amountMinor,costCenter) => ({
  key:clone(K[ref]), rev, payload:{currency,amountMinor,costCenter}
});
function validateRow(r) {
  if (!objectFields(r,["key","rev","payload"]) || !validKey(r.key))
    fail("ROW_KEY");
  if (!Number.isSafeInteger(r.rev) || r.rev < 1 ||
      !validPayload(r.payload)) fail("ROW_PAYLOAD");
}
const baseline = [
  row("A",1,"VND","100000","CC_A"),
  row("B",1,"VND","50000","CC_A"),
  row("C",1,"VND","-20000","CC_B"),
  row("D",1,"VND","0","CC_A"),
  row("E",1,"USD","10000","CC_US"),
  row("F",1,"VND","30000","CC_B"),
  row("G",1,"VND","40000","CC_A"),
  row("H",1,"USD","-2000","CC_US")
];
const after = (id,seq,ref,rev,currency,amountMinor,costCenter) => ({
  id,seq,kind:"AFTER",rev,key:clone(K[ref]),
  payload:{currency,amountMinor,costCenter}
});
const del = (id,seq,ref,rev) =>
  ({id,seq,kind:"DELETE",rev,key:clone(K[ref])});
const events = [
  after("e101",101,"A",2,"VND","120000","CC_A"),
  after("e102",102,"I",1,"VND","25000","CC_B"),
  del("e103",103,"C",2),
  after("e104",104,"B",2,"VND","50000","CC_C"),
  after("e105",105,"E",2,"USD","8000","CC_US"),
  after("e106",106,"D",2,"VND","10000","CC_A"),
  del("e107",107,"F",2),
  after("e108",108,"C",3,"VND","0","CC_B"),
  after("e109",109,"A",3,"VND","120000","CC_A")
];
const deliveries = [
  events[0],events[1],clone(events[0]),events[2],events[3],
  events[4],events[5],events[6],clone(events[2]),events[7],events[8]
];
function makeState(rows) {
  const state = {
    rows:new Map(), versions:new Map(), seen:new Map(),
    lastSeq:100, ledger:[], deliveries:0, applied:0, duplicate:0,
    inserted:0, updated:0, deleted:0, noOp:0
  };
  for (const input of rows) {
    validateRow(input);
    const r = clone(input), id = keyId(r.key);
    if (state.rows.has(id)) fail("BASELINE_DUPLICATE");
    state.rows.set(id,r);
    state.versions.set(id,r.rev);
  }
  return state;
}
function validateEvent(e) {
  if (e === null || typeof e !== "object" || Array.isArray(e))
    fail("EVENT_SHAPE");
  const fields = e.kind === "AFTER"
    ? ["id","seq","kind","rev","key","payload"]
    : ["id","seq","kind","rev","key"];
  if (!["AFTER","DELETE"].includes(e.kind) ||
      !objectFields(e,fields)) fail("EVENT_SHAPE");
  if (typeof e.id !== "string" || !/^e[0-9]+$/.test(e.id) ||
      !Number.isSafeInteger(e.seq) || e.seq < 101 ||
      !Number.isSafeInteger(e.rev) || e.rev < 1) fail("EVENT_ID");
  if (!validKey(e.key)) fail("KEY");
  if (e.kind === "AFTER" && !validPayload(e.payload))
    fail("PAYLOAD");
}
const payloadSig = p =>
  canon([p.currency,p.amountMinor,p.costCenter]);
const eventSig = e => canon([
  e.id,e.seq,e.kind,e.rev,e.key,
  e.kind === "AFTER"
    ? [e.payload.currency,e.payload.amountMinor,e.payload.costCenter]
    : null
]);
function appendContribution(s,e,side,r) {
  s.ledger.push({
    eventId:e.id,side,key:clone(r.key),sourceRev:r.rev,
    currency:r.payload.currency,
    deltaMinor:((side === "REMOVE" ? -1n : 1n) *
      BigInt(r.payload.amountMinor)).toString(),
    costCenter:r.payload.costCenter
  });
}
function applyBatch(input, batch) {
  const s = clone(input);
  for (const e of batch) {
    validateEvent(e);
    const signature = eventSig(e), id = keyId(e.key);
    s.deliveries++;
    if (s.seen.has(e.id)) {
      if (s.seen.get(e.id) !== signature) fail("EVENT_CONFLICT");
      s.duplicate++;
      continue;
    }
    if (e.seq !== s.lastSeq + 1) fail("SEQUENCE");
    const previousRev = s.versions.get(id) || 0;
    if (e.rev !== previousRev + 1) fail("REVISION");
    const old = s.rows.get(id);
    if (e.kind === "DELETE" && !old) fail("DELETE_ABSENT");
    if (old && e.kind === "AFTER" &&
        old.payload.currency !== e.payload.currency)
      fail("CURRENCY_CHANGE");
    if (old) appendContribution(s,e,"REMOVE",old);
    if (e.kind === "DELETE") {
      s.rows.delete(id);
      s.deleted++;
    } else {
      const next = {key:clone(e.key),rev:e.rev,payload:clone(e.payload)};
      appendContribution(s,e,"ADD",next);
      s.rows.set(id,next);
      if (!old) s.inserted++;
      else {
        s.updated++;
        if (payloadSig(old.payload) === payloadSig(next.payload)) s.noOp++;
      }
    }
    s.versions.set(id,e.rev);
    s.seen.set(e.id,signature);
    s.lastSeq = e.seq;
    s.applied++;
  }
  return s;
}
const sortRows = rows =>
  [...rows].sort((a,b) => keyId(a.key).localeCompare(keyId(b.key)));
const current = s => sortRows(s.rows.values());
const rowSig = r => canon([r.rev,r.payload.currency,
  r.payload.amountMinor,r.payload.costCenter]);
function diff(expected, actual) {
  const index = rows => {
    const map = new Map(), duplicates = [];
    for (const r of rows) {
      validateRow(r);
      const id = keyId(r.key);
      if (map.has(id)) duplicates.push(id);
      map.set(id,r);
    }
    return {map,duplicates:duplicates.sort()};
  };
  const e = index(expected), a = index(actual);
  if (e.duplicates.length) fail("EXPECTED_DUPLICATE");
  return {
    missing:[...e.map.keys()].filter(k => !a.map.has(k)).sort(),
    extra:[...a.map.keys()].filter(k => !e.map.has(k)).sort(),
    changed:[...e.map.keys()].filter(k => a.map.has(k) &&
      rowSig(e.map.get(k)) !== rowSig(a.map.get(k))).sort(),
    duplicates:a.duplicates
  };
}
const cleanDiff = d => Object.values(d).every(v => v.length === 0);
function totals(rows) {
  const out = {VND:0n,USD:0n};
  for (const r of rows) out[r.payload.currency] += BigInt(r.payload.amountMinor);
  return {count:rows.length,VND:out.VND.toString(),USD:out.USD.toString()};
}
function groups(rows) {
  const map = new Map();
  for (const r of rows) {
    const k = canon([r.key[2],r.payload.currency,r.payload.costCenter]);
    const g = map.get(k) || {key:k,count:0,sum:0n};
    g.count++; g.sum += BigInt(r.payload.amountMinor); map.set(k,g);
  }
  return [...map.values()].sort((a,b) => a.key.localeCompare(b.key))
    .map(g => [...JSON.parse(g.key),g.count,g.sum.toString()]);
}
const expectedFinal = [
  row("A",3,"VND","120000","CC_A"),
  row("B",2,"VND","50000","CC_C"),
  row("C",3,"VND","0","CC_B"),
  row("D",2,"VND","10000","CC_A"),
  row("E",2,"USD","8000","CC_US"),
  row("G",1,"VND","40000","CC_A"),
  row("H",1,"USD","-2000","CC_US"),
  row("I",1,"VND","25000","CC_B")
];
const expectedLedger = [
  ["e101","REMOVE","A",1,"VND","-100000","CC_A"],
  ["e101","ADD","A",2,"VND","120000","CC_A"],
  ["e102","ADD","I",1,"VND","25000","CC_B"],
  ["e103","REMOVE","C",1,"VND","20000","CC_B"],
  ["e104","REMOVE","B",1,"VND","-50000","CC_A"],
  ["e104","ADD","B",2,"VND","50000","CC_C"],
  ["e105","REMOVE","E",1,"USD","-10000","CC_US"],
  ["e105","ADD","E",2,"USD","8000","CC_US"],
  ["e106","REMOVE","D",1,"VND","0","CC_A"],
  ["e106","ADD","D",2,"VND","10000","CC_A"],
  ["e107","REMOVE","F",1,"VND","-30000","CC_B"],
  ["e108","ADD","C",3,"VND","0","CC_B"],
  ["e109","REMOVE","A",2,"VND","-120000","CC_A"],
  ["e109","ADD","A",3,"VND","120000","CC_A"]
].map(([eventId,side,ref,sourceRev,currency,deltaMinor,costCenter]) =>
  ({eventId,side,key:clone(K[ref]),sourceRev,currency,deltaMinor,costCenter}));
const initial = makeState(baseline);
const initialFingerprint = canon([...initial.rows]);
const result = applyBatch(initial,deliveries);
eq(canon([...initial.rows]),initialFingerprint,"baseline unchanged");
eq(totals(baseline),{count:8,VND:"200000",USD:"8000"},"baseline totals");
eq(totals(current(applyBatch(initial,events.slice(0,3)))),
  {count:8,VND:"265000",USD:"8000"},"cut103");
eq(totals(current(applyBatch(initial,events.slice(0,7)))),
  {count:7,VND:"245000",USD:"6000"},"cut107");
eq(totals(current(result)),{count:8,VND:"245000",USD:"6000"},"cut109");
test(cleanDiff(diff(expectedFinal,current(result))),"full expected snapshot");
eq(result.ledger,expectedLedger,"each independent signed contribution");
eq([result.deliveries,result.applied,result.duplicate,result.lastSeq],
  [11,9,2,109],"delivery counters");
eq([result.inserted,result.updated,result.deleted,result.noOp],
  [2,5,2,1],"event classifications");
eq([result.versions.size,result.rows.size,result.ledger.length],[9,8,14],
  "ever/current/contribution counts");
eq(result.versions.get(keyId(K.F)),2,"deleted F tombstone");
test(!result.rows.has(keyId(K.F)),"F absent");
eq(result.rows.get(keyId(K.C)).payload.amountMinor,"0","C zero retained");
eq(groups(current(result)),[
  ["1000","USD","CC_US",2,"6000"],
  ["1000","VND","CC_A",3,"170000"],
  ["1000","VND","CC_B",2,"25000"],
  ["1000","VND","CC_C",1,"50000"]
],"final group counts and sums");
const knownKeys = new Set(baseline.map(r => keyId(r.key)));
const finalKeys = new Set(expectedFinal.map(r => keyId(r.key)));
eq([...finalKeys].filter(k => !knownKeys.has(k)),[keyId(K.I)],"snapshot new");
eq([...knownKeys].filter(k => !finalKeys.has(k)),[keyId(K.F)],"snapshot removed");
eq(baseline.filter(r => finalKeys.has(keyId(r.key)) &&
  payloadSig(r.payload) !== payloadSig(
    expectedFinal.find(x => keyId(x.key) === keyId(r.key)).payload))
  .map(r => Object.keys(K).find(ref => keyId(K[ref]) === keyId(r.key))).sort(),
  ["A","B","C","D","E"],"snapshot payload-changed");
const ledgerTotals = result.ledger.reduce((a,x) =>
  (a[x.currency] += BigInt(x.deltaMinor),a),{VND:0n,USD:0n});
eq(ledgerTotals,{VND:45000n,USD:-2000n},"net changes");
const groupMoney = rows => new Map(groups(rows).map(g =>
  [canon(g.slice(0,3)),BigInt(g[4])]));
const bridge = groupMoney(baseline);
for (const x of result.ledger) {
  const k = canon([x.key[2],x.currency,x.costCenter]);
  bridge.set(k,(bridge.get(k) || 0n)+BigInt(x.deltaMinor));
}
const nonzeroMoney = map => [...map].filter(([,v]) => v !== 0n)
  .sort(([a],[b]) => a.localeCompare(b));
eq(nonzeroMoney(bridge),nonzeroMoney(groupMoney(expectedFinal)),
  "baseline plus ledger equals final group money");
const payloadOnly = rows => sortRows(rows).map(r => [r.key,r.payload]);
eq(payloadOnly(current(applyBatch(initial,events.slice(0,8)))),
  payloadOnly(current(result)),"e109 no payload change, but new event");
eq(result.rows.get(keyId(K.A)).rev,3,"e109 version kept");

function stateFingerprint(s) {
  return canon({
    rows:[...s.rows],versions:[...s.versions],seen:[...s.seen],
    lastSeq:s.lastSeq,ledger:s.ledger,
    counters:[s.deliveries,s.applied,s.duplicate,
      s.inserted,s.updated,s.deleted,s.noOp]
  });
}
function reject(seed,batch,code,label) {
  const before = stateFingerprint(seed), batchBefore = canon(batch);
  let error = "";
  try { applyBatch(seed,batch); } catch (e) { error = e.message; }
  eq(error,code,label);
  eq(stateFingerprint(seed),before,label+" leaves state unchanged");
  eq(canon(batch),batchBefore,label+" leaves input batch unchanged");
}
reject(initial,events.filter(e => e.id !== "e102"),"SEQUENCE","missing event");
reject(initial,[events[1],events[0]],"SEQUENCE","wrong order");
const conflict = clone(events[0]); conflict.payload.amountMinor = "999";
reject(result,[conflict],"EVENT_CONFLICT","conflicting replay");
reject(result,[after("e110",110,"A",2,"VND","1","CC_A")],
  "REVISION","old image");
reject(result,[after("e110",110,"A",5,"VND","1","CC_A")],
  "REVISION","revision gap");
reject(result,[del("e110",110,"F",3)],"DELETE_ABSENT","delete absent");
const shortKey = del("e110",110,"C",4); shortKey.key.pop();
reject(result,[shortKey],"KEY","delete missing key field");
const sparseKey = after("e110",110,"I",2,"VND","1","CC_B");
delete sparseKey.key[3];
reject(result,[sparseKey],"KEY","sparse array key");
const wrongCurrency = after("e110",110,"I",2,"VND","1","CC_B");
wrongCurrency.payload.currency = ["USD"];
reject(result,[wrongCurrency],"PAYLOAD","coercible currency is not a string");
reject(result,[after("e110",110,"I",2,"VND","1.5","CC_B")],
  "PAYLOAD","fractional minor unit");
const numericKey = del("e110",110,"C",4); numericKey.key[6] = 1;
reject(result,[numericKey],"KEY","numeric item");
reject(result,[after("e110",110,"A",4,"USD","1","CC_A")],
  "CURRENCY_CHANGE","uncontracted currency change");
const deleteWithAmount = del("e110",110,"C",4);
deleteWithAmount.payload = {currency:"VND",amountMinor:"0",costCenter:"CC_B"};
reject(result,[deleteWithAmount],"EVENT_SHAPE","delete not zero after image");
const withoutZero = expectedFinal.filter(r => keyId(r.key) !== keyId(K.C));
eq(totals(withoutZero).VND,"245000","dropping zero passes money");
test(!cleanDiff(diff(expectedFinal,withoutZero)),"dropping zero fails K");
const offset = clone(expectedFinal);
offset.find(r => keyId(r.key) === keyId(K.A)).payload.amountMinor = "120100";
offset.find(r => keyId(r.key) === keyId(K.G)).payload.amountMinor = "39900";
eq(totals(offset),totals(expectedFinal),"offset passes count and totals");
eq(groups(offset),groups(expectedFinal),"offset passes every group total");
eq(diff(expectedFinal,offset).changed.length,2,"offset fails per-key payload");
const changedKey = clone(expectedFinal); changedKey[7].key[5] = "9999";
eq(totals(changedKey),totals(expectedFinal),"key replacement passes totals");
eq([diff(expectedFinal,changedKey).missing.length,
    diff(expectedFinal,changedKey).extra.length],[1,1],"key replacement fails sets");
const duplicate = [...clone(expectedFinal),clone(expectedFinal[1])];
eq(diff(expectedFinal,duplicate).duplicates.length,1,"duplicate K detected");
const wrongGroup = clone(expectedFinal);
wrongGroup[1].payload.costCenter = "CC_A";
eq(totals(wrongGroup),totals(expectedFinal),"wrong group passes currency totals");
test(canon(groups(wrongGroup)) !== canon(groups(expectedFinal)),
  "wrong group fails reporting groups");
const repeat = applyBatch(result,[clone(events[0]),clone(events[2])]);
eq(current(repeat),current(result),"late exact replay keeps full snapshot");
eq(repeat.ledger,result.ledger,"late exact replay adds no contribution");
eq(repeat.duplicate,result.duplicate+2,"replay still counted as deliveries");

// Independent FULL mini-scenarios: amounts below are VND dong, not main totals.
const fullBefore = [
  row("A",1,"VND","100","CC_A"),row("B",1,"VND","50","CC_A")
];
const fullA = [row("A",2,"VND","120","CC_A")];
const fullAB = [...clone(fullA),row("B",1,"VND","50","CC_A")];
const fullContract = {scope:"FULL-LAB-SAME-SCOPE",cut:"FULL200"};
function acceptFull(rows,manifest) {
  if (manifest.scope !== fullContract.scope ||
      manifest.cut !== fullContract.cut) fail("FULL_SCOPE_CUT");
  if (manifest.complete !== true) fail("FULL_INCOMPLETE");
  const p = manifest.parts;
  if (!Array.isArray(p) || p.length !== 2 ||
      canon(p.map(x => x.id).sort()) !== canon(["N","S"]) ||
      p.some(x => x.received !== true ||
        !Number.isSafeInteger(x.count) || x.count < 0))
    fail("FULL_PARTITIONS");
  const keys = new Set();
  for (const r of rows) {
    validateRow(r);
    if (keys.has(keyId(r.key))) fail("FULL_DUPLICATE");
    keys.add(keyId(r.key));
    if (!["001","002"].includes(r.key[6])) fail("FULL_PARTITION_DOMAIN");
  }
  for (const part of p) {
    const actual = rows.filter(r => (r.key[6] === "001" ? "N" : "S") === part.id);
    if (actual.length !== part.count) fail("FULL_PARTITION_COUNT");
  }
  return clone(rows);
}
const manifest = (n,s) => ({
  ...fullContract,complete:true,
  parts:[{id:"N",received:true,count:n},{id:"S",received:true,count:s}]
});
const completeAbsent = acceptFull(fullA,manifest(1,0));
eq(totals(completeAbsent),{count:1,VND:"120",USD:"0"},
  "complete FULL with empty S can prove B absent in this independent case");
eq(diff(fullBefore,completeAbsent).missing,[keyId(K.B)],
  "complete current FULL removes B from comparison");
const verifiedAB = acceptFull(fullAB,manifest(1,1));
eq(totals(verifiedAB),{count:2,VND:"170",USD:"0"},
  "different case: incomplete A-only did not prove B removal");
function fullReject(rows,m,code,label) {
  const before = canon(rows); let error = "";
  try { acceptFull(rows,m); } catch(e) { error = e.message; }
  eq(error,code,label);
  eq(canon(rows),before,label+" leaves rows unchanged");
}
fullReject(fullA,{...manifest(1,0),complete:false},"FULL_INCOMPLETE","flag incomplete");
fullReject(fullA,{...manifest(1,0),parts:[{id:"N",received:true,count:1}]},
  "FULL_PARTITIONS","missing partition");
fullReject(fullA,{...manifest(1,0),scope:"ANOTHER-SCOPE"},
  "FULL_SCOPE_CUT","different filter scope");
fullReject(fullA,{...manifest(1,0),cut:"FULL199"},
  "FULL_SCOPE_CUT","different cut");
fullReject([...fullA,...fullA],manifest(2,0),
  "FULL_DUPLICATE","duplicate in FULL");
fullReject(fullA,manifest(1,1),
  "FULL_PARTITION_COUNT","declared row not delivered");
console.log("PASS "+checks+" checks; cut109 8 K / VND245000 / USD6000 cent; "+
  "11 deliveries / 9 events / 2 replay / 14 contributions.");
```

### 6.1. Những gì mã chứng minh

Expected snapshot và manifest đóng góp được viết thành literal độc lập với thuật toán applyBatch. Oracle không lấy chính output rồi đổi tên thành expected. Nó kiểm:

- K và payload của mọi dòng cuối, kể cả C zero và H âm.
- Đúng 14 đóng góp với side, rev, K, nhóm và dấu riêng.
- Đúng các mốc 103/107/109 thay vì chỉ một kết quả cuối.
- Replay đúng không tăng tiền hoặc ledger; replay xung đột bị từ chối.
- Mất một event, sai thứ tự, sai rev và delete thiếu K không được áp dụng một phần vào input.
- Sai bù trừ trong cùng nhóm vẫn bị phát hiện bằng so payload từng K.
- FULL thiếu partition, khác scope/cut, trùng K hoặc sai số dòng khai báo không đủ điều kiện để suy ra xóa.

Trong mã, từ chối batch giữ nguyên input vì hàm làm việc trên bản sao và chỉ trả kết quả khi xong. Đây là thuộc tính của hàm thuần bộ nhớ này, không phải phép thử transaction, rollback hay tính nguyên tử của SAP.

### 6.2. Những gì mã chưa chứng minh

- Nguồn thực đã phát đủ event hoặc snapshot thực đã đầy đủ.
- seq/rev của lab ánh xạ được sang ordering và contract của provider thật.
- Phân quyền đọc nguồn, quyền xem chi tiết hoặc quyền quản trị SAP.
- Semantics của một release, aDSO, transformation và DTP cụ thể đã được cấu hình.
- Sự bền vững sau crash, đồng thời, khóa, tốc độ tải hoặc độ trễ end-to-end.
- Các quy tắc chuyển đổi tiền tệ, quantity/unit, ngày giờ, master data hoặc rounding ngoài fixture.
- Đếm ledger logic của bài bằng đúng số record vật lý trong change log thật.
- Tính đầy đủ chỉ bằng một cờ complete do bên gửi tự điền.

Khi đưa vào hồ sơ dự án, ghi PASS_LOGIC_FIXTURE riêng với SAP_RUNTIME_NOT_EXECUTED. Không gọi các mã lỗi JavaScript là thông báo lỗi SAP.

## 7. Phân biệt xóa, zero và không xuất hiện

### 7.1. Delete tường minh

DELETE của e103 có đủ K và rev2. Theo hợp đồng, C đang tồn tại nên loại dòng đó khỏi current state, giữ rev cuối, và loại đúng giá trị cũ -20000. Dòng DELETE không cần chứa amount để thuật toán đã có baseline biết khoản phải loại. Nếu baseline không có C, không tự đoán amount bằng không; lab trả DELETE_ABSENT.

Điều này không khẳng định mọi delete nguồn thật chỉ có K, hoặc mọi hệ đích biết ảnh cũ. Phải xác minh contract cụ thể. Khi bằng chứng chưa đủ, giữ HOLD thay vì tự bù ảnh hoặc sửa target.

### 7.2. Dòng hiện hữu có giá trị zero

C rev3 có payload VND 0/CC_B nên phải có trong current. Nó đóng góp0 tiền nhưng1 count và một phần của tập K. Nếu báo cáo cố tình ẩn zero thì đó là quy tắc trình bày khác, cần nêu rõ; không được dùng ảnh báo cáo ẩn zero để kết luận active data đã xóa C.

D đi từ 0 thành 10000 là cập nhật một K đang có, không phải tạo mới. Dữ liệu không được phân loại theo biểu thức amount !== 0.

### 7.3. Vắng trong delta

Một batch delta chỉ chứa các thay đổi theo hợp đồng. G và H không xuất hiện trong chín event nhưng vẫn phải còn. Nếu coi “không có trong request này” là xóa, hàng loạt dòng không thay đổi sẽ biến mất.

Đối chiếu expected current phải bắt đầu từ baseline đúng cut rồi áp các thay đổi đủ thứ tự. Không lấy danh sách K của delta làm toàn bộ snapshot nguồn.

### 7.4. Vắng trong FULL

Vắng trong một tập FULL hiện tại có thể là bằng chứng dòng đã bị loại **chỉ trong một phạm vi đầy đủ và nhất quán đã được xác minh**. Tài liệu SAP về snapshot lưu ý giữ bộ lọc nhất quán hoặc tải tập đầy đủ, vì lọc thiếu có thể gây reverse record sai trong Snapshot Support. Không suy rằng một FULL overwrite thông thường tự loại mọi K cũ. [SAP Learning: Use Field-Based Modeling in Snapshot Scenarios](https://learning.sap.com/courses/implementing-modeling-scenarios-in-sap-bw-4hana/use-field-based-modeling-in-snapshot-scenarios_a4887ed2-c7f6-466d-aaec-9f5d926ffd97)

Ba ca độc lập của mini-fixture:

| Ca | Bằng chứng nhận được | Kết luận được phép | Không được kết luận |
|---|---|---|---|
| FULL-A | Cùng scope/cut, đủ partition N và S; S hoàn tất với 0 dòng, A=120 | Trong ca giả lập này B vắng; current chỉ A, tổng 120 | Không suy đây là dữ liệu thật của ca FULL-B |
| FULL-B thiếu | Chỉ nhận partition N có A=120; S chưa nhận | HOLD tính đầy đủ; chưa tính trạng thái thay thế được nghiệm thu | Không xóa B vì không thấy nó |
| FULL-B đủ | Đúng cut/scope của FULL-B; N có A=120, S có B=50 | Current A=120/B=50, tổng 170 | Không coi A-only120 trước đó là snapshot hoàn chỉnh |

FULL-A và FULL-B mô tả hai giả định nguồn khác nhau, không cộng nối chúng thành một chuỗi thực tế. Nếu trong FULL-B đã kết luận B bị xóa từ tập thiếu thì tổng 120 sẽ thấp hơn snapshot đủ 170 đúng 50. Cờ complete không chứng minh điều đó thay cho log nguồn, partition manifest và đối chiếu độc lập.

Oracle kiểm các phần khai báo nhất quán trong bài. Nó không thể biết bên gửi đã khai gian complete=true, hoặc đã bỏ một partition nhưng vẫn tạo manifest giả đúng cấu trúc. Bằng chứng production cần được thu thập trong quy trình được cấp quyền và gắn nguồn gốc; bài không thực hiện việc đó.

## 8. Từ kết quả kỹ thuật sang gói bằng chứng báo cáo

### 8.1. Gói kiểm chứng R007-v1

Một gói có thể bàn giao cho người rà soát gồm:

1. Contract: grain, K, payload, ảnh, thứ tự và phạm vi.
2. Baseline100 và snapshot nguồn độc lập tại109.
3. Event manifest 101–109 và các delivery nhận lại.
4. Bảng đối chiếu missing/extra/duplicate/payload mismatch.
5. Manifest14 đóng góp và hòa giải theo nhóm.
6. Quyết định tách kết quả fixture với những khả năng SAP chưa kiểm.

Trong thực tế, bằng chứng số request tải và số request activation cần được phân biệt. Tài liệu quản trị SAP cho thấy chúng ghi nhận các mốc khác nhau; phạm vi rollback còn phụ thuộc loại aDSO, change log, thứ tự request và quan hệ downstream. Một sai lệch được phát hiện không tự cấp quyền xóa request hay chạy lại. [SAP Learning: Administrating DataStore Objects (advanced)](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/administrating-datastore-objects-advanced-_c7b8c197-57da-4554-99c5-8e6b29554b0f)

Phạm vi phục hồi request đã activation ở đây là Standard aDSO có **Write Change Log** và các điều kiện được tài liệu áp dụng xác nhận. Không suy rộng sang Data Mart sau compression hoặc hứa xóa riêng một request bất kỳ; các quan hệ request mới hơn và downstream vẫn phải được người có thẩm quyền đánh giá. Đây là ràng buộc đọc hồ sơ, không phải chỉ thị khôi phục.

Bài không hướng dẫn thao tác rollback, dọn log hoặc chọn lại delta. Nếu cần kế hoạch khắc phục thật, trước hết giữ bằng chứng cần thiết, nêu dòng/phạm vi sai và chuyển tới người chịu trách nhiệm trong quy trình đã được phép.

### 8.2. Mẫu kết luận có giới hạn

Có thể ghi:

“R007-v1 tại cut109 khớp snapshot giả lập độc lập: 8 K, VND 245000 và USD 6000 cent. missing, extra, duplicate K và payload mismatch đều 0. Batch có 11 deliveries, 9 event phân biệt, 2 replay; ledger logic có 14 đóng góp. So cut100→109 có 1 K mới, 1 K mất, 5 K chung đổi payload và 2 K chung không đổi. Các guard và ca phản chứng ngoại tuyến đạt. Chưa kiểm SAP runtime, quyền, tính đầy đủ nguồn thật hoặc mapping vật lý.”

Không ghi “Dữ liệu SAP đã đúng” hoặc “Có thể publish” từ kết quả trên. Hồ sơ lab không chứa chữ ký người dùng, chứng nhận vận hành hay bằng chứng hệ thống thật.

### 8.3. Khi nào FAIL, khi nào HOLD?

| Tình huống | Kết luận | Dữ kiện phải giữ |
|---|---|---|
| Expected có C zero, actual thiếu C | FAIL snapshot | K bị thiếu, count, cut và quy tắc ẩn zero nếu có |
| Currency totals đúng nhưng A/G bù trừ sai | FAIL payload | Hai K và giá trị expected/actual, không chỉ tổng |
| Thiếu partition FULL | HOLD completeness | Scope/cut, partition chờ, những gì đã nhận |
| Không có bằng chứng ảnh nguồn là AFTER | HOLD contract | Provider/release/context và điểm chưa xác minh |
| Cùng event ID khác payload | FAIL contract lab | Cả hai envelope và chữ ký; không ghi đè bản cũ |
| Không được cấp quyền đọc chi tiết | HOLD quyền/bằng chứng | Phạm vi được phép, người cần cấp xác nhận theo quy trình |

HOLD không được quy đổi thành 0 dòng sai. Nó có nghĩa là chưa đủ căn cứ để phân loại. Không điền số liệu giả để làm bảng đối chiếu “xanh”.

### 8.4. Tối thiểu hóa dữ liệu trong bằng chứng

Gói kiểm thử tổng hợp không cần PII hoặc bí mật truy cập. Với dữ liệu thật, giữ các trường cần để chứng minh K và payload, cùng chính sách xem/lưu giữ đã được chấp thuận. Một bảng tổng nhóm có thể phù hợp với người xem báo cáo nhưng file chi tiết đầy đủ namespace có thể không phù hợp với cùng đối tượng.

Không lưu raw hoặc log vô thời hạn chỉ vì muốn “audit đầy đủ”. Không tự gửi gói bằng chứng cho bên khác. Trước khi chia sẻ cần kiểm nội dung, phiên bản, quyền liên quan và đúng người nhận.

## 9. Sản phẩm mẫu: hồ sơ nghiệm thu thay đổi R007-v1

### 9.1. Kịch bản và artifact bàn giao

Nhóm báo cáo nhận baseline100 và manifest e101–e109 cùng 11 delivery của mục 3, rồi cần giải thích vì sao số dòng cuối vẫn bằng 8 dù có tạo, xóa và tái tạo. Người rà soát chỉ được đánh giá dữ liệu tổng hợp được cấp; không có metadata provider, ảnh màn hình SAP hay kết quả chạy thật. Artifact sau là hồ sơ hoàn chỉnh cho **logic fixture**, không phải chứng nhận aDSO production:

```text
Hồ sơ: R007-v1 / CHANGE-RECON-109 / dữ liệu tổng hợp.
Chủ trách nhiệm trong lab: người lập hồ sơ đối chiếu; chữ ký vận hành: NOT_REQUESTED.
Grain: một trạng thái hiện tại của dòng chứng từ; K 7 chiều theo mục 3.1.
Scope: đúng K A-I/namespace đã cấp; baseline100 đến cut109, không filter bổ sung.
Contract: full AFTER thay payload; DELETE đủ K; seq liên tục; rev tăng theo K.
Baseline: 8 K, VND200000, USD8000 cent; expected độc lập tại mục 4.1.
Nhận: 11 deliveries/9 event phân biệt/2 exact replay; đã áp dụng 9 event.
Event: 2 AFTER vào K vắng, 5 AFTER vào K có, 2 DELETE; 1 no-op payload.
Current109: A3/B2/C3/D2/E2/G1/H1/I1; F vắng, tombstone F2; C zero còn.
Đối chiếu: missing0/extra0/duplicate K0/mismatch rev và payload0.
Tiền cuối: VND245000 và USD6000 cent; không có tổng chung hai tiền tệ.
Nhóm (company/currency/costCenter/count/sumMinor):
1000/USD/CC_US/2/6000; 1000/VND/CC_A/3/170000.
1000/VND/CC_B/2/25000; 1000/VND/CC_C/1/50000.
So snapshot: new I1/removed F1/changed A-B-C-D-E5/unchanged G-H2.
Ledger: 14 đóng góp đúng từng dòng mục 5; net VND+45000/USD-2000 cent.
Ca âm: thứ tự/rev/schema/replay conflict/zero/offset/đổi K/nhóm/FULL thiếu đều bị bắt.
Quyết định: PASS_LOGIC_FIXTURE; SAP_RUNTIME_NOT_EXECUTED.
Còn thiếu: provider/release/mapping thật, quyền, nguồn đầy đủ, runtime và độ bền.
Hành động SAP hoặc phát hành thật: NONE; không có quyền phát sinh từ hồ sơ này.
```

Ký hiệu A3 là Ref A ở rev3, không phải mã đối tượng SAP. Chi tiết tiền và costCenter từng K vẫn là bảng 4.1; manifest ký hiệu trong hồ sơ phải được giữ cùng đúng phiên bản của bảng đó và bảng 5, không thay chúng bằng ảnh tổng nhóm. Nếu thiếu một artifact chi tiết, phần tương ứng phải chuyển HOLD thay vì chỉ giữ chữ PASS.

### 9.2. Vì sao chọn cấu trúc này?

1. **Hai phép phân loại riêng:** 1 mới/1 mất của snapshot không che 2 lần thêm/2 lần xóa trong luồng; nhờ vậy chuỗi C bị xóa rồi tái tạo vẫn giải thích được.
2. **Định danh trước tổng:** giữ đủ namespace và so K/payload làm lỗi A+100/G−100 bị bắt dù mọi tổng nhóm cùng khớp. Ref là nhãn trình bày chứ không phải khóa tích hợp.
3. **Giữ count và version:** C zero đóng góp một dòng, e109 đóng góp một phiên bản; chúng không bị loại chỉ vì số tiền không đổi.
4. **Manifest đúng ảnh cũ và mới:** e104 phải loại B khỏi CC_A rồi thêm vào CC_C. Chỉ mang amount mà mất costCenter của ảnh cũ sẽ không hòa giải được nhóm.
5. **Quyết định có ranh giới:** PASS logic, SAP chưa kiểm và HOLD tính đầy đủ là các trạng thái khác nhau; người đọc không bị dẫn tới tự chạy lại request hoặc phát hành.

### 9.3. Nhánh ngoại lệ và tiêu chí nghiệm thu

Nếu actual bỏ C zero, hồ sơ ghi FAIL với missing K của C dù VND vẫn245000. Nếu e101 nhận lại với amount999, ghi FAIL contract và giữ cả chữ ký gốc/lần nhận xung đột; không dùng bản đến cuối để sửa current. Nếu chỉ có A=120 của FULL-B và chưa nhận S, ghi HOLD completeness; không đưa A-only vào hồ sơ R007 hoặc kết luận B đã xóa.

| ID | Given | When | Then |
|---|---|---|---|
| AC1 | Baseline100 và đủ delivery đúng hợp đồng | Áp dụng trên bản sao rồi so literal cuối | Có 8 K đúng rev/payload, F vắng, C zero hiện hữu; input baseline không đổi |
| AC2 | e101/e103 được giao lại nguyên vẹn | Đối chiếu envelope | Tăng số lần nhận/replay nhưng không thêm current hoặc ledger |
| AC3 | e109 có event ID mới và A rev3, payload bằng rev2 | Phân loại và kiểm phiên bản | APPLIED, updated tăng và no-op payload tăng; không gọi là replay |
| AC4 | A+100/G−100 trong cùng nhóm CC_A | So toàn K/payload cùng tổng nhóm | Tổng vẫn khớp nhưng changed=2, kết luận FAIL |
| AC5 | Đã đủ snapshot độc lập và manifest14 đóng góp | So nhóm cuối và cầu nối từ baseline | Bốn nhóm đúng count/sum; net VND+45000/USD−2000 cent, không cộng chéo đơn vị |
| AC6 | FULL-B mới có N chứa A=120, S chưa nhận | Đánh giá sự vắng mặt của B | HOLD; chỉ khi S được xác minh đủ mới so FULL, không suy xóa từ tập thiếu |

## Lỗi thường gặp và cách sửa

| Cách làm sai | Nguyên nhân và hệ quả | Cách phát hiện hoặc sửa trên hồ sơ |
|---|---|---|
| So COUNT và SUM rồi kết luận đúng | 8 dòng trước và sau; tổng có thể trùng do bù trừ | So tập K, occurrence và payload từng K trước khi ký kết |
| Cộng ảnh AFTER vào current | Có thể đúng với dữ liệu chỉ thêm, sai khi nguồn sửa | Chốt hợp đồng ảnh, tính A cuối 120000 thay vì 220000 |
| Dùng document/item làm khóa toàn cục | Mẫu đơn nguồn che va chạm; A/F/G/H có thể bị gộp thành một dòng | Dùng A/F/G/H để thử namespace trước khi chốt |
| Đổi DELETE thành AFTER 0 | Tổng tiền có lúc giống nhau | So sự hiện diện của K, count và tombstone; C/F là hai kết quả khác nhau |
| Coi K vắng trong delta là xóa | Nhầm delta với FULL hiện tại, làm mất những K không thay đổi | G/H phải còn; kiểm scope và loại extract |
| Dedup theo amount hoặc toàn payload | e109 giống ảnh cũ nhưng bỏ nó sẽ mất bằng chứng phiên bản3 | Giữ event ID/rev; phân biệt no-op nguồn với replay nhận lại |
| Chỉ so nhóm cuối, bỏ từng dòng | A+100/G-100 trong cùng nhóm không đổi SUM | So payload và expected snapshot độc lập |
| Dùng nhóm mới cho phần loại ảnh cũ | Tổng currency có thể vẫn đúng | Manifest e104 phải loại CC_A và thêm CC_C |
| Tin cờ complete mà không kiểm phạm vi | Một tập trả về 200 OK vẫn có thể thiếu partition và dẫn tới suy xóa sai | Ghi source evidence/scope/cut/partitions; không tự suy xóa |
| Nói14 ledger row bằng 14 business changes | Cặp loại/thêm và zero làm số kỹ thuật lớn hơn, khiến số nghiệp vụ bị đếm phồng | Báo riêng 11 delivery/9 event/8 current/14 contributions |
| Tải lại hoặc xóa request để thử sửa số | Có thể che dấu lỗi và phá chuỗi bằng chứng | Chốt lỗi ở mức K/contract; mọi hành động thật cần phạm vi được phép |
| Gộp VND và USD-minor | Muốn một con số duy nhất nhưng cộng hai đơn vị/thang đo tạo tổng vô nghĩa | Giữ currency/scale; chỉ quy đổi khi có hợp đồng và oracle khác |

## Bài thực hành

### Bài 1. Định danh không bị gộp

Dùng từ điển K ở mục 3.1. Liệt kê những Ref có cùng document 9001 và item 001. Nếu bỏ source, client và company thì va chạm nào xảy ra? Đầu ra là bảng các K đầy đủ và một mô tả grain không quá ba câu.

### Bài 2. Tính theo từng cut

Từ baseline và event manifest, tự tính cut103, 107, 109. Đầu ra phải có count, VND và USD-minor riêng, cùng giải thích vì sao DELETE C làm VND tăng và AFTER C=0 làm count tăng mà tiền không tăng.

### Bài 3. Hai định nghĩa “mới/cập nhật/xóa”

So cut100→109 rồi đếm theo sự kiện 101–109. Đầu ra là hai bảng có tên định nghĩa, tập Ref hoặc event ID cụ thể và số đếm. Giải thích vị trí của C và e109 trong từng bảng.

### Bài 4. Bắt lỗi tổng khớp

Từ snapshot 109, tăng amount của A thêm 100 và giảm amount của G đi 100. Đầu ra gồm tổng currency, các nhóm báo cáo, danh sách payload mismatch và kết luận. Vì sao so nhóm vẫn chưa đủ?

### Bài 5. Phân biệt zero với delete

Một ứng viên bỏ C khỏi snapshot cuối; ứng viên khác giữ F với amount 0/rev2. Đầu ra là missing/extra của từng ứng viên và điều mà so SUM có thể bỏ qua. Không tự sửa expected.

### Bài 6. Dấu và thuộc tính đóng góp

Dùng e103 và e104. Đầu ra là các dòng REMOVE/ADD với sourceRev, K, delta và costCenter, cùng phép hòa giải nhóm. Nêu một biến thể sai tổng currency vẫn không phát hiện được.

### Bài 7. FULL không đầy đủ

Dùng mini-fixture độc lập: trước A=100/B=50, mới chỉ nhận partition N có A=120. Đầu ra là quyết định lúc S chưa nhận, rồi kết quả khi S được xác minh có B=50. Phân biệt với một ca khác mà S hoàn tất 0 dòng. Không cộng dữ kiện hai ca.

### Bài 8. Biên bản nghiệm thu logic

Viết tối đa15 dòng, dùng đúng số liệu R007-v1. Phải có contract/scope/cut, đối chiếu toàn K/payload, số nhận và số sự kiện, ledger, các ca phản chứng và ít nhất ba điều chưa kiểm. Không tuyên bố đã chạy SAP hoặc tự cấp quyền phát hành.

## Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án và giải thích cho tám bài thực hành</summary>

### Gợi ý bài 1

A/F/G/H cùng 9001/001 nhưng khác company, source hoặc client. Chúng vẫn là bốn K. B có cùng document nhưng item 002. Grain là một trạng thái hiện tại của dòng chứng từ trong nguồn/client/công ty/năm/ledger xác định; Ref chỉ là nhãn đọc fixture, không thay thế K.

| Ref | K đầy đủ theo thứ tự đã chốt |
|---|---|
| A | [S4A,100,1000,2026,0L,9001,001] |
| F | [S4A,100,2000,2026,0L,9001,001] |
| G | [S4B,100,1000,2026,0L,9001,001] |
| H | [S4A,200,1000,2026,0L,9001,001] |

Bỏ đồng thời source/client/company khiến cả bốn thành [2026,0L,9001,001], không còn phân biệt được chúng.

### Gợi ý bài 2

cut103=(8; 265000 VND; 8000 USD-cent), cut107=(7; 245000; 6000), cut109=(8; 245000; 6000). Loại C=-20000 tạo delta+20000. Tái tạo C=0 thêm một K mà tiền không đổi. e109 giữ payload A=120000 nhưng rev tăng 3.

| Cut | K | VND minor | USD cent |
|---|---:|---:|---:|
| 103 | 8 | 265000 | 8000 |
| 107 | 7 | 245000 | 6000 |
| 109 | 8 | 245000 | 6000 |

### Gợi ý bài 3

So snapshot: mới I: 1, mất F: 1, chung đổi payload A/B/C/D/E: 5, chung không đổi G/H: 2. Theo sự kiện: AFTER vào K vắng e102/e108=2; AFTER vào K có e101/e104/e105/e106/e109=5; DELETE e103/e107=2. e109 nằm trong 5 cập nhật phiên bản nhưng chỉ 1 no-op payload. C là K chung đổi payload giữa hai cut nhưng có xóa/tái tạo trong chuỗi.

| So snapshot100→109 | Ref | Số K |
|---|---|---:|
| Mới | I | 1 |
| Mất | F | 1 |
| Chung đổi payload | A, B, C, D, E | 5 |
| Chung không đổi payload | G, H | 2 |

| Đếm sự kiện101–109 | Event ID | Số event |
|---|---|---:|
| AFTER vào K vắng | e102, e108 | 2 |
| AFTER vào K có | e101, e104, e105, e106, e109 | 5 |
| DELETE | e103, e107 | 2 |
| Trong nhóm AFTER vào K có: no-op payload | e109 | 1, không cộng lần nữa vào tổng9 |

### Gợi ý bài 4

VND vẫn 245000, USD 6000 cent, count 8. A/G đều thuộc company=1000/VND/CC_A nên cả count và SUM mọi nhóm vẫn đúng. Payload mismatch có 2 K. Kết luận FAIL chi tiết; một tổng nhóm không chứng minh từng đóng góp đúng.

Các bucket vẫn là 1000/USD/CC_US=(2;6000), 1000/VND/CC_A=(3;170000), 1000/VND/CC_B=(2;25000), 1000/VND/CC_C=(1;50000). Hai payload sai: A=120100 thay vì120000 và G=39900 thay vì40000; K và rev không đổi.

### Gợi ý bài 5

Bỏ C: missing C: 1, extra 0, tổng tiền không đổi nhưng count 7. Thêm F=0 vào snapshot chuẩn: extra F: 1, missing 0, count 9, tổng tiền cũng không đổi. Nếu ứng viên đồng thời bỏ C và thêm F=0 thì count vẫn 8, tổng giữ nguyên nhưng missing C: 1/extra F: 1. Kiểm tập K bắt được cả trường hợp này.

### Gợi ý bài 6

e103 REMOVE C rev1: +20000 VND/CC_B, vì giá trị nghiệp vụ cũ là -20000. e104 REMOVE B rev1: -50000 VND/CC_A; ADD B rev2: +50000 VND/CC_C. Dùng CC_C cho cả phần loại sẽ làm tổng currency đúng nhưng CC_A giữ dư 50000 và CC_C thiếu 50000 so snapshot đúng.

K của C là [S4A,100,1000,2026,0L,9002,001]; K của cả hai đóng góp B là [S4A,100,1000,2026,0L,9001,002]. Với riêng e104, CC_A giảm50000 và CC_C tăng50000; tổng VND net0. Với e103, CC_B tăng20000 do loại khoản âm. Không đổi K hoặc nhóm nguồn cũ để ép một tổng chung.

### Gợi ý bài 7

Khi S chưa nhận: HOLD completeness, không có cơ sở coi B bị xóa. Khi S có B=50: current A=120/B=50, tổng 170. Trong ca độc lập FULL-A, S hoàn tất 0 và phạm vi đầy đủ được giả định đúng, B mới được coi vắng, tổng 120. Chỉ complete=true mà không có bằng chứng nguồn/phạm vi không đủ làm kết luận production.

### Gợi ý bài 8

Một biên bản hợp lệ nêu R007-v1, baseline 100/cut109, AFTER/DELETE và K 7 chiều; snapshot khớp 8 K, VND 245000/USD 6000 cent; 11 deliveries/9 events/2 replay/14 signed contributions; missing/extra/duplicate/payload mismatch0; 1 mới/1 mất/5 chung đổi/2 chung không đổi. Có kiểm xung đột replay, version/thứ tự, zero, bù trừ và FULL thiếu. Những phần chưa kiểm gồm tính đầy đủ nguồn thật, quyền, mapping/release SAP, runtime, hiệu năng/đồng thời/độ bền. Kết luận chỉ PASS logic fixture.

Ví dụ biên bản 12 dòng, đủ dùng để đối chiếu với yêu cầu bài:

```text
Hồ sơ R007-v1; scope đúng namespace/K đã cấp, baseline100 → cut109.
Contract: AFTER đầy đủ, DELETE đủ K, seq101-109/rev tăng theo K.
K=[source,client,company,fiscalYear,ledger,document,item].
Baseline8; current8; VND245000/USD6000cent tách riêng.
Đã đối chiếu toàn K/rev/payload: missing0/extra0/duplicate0/mismatch0.
Nhận11 deliveries/9 events/2 exact replay; applied9.
Ledger14 đóng góp đúng manifest; netVND+45000/USD−2000cent.
Snapshot: newI1/removedF1/changedA-B-C-D-E5/unchangedG-H2.
C zero còn; F vắng/tombstone2; e109 là APPLIED/no-op payload.
Đã kiểm conflict/thứ tự/rev/schema/zero/offset/đổi K/FULL thiếu.
Chưa kiểm nguồn thật đầy đủ, quyền, provider/release/mapping, runtime/độ bền.
Kết luận PASS_LOGIC_FIXTURE; không chấp thuận hành động SAP hoặc phát hành.
```

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai snapshot có cùng số K vẫn không chứng minh không có tạo hoặc xóa trong khoảng giữa?
2. Trường hợp event ID mới, rev tăng nhưng payload không đổi khác exact replay ở bằng chứng nào?
3. Vì sao DELETE đầy đủ K không cần amount trong lab, nhưng thiếu baseline không được tự điền amount0?
4. Thuộc tính nào của ảnh cũ cần giữ khi costCenter đổi, và vì sao currency total không thay thế được nó?
5. Một báo cáo cố tình ẩn zero có đủ chứng minh dòng zero đã bị xóa khỏi current không?
6. Complete=true cùng tổng120 của FULL có đủ xác nhận B bị xóa không nếu chưa có bằng chứng partition/scope?
7. Khi một đối chiếu thất bại, vì sao kết quả ấy không tự cấp quyền rollback request hoặc mở rộng quyền đọc chi tiết?

<details>
<summary>Mở đáp án và giải thích cho bảy câu tự kiểm tra</summary>

1. Count là hiệu số tạo và mất, không giữ đường đi sự kiện. Fixture có I mới và F mất nên count cuối vẫn8; C còn có xóa/tái tạo giữa hai cut mà so snapshot chỉ thấy một K chung đổi payload.
2. Event ID và rev thuộc hợp đồng định danh thay đổi, không suy từ amount. e109 có ID mới/rev3 nên được áp dụng và giữ version; exact replay đòi cùng event ID lẫn envelope, không thêm ledger hoặc sửa current.
3. State đã có payload cũ theo K nên tính được phần loại; delete chỉ chỉ ra danh tính cần loại. Nếu baseline không có dòng, không biết khoản cần loại và không chứng minh trạng thái hợp lệ; lab trả DELETE_ABSENT thay vì tạo dữ kiện giả.
4. Phải giữ costCenter cũ của phần REMOVE bên cạnh giá trị có dấu và sourceRev. Dùng CC_C cho cả REMOVE/ADD e104 vẫn net0 theo VND nhưng làm sai CC_A và CC_C; cần so từng đóng góp và từng nhóm.
5. Không. Đó có thể chỉ là quy tắc trình bày; C rev3 amount0 vẫn hiện hữu và góp1 count. Cần artifact ở đúng tầng/cut và đối chiếu K, không lấy giao diện ẩn zero thay sự hiện diện dữ liệu.
6. Không. Cờ tự khai và một tổng không chứng minh nguồn đầy đủ. FULL-B phải HOLD khi S chưa nhận; chỉ sau bằng chứng cùng scope/cut và S đủ mới so snapshot. FULL-A có S hoàn tất0 là ca độc lập, không thay bằng chứng FULL-B.
7. FAIL chỉ mô tả sai khác trong phạm vi chứng minh, không phải ủy quyền sửa. Quyền xem raw/chi tiết, điều kiện Standard có Write Change Log, thứ tự request và downstream cần được đánh giá riêng; Data Mart sau compression không có cùng khả năng xóa riêng request. Giữ evidence tối thiểu và chuyển theo quy trình được phép, không hành động SAP từ PASS/FAIL lab.

</details>

## Checklist nghiệm thu

- [ ] Hồ sơ ghi đúng grain, K bảy chiều, scope, baseline/cut và hợp đồng AFTER/DELETE; seq/rev lab không bị gọi là metadata SAP.
- [ ] Namespace A/F/G/H và item A/B được giữ nguyên kiểu chuỗi; Ref không thay thế khóa nghiệp vụ.
- [ ] Các cut103/107/109 đạt lần lượt8/7/8 K, VND265000/245000/245000 và USD8000/6000/6000 cent.
- [ ] Current109 đủ đúng A/B/C/D/E/G/H/I cùng rev/payload; F vắng/tombstone2, C zero còn.
- [ ] Missing, extra, duplicate K và mismatch rev/payload đều0 so với literal độc lập, không chỉ COUNT/SUM.
- [ ] Phân loại snapshot1new/1removed/5changed/2unchanged tách khỏi event2inserted/5updated/2deleted/1no-op.
- [ ] 11 deliveries/9 events/2 replay/14 contributions được giải thích riêng; e109 không bị xóa như replay.
- [ ] Mỗi REMOVE/ADD đúng K/sourceRev/dấu/costCenter; ledger netVND+45000/USD−2000cent và hòa giải bốn nhóm.
- [ ] Bù trừ A/G, bỏ zero, thay K, trùng K và sai nhóm đều bị phép so thích hợp phát hiện dù tổng có thể đúng.
- [ ] FULL thiếu partition hoặc khác scope/cut giữ HOLD; complete=true không được tự xem là bằng chứng nguồn đầy đủ.
- [ ] Cặp trả lời/đề bài được đối chiếu đầy đủ; oracle và ca âm chỉ được ghi là kiểm logic bộ nhớ, input không bị sửa.
- [ ] Kết luận tách PASS fixture khỏi SAP/quyền/runtime chưa kiểm; dữ liệu bằng chứng có quyền và vòng đời phù hợp, không phát sinh rollback hoặc phát hành thật.

## 10. Chuyển tiếp sang kiểm chứng có kiểm soát

Trước khi đem mẫu này đối chiếu một aDSO thật, người chịu trách nhiệm cần gắn từng khẳng định vào bằng chứng được phép đọc: provider và release, cấu hình aDSO/transformation, mốc load và activation, snapshot nguồn cùng cut, quy tắc quyền và phạm vi dữ liệu. Đó là các đầu vào để đánh giá, không phải một danh sách lệnh cần thực hiện tự động.

Giữ ba câu hỏi tách biệt: sự kiện nào đã nhận, trạng thái nào đã hình thành, và chứng từ nào đã được đối chiếu. Khi một số tổng khớp, vẫn hỏi K nào góp vào nó. Khi một K vắng, hỏi đó là delete tường minh, vắng trong FULL đủ phạm vi, hay chỉ là bằng chứng còn thiếu. Chính sự phân biệt đó làm kết quả sau nạp có thể được kiểm tra lại thay vì chỉ có vẻ hợp lý.

## Tài liệu tham khảo

Các trang SAP dưới đây hỗ trợ khái niệm, không cung cấp fixture hay các đảm bảo runtime của bài. Tài liệu khóa học có thể thay đổi; khi áp dụng cần đối chiếu đúng sản phẩm, release và cấu hình được cấp. Mã R007-v1, seq/rev, event envelope, ledger và mọi số tiền là thiết kế tổng hợp riêng.

1. [Using the Standard DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-the-standard-datastore-object_bfe43684-098b-40fb-ac6f-f9c537d337b1): tầng dữ liệu, khóa và hành vi cập nhật.
2. [Updating Transactional Data in a Standard DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/updating-transactional-data-in-a-standard-datastore-object_dfc01b66-d50d-4c7c-806f-bf5832213497): ví dụ cập nhật cùng khóa và activation.
3. [Identifying Delta Process Properties](https://learning.sap.com/courses/implementing-data-provisioning-in-sap-bw-4hana/identifying-delta-process-properties): after/additive/delete, quy tắc đích và thứ tự.
4. [Use Field-Based Modeling in Snapshot Scenarios](https://learning.sap.com/courses/implementing-modeling-scenarios-in-sap-bw-4hana/use-field-based-modeling-in-snapshot-scenarios_a4887ed2-c7f6-466d-aaec-9f5d926ffd97): Snapshot Support, bộ lọc nhất quán và giới hạn suy xóa.
5. [Administrating DataStore Objects (advanced)](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/administrating-datastore-objects-advanced-_c7b8c197-57da-4554-99c5-8e6b29554b0f): phân biệt load/activation, phụ thuộc phục hồi và downstream.
6. [Use Different Types of DataStore Objects (advanced)](https://learning.sap.com/courses/implementing-modeling-scenarios-in-sap-bw-4hana/use-different-types-of-datastore-objects-advanced_b1e85c00-78c4-482a-b199-d8a5fd350803): biến thể aDSO và giới hạn giao diện đọc.
