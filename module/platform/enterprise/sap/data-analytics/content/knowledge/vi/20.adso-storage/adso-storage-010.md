# Thử nạp lại request và kiểm tra số tiền không tăng lặp

> **Trọng tâm bài học:** Kiểm chứng việc nhận lại request bằng danh tính sự kiện, khóa chứng từ và toàn bộ trạng thái tại cùng scope/cut, thay vì chỉ so tổng tiền trước và sau. **Nguyên tắc cốt lõi:** Cho phép nhật ký receipt tăng nhưng không áp lại hiệu ứng nghiệp vụ; đồng thời phải giữ mọi sự kiện mới hợp lệ dù số tiền không đổi và từ chối xung đột cùng danh tính.

## Mục tiêu học tập

- Phân biệt request/receipt, eventId, revision, K và cut bằng những phản ví dụ cụ thể.
- Tính snapshot C104/C107, số lần nhận và tổng riêng từng tiền tệ qua replay, repack và packet chồng lấn.
- Kiểm chứng sự kiện mới cùng số tiền, thay status hoặc khác K không bị loại nhầm thành duplicate.
- Đối chiếu từng K/payload, tombstone và nhóm để phát hiện mất zero, sai bù trừ hoặc đổi danh tính dù SUM đúng.
- Thiết kế ca âm có mã lỗi xác định và kiểm trạng thái đầu vào không đổi khi batch bị từ chối.
- Bàn giao kết luận logic fixture có bằng chứng, tách khỏi khả năng Repair/Repeat, quyền và runtime SAP chưa xác minh.

## 1. Câu hỏi đúng không chỉ là “tổng tiền có giữ nguyên không?”

Trong một luồng SAP Data Analytics, cùng bộ dữ liệu có thể được nhận lại sau khi bên gửi chưa biết lần trước đã hoàn tất hay chưa. Người kiểm tra muốn chứng minh báo cáo không ghi nhận hai lần một thay đổi. Nhưng nếu chỉ yêu cầu “chạy lần hai thì tổng tiền không đổi”, nhóm có thể vô tình chặn luôn một nghiệp vụ mới hợp lệ.

Có ba tình huống trông giống nhau khi chỉ nhìn cột tiền:

- Nhận lại E1 với đúng danh tính, phiên bản và toàn bộ nội dung trước đó: đây là phát lại trong hợp đồng của bài.
- Nhận E2 mới, cùng khóa chứng từ và cùng số tiền, nhưng trạng thái chuyển từ OPEN sang CLOSED: đây là thay đổi hợp lệ.
- Nhận E3 mới cho một khóa chứng từ khác, số tiền bằng một dòng đã có: đây cũng là dữ liệu hợp lệ.

Ngược lại, cùng eventId nhưng nội dung khác không phải một bản sửa “đến sau thì dùng”. Nó là xung đột danh tính cần dừng và giải trình. Nếu tự chọn nội dung cuối cùng, bên nhận không còn chứng minh được sự kiện nào đã được chấp nhận.

Bài thuộc chương **Lưu dữ liệu bằng aDSO** của module **SAP Data Analytics**. Đích đến là một phép kiểm có thể đọc lại: xác định lần giao, sự kiện, trạng thái chứng từ, phạm vi nguồn, điểm cắt và kết quả từng khóa. Từ đó mới kết luận việc nhận lại có tăng số tiền lặp hay không.

**Ranh giới thực hành:** mọi hệ nguồn, chứng từ, request, event, phiên bản, số tiền và quyền được nói tới trong fixture đều là tổng hợp. Không có kết nối SAP, endpoint, tài khoản hoặc bí mật. Không gửi lại DTP, chạy process chain, truy vấn tenant, xóa request, kích hoạt dữ liệu, sửa transformation, cấu hình subscription, triển khai hay phát hành. Mã chỉ chạy các cấu trúc dữ liệu trong bộ nhớ của Node.js. Các nhãn SYN không phải request ID thật của SAP.

Tên bài dùng “nạp lại request” theo câu hỏi kiểm chứng nghiệp vụ. Nó không có nghĩa mọi loại process trong SAP đều có thể tạo một request mới để chạy lại. Phải phân biệt hành vi mô hình trong lab với cơ chế Repair/Repeat mà sản phẩm thực sự hỗ trợ.

## 2. Phân biệt năm danh tính trước khi so số

### 2.1. Request không phải chứng từ

Một báo cáo có thể chứa bảy trạng thái hiện hành nhưng nhật ký nhận tới hai mươi mốt dòng. Điều đó không tự tạo mâu thuẫn: mỗi bảng đang đếm một đối tượng khác nhau.

| Danh tính | Câu hỏi nó trả lời | Có được dùng thay thế không? |
|---|---|---|
| Khóa nghiệp vụ K | Trạng thái hiện hành thuộc dòng chứng từ nào? | Không thay bằng request ID |
| eventId | Thay đổi nguồn nào đang được nói tới? | Không thay bằng số tiền hoặc K đơn lẻ |
| revision của K | Thay đổi này đứng ở phiên bản nào của cùng K? | Không thay bằng giờ nhận |
| request/receipt | Dữ liệu được giao hoặc nhận trong lần nào? | Không làm một sự kiện cũ thành nghiệp vụ mới |
| cut/watermark | Tập đã xử lý tới ranh giới nào theo hợp đồng? | Không thay bằng đồng hồ hiển thị trên màn hình |

Trong tài liệu SAP, Standard aDSO có semantic key cho trạng thái dữ liệu; change log có tọa độ kỹ thuật gồm request, package và record. Key figure còn có thể được ghi theo Overwrite, Add hoặc Not Update. Do vậy, nhìn một request mới không đủ suy ra dữ liệu nghiệp vụ phải tăng thêm. [SAP Learning: Using the Standard DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-the-standard-datastore-object_bfe43684-098b-40fb-ac6f-f9c537d337b1)

Các danh tính eventId, revision và watermark trong bài là hợp đồng do bài tự đặt. Không khẳng định mọi extractor SAP cung cấp trực tiếp các trường ấy hoặc cùng loại bảo đảm. Khi làm việc với nguồn thật, nhóm cần tài liệu đúng provider/release và metadata đã được phép xem để tìm bằng chứng tương đương. Nếu không có, ghi **CHƯA XÁC MINH**.

### 2.2. “Cùng K” có thể là cập nhật, không phải trùng

K là danh tính của trạng thái chứng từ, không phải danh tính bất biến của một thông điệp. Với after-image, K đã có có thể được cập nhật bởi một ảnh mới. Hai ảnh có số tiền giống nhau vẫn có thể khác trạng thái, đơn vị phân bổ hoặc thuộc tính báo cáo.

Giả sử K=F có số tiền 30000 VND, dept=S, status=OPEN, rev=1. E2 đưa F sang rev=2, vẫn 30000 VND và dept=S nhưng status=CLOSED. Một bộ lọc “K và amount đã có thì bỏ” sẽ làm tiền đúng nhưng báo cáo chứng từ mở sai. Đây không phải trường hợp có thể bỏ qua vì “không ảnh hưởng SUM”.

Tương tự, H mới có số tiền 30000 VND bằng F. H có document khác và phải tồn tại riêng. Dedup theo bộ company/currency/amount làm biến mất một chứng từ thật trong fixture.

### 2.3. “Cùng eventId” chỉ an toàn khi cùng nội dung

Trong hợp đồng lab, chữ ký sự kiện gồm sequence, mode, K, revision và toàn bộ payload liên quan. Receipt/request không nằm trong chữ ký nghiệp vụ ấy: gói nhận mới không được tạo một thay đổi mới.

- Cùng eventId, cùng chữ ký: DUPLICATE; ghi nhận đã nhận lại, không áp nghiệp vụ lần nữa.
- Cùng eventId, khác chữ ký: EVENT_CONFLICT; không chấp nhận bên nào theo kiểu “last wins”.
- eventId mới, sequence/revision hợp lệ: xem như sự kiện mới, kể cả amount bằng trước.
- eventId mới nhưng sequence cũ chưa biết: ORDER; không đoán rằng đó là duplicate.
- Không đủ danh tính hoặc bằng chứng thứ tự: HOLD trên hồ sơ, thay vì khẳng định đã chống trùng.

Chuẩn hóa chữ ký cần hợp đồng về kiểu và trường, không chỉ lấy JSON tùy ý do bên gửi sắp xếp. Oracle xây chữ ký bằng danh sách vị trí cố định sau khi kiểm schema. Cùng nội dung nhưng thứ tự khai báo thuộc tính của object khác nhau không tạo xung đột giả.

## 3. Cách cập nhật quyết định việc nhận lại có nguy hiểm thế nào

### 3.1. After-image: thay trạng thái, không cộng ảnh

Với A, baseline=100000, ảnh E1=120000, ảnh E7=125000. Giá trị hiện hành đúng cuối là 125000. Cộng ba ảnh thành 345000 không phải “đã nhận đủ lịch sử”, mà là trả lời sai câu hỏi hiện trạng. Nếu nhận lại E1 và E7 rồi cộng tiếp, kết quả còn có thể thành 590000.

Tài liệu SAP phân biệt loại ảnh và phép ghi tương thích; after-image cần ngữ nghĩa overwrite và thứ tự phù hợp để ảnh cũ không ghi đè ảnh mới. Đây là lý do không dùng một kiểm thử replay duy nhất cho mọi nguồn được gọi chung là delta. [SAP Learning: Identifying Delta Process Properties](https://learning.sap.com/courses/implementing-data-provisioning-in-sap-bw-4hana/identifying-delta-process-properties)

Ngay cả overwrite cũng chưa đủ chứng minh replay an toàn:

1. Một ảnh cũ có thể đến lại sau ảnh mới.
2. Khóa thiếu namespace có thể làm ảnh của công ty này ghi đè công ty khác.
3. Attribute đổi nhưng amount không đổi có thể bị lọc nhầm.
4. Một downstream additive có thể nhận thêm đóng góp dù lớp current vẫn đúng.
5. Dữ liệu đã xóa có thể bị ảnh cũ làm sống lại nếu quên lịch sử phiên bản.

Oracle dùng eventId/chữ ký, sequence và revision để diễn đạt các cổng lab. Không suy rằng cấu hình overwrite của SAP tự cung cấp toàn bộ các cổng này.

### 3.2. Additive: cùng mức chênh lệch có thể phát sinh hai lần hợp lệ

Một ví dụ riêng, không cộng vào bộ after-image phía dưới:

| eventId | Ý nghĩa trong ví dụ riêng | VND tăng/giảm |
|---|---|---:|
| P1 | Ghi nhận nghiệp vụ thứ nhất | 10000 |
| P2 | Ghi nhận nghiệp vụ thứ hai độc lập | 10000 |
| P3 | Điều chỉnh giảm | -2000 |

Tổng đúng của ba sự kiện là 18000 VND. P1 và P2 không được nhập thành một chỉ vì đều +10000. Nhận lại đúng P1 thì tổng vẫn 18000; cộng mù bản nhận lại thành 28000. Dedup theo giá trị tiền thì lại có thể chỉ giữ một +10000 và -2000, thành 8000.

Data Mart aDSO có ngữ nghĩa tổng hợp, không hỗ trợ overwrite key figure như Standard; activation của nó là compression, không phải một cơ chế chung để xóa tác động lặp của mọi dữ liệu đầu vào. [SAP Learning: Using the Data Mart DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-the-data-mart-datastore-object_d21a87ca-4002-418e-a69b-acb3148565d1)

Ví dụ additive nhỏ chỉ minh họa việc giữ danh tính sự kiện khi cộng một lần. Nó không tái hiện record modes, DTP, queue, delta subscription hoặc bảo đảm exactly-once của một sản phẩm.

### 3.3. Repair, Repeat và “giao lại” không đồng nghĩa

SAP phân biệt Repair chạy lại instance đã dừng với Repeat tạo instance mới, tùy process type. Tài liệu process chain nêu trường hợp DTP gắn dữ liệu với request, nên không thể suy rằng cứ tạo request number mới là lặp lại cùng hành động theo cách tương đương. [SAP Learning: Using Process Chains](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-process-chains_b7071e55-3d5e-4a43-bd38-40e549f04918)

Các request SYN_R1_RETRY và SYN_R3_REPACK trong bài chỉ là envelope giả lập để chứng minh thuật toán không dùng tên lần giao làm danh tính nghiệp vụ. Chúng không mô tả một thao tác được hỗ trợ trên SAP và không phải chỉ dẫn tạo DTP request mới.

Trước một bài kiểm thực tế đã được phê duyệt, hồ sơ phải nói rõ đang kiểm repair instance, giao lại packet ở lớp tích hợp, hay lấy một tập nguồn mới cùng phạm vi. Nếu không phân biệt được, không nên dùng một nhãn “rerun PASS” cho cả ba.

## 4. Thiết kế phép kiểm ngoại tuyến trước khi đọc kết quả

### 4.1. Chốt điều không được thay trong phép thử replay

Hai lần nhận chỉ được so như replay nếu cùng:

- Danh tính nguồn, client, company scope và năm.
- Phiên bản hợp đồng grain, schema và quy tắc dấu.
- Manifest sự kiện và nội dung toàn bộ sự kiện.
- Điểm cắt nguồn hoặc ranh giới sequence mà packet tuyên bố.
- Quy tắc xử lý cập nhật/xóa và cách đọc kết quả cuối.
- Snapshot expected độc lập hoặc artifact tham chiếu có thể giải trình.

Không sửa expected theo kết quả đích để đạt PASS. Không nới scope sau khi phát hiện thiếu dòng. Không bỏ dòng zero vì nó làm số dòng khó khớp. Không lấy tổng đã đối soát ở cut104 để chứng nhận payload ở cut107.

Trong fixture, complete manifest là dữ kiện giả lập do đề bài cấp. Oracle có thể chứng minh nó kiểm đủ danh sách đã cấp, không chứng minh nguồn SAP thật đã phát mọi thay đổi ngoài danh sách đó.

### 4.2. So các đại lượng riêng, đừng yêu cầu mọi thứ bất biến

| Đại lượng | Nhận lại đúng E1–E4 | Nhận E5–E7 mới | Nhận lại toàn bộ dưới envelope khác |
|---|---|---|---|
| Receipt count | Tăng 4 | Tăng 3 | Tăng 7 |
| Sự kiện đã áp | Không tăng | Tăng 3 | Không tăng |
| K hiện hành | Không đổi | Có thể đổi theo create/delete | Không đổi |
| Revision/tombstone | Không đổi | Tăng đúng hợp đồng | Không đổi |
| Toàn bộ payload current | Không đổi | Đổi đúng expected | Không đổi |
| Tổng nhóm currency | Không đổi | Đổi theo nghiệp vụ | Không đổi |
| Nhật ký lần nhận | Thêm DUPLICATE | Thêm APPLIED | Thêm DUPLICATE |

Vì receipt được phép tăng, không so cả object chứa receipt để yêu cầu “bằng nhau tuyệt đối”. Oracle có hai fingerprint: core gồm rows, versions, seen và watermark; full thêm receipts để kiểm input không bị sửa khi hàm thất bại. Đây là hai thuộc tính khác nhau.

### 4.3. Negative control là một phần của bằng chứng

Nếu một bộ kiểm chỉ chạy dữ liệu đúng, chưa biết nó có phát hiện lỗi cần quan tâm hay không. Bài chủ động tạo thiếu sự kiện, mất zero, sai bù trừ, đổi nhóm, đổi K, currency sai kiểu, khóa sparse, replay xung đột, revision cũ và lỗi ở cuối batch.

Kết quả mong đợi không chỉ là “có lỗi”. Cần đúng loại lỗi và trạng thái đầu vào không đổi. Nếu batch bị từ chối sau khi đã làm biến đổi một phần state mà người gọi đang giữ, việc thử lại có thể khởi đầu từ một mốc không còn rõ.

Tính bất biến trong oracle là do hàm thuần làm việc trên bản sao. Không suy diễn rằng nó chứng minh transaction, rollback, crash recovery hay tính nguyên tử của SAP.

### 4.4. Sơ đồ các cổng kiểm trong hợp đồng lab

```mermaid
flowchart TD
    A["Baseline và manifest độc lập"] --> B["Kiểm scope, coverage và schema packet"]
    B -->|"Không đạt"| X["FAIL hợp đồng; input không đổi"]
    B -->|"Đạt"| C["Xét từng event trong packet"]
    C --> D{"eventId đã biết?"}
    D -->|"Có"| E{"Toàn chữ ký khớp?"}
    E -->|"Không"| X
    E -->|"Có"| F["Ghi DUPLICATE receipt; core không đổi"]
    D -->|"Chưa"| G{"Sequence và revision kế tiếp?"}
    G -->|"Không"| X
    G -->|"Có"| H["Áp AFTER hoặc DELETE trên bản sao"]
    H --> I["Giữ seen, revision và tombstone"]
    F --> J{"Còn event trong packet?"}
    I --> J
    J -->|"Có"| C
    J -->|"Không"| K["So K, payload và nhóm với expected"]
    K --> L["Kết luận fixture và ghi phần SAP chưa xác minh"]
```

Sơ đồ mô tả hàm thuần của bài, không phải process chain hay màn hình SAP. Nhánh duplicate vẫn đi tiếp tới event sau, nên packet vừa chứa sự kiện cũ vừa chứa sự kiện mới không bị bỏ nguyên gói. Cổng cuối đối chiếu cả danh tính/payload và nhóm, vì các cổng nhận sự kiện không tự chứng minh expected nguồn đã đầy đủ.

## 5. Bộ dữ liệu REPLAY-LAB-v1

### 5.1. Hợp đồng và đơn vị

K có bảy thành phần theo đúng thứ tự:

```text
[source, client, company, fiscalYear, document, item, ledger]
```

Mọi mã là primitive string, giữ số không đầu. Scope là source=LAB_S4, client=100, company thuộc 1000/2000, fiscalYear=2026, ledger=0L. Document có sáu chữ số, item có ba chữ số. Các ràng buộc này là miền của lab, không phải mô tả mọi kiểu mã SAP.

Payload current gồm revision, currency, minor, dept và status. Currency chỉ VND/USD; minor là số nguyên an toàn của JavaScript. Trong lab, VND dùng một đơn vị bằng một đồng; USD dùng cent. Không có tỷ giá và không có phép cộng chéo currency. Dept chỉ N/S, status chỉ OPEN/CLOSED.

- AFTER mang toàn bộ payload hiện hành để thay trạng thái K.
- DELETE chỉ mang K và revision cùng định danh sự kiện/sequence; không mang amount=0.
- Sequence tăng liền từ 101 đến 107 cho sự kiện mới.
- Baseline ở cut100, mỗi K hiện có rev1.
- Revision mới của K phải bằng revision đã biết +1.
- Sau DELETE, giữ revision dưới dạng tombstone logic dù current không còn K.
- eventId duy nhất trong scope hợp đồng; cùng ID/chữ ký được nhận lại, khác chữ ký bị từ chối.

Tombstone là dấu nhớ phiên bản của thuật toán lab, không phải đề xuất tự tạo bảng vật lý trong SAP. Cũng không diễn giải các chuỗi AFTER/DELETE thành record modes SAP đã được xác minh.

### 5.2. Bảng khóa

Những cột source, client, fiscalYear và ledger dưới đây chung cho cả tám K. Chúng vẫn phải có trong khóa thực dùng trong oracle, không được loại vì bảng trình bày đã rút gọn.

| ref | source | client | company | fiscalYear | document | item | ledger |
|---|---|---|---|---|---|---|---|
| A | LAB_S4 | 100 | 1000 | 2026 | 900001 | 001 | 0L |
| B | LAB_S4 | 100 | 1000 | 2026 | 900001 | 002 | 0L |
| C | LAB_S4 | 100 | 1000 | 2026 | 900002 | 001 | 0L |
| D | LAB_S4 | 100 | 1000 | 2026 | 900003 | 001 | 0L |
| E | LAB_S4 | 100 | 2000 | 2026 | 900001 | 001 | 0L |
| F | LAB_S4 | 100 | 1000 | 2026 | 900004 | 001 | 0L |
| G | LAB_S4 | 100 | 1000 | 2026 | 900005 | 001 | 0L |
| H | LAB_S4 | 100 | 1000 | 2026 | 900006 | 001 | 0L |

A và B cùng document nhưng khác item. A và E cùng document/item nhưng khác company. F và H sẽ có số tiền, currency và dept giống nhau sau E2/E3 nhưng vẫn khác document. Ba cặp này phản bác ba cách dedup sai khác nhau.

### 5.3. Baseline C100

| ref | revision | currency | minor | dept | status |
|---|---:|---|---:|---|---|
| A | 1 | VND | 100000 | N | OPEN |
| B | 1 | VND | -20000 | N | OPEN |
| C | 1 | VND | 0 | S | OPEN |
| D | 1 | USD | 5000 | N | OPEN |
| E | 1 | VND | 50000 | N | OPEN |
| F | 1 | VND | 30000 | S | OPEN |
| G | 1 | USD | -1000 | S | OPEN |

C100 có 7 K, trong đó 5 dòng VND tổng 160000 và 2 dòng USD tổng 4000 cent. USD tương ứng40,00 USD; không phải 4000 USD. C là một dòng zero có danh tính và phải tồn tại.

Tổng VND được tính độc lập: 100000 −20000 +0 +50000 +30000 =160000. Tổng USD: 5000 −1000 =4000 cent.

### 5.4. Bảy sự kiện nguồn

| eventId | sequence | mode | ref | revision mới | currency | minor | dept | status |
|---|---:|---|---|---:|---|---:|---|---|
| E1 | 101 | AFTER | A | 2 | VND | 120000 | N | OPEN |
| E2 | 102 | AFTER | F | 2 | VND | 30000 | S | CLOSED |
| E3 | 103 | AFTER | H | 1 | VND | 30000 | S | OPEN |
| E4 | 104 | AFTER | D | 2 | USD | 6500 | N | OPEN |
| E5 | 105 | DELETE | B | 2 | Không gửi | Không gửi | Không gửi | Không gửi |
| E6 | 106 | AFTER | E | 2 | VND | 50000 | S | OPEN |
| E7 | 107 | AFTER | A | 3 | VND | 125000 | N | OPEN |

E2 và E3 cố ý cùng amount, currency, dept nhưng status khác nhau trong bảng: F=CLOSED, H=OPEN. Ngay cả nếu sau đó hai status bằng nhau, K vẫn độc lập. Không lấy bất kỳ tập con payload nào thay danh tính chứng từ.

E5 xóa dòng âm -20000, nên tổng VND tăng 20000. Điều này không có nghĩa DELETE được hiểu là cộng tiền: tổng tăng vì một số âm không còn thuộc current. E6 chuyển E từ N sang S mà không đổi tổng toàn currency. E7 sửa A lần thứ hai để replay E1 cũ không được làm A quay về 120000.

### 5.5. Các envelope giả lập

| Lần nhận | Manifest sequence | eventId theo thứ tự | Vai trò |
|---|---|---|---|
| SYN_R1 | 101–104 | E1, E2, E3, E4 | Nhận mới bốn sự kiện |
| SYN_R1_RETRY | 101–104 | E1, E2, E3, E4 | Cùng sự kiện, cùng payload |
| SYN_R2 | 105–107 | E5, E6, E7 | Nhận mới ba sự kiện |
| SYN_R2_RETRY | 105–107 | E5, E6, E7 | Cùng sự kiện, cùng payload |
| SYN_R3_REPACK | 101–107 | E1, E2, E3, E4, E5, E6, E7 | Gộp lại dưới nhãn nhận mới |

Manifest mang scope, from, to và danh sách eventIds do đề cấp độc lập. Oracle kiểm packet đủ số phần tử, không thiếu slot, không trùng ID, khớp coverage và sequence liên tiếp. Nó không đi tìm thêm sự kiện trên mạng hoặc tự xây expected từ những dòng nhận được.

Bốn envelope đầu tạo 14 receipt:7 APPLIED và 7 DUPLICATE. Khi nhận envelope thứ năm, receipt lên 21, số sự kiện đã áp vẫn 7 và DUPLICATE cộng dồn thành 14.

Một biến thể được kiểm riêng là nhận SYN_R3_REPACK ngay sau C104: E1–E4 là duplicate, E5–E7 là mới. Kết quả phải có 3 APPLIED/4 DUPLICATE và đúng cùng core C107. Điều này chống cách làm sai “đã thấy một event trong packet thì bỏ cả packet”.

## 6. Tự tính snapshot trước khi chạy mã

### 6.1. Snapshot C104 sau SYN_R1

| ref | revision | currency | minor | dept | status |
|---|---:|---|---:|---|---|
| A | 2 | VND | 120000 | N | OPEN |
| B | 1 | VND | -20000 | N | OPEN |
| C | 1 | VND | 0 | S | OPEN |
| D | 2 | USD | 6500 | N | OPEN |
| E | 1 | VND | 50000 | N | OPEN |
| F | 2 | VND | 30000 | S | CLOSED |
| G | 1 | USD | -1000 | S | OPEN |
| H | 1 | VND | 30000 | S | OPEN |

C104 có 8 dòng:6 VND/210000 và 2 USD/5500 cent. VND tăng 20000 do E1 và 30000 do E3. E2 làm thay trạng thái F nhưng không đổi tiền. E4 tăng USD 1500 cent.

Nhận lại SYN_R1 phải giữ nguyên đủ cả tám payload, không chỉ giữ hai tổng. Nếu F quay lại OPEN mà hai tổng không đổi, đó vẫn là FAIL.

### 6.2. Snapshot C107

| ref | revision | currency | minor | dept | status |
|---|---:|---|---:|---|---|
| A | 3 | VND | 125000 | N | OPEN |
| C | 1 | VND | 0 | S | OPEN |
| D | 2 | USD | 6500 | N | OPEN |
| E | 2 | VND | 50000 | S | OPEN |
| F | 2 | VND | 30000 | S | CLOSED |
| G | 1 | USD | -1000 | S | OPEN |
| H | 1 | VND | 30000 | S | OPEN |

B không còn trong current; revision đã biết của B vẫn 2. Có8 K từng xuất hiện nhưng7 K hiện hành. Không cộng số tombstone vào số dòng báo cáo.

C107 có 5 dòng VND tổng 235000 và 2 dòng USD tổng 5500 cent. Tính độc lập từ baseline: 160000 +20000 +30000 +20000 +5000 =235000. USD: 4000 +1500 =5500 cent, tức55,00 USD.

### 6.3. Tổng nhóm cuối và biến động không đổi tổng

| company | currency | dept | Số dòng | sumMinor |
|---|---|---|---:|---:|
| 1000 | VND | N | 1 | 125000 |
| 1000 | VND | S | 3 | 60000 |
| 2000 | VND | S | 1 | 50000 |
| 1000 | USD | N | 1 | 6500 |
| 1000 | USD | S | 1 | -1000 |

Nhóm1000/VND/S có C, F, H nên count=3 dù C=0. Nhóm2000/VND/S chỉ có E. Nếu E còn dept=N sau E6, tổng VND 235000 vẫn khớp nhưng lát cắt bộ phận sai50000.

Không gọi năm dòng tổng hợp này là “năm chứng từ”. Chúng là năm nhóm từ bảy K. Nếu một Query không hiển thị nhóm zero theo quy tắc riêng, hồ sơ phải phân biệt zero-suppression của trình bày với việc mất một K trong dữ liệu trạng thái.

### 6.4. Bảng mốc nhận

| Mốc | Receipts cộng dồn | APPLIED cộng dồn | DUPLICATE cộng dồn | K current | VND | USD-cent |
|---|---:|---:|---:|---:|---:|---:|
| C100 | 0 | 0 | 0 | 7 | 160000 | 4000 |
| Sau SYN_R1 | 4 | 4 | 0 | 8 | 210000 | 5500 |
| Sau SYN_R1_RETRY | 8 | 4 | 4 | 8 | 210000 | 5500 |
| Sau SYN_R2 | 11 | 7 | 4 | 7 | 235000 | 5500 |
| Sau SYN_R2_RETRY | 14 | 7 | 7 | 7 | 235000 | 5500 |
| Sau SYN_R3_REPACK | 21 | 7 | 14 | 7 | 235000 | 5500 |

Tổng tiền C100 và C107 không cần bằng nhau: đã có nghiệp vụ mới. Điều cần giữ bất biến là core trước và sau từng replay tương đương, ở cùng mốc nghiệp vụ. Đó là khác biệt giữa chống nhận lại và cấm dữ liệu thay đổi.

## 7. Oracle Node.js thuần bộ nhớ

Mã dưới đây không đọc/ghi tệp, không gọi mạng, không dùng SAP SDK và không thực hiện thao tác trên hệ thống nguồn. Nó dùng assert của Node.js và structuredClone để diễn đạt một hợp đồng nhỏ. Baseline, events và hai expected snapshots là các literal tách biệt; expected không lấy từ output của applyPacket.

Chỉ hai mode lab AFTER/DELETE được hỗ trợ. Revision và sequence là hàng rào do đề giả định, không được gọi là trường bắt buộc hoặc cách hoạt động phổ quát của SAP. Số tiền đều nhỏ hơn miền số nguyên an toàn; việc cộng trong fixture không thay thế kiểm overflow/decimal của kiểu dữ liệu đích thật.

```javascript
"use strict";
const assert = require("node:assert/strict");
let checks = 0;
const ok = (v, label) => { assert.ok(v, label); checks++; };
const eq = (a, b, label) => { assert.deepEqual(a, b, label); checks++; };
const fail = code => { throw new Error(code); };
const copy = x => structuredClone(x);
const dense = (a, n) => Array.isArray(a) && a.length === n &&
  Array.from({length:n}, (_, i) => i).every(i =>
    Object.prototype.hasOwnProperty.call(a, i));
const fields = (x, names) => x !== null && typeof x === "object" &&
  !Array.isArray(x) &&
  JSON.stringify(Object.keys(x).sort()) === JSON.stringify([...names].sort());
const key = (company, doc, item="001") =>
  ["LAB_S4","100",company,"2026",doc,item,"0L"];
const K = {
  A:key("1000","900001"), B:key("1000","900001","002"),
  C:key("1000","900002"), D:key("1000","900003"),
  E:key("2000","900001"), F:key("1000","900004"),
  G:key("1000","900005"), H:key("1000","900006")
};
const ks = k => JSON.stringify(k);
function validateKey(k) {
  if (!dense(k,7) || !k.every(v => typeof v === "string" && v.length > 0) ||
      !/^\d{4}$/.test(k[2]) || !/^\d{4}$/.test(k[3]) ||
      !/^\d{6}$/.test(k[4]) || !/^\d{3}$/.test(k[5])) fail("KEY");
  if (k[0] !== "LAB_S4" || k[1] !== "100" ||
      !["1000","2000"].includes(k[2]) || k[3] !== "2026" ||
      k[6] !== "0L") fail("SCOPE");
}
function validatePayload(r) {
  if (typeof r.currency !== "string" ||
      !["VND","USD"].includes(r.currency)) fail("CURRENCY");
  if (!Number.isSafeInteger(r.minor)) fail("AMOUNT");
  if (typeof r.dept !== "string" || !["N","S"].includes(r.dept)) fail("DEPT");
  if (typeof r.status !== "string" ||
      !["OPEN","CLOSED"].includes(r.status)) fail("STATUS");
}
const row = (k,rev,currency,minor,dept,status="OPEN") =>
  ({key:copy(k),rev,currency,minor,dept,status});
const baseline = [
  row(K.A,1,"VND",100000,"N"), row(K.B,1,"VND",-20000,"N"),
  row(K.C,1,"VND",0,"S"), row(K.D,1,"USD",5000,"N"),
  row(K.E,1,"VND",50000,"N"), row(K.F,1,"VND",30000,"S"),
  row(K.G,1,"USD",-1000,"S")
];
// These literals are independently specified, not computed by applyPacket.
const expected1 = [
  row(K.A,2,"VND",120000,"N"), row(K.B,1,"VND",-20000,"N"),
  row(K.C,1,"VND",0,"S"), row(K.D,2,"USD",6500,"N"),
  row(K.E,1,"VND",50000,"N"), row(K.F,2,"VND",30000,"S","CLOSED"),
  row(K.G,1,"USD",-1000,"S"), row(K.H,1,"VND",30000,"S")
];
const expected2 = [
  row(K.A,3,"VND",125000,"N"), row(K.C,1,"VND",0,"S"),
  row(K.D,2,"USD",6500,"N"), row(K.E,2,"VND",50000,"S"),
  row(K.F,2,"VND",30000,"S","CLOSED"),
  row(K.G,1,"USD",-1000,"S"), row(K.H,1,"VND",30000,"S")
];
const after = (id,seq,r) => ({id,seq,kind:"AFTER",...copy(r)});
const events = [
  after("E1",101,row(K.A,2,"VND",120000,"N")),
  after("E2",102,row(K.F,2,"VND",30000,"S","CLOSED")),
  after("E3",103,row(K.H,1,"VND",30000,"S")),
  after("E4",104,row(K.D,2,"USD",6500,"N")),
  {id:"E5",seq:105,kind:"DELETE",key:copy(K.B),rev:2},
  after("E6",106,row(K.E,2,"VND",50000,"S")),
  after("E7",107,row(K.A,3,"VND",125000,"N"))
];
const scope = "LAB_S4/100/2026/0L/1000,2000";
const m1 = {scope,from:101,to:104,eventIds:["E1","E2","E3","E4"]};
const m2 = {scope,from:105,to:107,eventIds:["E5","E6","E7"]};
const mall = {scope,from:101,to:107,eventIds:["E1","E2","E3","E4","E5","E6","E7"]};
const packet = (requestId,manifest,es) =>
  ({requestId,manifest:copy(manifest),events:copy(es)});
const p1 = packet("SYN_R1",m1,events.slice(0,4));
const p2 = packet("SYN_R2",m2,events.slice(4));
function canonicalRows(rs) {
  if (!dense(rs,rs.length)) fail("ROWS");
  const seen = new Set();
  const out = [];
  for (const r of rs) {
    if (!fields(r,["key","rev","currency","minor","dept","status"])) fail("ROW_SHAPE");
    validateKey(r.key); validatePayload(r);
    if (!Number.isSafeInteger(r.rev) || r.rev < 1) fail("VERSION");
    const k = ks(r.key);
    if (seen.has(k)) fail("DUPLICATE_KEY");
    seen.add(k);
    out.push([k,r.rev,r.currency,r.minor,r.dept,r.status]);
  }
  return out.sort((a,b) => a[0].localeCompare(b[0]));
}
function init(rs) {
  canonicalRows(rs);
  return {rows:new Map(rs.map(r => [ks(r.key),copy(r)])),
    versions:new Map(rs.map(r => [ks(r.key),r.rev])),
    seen:new Map(),watermark:100,receipts:[]};
}
const sorted = m => [...m].sort((a,b) => a[0].localeCompare(b[0]));
const fingerprint = (s,includeReceipts=false) => JSON.stringify({
  rows:canonicalRows([...s.rows.values()]), versions:sorted(s.versions),
  seen:sorted(s.seen),watermark:s.watermark,
  ...(includeReceipts?{receipts:s.receipts}:{})
});
function validateEvent(e) {
  if (e === null || typeof e !== "object" || Array.isArray(e)) fail("SHAPE");
  if (!["AFTER","DELETE"].includes(e.kind)) fail("MODE");
  const names = ["id","seq","kind","key","rev"];
  if (e.kind === "AFTER") names.push("currency","minor","dept","status");
  if (!fields(e,names)) fail("SHAPE");
  if (typeof e.id !== "string" || !/^E[1-9]\d*$/.test(e.id)) fail("EVENT_ID");
  if (!Number.isSafeInteger(e.seq) || e.seq < 1) fail("SEQUENCE");
  validateKey(e.key);
  if (!Number.isSafeInteger(e.rev) || e.rev < 1) fail("VERSION");
  if (e.kind === "AFTER") validatePayload(e);
}
const signature = e => JSON.stringify([
  e.seq,e.kind,e.key,e.rev,
  ...(e.kind === "AFTER"?[e.currency,e.minor,e.dept,e.status]:[])
]);
function applyPacket(input,p) {
  if (!fields(p,["requestId","manifest","events"]) ||
      typeof p.requestId !== "string" || !/^SYN_[A-Z0-9_]+$/.test(p.requestId)) fail("PACKET");
  const m = p.manifest;
  if (!fields(m,["scope","from","to","eventIds"]) || m.scope !== scope ||
      !Number.isSafeInteger(m.from) || !Number.isSafeInteger(m.to) ||
      m.from < 1 || m.to < m.from) fail("MANIFEST");
  const n = m.to - m.from + 1;
  if (!dense(p.events,n) || !dense(m.eventIds,n)) fail("MANIFEST_LENGTH");
  if (new Set(m.eventIds).size !== n) fail("MANIFEST_COVERAGE");
  for (let i=0;i<n;i++) {
    validateEvent(p.events[i]);
    if (p.events[i].id !== m.eventIds[i]) fail("MANIFEST_COVERAGE");
    if (p.events[i].seq !== m.from+i) fail("MANIFEST_SEQUENCE");
  }
  const s = copy(input); // No mutation of input, even on a late batch failure.
  let applied = 0, duplicate = 0;
  for (const e of p.events) {
    const sig = signature(e), k = ks(e.key);
    if (s.seen.has(e.id)) {
      if (s.seen.get(e.id) !== sig) fail("EVENT_CONFLICT");
      duplicate++;
      s.receipts.push([p.requestId,e.id,"DUPLICATE"]);
      continue;
    }
    if (e.seq !== s.watermark+1) fail("ORDER");
    if (e.rev !== (s.versions.get(k)??0)+1) fail("VERSION");
    if (e.kind === "DELETE") {
      if (!s.rows.has(k)) fail("DELETE_MISSING");
      s.rows.delete(k);
    } else {
      s.rows.set(k,row(e.key,e.rev,e.currency,e.minor,e.dept,e.status));
    }
    s.versions.set(k,e.rev); // Tombstone version survives deletion.
    s.seen.set(e.id,sig);
    s.watermark=e.seq;
    applied++;
    s.receipts.push([p.requestId,e.id,"APPLIED"]);
  }
  return {state:s,applied,duplicate};
}
function totals(rs) {
  const z = {VND:{count:0,sum:0},USD:{count:0,sum:0}};
  for (const r of rs) { z[r.currency].count++; z[r.currency].sum+=r.minor; }
  return z;
}
function groups(rs) {
  const out = {};
  for (const r of rs) {
    const k = [r.key[2],r.currency,r.dept].join("/");
    out[k]??={count:0,sum:0}; out[k].count++; out[k].sum+=r.minor;
  }
  return out;
}
function matches(s,expected,label) {
  eq(canonicalRows([...s.rows.values()]),canonicalRows(expected),label);
}
const s0 = init(baseline), before0=fingerprint(s0,true);
const a = applyPacket(s0,p1), s1=a.state;
eq([a.applied,a.duplicate],[4,0],"R1 counters");
eq(fingerprint(s0,true),before0,"R1 input unchanged");
matches(s1,expected1,"C104 rows");
eq(totals([...s1.rows.values()]),{VND:{count:6,sum:210000},USD:{count:2,sum:5500}},"C104 totals");
const r1 = applyPacket(s1,{...copy(p1),requestId:"SYN_R1_RETRY"});
eq([r1.applied,r1.duplicate],[0,4],"R1 replay counters");
eq(fingerprint(r1.state),fingerprint(s1),"R1 replay core unchanged");
eq(r1.state.receipts.length,8,"R1 replay receipts");
const b = applyPacket(r1.state,p2), s2=b.state;
eq([b.applied,b.duplicate],[3,0],"R2 counters");
matches(s2,expected2,"C107 rows");
eq(totals([...s2.rows.values()]),{VND:{count:5,sum:235000},USD:{count:2,sum:5500}},"C107 totals");
eq(groups([...s2.rows.values()]),{
 "1000/VND/N":{count:1,sum:125000},"1000/VND/S":{count:3,sum:60000},
 "1000/USD/N":{count:1,sum:6500},"2000/VND/S":{count:1,sum:50000},
 "1000/USD/S":{count:1,sum:-1000}
},"C107 groups");
eq(s2.rows.get(ks(K.F)).status,"CLOSED","same-amount update kept");
ok(s2.rows.has(ks(K.F))&&s2.rows.has(ks(K.H)),"equal-valued distinct K kept");
ok(!s2.rows.has(ks(K.B))&&s2.versions.get(ks(K.B))===2,"delete tombstone");
const r2=applyPacket(s2,{...copy(p2),requestId:"SYN_R2_RETRY"});
eq([r2.applied,r2.duplicate],[0,3],"R2 replay counters");
eq(fingerprint(r2.state),fingerprint(s2),"R2 replay core unchanged");
eq(r2.state.receipts.length,14,"14 total receipts");
eq([r2.state.seen.size,r2.state.versions.size,r2.state.watermark],[7,8,107],"events ever K cut");
const repack=packet("SYN_R3_REPACK",mall,events);
const r3=applyPacket(r2.state,repack);
eq([r3.applied,r3.duplicate,r3.state.receipts.length],[0,7,21],"repacked replay");
eq(fingerprint(r3.state),fingerprint(s2),"new request ID is not new business");
const mixed=applyPacket(s1,repack);
eq([mixed.applied,mixed.duplicate],[3,4],"overlapping packet");
eq(fingerprint(mixed.state),fingerprint(s2),"overlap same core");
eq(fingerprint(applyPacket(s0,repack).state),fingerprint(s2),"one packet same core");
function reject(s,p,code,label) {
  const before=fingerprint(s,true);
  assert.throws(()=>applyPacket(s,p),e=>e.message===code,label); checks++;
  eq(fingerprint(s,true),before,label+" input immutable");
}
function alter(p,fn) {const q=copy(p);fn(q);return q;}
reject(s0,alter(p1,p=>p.events.pop()),"MANIFEST_LENGTH","missing delivery");
reject(s0,alter(p1,p=>p.manifest.eventIds[0]="E9"),"MANIFEST_COVERAGE","wrong coverage");
reject(s0,alter(p1,p=>p.events[0].seq=102),"MANIFEST_SEQUENCE","wrong declared order");
reject(s0,alter(p1,p=>p.events[0].kind="ADD"),"MODE","unknown mode");
reject(s0,alter(p1,p=>p.events[0].currency=["VND"]),"CURRENCY","currency array");
reject(s0,alter(p1,p=>p.events[0].minor="120000"),"AMOUNT","string money");
reject(s0,alter(p1,p=>p.events[0].minor=Number.MAX_SAFE_INTEGER+1),"AMOUNT","unsafe money");
reject(s0,alter(p1,p=>delete p.events[0].key[3]),"KEY","sparse key");
reject(s0,alter(p1,p=>p.events[0].key[1]=100),"KEY","numeric code");
reject(s0,alter(p1,p=>p.events[0].key[1]="200"),"SCOPE","wrong client");
reject(s0,alter(p1,p=>delete p.events[0].status),"SHAPE","missing status");
reject(s1,alter(p2,p=>p.events[0].minor=0),"SHAPE","delete with money");
reject(s0,alter(p1,p=>p.events[0].rev=1),"VERSION","old revision");
reject(s0,p2,"ORDER","gap before R2");
reject(s1,alter(p1,p=>p.events[0].minor=999),"EVENT_CONFLICT","conflicting replay");
reject(s1,alter(p2,p=>p.events[2].rev=8),"VERSION","late batch error");
const single = e => packet("SYN_NEG",{scope,from:e.seq,to:e.seq,eventIds:[e.id]},[e]);
reject(s2,single({...copy(events[0]),id:"E8"}),"ORDER","unknown old event");
reject(s2,single({id:"E8",seq:108,kind:"DELETE",
 key:key("1000","999999"),rev:1}),"DELETE_MISSING","delete nonexistent");
reject(s2,single(after("E8",108,row(K.B,2,"VND",-20000,"N"))),"VERSION","stale recreate");
reject(s2,single({...copy(events[0]),seq:108}),"EVENT_CONFLICT","same ID new sequence");
const statusOnly=applyPacket(s2,single(after("E8",108,row(K.A,4,"VND",125000,"N","CLOSED"))));
eq([statusOnly.applied,statusOnly.duplicate],[1,0],"new same-amount event applied");
eq(statusOnly.state.rows.get(ks(K.A)).status,"CLOSED","new payload kept");
eq(totals([...statusOnly.state.rows.values()]),totals(expected2),"same total not duplicate");
const offset=copy(expected2); offset[0].minor+=100; offset[6].minor-=100;
eq(totals(offset),totals(expected2),"offset total unchanged");
assert.notDeepEqual(canonicalRows(offset),canonicalRows(expected2)); checks++;
const noZero=expected2.filter(r=>ks(r.key)!==ks(K.C));
eq(totals(noZero).VND.sum,235000,"zero omitted preserves money");
assert.notDeepEqual(canonicalRows(noZero),canonicalRows(expected2)); checks++;
const moved=copy(expected2); moved[3].dept="N";
eq(totals(moved),totals(expected2),"wrong department preserves money");
assert.notDeepEqual(groups(moved),groups(expected2)); checks++;
const wrongK=copy(expected2); wrongK[1].key=key("1000","900099");
eq(totals(wrongK),totals(expected2),"substituted zero key preserves totals");
assert.notDeepEqual(canonicalRows(wrongK),canonicalRows(expected2)); checks++;
assert.throws(()=>canonicalRows([...copy(expected2),copy(expected2[0])]),
 e=>e.message==="DUPLICATE_KEY"); checks++;
// Separate additive example, not added to the main after-image dataset.
const additions=[
 {id:"P1",currency:"VND",minor:10000},
 {id:"P2",currency:"VND",minor:10000},
 {id:"P3",currency:"VND",minor:-2000}
];
function sumOnce(es) {
  const seen=new Map();let total=0;
  for(const e of es) {
    if(!fields(e,["id","currency","minor"]) || typeof e.id!=="string" ||
      !/^P[1-9]\d*$/.test(e.id) || e.currency!=="VND" ||
      !Number.isSafeInteger(e.minor)) fail("ADD_SCHEMA");
    const sig=JSON.stringify([e.currency,e.minor]);
    if(seen.has(e.id)) {
      if(seen.get(e.id)!==sig) fail("ADD_CONFLICT");
    } else {seen.set(e.id,sig);total+=e.minor;}
  }
  return {events:seen.size,total};
}
eq(sumOnce(additions),{events:3,total:18000},"equal additive events legitimate");
eq(sumOnce([...additions,copy(additions[0])]),{events:3,total:18000},"additive replay once");
eq([...additions,additions[0]].reduce((n,e)=>n+e.minor,0),28000,"naive additive repeated");
assert.throws(()=>sumOnce([...additions,{...additions[0],minor:999}]),
 e=>e.message==="ADD_CONFLICT"); checks++;
console.log("PASS",checks,"checks; after-image final: 7 rows, VND235000, USD5500 cent;",
 "14 receipts/7 applied/7 duplicate; repack:21 receipts/14 duplicate;",
 "additive separate:3 events/VND18000.");
```

Kết quả chuẩn của khối mã:

```text
PASS 79 checks; after-image final: 7 rows, VND235000, USD5500 cent;
14 receipts/7 applied/7 duplicate; repack:21 receipts/14 duplicate;
additive separate:3 events/VND18000.
```

Dòng console được trình bày xuống dòng cho dễ đọc; Node in nó trên một dòng. Các checks đếm assertion của fixture, không phải 79 chức năng SAP được chứng nhận. Hai ví dụ after-image và additive giữ expected và tổng riêng; tuyệt đối không cộng18000 của ví dụ additive vào235000 của current after-image.

## 8. Đọc bằng chứng mà oracle tạo ra

### 8.1. Không tăng lặp là bất biến của kết quả nghiệp vụ

Sau SYN_R2_RETRY, core giữ nguyên snapshot C107:7 current,8 ever K,7 event đã áp, watermark107, tombstone B=2. Receipts tăng từ 11 lên 14. Nếu yêu cầu cả nhật ký lần nhận không thay đổi thì phép kiểm đặt sai tiêu chí.

Fingerprint core còn giữ cả phiên bản và tập chữ ký sự kiện, không chỉ SUM. Nhờ vậy, replay không được âm thầm đổi khả năng chặn ảnh cũ hoặc quên rằng E1 từng được nhận.

Cùng một trạng thái tiền không nhất thiết có cùng bằng chứng. Hai triển khai có thể cho 235000 VND hôm nay nhưng một bên không lưu được danh tính cần cho nhận lại sau này. Oracle chỉ cho thấy cách biểu diễn bằng chứng trong bộ nhớ; thiết kế thật còn phải xác định nơi lưu, vòng đời và khôi phục đã được phê duyệt.

### 8.2. Thay envelope không biến sự kiện cũ thành nghiệp vụ mới

SYN_R3_REPACK dùng requestId khác, manifest dài hơn, nhưng chứa đúng E1–E7 đã biết. Kết quả0 APPLIED/7 DUPLICATE chứng minh hàm không lấy requestId làm khóa nghiệp vụ.

Một implementation đặt requestId vào K current có thể làm số dòng tăng mà không lộ ngay khi báo cáo chọn “request mới nhất”. Một implementation cộng tiền theo mỗi lần packet hoàn tất lại có thể làm tổng tăng. Cần so ngay tại tầng trạng thái và tại tầng báo cáo theo đúng grain, không chỉ thử một màn hình có filter che dữ liệu cũ.

Ngược lại, repack sau C104 có bốn cũ và ba mới. Hành vi đúng là xử lý từng sự kiện theo danh tính, không loại nguyên packet vì thấy một phần trùng, cũng không áp lại nguyên packet vì có một phần mới.

### 8.3. Cùng số tiền không chứng minh là duplicate

Hai phép thử trong mã tách điều này:

- E2 thay F sang CLOSED ở amount30000; phải APPLIED.
- Một E8 riêng sau C107 thay A sang CLOSED ở amount125000, rev4, seq108; vẫn APPLIED dù tổng currency không đổi.

E8 là ca kiểm riêng phát sinh từ bản sao C107; không cộng nó vào bảng mốc C107 và không đổi expected2. Nó chứng minh cổng replay dựa trên danh tính/chữ ký, không dựa trên việc amount bằng trạng thái cũ.

F/H khác K nên cả hai phải tồn tại. Nếu dedup theo amount, currency và dept, một dòng có thể biến mất. Nếu dedup theo K và amount, cập nhật status vẫn có thể mất. Phải biết đang giải quyết trùng thông điệp hay đang hợp nhất trạng thái chứng từ.

### 8.4. Các ca âm và lý do phải giữ đầu vào

| Nhóm phản chứng | Mã mong đợi trong oracle | Bằng chứng cần đọc |
|---|---|---|
| Bỏ một event khỏi packet | MANIFEST_LENGTH | Không nhận packet thiếu như đầy đủ |
| Đổi ID khai báo nhưng không đổi event | MANIFEST_COVERAGE | Manifest và dữ liệu phải cùng danh sách |
| Sequence trái vị trí đã khai báo | MANIFEST_SEQUENCE | Không tự sắp lại để che lỗi |
| Mode ngoài hợp đồng | MODE | Không mặc định mode lạ thành AFTER |
| Currency là array | CURRENCY | Không ép kiểu để chấp nhận một mã có vẻ đúng |
| Amount là string hoặc vượt safe integer | AMOUNT | Không cộng chuỗi/làm tròn mất bằng chứng |
| Key thiếu slot hoặc có mã số thay chuỗi | KEY | Không để JSON biến khóa khuyết thành một K mới |
| Client sai scope | SCOPE | Không nhận một nguồn khác vào cùng kết luận |
| AFTER thiếu status, DELETE mang money | SHAPE | Phân biệt ảnh đầy đủ với ảnh xóa |
| Revision không đúng bước kế tiếp | VERSION | Không đoán phiên bản mới nhất từ giờ nhận |
| R2 đến khi chưa xử lý R1 | ORDER | Không báo cut107 đầy đủ khi thiếu 101–104 |
| Cùng eventId khác payload/sequence | EVENT_CONFLICT | Không tự ưu tiên lần nhận cuối |
| DELETE K chưa tồn tại | DELETE_MISSING | Không coi mọi xóa lạ là thành công yên lặng |

Tên mã do bài tự đặt, không phải message class hoặc error code SAP. Mỗi lần reject kiểm lại full fingerprint của input. Ca “late batch error” cố ý làm sai E7 khi E5/E6 hợp lệ: hàm được phép làm việc trên bản sao rồi ném lỗi, nhưng state mà người gọi giữ không được đổi một phần.

Điều này không phải cơ chế phục hồi production. Nó không kiểm crash ở giữa commit, hai worker cùng ghi, transaction giữa state và seen, hay retry sau lỗi mạng. Không đưa kết quả này làm bằng chứng exactly-once end-to-end.

### 8.5. Tại sao khóa sparse là lỗi thật ở cấp object lab?

Một array có length=7 nhưng thiếu slot ở vị trí3 vẫn có thể vượt qua array.every: phương thức này bỏ qua slot khuyết. Nếu chỉ kiểm length rồi every cho kiểu chuỗi, khóa thiếu fiscalYear có thể bị chấp nhận.

Hàm dense kiểm từng index có own property trước khi validateKey đọc kiểu/miền. Ca negative xóa key[3] phải trả KEY. Đây là bảo vệ schema object trong ví dụ JavaScript, không phải tuyên bố dữ liệu SAP đang có lỗi sparse array.

Tương tự, currency=["VND"] không được coi là "VND". Mã kiểm primitive string trước khi đối chiếu miền. Hợp đồng dữ liệu cần cách xử lý rõ ràng cho kiểu sai thay vì để ngôn ngữ lập trình ép kiểu ngầm.

## 9. So đúng từng K trước khi kết luận báo cáo đúng

### 9.1. Bốn lớp đối chiếu cần tách

| Lớp | So gì? | Vì sao SUM chưa đủ? |
|---|---|---|
| Schema | Kiểu, miền, khóa đầy đủ và ảnh đúng shape | Một currency ép kiểu có thể vẫn hiện giống mã đúng |
| Danh tính | Missing, extra, duplicate occurrence của K | Bỏ zero hoặc thay zero bằng K khác vẫn giữ tiền |
| Payload | Revision, currency, minor, dept, status trên giao K | Đổi dept hoặc status không nhất thiết đổi tổng |
| Tổng hợp | Count và sum theo company/currency/dept | Sai bù trừ có thể qua tổng nhóm nhưng sai từng chứng từ |

Các hàm canonicalRows và groups là hai phép kiểm khác nhau. canonicalRows từ chối K trùng trong một snapshot nhận từ ngoài; Map current tự nó chỉ giữ một giá trị cho mỗi key, nên không dùng tính chất của Map để tuyên bố dữ liệu xuất ra không bao giờ có duplicate.

Expected rows được khai báo riêng với input events. Ngoài ra, số tiền và count trong các bảng mục6 được tính tay. Hai lớp ấy giúp tránh việc vừa dùng cùng hàm apply để tạo kết quả vừa dùng chính kết quả ấy làm expected.

### 9.2. Bốn ứng viên có tổng đúng nhưng không được nghiệm thu

**Bù trừ A/H.** Tăng A từ 125000 lên 125100 và giảm H từ 30000 xuống29900. VND vẫn 235000, USD vẫn 5500 cent, số dòng vẫn 7. Hai payload sai; full-row comparison phải FAIL. Nếu hai dòng cùng nhóm báo cáo thì thậm chí tổng nhóm đó vẫn có thể đúng.

**Mất C.** Bỏ dòng zero C. VND vẫn 235000 nhưng còn 6 current. Đây là thiếu một danh tính hợp lệ, không phải tối ưu lưu trữ vô hại. Hành vi trình bày Query khác với việc xóa trạng thái khỏi snapshot expected.

**Đổi department E.** Giữ E ở N thay vì S. Số dòng và tổng theo currency không đổi. Nhóm2000/VND/N xuất hiện sai, nhóm2000/VND/S thiếu 50000. Không chữa bằng cách gộp N và S cho biểu đồ “đỡ lệch”.

**Thay K của C.** Giữ payload0 nhưng đổi document900002 thành 900099. Count/sum đều giữ nguyên, nhưng thiếu K thật và có K thừa. Đối chiếu danh tính bắt được điều mà đối chiếu currency count/sum không thấy.

Thêm một bản sao của A trong output cũng phải bị phát hiện như duplicate occurrence. Nếu ứng dụng đọc output vào Map trước khi kiểm duplicate, nó có thể tự xóa bằng chứng lỗi rồi mới so. Vì vậy validator snapshot kiểm trùng trên mảng đầu vào trước khi canonical hóa.

### 9.3. Không lấy một cut để chứng minh cut khác

C104 có 8 dòng, VND 210000; C107 có 7 dòng, VND 235000. So hai mốc rồi thấy tiền khác không phải bằng chứng retry làm tăng lặp: giữa chúng có E5/E6/E7 mới hợp lệ.

Phép thử phải ghi rõ “trước replay” và “sau replay” ở cùng tập sự kiện đã áp. Bảng mốc receipt cho thấy chính xác các cặp cần bất biến: sau R1 với sau R1_RETRY; sau R2 với sau R2_RETRY; sau R2_RETRY với sau R3_REPACK.

Nếu downstream vẫn ở cut104 trong khi current ở107, hồ sơ ghi **CHƯA CÙNG CUT**. Không sửa tổng expected thành 210000 để đạt khớp và không suy rằng upstream đã mất dữ liệu. Cần bằng chứng ranh giới đã truyền tới downstream theo luồng được phép.

## 10. Sản phẩm mẫu: hồ sơ bàn giao REPLAY-LAB-v1

### 10.1. Hồ sơ tối thiểu có thể đọc lại

| Thành phần | Giá trị của bài |
|---|---|
| ID hợp đồng | REPLAY-LAB-v1 |
| Loại dữ liệu chính | Full AFTER và DELETE tường minh theo hợp đồng lab |
| Scope | LAB_S4/client100/year2026/ledger0L/company1000,2000 |
| Grain current | Một dòng trạng thái cho mỗi K bảy thành phần |
| Baseline/cut cuối | C100 → C107 |
| Expected | Bảng C104, C107 và năm nhóm cuối, độc lập với output |
| Danh tính thay đổi | E1–E7, sequence101–107, revision theo K |
| Replay | Nhận lại hai packet và repack toàn bộ dưới envelope khác |
| Kết quả bốn lần đầu |14 receipt,7 applied,7 duplicate,7 current,8 ever K |
| Kết quả repack |21 receipt,7 applied,14 duplicate, core không đổi |
| Đơn vị cuối |VND 235000;USD 5500 cent; không quy đổi |
| Ngoại lệ kiểm |Schema, coverage, order, version, conflict, delete và ứng viên tổng đúng nhưng chi tiết sai |
| Trạng thái |PASS_LOGIC_FIXTURE_ONLY |
| Chưa được xác nhận |SAP provider, metadata thực, authorization, runtime, đồng thời, lưu bền, hiệu năng, downstream |
| Người ký nghiệp vụ/SAP thật |Chưa có; không được tự điền đã phê duyệt |

Một artifact có thể giữ các snapshot và manifest được cấp cùng kết quả assertion, đủ để người rà soát tính lại. Không cần hostname, user ID thật, mật khẩu, token, dữ liệu khách hàng hoặc raw của hệ thống sản xuất.

### 10.2. Ba loại kết luận khác nhau

**PASS_LOGIC_FIXTURE_ONLY:** khớp đủ K/payload/currency groups, replay core bất biến, sự kiện mới cùng amount vẫn được áp, negative controls phát hiện lỗi. Đây là kết luận mà bài có thể đưa ra.

**FAIL_LOGIC_FIXTURE:** một ứng viên bị nhân tiền, mất zero, đổi K, mất cập nhật status, sai phiên bản hoặc nhận conflict. Giữ bằng chứng expected/actual và mã lỗi; không sửa expected để né phản chứng.

**HOLD_EVIDENCE:** thiếu provider/release, scope/cut, manifest độc lập, mapping, quyền hoặc bằng chứng downstream. Đây là thiếu căn cứ để đưa kết luận hệ thống, không phải bằng chứng chắc chắn SAP bị lỗi.

Không đánh PASS chỉ vì stdout có chữ PASS nếu code đã bị rút mất negative test, expected được sinh từ output hoặc đầu vào không còn đúng fixture. Phiên bản mã và fingerprint nội dung cần đi cùng kết quả khi người khác tái kiểm.

### 10.3. Vì sao hồ sơ chọn những cách này?

- **Giữ bảy chiều K:** phân biệt A/B theo item, A/E theo company và nguồn/client/year/ledger theo namespace; tránh gộp tình cờ do dữ liệu mẫu nhỏ.
- **Giữ payload đầy đủ:** bắt E2/E6 và sai bù trừ, thay vì chỉ nhìn một tổng đúng.
- **Tách receipt khỏi event:** cho phép nhật ký lần nhận tăng nhưng không nhân hiệu ứng nghiệp vụ.
- **Giữ revision sau xóa:** không để ảnh cũ làm B sống lại; không biến delete thành zero.
- **Expected literal độc lập:** không dùng chính applyPacket để “chứng minh” nó đúng.
- **Kiểm repack và overlap:** chứng minh thay request envelope không làm thay danh tính, đồng thời không bỏ sự kiện mới khi packet trộn cũ/mới.
- **Không thực hiện SAP runtime:** giữ đúng phạm vi bằng chứng hiện có; không tạo tác động thật chỉ để minh họa bài học.

Các lựa chọn này là lý do thiết kế của artifact lab, không phải khuyến nghị bật một cấu hình cho mọi aDSO. Một nguồn không có eventId/revision tương đương cần thiết kế kiểm chứng khác, không được tự bịa chúng rồi gọi là dữ liệu nguồn.

### 10.4. Nghiệm thu một kịch bản đầu-cuối

**Bối cảnh:** người rà soát dữ liệu muốn biết nhận lại cùng tập thay đổi có tăng tiền hoặc làm lùi status/phiên bản hay không. Đầu vào cố định là C100, K ở mục 5.2, E1–E7, manifest hai packet và expected C104/C107 độc lập. Sản phẩm bàn giao là hồ sơ mục 10.1 kèm bảng mốc mục 6.4, snapshot và năm nhóm mục 6, kết quả oracle cùng các quyết định dưới đây. Không có đối tượng SAP được kết nối hay sửa đổi.

Phần kết luận đã điền của hồ sơ ghi: **PASS_LOGIC_FIXTURE_ONLY**; C107 có 7 current/8 ever K, B vắng nhưng revision 2 được nhớ, F=CLOSED, E ở S và H tồn tại riêng. Bốn lần nhận có 14 receipt=7 APPLIED+7 DUPLICATE; repack lên 21 receipt/14 DUPLICATE mà core không đổi. VND đạt 5 dòng/235000; USD đạt 2 dòng/5500 cent; năm nhóm đúng cả count/sum. Đối chiếu toàn K/revision/currency/minor/dept/status khớp expected độc lập. Quyền, metadata/release provider, lưu bền, đồng thời và downstream thật đều **CHƯA XÁC MINH**, không có chữ ký chấp thuận vận hành.

Ba nhánh ngoại lệ không bị gộp vào kết quả đạt: replay E1 có minor999 là **FAIL hợp đồng**, không dùng last-wins; snapshot bỏ C zero là **FAIL đầy đủ** dù tiền đúng; downstream chỉ có cut104 là **HOLD chưa cùng cut**, không sửa expected C107 để làm khớp. Nếu không còn bằng chứng xác định cùng sự kiện hay cùng scope, hồ sơ cũng giữ HOLD thay vì suy ra replay từ số tiền bằng nhau.

| ID | Given | When | Then |
|---|---|---|---|
| AC1 | C100 và đủ E1–E4 theo manifest | Nhận SYN_R1 rồi nhận lại đúng packet | C104 có 8 K/210000 VND/5500 USD-cent; lần sau 0 APPLIED/4 DUPLICATE, core giữ nguyên, receipt lên 8 |
| AC2 | Sau R1_RETRY, còn E5–E7 đúng hợp đồng | Nhận R2 và replay R2 | C107 khớp từng dòng; 14 receipt/7 APPLIED/7 DUPLICATE, B vắng và C zero còn |
| AC3 | C107 và toàn E1–E7 đã biết | Nhận SYN_R3_REPACK có envelope mới | 0 APPLIED/7 DUPLICATE; receipt lên 21, core/phiên bản/seen/cut107 không đổi |
| AC4 | Nhánh riêng đang ở C104 | Nhận REPACK gồm bốn cũ/ba mới | 3 APPLIED/4 DUPLICATE; tổng receipt 11, cùng core C107, không bỏ cả packet |
| AC5 | E2 mới hoặc H mới có số tiền bằng trước | Kiểm toàn danh tính và payload | E2 giữ F=CLOSED, H tồn tại độc lập; chỉ replay nguyên E2 mới DUPLICATE |
| AC6 | E1 cùng ID đổi minor hoặc E7 sai revision ở cuối batch | Hàm từ chối theo cổng tương ứng | EVENT_CONFLICT hoặc VERSION; full fingerprint input không đổi, không ghi PASS từ một kết quả nửa batch |

## 11. Giới hạn phải giữ khi chuyển từ lab sang một hệ thống được phép kiểm

### 11.1. “Đã nhớ event” cần sống qua lỗi và có vòng đời được phép

Trong bộ nhớ, seen tồn tại cùng state nên replay E1 được nhận ra. Sau khi process kết thúc, tất cả biến mất. Không có lưu bền, commit nguyên tử, chống hai consumer áp cùng lúc hoặc cơ chế xác minh khi kết quả lần trước chưa rõ.

Một thiết kế thật cần bằng chứng tương ứng cho:

- Danh tính và hợp đồng của provider thực.
- Tính đầy đủ của baseline và boundary delta.
- Tọa độ request/load/activation và quan hệ downstream.
- Cách xác định điều đã commit khi lần gọi trước không có kết quả rõ.
- Thời hạn giữ các bằng chứng nhận lại và điều kiện phục hồi trong phạm vi đã được phê duyệt.
- Kiểm soát truy cập và cách ẩn dữ liệu không cần thiết trong log.

Danh sách này là yêu cầu hồ sơ, không phải chỉ dẫn thao tác hệ thống. Không tự tăng retention, mở quyền, thay cấu hình queue hoặc giữ raw vô hạn vì bài có một Map tên seen.

### 11.2. Đúng current chưa tự chứng minh đúng change log và downstream

Tài liệu cập nhật Standard aDSO cho thấy activation có quan hệ giữa inbound, active và change log; ảnh thay đổi gắn với thời điểm activation. Như vậy, kiểm một snapshot current không tự xác nhận mọi biên truyền tiếp đều đúng. [SAP Learning: Updating Transactional Data in a Standard DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/updating-transactional-data-in-a-standard-datastore-object_dfc01b66-d50d-4c7c-806f-bf5832213497)

Bài không tạo manifest change log vật lý, không khẳng định số row của nó bằng 7 event hoặc14 receipt. Nếu một bài kiểm được phép sau này xét downstream additive, cần expected đóng góp theo nhóm và cut riêng, rồi kiểm replay ở biên đó. Không lấy đúng tiền current làm giấy chứng nhận chống lặp end-to-end.

Cũng không đọc trực tiếp các bảng sinh tự động như một giao diện tích hợp được hỗ trợ chỉ vì tài liệu minh họa chúng. Bằng chứng thực cần đến từ công cụ/contract được hỗ trợ và quyền phù hợp.

### 11.3. Không “dọn rồi nạp lại” để làm phép thử dễ hơn

Xóa dữ liệu rồi nạp từ đầu có thể khiến tổng cuối trông đúng nhưng không kiểm được hành vi replay trong trạng thái thật đã có dữ liệu. Nó còn có thể ảnh hưởng request mới hơn hoặc đích nhận delta.

SAP mô tả rollback request Standard phụ thuộc change log và trình tự request; các đích delta liên quan cần được xét. Data Mart đã compression không còn cùng khả năng thao tác riêng theo request. Vì thế rollback không phải bước dọn mặc định của phép thử này. [SAP Learning: Administrating DataStore Objects (advanced)](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/administrating-datastore-objects-advanced-_c7b8c197-57da-4554-99c5-8e6b29554b0f)

Nếu đề cập phục hồi request đã activation, chỉ đặt trong cấu hình Standard với Write Change Log và các phụ thuộc có bằng chứng. Không áp lời hứa ấy sang Data Mart. Bài không thực hiện rollback, xóa request hay thay trạng thái kỹ thuật để buộc một hành động chạy.

Đối với phục hồi riêng từng request, nguồn SAP trên mô tả lựa chọn **Activate Request by Request**. Vì vậy không suy rằng bất kỳ cấu hình Standard nào cũng phục hồi độc lập từng load request; phải giữ đúng quan hệ load/activation và điều kiện log, request mới hơn cùng đích delta liên quan.

### 11.4. Không suy xóa từ một tập FULL chưa chứng minh đầy đủ

Fixture dùng E5 DELETE tường minh. Vắng B sau E5 có căn cứ sự kiện; không cần giả lập Snapshot Support.

Nếu thay nguồn bằng FULL hiện trạng, một K vắng chỉ có thể được đánh giá theo hợp đồng đầy đủ/cùng scope, filter, cut. Một partition chưa tới hoặc bộ lọc bị hẹp không chứng minh K đã bị xóa. Tài liệu SAP mô tả Snapshot Support trong phạm vi nguồn FULL hiện trạng và nhận diện dòng không còn; điều đó không hợp thức hóa dùng một tập thiếu làm snapshot chuẩn. [SAP Learning: Use Field-Based Modeling in Snapshot Scenarios](https://learning.sap.com/courses/implementing-modeling-scenarios-in-sap-bw-4hana/use-field-based-modeling-in-snapshot-scenarios_a4887ed2-c7f6-466d-aaec-9f5d926ffd97)

Nguồn Snapshot Support này hỗ trợ phân biệt khái niệm, không được dùng để tuyên bố tính năng đã được bật hoặc phù hợp hệ thống thật. Các lựa chọn phụ thuộc release/cấu hình thực tế phải được xác minh riêng.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
|---|---|---|
| Đưa requestId vào K hoặc dùng nó để nhận diện nghiệp vụ mới | REPACK đổi envelope có thể tạo thêm trạng thái hoặc tiền dù E1–E7 không đổi | Giữ K bảy chiều, E/chữ ký và receipt riêng; AC3 phải giữ core dù receipt tăng |
| Dedup bằng K+amount hoặc currency+amount | Mất cập nhật CLOSED của F hoặc mất H hợp lệ có cùng 30000 | So eventId/chữ ký và phiên bản; kiểm đồng thời F=CLOSED và H tồn tại |
| Bỏ cả packet khi thấy E1 đã có | Packet overlap còn E5–E7 mới, nên dừng sai ở C104 | Kiểm từng E; nhánh C104→REPACK phải 3 APPLIED/4 DUPLICATE và đạt C107 |
| Replay ảnh AFTER bằng cách cộng vào current | Nhầm ảnh trạng thái với chênh lệch; riêng A có thể thành345000 trước cả replay | Chốt mode của provider và phép ghi tương thích; lab thay trọn payload, không cộng after-image |
| Nhận cùng ID khác payload theo last-wins | Mất bằng chứng nội dung đã được chấp nhận; current có thể bị ảnh xung đột làm sai | Trả EVENT_CONFLICT, giữ input và hai chữ ký để giải trình trong phạm vi được phép |
| Chỉ so SUM rồi bỏ zero, gộp namespace hoặc bỏ status | Tiền vẫn đúng nhưng thiếu K=C, sai company/dept hoặc danh sách chứng từ mở | So danh tính/multiplicity, full payload rồi count/sum từng nhóm; không canonical hóa qua Map trước kiểm duplicate |
| So C104 với C107 rồi gọi phần tăng là do retry | Trộn replay với ba sự kiện mới hợp lệ, dẫn tới chặn nghiệp vụ mới | Gắn mỗi so sánh vào cùng cut/tập E; giữ riêng các cặp trước/sau replay trong bảng mốc |
| Dọn dữ liệu, xóa request hoặc coi PASS bộ nhớ là exactly-once SAP | Phép thử không còn kiểm trạng thái đã có; còn bỏ qua log, đích delta, quyền và lưu bền | Không thao tác hệ thống trong bài; lập hồ sơ thiếu bằng chứng, phân biệt Repair/Repeat và phục hồi Standard có log với Data Mart |

## Bài thực hành

Các bài dùng dữ liệu tổng hợp đã cấp. Không thực hiện nạp SAP, gọi API, thay request, chạy DTP hay sửa hệ thống. Viết kết quả trước rồi đối chiếu phần lời giải.

### Bài 1. Gọi đúng tên các số đếm

**Đầu vào:** baseline7 K, E1–E7 và bốn envelope đầu ở mục5.5.

**Yêu cầu:** tính receipt, APPLIED, DUPLICATE, current K, ever K và watermark sau SYN_R2_RETRY. Giải thích vì sao mỗi con số có ý nghĩa khác nhau.

**Đầu ra:** một dòng sáu số có nhãn, kèm hai câu phản bác “14 receipt nghĩa là 14 chứng từ” và “có 8 K từng xuất hiện nên current phải 8”.

### Bài 2. Tính snapshot và tiền sau từng nhóm

**Đầu vào:** baseline, bảy sự kiện, quy tắc AFTER/DELETE.

**Yêu cầu:** tính C104 và C107 theo K, revision, amount, dept, status; tính count và sum riêng VND/USD. Giải thích vì sao DELETE ở E5 làm VND tăng.

**Đầu ra:** hai bảng snapshot và hai dòng count/sum theo currency. Không có tổng tiền chéo currency.

### Bài 3. Cùng tiền nhưng ba ý nghĩa

**Đầu vào:** F rev1/OPEN/30000, E2 đổi sang rev2/CLOSED/30000, E3 tạo H/30000 và replay nguyên E2.

**Yêu cầu:** phân loại từng thay đổi/lần nhận là APPLIED hoặc DUPLICATE. Chỉ ra field nào làm phương pháp K+amount không đủ và vì sao dedup theo currency+amount làm mất H.

**Đầu ra:** bảng ba quyết định cùng lý do và payload cuối của F/H.

### Bài 4. Overlap packet cũ/mới

**Đầu vào:** state C104, sau đó nhận SYN_R3_REPACK với E1–E7 đúng payload.

**Yêu cầu:** dự đoán số applied/duplicate của packet, core cuối và receipt count cuối trong nhánh riêng này. So với trường hợp nhận cùng packet từ C100.

**Đầu ra:** hai dòng kết quả; giải thích vì sao không được bỏ cả packet khi thấy E1 đã có.

### Bài 5. Tổng đúng nhưng snapshot sai

**Đầu vào:** expected C107 và bốn biến thể: A+100/H−100; bỏ C; E giữ dept=N; C đổi document thành 900099.

**Yêu cầu:** tính chỉ số nào vẫn đúng, chỉ số nào sai và lớp đối chiếu nào bắt được. Không được kết luận chỉ từ VND 235000/USD 5500.

**Đầu ra:** bảng bốn hàng gồm count/sum/danh tính-payload/nhóm và quyết định.

### Bài 6. Từ chối mà không làm bẩn baseline

**Đầu vào:** C104, p2 và ba biến thể riêng: E7 revision8; E5 DELETE kèm minor0; E1 nhận lại cùng id nhưng minor999.

**Yêu cầu:** dự đoán VERSION, SHAPE hay EVENT_CONFLICT tương ứng. Nêu core/full input có được thay đổi sau reject không. Sau đó giải thích vì sao giữ input của hàm không chứng minh transaction SAP.

**Đầu ra:** ba mã lỗi, một bất biến input và một giới hạn áp dụng.

### Bài 7. Ví dụ additive độc lập

**Đầu vào:** P1=+10000, P2=+10000, P3=−2000 VND; sau đó nhận lại đúng P1.

**Yêu cầu:** tính tổng đúng, tổng cộng mù và tổng sai nếu dedup theo amount. Nếu P1 nhận lại với 999 thay vì10000 thì quyết định gì?

**Đầu ra:** ba tổng và một quyết định có lý do. Không cộng kết quả này vào after-image C107.

### Bài 8. Viết biên bản kiểm chứng ngắn

**Đầu vào:** toàn bộ kết quả REPLAY-LAB-v1; không có metadata, quyền hoặc bằng chứng SAP runtime thật.

**Yêu cầu:** viết biên bản không quá14 dòng nêu scope, grain, baseline/cut, nhận mới/replay/repack, full-row/count/sum, negative control và các lớp chưa xác minh. Phân biệt PASS_LOGIC_FIXTURE_ONLY với chấp thuận vận hành.

**Đầu ra:** biên bản có đủ dữ kiện để người khác đọc lại mà không cần tài khoản hoặc thông tin bí mật.

## Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án gợi ý cho tám bài thực hành</summary>

### Đáp án 1

Sau SYN_R2_RETRY: **receipt14;APPLIED7;DUPLICATE7;current K7;ever K8;watermark107**. Receipt đếm lần nhận; seen đếm sự kiện duy nhất đã áp; current đếm dòng trạng thái đang tồn tại; ever keys gồm cả B đã xóa và H mới.

Có14 receipt không có nghĩa có 14 chứng từ: bảy lần nhận là lặp sự kiện cũ. Có8 K từng xuất hiện không đòi current8 vì B đã bị E5 xóa và tombstone không phải dòng hiện hành.

### Đáp án 2

C104 đúng bảng6.1:8 K, VND 6 dòng/210000, USD 2 dòng/5500 cent. F=CLOSED, H=OPEN; A rev2/120000, D rev2/6500. Các dòng khác giữ baseline.

C107 đúng bảng6.2:7 K, VND 5 dòng/235000, USD 2 dòng/5500 cent. B vắng; E ởS; A rev3/125000. Xóa B loại số âm−20000 khỏi current nên VND tăng 20000. Không điền amount=0 cho B: cách đó giữ một dòng zero thay vì làm K vắng.

Bảng payload đầy đủ theo ref, với mỗi ô theo thứ tự `revision / currency / minor / dept / status`; K tương ứng giữ nguyên mục 5.2:

| ref | C104 | C107 |
|---|---|---|
| A | 2 / VND / 120000 / N / OPEN | 3 / VND / 125000 / N / OPEN |
| B | 1 / VND / -20000 / N / OPEN | Vắng; tombstone revision 2, không là current |
| C | 1 / VND / 0 / S / OPEN | 1 / VND / 0 / S / OPEN |
| D | 2 / USD / 6500 / N / OPEN | 2 / USD / 6500 / N / OPEN |
| E | 1 / VND / 50000 / N / OPEN | 2 / VND / 50000 / S / OPEN |
| F | 2 / VND / 30000 / S / CLOSED | 2 / VND / 30000 / S / CLOSED |
| G | 1 / USD / -1000 / S / OPEN | 1 / USD / -1000 / S / OPEN |
| H | 1 / VND / 30000 / S / OPEN | 1 / VND / 30000 / S / OPEN |

### Đáp án 3

| Tác động/lần nhận | Quyết định | Lý do |
|---|---|---|
| E2 mới | APPLIED | eventId mới, seq102, rev2, status thay đổi dù amount giữ nguyên |
| E3 mới | APPLIED | K=H khác K=F; số tiền bằng nhau không đồng nhất chứng từ |
| Replay nguyên E2 | DUPLICATE | eventId và toàn chữ ký đã có; không áp lại hoặc lùi trạng thái |

F cuối rev2, VND 30000, S, CLOSED; H rev1, VND 30000, S, OPEN. K+amount che cập nhật status; currency+amount có thể làm mất một K. Nếu hai payload sau này giống nhau hoàn toàn, document vẫn phân biệt K.

### Đáp án 4

Nhánh riêng C100→R1→REPACK: R1 có 4 applied, sau đó REPACK có 3 applied/4 duplicate. Receipt cuối=4+7=11; core C107 có 7 current, VND 235000/USD 5500 cent,7 event đã áp.

Nhận REPACK trực tiếp từ C100 có 7 applied/0 duplicate,7 receipt, cùng core C107. Hai nhánh không cần cùng receipt count vì lịch sử giao khác nhau; payload, versions, seen vàwatermark phải cùng. Bỏ cả packet sau khi thấy E1 sẽ làm mất E5/E6/E7 và dừng sai ở C104.

### Đáp án 5

| Ứng viên | Chỉ số còn khớp | Sai lệch phải bắt | Kết luận |
|---|---|---|---|
| A+100/H−100 |7 dòng, VND 235000, USD 5500 |Hai payload amount sai; trong fixture hai nhóm VND cũng đổi125100 và 59900 |FAIL |
| Bỏ C |Tiền theo currency giữ nguyên |Còn6 dòng, thiếu K=C; nhóm1000/VND/S còn 2 dòng thay vì3 |FAIL |
| E ởN |7 dòng và mọi tổng currency |Payload dept sai, nhóm2000/VND/N thừa và 2000/VND/S thiếu |FAIL |
| Đổi K của C |7 dòng, count/sum currency và nhóm không đổi |Missing K=C, extra K900099; payload0 đúng không cứu được sai danh tính |FAIL |

A/H trong fixture thuộc hai nhóm khác nhau nên tổng nhóm bắt được, nhưng nếu chọn hai dòng cùng nhóm để bù thì full-row mới chắc chắn phân biệt. Bài yêu cầu cả hai tầng, không dựa vào việc phản chứng tình cờ vượt qua hay bị bắt ở một tầng.

### Đáp án 6

E7 revision8 trả VERSION; E5 DELETE kèm minor0 trả SHAPE; replay E1 với minor999 trả EVENT_CONFLICT. Lần thứ nhất có thể lỗi muộn sau khi bản sao nội bộ đã đi qua E5/E6, nhưng input mà caller giữ vẫn có full fingerprint ban đầu.

Sự bất biến ấy do applyPacket clone input. Nó không chứng minh commit/rollback của database, durability, nhiều consumer đồng thời hay kết quả sau mất kết nối. Những lớp đó vẫn NOT_EXECUTED trong bài.

### Đáp án 7

Tổng đúng=10000+10000−2000=18000. Nhận lại P1 đúng nội dung giữ 18000; cộng mù thành 28000. Dedup theo giá trị +10000 chỉ giữ một trong P1/P2 sẽ cho 8000, làm mất một nghiệp vụ thật.

P1 với 999 tạo ADD_CONFLICT vì ID đã có nhưng payload khác; không chấp nhận sửa âm thầm. Ví dụ này độc lập với current after-image; không có kết quả253000 VND bằng cách cộng hai bài lại.

### Đáp án 8

Một biên bản hợp lệ:

```text
Contract: REPLAY-LAB-v1; synthetic Node.js/in-memory only.
Scope: LAB_S4/client100/year2026/0L/company1000,2000.
Grain: one current row per seven-part K; baseline C100 -> C107.
New events E1-E7: 7 APPLIED; same-amount status update retained.
R1/R2 plus their replays: 14 receipts = 7 applied + 7 duplicate.
REPACK adds 7 duplicate receipts; total21, core unchanged.
C107: 7 current K/8 ever K, B absent with remembered revision2.
Full K/revision/currency/minor/dept/status equals independent expected.
VND5 rows/235000; USD2 rows/5500 cent; five groups exact.
Missing zero, offset, wrong K/dept and conflicting replay are detected.
Source coverage/order/schema/version negative controls reject unchanged input.
Result: PASS_LOGIC_FIXTURE_ONLY; no real SAP request or runtime executed.
Provider/release/metadata/rights/durability/concurrency/downstream unverified.
No operational approval, rollback, retention or deployment change is implied.
```

</details>

## Câu hỏi tự kiểm tra

1. Vì sao core phải giữ cả seen và tombstone thay vì chỉ snapshot current khi kiểm replay?
2. Một eventId mới có seq/revision kế tiếp và toàn payload bằng trước có nhất thiết là duplicate không?
3. Vì sao fingerprint có receipt không phù hợp để yêu cầu trạng thái trước/sau replay bằng nhau, nhưng lại hữu ích khi kiểm hàm reject?
4. Vì sao Map chỉ giữ một value mỗi K không chứng minh mảng output từ ngoài không có duplicate occurrence?
5. Có thể dùng exactly-once của ví dụ bộ nhớ để kết luận downstream additive hoặc khả năng sau restart đã đạt không?
6. Một tập FULL thiếu partition không còn B có cho phép thay DELETE tường minh bằng suy xóa B không?
7. Vì sao phải biết process type và instance trước khi diễn giải Repair/Repeat, thay vì tạo request number mới theo ý muốn?

<details>
<summary>Mở đáp án gợi ý cho bảy câu tự kiểm tra</summary>

1. Current không nhớ toàn bộ E đã nhận và không còn B sau DELETE. Seen giúp nhận đúng E cũ; revision/tombstone giúp chặn ảnh cũ hoặc tái tạo sai phiên bản. Tiền/current đúng hôm nay không thay thế hai loại bằng chứng đó.
2. Không. Theo hợp đồng lab, E mới và thứ tự/phiên bản hợp lệ vẫn APPLIED dù không đổi tiền hay payload; replay cần chính ID và chữ ký đã có. Phải ghi nhận phiên bản mới đúng hợp đồng thay vì dedup theo giá trị.
3. Replay thêm receipt hợp lệ nên full fingerprint được phép đổi; bất biến cần xét là core. Khi reject, input mà caller giữ phải không đổi cả receipt, nên full fingerprint trước/sau phát hiện tác động nửa batch.
4. Chuyển mảng lỗi sang Map có thể tự ghi đè một occurrence và xóa dấu vết trùng. Cần kiểm K lặp trên mảng trước khi đưa về dạng chuẩn; canonicalRows làm việc đó trước khi so payload.
5. Không. Oracle không có commit, crash/restart, nhiều consumer hoặc kênh truyền tiếp. Downstream cần expected đóng góp/cut riêng; dữ liệu sau restart cần bằng chứng lưu bền/phục hồi được phép, không thể suy từ biến seen còn sống trong một process.
6. Không. Vắng do partition chưa tới khác xóa nghiệp vụ. Phải xác minh FULL cùng scope/filter/cut và đủ tập theo hợp đồng; thiếu bằng chứng giữ HOLD. Fixture chính có E5 DELETE tường minh nên không dùng suy xóa từ tập thiếu.
7. Repair/Repeat có ý nghĩa theo process type và dữ liệu gắn với instance; tài liệu SAP phân biệt chạy lại instance đã dừng với tạo instance mới. Envelope SYN của bài chỉ là nhãn fixture, không cho phép hay chứng minh một DTP có thể lặp bằng request number mới.

</details>

## Checklist nghiệm thu

- [ ] Hồ sơ ghi REPLAY-LAB-v1, K bảy chiều, scope và cut C100/C104/C107; giả định lab không bị nhận là bằng chứng provider thật.
- [ ] K/eventId/revision/request/receipt/cut có vai trò riêng; không dùng K+amount hoặc requestId thay danh tính thay đổi.
- [ ] Baseline và expected C104/C107 được giữ độc lập với output của applyPacket; mọi mã giữ primitive string/số không đầu.
- [ ] C104 đủ8 K với F=CLOSED/H có riêng; VND6 dòng/210000 và USD2 dòng/5500 cent đúng từng payload.
- [ ] C107 đủ7 current/8 ever K, B vắng/tombstone2, C zero còn, A rev3/125000 và E ởS.
- [ ] C107 khớp VND5/235000, USD2/5500 cent và năm nhóm count/sum; không có tổng tiền chéo currency.
- [ ] Bốn envelope đầu đạt14 receipt/7 APPLIED/7 DUPLICATE; repack đạt21 receipt/14 DUPLICATE, core bất biến.
- [ ] Overlap từ C104 có3 APPLIED/4 DUPLICATE và11 receipt; nhận cùng packet từ C100 có7 APPLIED/0 DUPLICATE và7 receipt, cùng core C107.
- [ ] E mới cùng amount/status hợp lệ không bị dedup; replay cùng E khác chữ ký bị từ chối; mọi ca lỗi giữ full fingerprint input.
- [ ] Offset, bỏ zero, đổi K/dept và duplicate output đều bị kiểm thích hợp phát hiện, không chỉ chạy ca đúng.
- [ ] Ví dụ additive giữ riêng3 event/18000 VND; kết quả không bị cộng vào235000 VND của current after-image.
- [ ] Kết luận chỉ PASS_LOGIC_FIXTURE_ONLY; SAP/runtime/quyền/lưu bền/đồng thời/downstream chưa kiểm, không có retry, xóa, rollback, cấu hình hoặc phát hành thật.

## 12. Kết luận

“Nạp lại mà tiền không tăng lặp” chỉ có ý nghĩa khi biết **cái gì được nhận lại**, ở scope/cut nào, với ngữ nghĩa ảnh và danh tính nào. Một request mới không nhất thiết là nghiệp vụ mới; một số tiền giống trước không nhất thiết là duplicate.

Trong REPLAY-LAB-v1, bốn lần nhận tạo 14 receipt nhưng chỉ 7 event được áp. Repack làm receipt lên 21 mà current vẫn 7 K, VND 235000 vàUSD5500 cent. Hai cập nhật cùng amount vẫn được giữ đúng; xung đột danh tính bị từ chối; zero, trạng thái, nhóm và tombstone đều có bằng chứng riêng.

Kết quả có giá trị vì expected và input tách biệt, đối chiếu tới từng K/payload và có negative controls. Nó không xác nhận một hệ thống SAP thật đã có khả năng exactly-once, không thay kiểm chứng provider/mapping/runtime và không cho phép chạy lại hoặc xóa dữ liệu trong tenant.

## Tài liệu tham khảo

Các nguồn dưới đây là tài liệu SAP chính thức đã đối chiếu cho khái niệm sản phẩm. Fixture,79 assertions, nhãn request/event, các số tiền và mã lỗi là thiết kế riêng của bài. Tài liệu Learning mô tả tình huống/cấu hình trong khóa học; trước ứng dụng thực cần kiểm phiên bản SAP BW/4HANA và cấu hình đang dùng.

1. [Using the Standard DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-the-standard-datastore-object_bfe43684-098b-40fb-ac6f-f9c537d337b1): semantic/technical keys và hành vi key figure.
2. [Identifying Delta Process Properties](https://learning.sap.com/courses/implementing-data-provisioning-in-sap-bw-4hana/identifying-delta-process-properties): dạng ảnh, serialization và phép cập nhật phù hợp.
3. [Using Process Chains](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-process-chains_b7071e55-3d5e-4a43-bd38-40e549f04918): phạm vi Repair/Repeat theo process type.
4. [Using the Data Mart DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-the-data-mart-datastore-object_d21a87ca-4002-418e-a69b-acb3148565d1): tổng hợp, compression và giới hạn overwrite.
5. [Updating Transactional Data in a Standard DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/updating-transactional-data-in-a-standard-datastore-object_dfc01b66-d50d-4c7c-806f-bf5832213497): minh họa activation và change log.
6. [Administrating DataStore Objects (advanced)](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/administrating-datastore-objects-advanced-_c7b8c197-57da-4554-99c5-8e6b29554b0f): quan hệ request, rollback và downstream.
7. [Use Field-Based Modeling in Snapshot Scenarios](https://learning.sap.com/courses/implementing-modeling-scenarios-in-sap-bw-4hana/use-field-based-modeling-in-snapshot-scenarios_a4887ed2-c7f6-466d-aaec-9f5d926ffd97): Snapshot Support cho FULL hiện trạng, khác DELETE tường minh.
