# Thử khởi động lại luồng và kiểm tra khả năng chạy lặp

> **Trọng tâm bài học:** Phục hồi một luồng nạp chỉ đạt yêu cầu dữ liệu khi tập đích sau chạy lại hội tụ về đúng baseline, kể cả phần đã ghi trước gián đoạn. Nhận lại dữ liệu không được nhân đôi giao dịch, dựng lại khóa đã xóa hoặc làm bản cũ ghi đè bản mới.
> **Nguyên tắc cốt lõi:** Chốt đúng phạm vi hành động và đối chiếu khóa, phiên bản, payload cùng tổng theo currency; bằng chứng kỹ thuật và kết luận dữ liệu phải được ghi riêng.

## Mục tiêu học tập

- Phân biệt tự thử lại, tiếp tục và khởi động lại theo cấp flow/object, trạng thái và run settings được hỗ trợ.
- Thiết kế baseline và ma trận thử tách nhận lại cùng dữ liệu khỏi thay đổi nghiệp vụ mới.
- Tính lại số dòng, khóa thiếu/thừa/lặp, phiên bản và tổng có dấu theo từng currency sau phục hồi.
- Kiểm chứng phần giao nhau, dòng 0, xóa, bản cũ và xung đột bằng oracle độc lập trong bộ nhớ.
- Lập biên bản PASS/HOLD/UNKNOWN có giới hạn bằng chứng, không suy diễn kết quả fixture thành bảo đảm runtime.
- Xác định bằng chứng còn thiếu và người chịu trách nhiệm trước khi đề xuất mở lại downstream.


Một luồng nạp bị gián đoạn có thể đã ghi một phần dữ liệu vào đích trước khi người vận hành nhìn thấy lỗi. Chạy lại mà không hiểu phần đã ghi, phạm vi nguồn và trạng thái phục hồi có thể tạo bản ghi lặp, giữ lại dữ liệu đã xóa, hoặc làm một phiên bản cũ ghi đè phiên bản mới. Báo cáo cuối cùng vẫn có thể trông hợp lý nếu lỗi chỉ rơi vào dòng có giá trị bằng không.

Bài học thuộc chương **Luồng nạp Datasphere** của module **SAP_DATA_ANALYTICS**. Mục đích là thiết kế phép thử phục hồi và chứng minh kết quả dữ liệu sau chạy lại, trước khi cho sản phẩm dữ liệu tiếp tục phục vụ báo cáo, kế hoạch hoặc phân tích. Bài không hướng dẫn tạo lại connection, triển khai flow mới hay xử lý sự cố bằng cách xóa dữ liệu thật.

> **Ranh giới thực hành:** Tất cả tên object, chứng từ, số tiền, sự kiện và mã bằng chứng trong bài đều tổng hợp. Oracle JavaScript chỉ xử lý mảng và Map trong bộ nhớ; không gọi SAP, không đọc/ghi file, không dùng mạng, không sửa bảng. Các đoạn runbook là thiết kế cần được người có quyền phê duyệt trước khi áp dụng trong sandbox; chúng không phải lệnh yêu cầu thao tác trên tenant.

## 1. Xác định đúng lời hứa của phép thử chạy lại

### 1.1 Chạy lặp phải có cùng đầu vào và cùng ý nghĩa kết quả

Với một tập đầu vào cố định B và quy tắc xử lý F, tính chạy lặp an toàn thường được diễn đạt:

- Sau lần đầu, trạng thái đích là F(B).
- Đưa lại đúng B không làm thay đổi kết quả nghiệp vụ đã đúng.
- Nếu lần đầu chỉ xử lý được một phần B, phục hồi rồi đưa lại B phải hội tụ về cùng kết quả đầy đủ.
- Nếu nguồn đã thay đổi thành B mới, phải đối chiếu với đường cơ sở mới. Không dùng việc kết quả khác B cũ để kết luận mất tính chạy lặp.

Đây là hợp đồng kiểm chứng của bài. Nó không khẳng định mọi chế độ nạp của Datasphere có một cách cài đặt giống nhau, cũng không suy ra một connector có thể dựng lại snapshot nguồn tùy ý.

Cần ghi rõ **sản phẩm đích là gì**:

| Sản phẩm | Điều cần giữ đúng khi nhận lại dữ liệu |
|---|---|
| Bảng biểu diễn trạng thái chứng từ hiện tại | Mỗi khóa có đúng phiên bản có hiệu lực; dòng đã xóa không bị dựng lại bởi bản cũ |
| Nhật ký sự kiện thay đổi | Cùng sự kiện không bị tính thành hai sự kiện nghiệp vụ; lịch sử hợp lệ vẫn được bảo toàn |
| Bảng tổng hợp số dư hoặc doanh thu | Một phép cộng lại do gửi lại không được làm tăng số liệu lần thứ hai |
| Snapshot kỳ cố định | Tập khóa, thuộc tính và các tổng của cùng baseline không đổi sau lần nạp lại được kiểm soát |

Bài tập chính dùng **bảng trạng thái hiện tại**, không dùng bảng nhật ký append-only và không dùng phép cộng trực tiếp vào số dư. Vì vậy, một bản sửa amount của cùng khóa thay thế giá trị trước đó theo phiên bản tổng hợp đã quy định; nó không phải một khoản tiền mới để cộng vào.

### 1.2 Ba câu hỏi độc lập

Một bản sao có thể không có khóa lặp nhưng vẫn thiếu chứng từ. Một bản sao có đủ số dòng và tổng tiền nhưng sai tập khóa. Một flow có thể tự phục hồi về mặt kỹ thuật nhưng báo cáo đọc trước khi dữ liệu đã đủ.

Khi nghiệm thu, trả lời riêng:

1. **Phục hồi vận hành:** Hành động nào đã xảy ra, ở cấp flow hay object, với run settings nào và bằng chứng nào?
2. **Toàn vẹn dữ liệu:** Đích có đúng đa tập dòng và phiên bản của baseline được chọn không?
3. **Tính sẵn sàng sử dụng:** Có đủ bằng chứng để mở downstream hay vẫn phải giữ HOLD?

Không viết “đã chứng minh exactly-once” chỉ vì chạy cùng fixture hai lần không đổi kết quả. Kết luận hợp lệ trong bài là: **quy tắc mô phỏng hội tụ về trạng thái mong đợi cho những ca tổng hợp đã thử**. Muốn kết luận trên runtime cần kiểm chứng cấu hình, cơ chế nguồn/đích và các tình huống được yêu cầu trong môi trường thực.

### 1.3 Chuỗi quyết định cho phép thử phục hồi

Sơ đồ là cổng kiểm soát của bài, không phải danh sách nút cần bấm trên SAP. Nhánh thao tác chỉ được xem xét khi có quyền và bằng chứng; nhánh dữ liệu vẫn phải thực hiện dù trạng thái kỹ thuật có vẻ tốt.

```mermaid
flowchart TD
    A["Chốt sản phẩm và baseline"] --> B["Xác minh runtime và settings có hiệu lực"]
    B --> C{"Đủ bằng chứng và quyền?"}
    C -- Chưa --> H["UNKNOWN hoặc HOLD và bàn giao"]
    C -- Có --> D["Chọn hành động đúng cấp đã được duyệt"]
    D --> E["Giữ bằng chứng trước và sau phục hồi"]
    E --> F["Đọc tập đích tại đúng baseline"]
    F --> G["Đối chiếu khóa phiên bản payload và tổng"]
    G --> I{"Tất cả cổng dữ liệu đạt?"}
    I -- Không --> J["HOLD và điều tra chênh lệch"]
    I -- Có --> K["Ghi PASS đúng phạm vi đã chứng minh"]
    K --> L["Chỉ mở downstream khi đủ cổng thực tế"]
```

## 2. Phân biệt thao tác Datasphere trước khi thiết kế phép thử

### 2.1 Các hành động có tên gần nhau nhưng phạm vi khác nhau

Tài liệu SAP phân biệt: **Pause** giữ theo dõi thay đổi nguồn; **Resume** chuyển phần chờ. Với **Initial Only**, Stop xóa runtime state, lần sau từ đầu. Với delta **At Scheduled Time**, Stop **with Clean Up** xóa state; **without Clean Up** giữ state. **Restart Object** bắt đầu lại nhưng không hỗ trợ At Scheduled Time. Luồng có lịch cần pause lịch. Đây là điều kiện theo loại flow, không phải quy tắc “Stop luôn xóa đích”. [SAP: Working With Existing Replication Flow Runs](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/working-with-existing-replication-flow-runs-da62e1e.md)

Không dùng chữ “restart” một mình trong biên bản. Ghi **nhãn hành động chính xác, cấp tác động, run/object liên quan và điều kiện cấu hình đã xác minh**. Nếu giao diện không cho phép hành động mong muốn, giữ HOLD để người có quyền đánh giá; không tìm cách ép trạng thái, sửa checkpoint hoặc dùng thao tác xóa để làm nút xuất hiện.

### 2.2 Tự thử lại không có nghĩa là người dùng phải phát lệnh mới

Theo tài liệu chạy replication flow, gián đoạn tạm thời có thể được tiếp tục tự động tại điểm lỗi; lỗi vĩnh viễn cần được xử lý rồi tiếp tục thủ công. [SAP: Run a Replication Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/run-a-replication-flow-98a26b2.md)

SAP cũng mô tả trạng thái tổng hợp có thể kèm lỗi của object; khi flow còn **Running/Active** không thể khởi tạo run khác cùng flow. **Retrying** ở object có thể gắn với lỗi tạm thời hoặc chờ delta. Vì vậy, màu trạng thái cấp flow không đủ để quyết định nghiệm thu dữ liệu. [SAP: Statuses and Substatuses for Replication Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/statuses-and-substatuses-for-replication-flows-fafc1e2.md)

Quyết định thực tế nên dựa trên bằng chứng đang có:

| Quan sát | Quyết định kiểm soát của tình huống học tập |
|---|---|
| Chưa biết run trước đã chấm dứt hay đang tự phục hồi | Chưa phát yêu cầu mới; ghi UNKNOWN cho phần trạng thái chưa xác minh |
| Một object lỗi, các object khác vẫn làm việc | Khoanh đúng object và sản phẩm phụ thuộc; không coi toàn bộ dữ liệu đã sạch |
| Mất phản hồi sau một thao tác | Kiểm tra bằng chứng đọc lại trước; không coi mất phản hồi là chắc chắn chưa thực hiện |
| Lỗi schema hoặc payload xung đột | Làm rõ nguyên nhân và hợp đồng dữ liệu; lặp vô hạn cùng yêu cầu không giải quyết lỗi |
| Đã có hành động được duyệt và trạng thái phù hợp | Ghi bằng chứng trước/sau, sau đó đối chiếu dữ liệu ở cùng baseline |

Bảng này là thiết kế runbook của bài, không phải bảng ánh xạ đầy đủ trạng thái SAP sang mọi nút thao tác.

### 2.3 Hai cấu hình phải được ghi riêng

**Load type** trả lời nạp dữ liệu nền và thay đổi nào. **Run settings** trả lời cách vận hành cụ thể. SAP mô tả On Delta Interval là tác vụ dài hạn; At Scheduled Time xử lý delta sẵn có rồi kết thúc. Với bảng đích database đã có dữ liệu, **Delete All Before Loading** bật sẽ xóa nội dung trước nạp; tắt dùng insert/upsert. Các đích khác có quy tắc riêng. Vì vậy, phải kiểm đúng loại đích và settings có hiệu lực. [SAP: Configure the Run Settings of a Replication Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/configure-the-run-settings-of-a-replication-flow-3f5ba0c.md)

Trong phép thử này, target logic là một **bảng trạng thái tổng hợp tương tự local table ở standard space**. Không chuyển các kết luận mô phỏng sang local table (file), cloud storage, Kafka hay đích khác. Bài không yêu cầu thay đổi Delete All Before Loading và không coi xóa đích là bước chuẩn để thử tính chạy lặp.

Đặc biệt, việc một cơ chế có upsert không tự chứng minh nó xóa những khóa đã biến mất khỏi snapshot nguồn. Nếu hợp đồng yêu cầu đúng trạng thái hiện tại, phép thử phải có ca xóa và ca khóa cũ còn ở đích.

## 3. Hợp đồng dữ liệu và bộ chứng từ tổng hợp

### 3.1 Khóa, giá trị và phiên bản

Nhóm báo cáo muốn đưa chứng từ từ nguồn logic **S4_SYN** sang bảng tổng hợp **T_SYN_JOURNAL_CURRENT** phục vụ một mô hình phân tích. Hai tên này không định danh object SAP chuẩn. Phép thử chỉ có company C100, client 100, ledger 0L, năm 2026, kỳ nghiệp vụ giả định tháng 10.

Khóa đầy đủ trong fixture gồm bảy thành phần:

**system + client + ledger + company + year + document + item**

Mọi thành phần khóa được giữ dưới dạng chuỗi. Không chuyển document sang số vì số 0 đầu có ý nghĩa trong nhận dạng đã quy định. Oracle tạo khóa bằng JSON array theo thứ tự cố định; nó không ghép bằng một dấu phân cách có thể xuất hiện trong giá trị.

Hai thuộc tính dùng để đối chiếu nội dung là:

- **amount:** số nguyên có dấu tính bằng minor units, không dùng số thực.
- **currency:** chỉ VND hoặc USD trong fixture này.

Quy ước riêng của fixture: VND có 1 minor unit = 1 VND; USD có 1 minor unit = 0,01 USD. Đây là quy ước học tập được ghi rõ, không phải suy luận về metadata tiền tệ của mọi hệ thống SAP. Không cộng hai currency thành một tổng.

**v** là phiên bản đơn điệu theo từng khóa, do bài tổng hợp cung cấp. Nó không phải trường chuẩn được mọi CDS hay replication flow xuất ra. Oracle dùng v để phân biệt dữ liệu cũ, mới và xung đột. Nếu nguồn thực không cung cấp thông tin thứ tự tương đương được bảo đảm, không được tự chế v từ thời điểm nhận mạng.

### 3.2 Baseline B0: sáu dòng trước gián đoạn

Mọi dòng trong bảng dưới cùng có system S4_SYN, client 100, ledger 0L, company C100, year 2026, item 001 và v=1.

| Nhãn | document | amount | currency | Ý nghĩa để kiểm chứng |
|---|---|---:|---|---|
| A1 | 0000000101 | 1000000 | VND | Giá trị dương sẽ được sửa ở B1 |
| A2 | 0000000102 | -200000 | VND | Giá trị âm sẽ bị xóa ở B1 |
| A3 | 0000000103 | 0 | VND | Dòng 0 phải vẫn hiện diện |
| A4 | 0000000104 | 350000 | VND | Dòng không thay đổi, không được mất |
| A5 | 0000000105 | 12345 | USD | 123,45 USD trước sửa |
| A6 | 0000000106 | -345 | USD | -3,45 USD, kiểm tra dấu |

Baseline B0 có **6 dòng, 6 khóa**, tổng **VND 1150000**, tổng **USD 12000 minor units = 120,00 USD**.

Tổng VND được tính: 1000000 − 200000 + 0 + 350000 = 1150000. Tổng USD: 12345 − 345 = 12000. Nhãn A1–A6 chỉ giúp đọc bảng, không phải thành phần khóa.

### 3.3 Các thay đổi tạo baseline B1

Bài giả định có stream tổng hợp STREAM_A. Mỗi sự kiện có seq dùng làm thứ tự minh họa của stream, một event ID duy nhất và operation I/U/D. Với I/U, row là **after-image đầy đủ**. Với D, row chứa đủ khóa, v mới, amount=null và currency=null.

| seq | operation | document | v | amount sau thay đổi | currency | Hiệu lực mong muốn |
|---:|---|---|---:|---:|---|---|
| 101 | U | 0000000101 | 2 | 900000 | VND | Thay A1 từ 1000000 thành 900000 |
| 102 | D | 0000000102 | 2 | null | null | Xóa A2 khỏi bảng trạng thái hiện tại |
| 103 | I | 0000000107 | 1 | 50000 | VND | Thêm một khóa mới |
| 104 | U | 0000000105 | 2 | 12500 | USD | Thay A5 thành 125,00 USD |
| 105 | I | 0000000108 | 1 | 0 | VND | Thêm khóa mới có giá trị 0 |

Đây là các thay đổi **độc lập theo khóa**, được áp dụng vào B0 để tạo B1. Không diễn giải I/U/D là mã nghiệp vụ chuẩn của một nguồn SAP cụ thể. Kỳ và trường khóa ngoài document giữ nguyên như B0.

B1 còn A1, A3, A4, A5, A6 và thêm hai document 0000000107/0000000108. Tổng:

- Số dòng: 6 − 1 + 2 = **7**.
- VND: 1150000 − 100000 + 200000 + 50000 + 0 = **1300000**.
- USD: 12000 + (12500 − 12345) = **12155 minor units = 121,55 USD**.
- VND có 5 dòng, USD có 2 dòng; tất cả 7 khóa phải duy nhất.

Xóa một dòng âm làm tổng VND tăng 200000. Nếu người đọc thấy tổng tăng rồi kết luận có bản ghi lặp, họ đã bỏ qua ý nghĩa dấu. Tăng tổng tiền chỉ là dấu hiệu để điều tra, không phải định nghĩa lỗi lặp.

### 3.4 Baseline không chỉ là giờ kiểm tra

Để kết luận một phép chạy lại đúng, cần một chuẩn B0 hoặc B1 có thể đọc lại. Một truy vấn nguồn tại thời điểm sau gián đoạn không mặc nhiên tương đương nguồn tại lúc run đầu bắt đầu. Nếu nguồn đã sửa dữ liệu, cần nhãn baseline, phạm vi và bằng chứng thay đổi.

Trong thực hành tổng hợp, các mảng base và expected1 là chuẩn độc lập đã liệt kê. expected1 không được tạo bằng chính hàm apply đang kiểm thử. Nhờ vậy, lỗi trong thuật toán apply không tự sinh ra cùng một chuẩn sai rồi báo PASS.

Trong tình huống thực, nhóm dữ liệu phải thống nhất cách giữ bằng chứng nguồn phù hợp quyền truy cập, retention và khả năng nguồn. Nếu không dựng lại được mốc cần hỏi, ghi UNKNOWN/HOLD; không điều chỉnh ngưỡng hoặc thay nguồn so sánh chỉ để kết quả khớp.

## 4. Ma trận thử phục hồi và tiêu chí quyết định

### 4.1 Mỗi ca có một điều cần chứng minh

Các ca A–K dưới đây là **phép thử tổng hợp**. Một số ca cố ý sai để chứng minh cổng kiểm tra phát hiện được lỗi. PASS của phép kiểm thử có thể là thuật toán đã báo đúng HOLD cho dữ liệu sai; không nhầm với dữ liệu của ca đó đủ điều kiện sử dụng.

| Ca | Thiết lập và hành động trong bộ nhớ | Chuẩn đối chiếu | Kết luận dữ liệu mong đợi |
|---|---|---|---|
| A | Áp dụng đủ B0 vào mô hình rỗng | B0 | PASS, 6 dòng |
| B | Đưa lại cùng các sự kiện tạo B0 | B0 | PASS, vẫn 6 dòng |
| C | Cố ý append hai bản B0 thành một mảng | B0 | HOLD, 12 dòng và 6 bản sao dư |
| D | B0, áp 101–103, giả lập gián đoạn rồi đưa lại 101–105 | B1 | PASS, 7 dòng |
| E | Sau D, đưa lại toàn bộ 101–105 một lần nữa | B1 | PASS, không đổi trạng thái |
| F | Sau E, đưa một bản cũ của A2 bằng event ID vận chuyển khác | B1 | PASS nếu tombstone ngăn dựng lại A2 |
| G | Cố ý upsert các dòng B1 lên B0 nhưng bỏ qua xóa | B1 | HOLD, A2 còn sót |
| H | Bỏ document 0000000108, thêm document 0000000999 cùng amount 0 | B1 | HOLD dù count và tổng khớp |
| I | Gửi cùng event ID với payload khác, rồi cùng key/version với payload khác | B1 | HOLD sự kiện xung đột; trạng thái đã nhận không bị sửa |
| J | Giả định biên nhận nói đến 105 nhưng đích thiếu document của 105 | B1 | HOLD, không tin biên nhận thay cho dữ liệu |
| K | Hai document mới khác khóa, cùng 50000 VND | Hai dòng hợp lệ riêng | PASS, giữ cả hai |

Các ca D, E, F và I liên tiếp trên cùng mô hình recovered để kiểm chứng tình trạng sau phục hồi. C, G, H, J và K là các tập đích độc lập, không cộng dồn lỗi của chúng. A/B dùng mô hình riêng, không cộng B0 lần nữa vào recovered.

### 4.2 Không dùng count hoặc tổng làm cổng duy nhất

Đối chiếu tối thiểu gồm:

- Số dòng vật lý và số khóa phân biệt.
- Số khóa thiếu, khóa ngoài chuẩn, bản sao dư.
- Số khóa có thuộc tính/version không khớp.
- Tổng có dấu tách currency.
- Hiện diện của dòng 0 và xử lý đúng dòng âm.
- Dòng bị xóa không còn hiện hữu trong sản phẩm trạng thái.
- Khi có replay, phiên bản mới không bị ghi đè bởi payload cũ.

Trong ca H, bỏ một dòng 0 rồi thêm một khóa 0 khác không đổi count và tổng. Chỉ phép đối chiếu tập khóa mới nhận ra missing=1, extra=1. Trong ca J, thiếu dòng 0 làm count giảm nhưng tổng vẫn khớp. Hai ca này giúp phát hiện runbook chỉ nhìn tổng tài chính.

Nếu đích thực có chuyển đổi được duyệt, không so payload raw với đích sau chuyển đổi một cách máy móc. Cần một hợp đồng mapping độc lập và chuẩn sau mapping. Bài hiện tại chủ ý dùng bản sao không biến đổi để tập trung vào phục hồi, khóa và phiên bản.

### 4.3 Điều kiện dừng và phạm vi mở downstream

Giữ HOLD khi:

- Không biết dữ liệu thuộc B0 hay B1, hoặc không biết settings runtime dùng phiên bản nào.
- Có cùng event ID nhưng nội dung khác.
- Có cùng khóa/v nhưng hai payload khác mà nguồn chưa xác nhận bản đúng.
- Không chứng minh được tính đầy đủ của thay đổi sau mốc gián đoạn.
- Chỉ có bằng chứng trạng thái kỹ thuật, không có tập dữ liệu đích tương ứng.
- Có một object/partition bắt buộc chưa đủ bằng chứng, dù các object khác tốt.

Một cơ chế phát hiện xung đột phải giữ lại thông tin cần điều tra trong vùng bằng chứng được phép, không đưa bí mật hay dữ liệu cá nhân vào ticket. Trong bài, oracle chỉ ném lỗi có tên; nó không tự chọn payload thắng, không sửa dữ liệu nguồn và không chuyển sang chế độ bỏ qua lỗi.

## 5. Oracle tự chứa: kiểm tra lặp, bản cũ, xóa và xung đột

### 5.1 Các giả định phải đọc trước khi chạy

Oracle dưới đây minh họa một **mô hình kiểm chứng**, không tái hiện runtime SAP. Nó có những lựa chọn thiết kế rõ ràng:

1. Mỗi event ID định danh một envelope bất biến. Đưa lại cùng ID và cùng envelope trả REPLAY.
2. v tăng theo từng khóa trong fixture. Phiên bản thấp hơn trả STALE, không thay trạng thái.
3. Cùng khóa/v phải cho cùng trạng thái nghiệp vụ. Khác payload trả KEY_VERSION_CONFLICT.
4. Xóa để lại một tombstone trong Map nội bộ. Dòng xóa không hiện trong bảng phục vụ báo cáo, nhưng v xóa vẫn giúp chặn bản cũ.
5. Sự kiện hợp lệ mới cập nhật Map và seen. Các nhánh phát hiện xung đột ném lỗi trước khi ghi thay đổi tương ứng.
6. Các số đều ở trong miền số nguyên an toàn của JavaScript; oracle kiểm giới hạn khi cộng tổng.

Không coi seen là bảng checkpoint của SAP. Không coi tombstone trong bộ nhớ là yêu cầu tự thêm bảng kỹ thuật vào tenant. Nếu muốn áp dụng một thiết kế thực, phải đánh giá retention, tính nguyên tử giữa ghi dữ liệu và ghi bằng chứng, ordering, semantics nguồn và quyền thay đổi. Mất seen hoặc dọn tombstone không đúng có thể làm kết luận khác; bài không chứng minh cơ chế lưu bền đó.

seq giúp đọc thứ tự fixture và tạo ID, nhưng không được dùng làm “giờ mới nhất” để thắng mọi xung đột. Bản A2 cũ được gắn seq=900 ở ca F vẫn không được thắng phiên bản xóa v=2. Thứ tự đến của mạng không thay thế thứ tự nghiệp vụ đã được bảo đảm.

Mã chạy bằng JavaScript tiêu chuẩn trong môi trường được phép. Không cần package ngoài và không có thao tác nhập/xuất hệ thống. Kết quả console chỉ là bằng chứng **SYNTHETIC / IN_MEMORY / NO_SAP_RUNTIME**.

```javascript
"use strict";
// SYNTHETIC ONLY: no SAP, network, API, filesystem or database.
const assert = (ok, message) => { if (!ok) throw Error(message); };
const dims = ["system", "client", "ledger", "company", "year", "document", "item"];
const baseRow = (document, amount, currency, v = 1) => ({
  system: "S4_SYN", client: "100", ledger: "0L", company: "C100",
  year: "2026", document, item: "001", amount, currency, v
});
const base = [
  baseRow("0000000101", 1000000, "VND"),
  baseRow("0000000102", -200000, "VND"),
  baseRow("0000000103", 0, "VND"),
  baseRow("0000000104", 350000, "VND"),
  baseRow("0000000105", 12345, "USD"),
  baseRow("0000000106", -345, "USD")
];
const keyOf = r => JSON.stringify(dims.map(k => {
  assert(typeof r[k] === "string" && r[k].length > 0, "INVALID_KEY:" + k);
  return r[k];
}));
const businessPayload = r => JSON.stringify([
  ...dims.map(k => r[k]), r.amount, r.currency, r.v
]);
const clone = x => JSON.parse(JSON.stringify(x));
function makeEvent(seq, op, row) {
  return { id: "STREAM_A:" + seq, seq, op, row: clone(row) };
}
const initial = base.map((r, i) => makeEvent(i + 1, "I", r));
const delta = [
  makeEvent(101, "U", baseRow("0000000101", 900000, "VND", 2)),
  makeEvent(102, "D", baseRow("0000000102", null, null, 2)),
  makeEvent(103, "I", baseRow("0000000107", 50000, "VND")),
  makeEvent(104, "U", baseRow("0000000105", 12500, "USD", 2)),
  makeEvent(105, "I", baseRow("0000000108", 0, "VND"))
];
const expected1 = [
  baseRow("0000000101", 900000, "VND", 2),
  baseRow("0000000103", 0, "VND"),
  baseRow("0000000104", 350000, "VND"),
  baseRow("0000000105", 12500, "USD", 2),
  baseRow("0000000106", -345, "USD"),
  baseRow("0000000107", 50000, "VND"),
  baseRow("0000000108", 0, "VND")
];
function validate(e) {
  assert(Number.isSafeInteger(e.seq) && e.seq > 0, "INVALID_SEQ");
  assert(typeof e.id === "string" && e.id.length > 0, "INVALID_EVENT_ID");
  assert(["I", "U", "D"].includes(e.op), "INVALID_OP");
  keyOf(e.row);
  assert(Number.isSafeInteger(e.row.v) && e.row.v > 0, "INVALID_VERSION");
  if (e.op === "D") {
    assert(e.row.amount === null && e.row.currency === null, "INVALID_DELETE");
  } else {
    assert(Number.isSafeInteger(e.row.amount), "INVALID_AMOUNT");
    assert(["VND", "USD"].includes(e.row.currency), "INVALID_CURRENCY");
  }
}
function statePayload(e) {
  return e.op === "D" ? "TOMBSTONE" : businessPayload(e.row);
}
function envelope(e) {
  return JSON.stringify([e.seq, e.op, businessPayload(e.row)]);
}
function newModel() { return { rows: new Map(), seen: new Map() }; }
function apply(model, e) {
  validate(e);
  const body = envelope(e);
  if (model.seen.has(e.id)) {
    assert(model.seen.get(e.id) === body, "EVENT_ID_CONFLICT");
    return "REPLAY";
  }
  const key = keyOf(e.row);
  const current = model.rows.get(key);
  if (current && e.row.v === current.v) {
    assert(statePayload(e) === current.payload, "KEY_VERSION_CONFLICT");
    model.seen.set(e.id, body);
    return "SAME_VERSION";
  }
  if (current && e.row.v < current.v) {
    model.seen.set(e.id, body);
    return "STALE";
  }
  model.rows.set(key, {
    v: e.row.v, payload: statePayload(e),
    row: e.op === "D" ? null : clone(e.row)
  });
  model.seen.set(e.id, body);
  return "APPLIED";
}
function feed(model, events) { return events.map(e => apply(model, e)); }
function visible(model) {
  return [...model.rows.values()].filter(x => x.row !== null).map(x => clone(x.row));
}
function totals(rows) {
  const out = { VND: 0, USD: 0 };
  for (const r of rows) {
    assert(["VND", "USD"].includes(r.currency), "BAD_TOTAL_CURRENCY");
    assert(Number.isSafeInteger(r.amount), "BAD_TOTAL_AMOUNT");
    out[r.currency] += r.amount;
    assert(Number.isSafeInteger(out[r.currency]), "TOTAL_OVERFLOW");
  }
  return out;
}
function compare(actual, expected) {
  const groups = rows => {
    const map = new Map();
    for (const r of rows) {
      const k = keyOf(r);
      if (!map.has(k)) map.set(k, []);
      map.get(k).push(r);
    }
    return map;
  };
  const a = groups(actual), e = groups(expected);
  assert([...e.values()].every(v => v.length === 1), "BAD_EXPECTED_BASELINE");
  const missing = [...e.keys()].filter(k => !a.has(k)).length;
  const extra = [...a.keys()].filter(k => !e.has(k)).length;
  const duplicateCopies = [...a.values()].reduce((n, g) => n + g.length - 1, 0);
  const mismatch = [...e.keys()].filter(k =>
    a.has(k) && a.get(k).some(r => businessPayload(r) !== businessPayload(e.get(k)[0]))
  ).length;
  const ta = totals(actual), te = totals(expected);
  const equalTotals = ta.VND === te.VND && ta.USD === te.USD;
  return {
    rows: actual.length, keys: a.size, missing, extra, duplicateCopies, mismatch,
    totals: ta, pass: missing === 0 && extra === 0 && duplicateCopies === 0 &&
      mismatch === 0 && equalTotals
  };
}
function report(name, actual, expected) {
  const result = compare(actual, expected);
  console.log(name + " " + JSON.stringify(result));
  return result;
}
function expectThrow(fn, message) {
  let caught = false;
  try { fn(); } catch (e) { caught = e.message === message; }
  assert(caught, "EXPECTED_ERROR:" + message);
}
const a = newModel();
feed(a, initial);
assert(report("A_BASELINE", visible(a), base).pass, "A");
feed(a, initial);
assert(report("B_REPLAY_BASELINE", visible(a), base).pass, "B");
const append = [...clone(base), ...clone(base)];
assert(!report("C_NAIVE_APPEND", append, base).pass, "C");
const recovered = newModel();
feed(recovered, initial);
feed(recovered, delta.slice(0, 3));
feed(recovered, delta); // Replay first 3, then apply 104/105.
assert(report("D_RECOVER_AND_REPLAY", visible(recovered), expected1).pass, "D");
feed(recovered, delta);
assert(report("E_REPLAY_ALL_DELTA", visible(recovered), expected1).pass, "E");
const staleTransport = clone(initial[1]);
staleTransport.id = "REDLV:900"; staleTransport.seq = 900;
assert(apply(recovered, staleTransport) === "STALE", "TOMBSTONE_BLOCKS_OLD_ROW");
assert(report("F_OLD_ROW_AFTER_DELETE", visible(recovered), expected1).pass, "F");
const upsertOnly = new Map(base.map(r => [keyOf(r), clone(r)]));
for (const r of expected1) upsertOnly.set(keyOf(r), clone(r));
assert(!report("G_MISSED_DELETE", [...upsertOnly.values()], expected1).pass, "G");
const zeroSwap = expected1.filter(r => r.document !== "0000000108");
zeroSwap.push(baseRow("0000000999", 0, "VND"));
assert(!report("H_EQUAL_COUNT_AND_TOTALS", zeroSwap, expected1).pass, "H");
const conflictId = clone(delta[0]); conflictId.row.amount = 900001;
expectThrow(() => apply(recovered, conflictId), "EVENT_ID_CONFLICT");
const conflictVersion = clone(delta[0]);
conflictVersion.id = "STREAM_A:901"; conflictVersion.seq = 901;
conflictVersion.row.amount = 900001;
expectThrow(() => apply(recovered, conflictVersion), "KEY_VERSION_CONFLICT");
assert(report("I_CONFLICT_DID_NOT_MUTATE", visible(recovered), expected1).pass, "I");
const missingZero = expected1.filter(r => r.document !== "0000000108");
assert(!report("J_ACK_AHEAD_OF_DATA", missingZero, expected1).pass, "J");
const twoValid = [baseRow("0000000801", 50000, "VND"), baseRow("0000000802", 50000, "VND")];
const distinct = newModel();
feed(distinct, twoValid.map((r, i) => makeEvent(801 + i, "I", r)));
assert(report("K_TWO_VALID_SAME_AMOUNT", visible(distinct), twoValid).pass, "K");
assert(totals(expected1).VND === 1300000 && totals(expected1).USD === 12155, "B1_TOTALS");
assert(recovered.rows.size === 8 && visible(recovered).length === 7, "TOMBSTONE_COUNT");
console.log("ALL_SYNTHETIC_ASSERTIONS_PASSED");
```

### 5.2 Kết quả kỳ vọng

Sau khi các assertion đạt, dòng cuối phải là **ALL_SYNTHETIC_ASSERTIONS_PASSED**. Kết quả từng ca:

| Nhãn console | rows/keys | missing/extra/duplicateCopies/mismatch | VND | USD minor units | pass |
|---|---:|---|---:|---:|---|
| A_BASELINE | 6/6 | 0/0/0/0 | 1150000 | 12000 | true |
| B_REPLAY_BASELINE | 6/6 | 0/0/0/0 | 1150000 | 12000 | true |
| C_NAIVE_APPEND | 12/6 | 0/0/6/0 | 2300000 | 24000 | false |
| D_RECOVER_AND_REPLAY | 7/7 | 0/0/0/0 | 1300000 | 12155 | true |
| E_REPLAY_ALL_DELTA | 7/7 | 0/0/0/0 | 1300000 | 12155 | true |
| F_OLD_ROW_AFTER_DELETE | 7/7 | 0/0/0/0 | 1300000 | 12155 | true |
| G_MISSED_DELETE | 8/8 | 0/1/0/0 | 1100000 | 12155 | false |
| H_EQUAL_COUNT_AND_TOTALS | 7/7 | 1/1/0/0 | 1300000 | 12155 | false |
| I_CONFLICT_DID_NOT_MUTATE | 7/7 | 0/0/0/0 | 1300000 | 12155 | true |
| J_ACK_AHEAD_OF_DATA | 6/6 | 1/0/0/0 | 1300000 | 12155 | false |
| K_TWO_VALID_SAME_AMOUNT | 2/2 | 0/0/0/0 | 100000 | 0 | true |

Ở ca I, pass=true chỉ xác nhận **trạng thái giữ nguyên sau khi xung đột bị chặn**. Hai envelope xung đột đã bị expectThrow xác nhận lỗi; chúng không được coi là sự kiện nghiệp vụ được chấp nhận. Trong vận hành, xung đột chưa xử lý vẫn giữ HOLD phạm vi liên quan.

Sau các ca D–I, Map recovered có **8 khóa nội bộ** nhưng chỉ **7 dòng hiển thị**, vì A2 có tombstone. Không dùng kích thước Map này làm count bảng dữ liệu nghiệp vụ. Đếm tombstone như chứng từ còn hiệu lực sẽ làm sai cả độ đầy đủ lẫn tổng hợp.

### 5.3 Đọc kết quả theo loại lỗi

**C: cùng tập dữ liệu bị cộng thêm.** So với A, rows tăng từ 6 lên 12 nhưng keys vẫn 6; duplicateCopies=6. Các tổng đều gấp đôi. Đây là ca append cố ý sai, không phải mô tả mặc định của replication flow.

**D/E: phục hồi có phần giao nhau.** Trước gián đoạn đã có 101–103; khi phát lại 101–105, phần đầu được nhận diện đã thấy, phần sau được áp dụng. E lặp lại tất cả mà không làm tăng số dòng hoặc thay số tiền. Cả D/E phải so B1 chứ không so B0.

**F: bản cũ sau xóa.** Dùng event ID khác tránh phụ thuộc hoàn toàn vào seen. Bản v=1 vẫn bị tombstone v=2 chặn. Nếu bỏ kiểm tra phiên bản hoặc quên giữ bằng chứng xóa, A2 có thể quay lại dù replay nguyên ID trước đó đã từng an toàn.

**G: không lặp nhưng vẫn sai.** Có 8 khóa duy nhất, không có duplicateCopies. A2 âm còn sót khiến tổng VND thấp hơn chuẩn 200000. Việc không có duplicate không đồng nghĩa đúng trạng thái sau thay đổi.

**H/J: lỗi vô hình với tổng tiền.** Một khóa 0 bị thay hoặc bị mất vẫn làm dataset sai. Các tổng không đủ bảo vệ báo cáo đếm số chứng từ, phân tích tần suất hoặc kiểm toán hiện diện.

**K: hai khoản hợp lệ giống nhau.** Cùng amount/currency không phải tiêu chí khử lặp. Hai document khác khóa vẫn phải có hai dòng và tổng 100000. Xóa một dòng bằng DISTINCT trên amount/currency sẽ tạo mất dữ liệu hợp lệ.

### 5.4 Những gì chưa được chứng minh

Oracle không kiểm tra kết nối, quyền đọc nguồn, quyền ghi đích, khả năng CDC, vị trí commit, log retention, schema evolution, partition ordering thực, retry policy hay thời gian truy vấn thấy dữ liệu. Nó cũng không chứng minh một hệ thống có thể phục hồi nếu log nguồn đã quá hạn.

Nó không phải hướng dẫn tự cài đặt một engine replication thay cho Datasphere. Giá trị của oracle là giúp người học tạo **chuẩn độc lập** và các ca lỗi có thể phân biệt, để sau này đọc bằng chứng tenant một cách có kỷ luật.

Trong triển khai thực, một thao tác có thể được áp dụng ở đích nhưng phản hồi hoặc ghi nhận tiến độ thất bại. Nếu target commit và checkpoint không được nhìn nhận cùng semantics, nhận lại dữ liệu có thể là tình huống bình thường cần xử lý. Bài dùng phần giao nhau 101–103 để minh họa yêu cầu kiểm chứng, không khẳng định checkpoint thật nằm ở đâu.

## 6. Thiết kế runbook thử có kiểm soát trong sandbox

### 6.1 Trước thử: lập phiếu phạm vi và chặn tác động ngoài ý muốn

Trước khi có thao tác thật, người phụ trách cần một phiếu được duyệt. Phiếu này là mẫu thiết kế, không có nghĩa bài đã được chạy trên tenant:

| Nhóm thông tin | Bằng chứng cần chuẩn bị |
|---|---|
| Định danh | Tenant/space/flow/object được phép; loại đích và sản phẩm downstream |
| Cấu hình có hiệu lực | Phiên bản flow triển khai; projection, filter, khóa và run settings gắn đúng runtime |
| Chuẩn dữ liệu | Baseline, phạm vi nguồn, quy ước currency và cách dựng lại chuẩn |
| Hành động định thử | Nhãn chính xác và cấp flow/object; mục tiêu cần chứng minh |
| Cách tạo gián đoạn | Chỉ cách được chủ sandbox cho phép; không gây lỗi hệ thống hoặc tác động nguồn dùng chung |
| Quan sát | Mốc trước/sau, run/object/partition phù hợp, dữ liệu đích và bằng chứng nguồn |
| Tiêu chí quyết định | PASS/HOLD/UNKNOWN, người kết luận và điều kiện mở downstream |
| Phục hồi | Chủ trách nhiệm, điều kiện dừng, cách bảo toàn bằng chứng và phương án được duyệt |

Không thử phục hồi bằng cách tắt hệ thống nguồn thật, sửa credential, gây network failure hoặc phá object. Trong bài này không có gián đoạn thật nào được thực hiện. Với sandbox, cách thử và phạm vi tác động phải được phê duyệt riêng, phù hợp chính sách vận hành.

Người chỉ có quyền xem log không được suy ra họ có quyền thay settings hoặc phát lệnh. SAP nêu các quyền thao tác và xem log trong Flows monitor theo scoped role. [SAP: Monitoring Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-flows-b661ea0.md)

### 6.2 Khi mất phản hồi: không phát lại một cách mù quáng

Ví dụ tổng hợp: nhóm đã yêu cầu một hành động được duyệt nhưng màn hình không trả kết quả. Có ba khả năng cần tách:

- Yêu cầu chưa đến runtime.
- Yêu cầu đã được chấp nhận nhưng giao diện chưa phản ánh.
- Yêu cầu đã thực hiện một phần hoặc hoàn tất nhưng phản hồi bị mất.

Chỉ sự cố giao diện không phân biệt được ba khả năng này. Runbook nên yêu cầu đọc lại bằng chứng đúng runtime, ghi thời điểm quan sát và người chịu trách nhiệm. Nếu vẫn chưa xác minh được, giữ UNKNOWN/HOLD thay vì phát nhiều thao tác cạnh tranh.

Đối với dữ liệu, thiết kế phép thử phải chịu được việc nhìn thấy phần đã áp dụng trước khi phần sau hoàn thành. Phần giao nhau trong ca D đại diện cho câu hỏi: “Nếu nhận lại những thay đổi đã áp dụng, trạng thái cuối có còn đúng không?”. Nó không cung cấp quyền thay checkpoint thực.

### 6.3 Quan sát đúng cấp, không cộng metric thành số dòng nghiệp vụ

SAP cung cấp metrics theo replication object và partition, bao gồm số thao tác, thời gian và thông tin partition; tài liệu cũng phân biệt metric delta. Các giá trị đó hỗ trợ điều tra nhưng cần được đọc đúng định nghĩa. [SAP: Understanding Replication Flow Metrics](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/understanding-replication-flow-metrics-39c116d.md)

Phiếu bằng chứng của bài nên nối các mảnh sau:

1. Cấu hình runtime nào đang được đánh giá.
2. Baseline và phạm vi nghiệp vụ cần đạt.
3. Trạng thái và lỗi của những object/partition bắt buộc.
4. Tập đích tại mốc kiểm tra, với quyền đọc phù hợp.
5. Kết quả đối chiếu khóa, payload, dấu, currency, count và tổng.
6. Kết luận cho từng cổng và giới hạn chưa chứng minh.

Không cộng operation count của nhiều lần nhận lại rồi đòi nó bằng số dòng hiện hữu. Một dòng có thể được cập nhật nhiều lần, một delete có thể làm giảm số dòng, và một bản nhận lại có thể không làm đổi trạng thái. Cần biết metric đang đếm điều gì trước khi so với bảng nghiệp vụ.

Nếu một metric không hiển thị, ghi “chưa có” hoặc “không áp dụng theo bằng chứng”, không tự điền 0. Nếu status flow có vẻ ổn nhưng một object bắt buộc còn lỗi, không đổi kết luận dữ liệu của object đó thành PASS.

### 6.4 Sau thử: giữ lịch sử thay vì sửa lời kể

Mỗi lần kiểm chứng nên giữ một biên bản theo baseline và cấu hình tương ứng. Không ghi đè biên bản HOLD ban đầu bằng PASS của lần sau mà không nói đã đổi điều gì.

Ví dụ, nếu sau ca G nhóm tìm được bằng chứng xóa và dựng lại đúng B1, biên bản mới phải ghi:

- Ca G ban đầu thiếu xử lý xóa, còn khóa 0000000102.
- Nguyên nhân được xác nhận và cách sửa trong phạm vi được duyệt.
- Bộ dữ liệu đọc lại nào làm chuẩn, tại mốc nào.
- Kết quả mới thiếu/thừa/lặp/sai đều 0, có xử lý dòng 0.
- Phạm vi sản phẩm được mở lại và phần vẫn chưa được chứng minh.

Hủy một lịch chạy hoặc ngưng downstream không tự chứng minh runtime đã dừng hay dữ liệu đã quay về trạng thái cũ. Cũng không gọi việc “thử chạy lại” là rollback. Mọi kết luận về trạng thái phải dựa trên đọc lại tương ứng.

## 7. Sản phẩm mẫu: biên bản phục hồi dữ liệu hiện tại

### 7.1 Bối cảnh và lựa chọn thiết kế

Nhóm phân tích cần bảng chứng từ B1 phục vụ đếm số dòng và tổng tiền theo currency. Dòng bị xóa, dòng 0 và các sửa amount đều có ý nghĩa. Đầu vào gồm B0 sáu dòng, năm thay đổi 101–105 và chuẩn B1 viết độc lập ở mục 3; giả lập gián đoạn sau 101–103, rồi nhận lại 101–105 như ca D.

Chuỗi đầu-cuối là: chốt hợp đồng → áp phần đầu → nhận lại có phần giao nhau → đối chiếu đủ B1 → thử E/F/I → lập biên bản mục 7.2. Bộ sản phẩm hoàn chỉnh gồm ma trận A–K, bảng kết quả oracle mục 5.2, biên bản dưới đây và danh sách ngoại lệ mục 7.3. Kết quả dữ liệu ca D/E/F đạt trong bộ nhớ; quyền sử dụng ở tenant thật chưa được chứng minh và vẫn HOLD. Họ chọn các kiểm soát sau cho mô hình tổng hợp:

| Quyết định | Lý do | Ca chứng minh |
|---|---|---|
| So với expected1 viết độc lập | Tránh dùng cùng thuật toán để tạo cả kết quả lẫn đáp án | D/E và toàn bộ compare |
| Giữ đủ khóa và version theo hợp đồng | Không gộp hai chứng từ hợp lệ hoặc cho bản cũ thắng bản mới | F, I, K |
| Đối chiếu khóa và payload trước khi chấp nhận tổng | Count/tổng có thể đúng khi một dòng 0 bị thay | H/J |
| Giữ dấu xóa trong mô hình nội bộ | Bản cũ đến muộn không dựng lại chứng từ đã xóa | F/G |
| Chặn xung đột, không “last message wins” | Thứ tự nhận không xác định payload đúng | I |

Các lựa chọn này giải quyết một bài kiểm chứng nhỏ. Chúng không thay thế quyết định thiết kế lưu bền, retention và kiểm soát quyền trong hệ thống thật.

### 7.2 Biên bản tổng hợp có thể kiểm tra lại

```text
Evidence class: SYNTHETIC / IN_MEMORY / NO_SAP_RUNTIME
Product: T_SYN_JOURNAL_CURRENT, current-state fixture
Reference baseline: B1 = B0 plus STREAM_A events 101..105
Scope: S4_SYN / client 100 / ledger 0L / company C100 / year 2026
Key: system+client+ledger+company+year+document+item
Recovery scenario D: 101..103 applied before simulated interruption;
                     101..105 supplied afterward
Expected/observed visible rows: 7 / 7
Expected/observed distinct keys: 7 / 7
Missing / extra / duplicate copies / mismatched keys: 0 / 0 / 0 / 0
VND expected/observed minor units: 1300000 / 1300000
USD expected/observed minor units: 12155 / 12155
Replay E: visible data unchanged
Old-row scenario F: stale v1 for deleted key blocked by v2 tombstone
Conflict scenario I: both expected errors detected; accepted state unchanged
Technical SAP runtime gate: NOT_OBSERVED
Fixture data gate: PASS for D/E/F and accepted state in I
Downstream in real tenant: HOLD until authorized runtime evidence exists
```

Biên bản trên không gán một run ID SAP giả và không ghi Completed cho tenant chưa quan sát. Dòng cuối không mâu thuẫn với PASS fixture: hai kết luận nói về hai phạm vi bằng chứng khác nhau.

### 7.3 Nhánh ngoại lệ cần bàn giao

Nếu không biết v trong nguồn thực có semantics nào, người học không được áp quy tắc “lớn hơn thắng” một cách mặc định. Bàn giao câu hỏi cho chủ nguồn: version có tăng theo từng khóa không, delete có thứ tự không, after-image hay delta amount, và có thể nhận bản cũ ngoài cửa sổ retention không?

Nếu chỉ có Delta Only mà không có bằng chứng dữ liệu nền đầy đủ, không dùng vài thay đổi thành công để kết luận toàn bộ snapshot đã đủ. Cần một kế hoạch baseline riêng được duyệt. Nếu log nguồn không còn phần cần bù, một bước Resume giả định không đủ để chứng minh không mất dữ liệu; giữ HOLD và đánh giá phương án nạp lại có kiểm soát.

Nếu cùng một event ID có hai payload, giữ tên lỗi và bằng chứng được phép. Không tự chọn bản đến sau hoặc tăng version thủ công để vượt cổng. Hai tình huống đều có thể làm bằng chứng vẻ ngoài nhất quán nhưng sai dữ liệu nghiệp vụ.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả có thể thấy | Cách khắc phục trong phép kiểm chứng |
|---|---|---|
| Viết “restart xong” nhưng không ghi cấp, action và settings | Không tái lập được hành động đã xảy ra | Nối nhãn chính xác với runtime và cấu hình có hiệu lực |
| Append B0 lần hai rồi lấy DISTINCT khi báo cáo | Che lỗi lặp, vẫn có thể sai count ở nơi khác | Kiểm vật lý ở đích, giữ duplicateCopies và đối chiếu payload |
| Dùng amount/currency để khử lặp | Xóa một trong hai document hợp lệ | Dùng khóa nghiệp vụ đủ phạm vi; ca K phải giữ hai dòng |
| Chỉ kiểm không có duplicate | Bỏ lọt A2 đã xóa nhưng còn sót | Kiểm tập khóa thừa và ca xóa, không chỉ uniqueness |
| Coi upsert là tự động loại mọi khóa cũ | Đích có dữ liệu không còn trong chuẩn | Thiết kế ca G và quy tắc xóa được xác minh |
| Dùng thời điểm nhận để chọn bản thắng | Bản cũ đến muộn có thể ghi đè trạng thái mới | Dựa semantics thứ tự được nguồn bảo đảm; thiếu thì HOLD |
| Chỉ nhìn tổng tiền | Mất hoặc thay khóa có amount=0 không bị thấy | Anti-join/tập khóa và kiểm hiện diện dòng 0 |
| So B1 với B0 rồi gọi mọi khác biệt là lỗi retry | Chẩn đoán nhầm cập nhật hợp lệ | Chốt baseline, phạm vi thay đổi và sản phẩm current-state |
| Thấy assertion PASS rồi tuyên bố tenant an toàn | Mở downstream khi runtime chưa được kiểm | Tách fixture gate và runtime gate trong biên bản |
| Chạy lại liên tục khi lỗi không rõ nguyên nhân | Tạo thêm nhiễu và khó truy nguyên lần nào làm gì | Bảo toàn bằng chứng, xác minh trạng thái và xử lý nguyên nhân |

## Bài thực hành

Các bài dưới chỉ dùng bảng và oracle tổng hợp. Không thực hiện hành động trên SAP hoặc thay settings thật.

### Bài 1. Nhận lại B0 nguyên vẹn

**Đầu vào:** B0 có 6 dòng. Phương án P append hai bản; phương án Q đưa lại cùng initial vào mô hình a.

**Yêu cầu:** Tính rows, keys, duplicateCopies và hai tổng của từng phương án. Viết kết luận cho bảng trạng thái hiện tại và nêu vì sao việc P có cùng sáu khóa vẫn không đủ.

### Bài 2. Phục hồi sau phần thay đổi đã áp dụng

**Đầu vào:** B0 đã có đủ; 101–103 đã được áp dụng. Sau gián đoạn, mô hình nhận lại 101–105.

**Yêu cầu:** Tính trạng thái cuối B1 bằng tay, tách VND/USD. Nêu sự kiện nào là replay, sự kiện nào mới, và chứng minh vì sao count cuối là 7 chứ không phải 8 hoặc 11.

### Bài 3. Chặn bản cũ và phát hiện dữ liệu còn sót

**Đầu vào:** Ca F đưa lại A2 v=1 bằng ID vận chuyển mới. Ca G upsert các dòng B1 vào B0 nhưng không xử lý delete.

**Yêu cầu:** Giải thích cơ chế chặn trong F; tính số dòng, khóa thừa và tổng trong G. Nếu chỉ lưu dòng đang hiện hữu mà quên bằng chứng xóa, rủi ro nào chưa được kiểm soát?

### Bài 4. Count và tổng đúng nhưng sản phẩm sai

**Đầu vào:** B1 bị bỏ document 0000000108, thêm document 0000000999 amount=0 VND. Ca độc lập khác chỉ bỏ 0000000108 và người nhận có biên nhận đến seq105.

**Yêu cầu:** Tính các cổng đối chiếu của H và J. Viết hai câu bàn giao: một câu về dữ liệu, một câu về giới hạn của biên nhận. Không gọi tổng đúng là dữ liệu đầy đủ.

### Bài 5. Thiết kế cổng bàn giao khi fixture đạt nhưng runtime chưa rõ

**Đầu vào:** Ca D/E/F đạt đúng B1 trong bộ nhớ. Với tenant giả định cần bàn giao, chỉ có ảnh draft của flow, chưa nối được với bản triển khai và run settings; màn hình sau một yêu cầu được duyệt bị mất phản hồi. Người lập báo cáo chỉ có quyền đọc, chưa có bằng chứng của object bắt buộc và chưa đọc đích. Đây là tình huống trên giấy, không phải quan sát thật.

**Yêu cầu đầu ra:** Viết biên bản sáu dòng gồm: kết luận fixture; kết luận runtime; quyết định downstream; ba nhóm bằng chứng cần bổ sung; chủ trách nhiệm cần xác minh; một tiêu chí Given–When–Then để xem xét lại. Không đề xuất bấm lại, thay checkpoint hoặc xin quyền rộng hơn chỉ để thử.

### Gợi ý tự đối chiếu

<details>
<summary>Mở sau khi đã hoàn thành 5 bài thực hành</summary>

**Bài 1:** P có 12 dòng, 6 khóa, 6 bản sao dư, VND 2300000 và USD 24000 minor units; HOLD. Q vẫn có 6 dòng, 6 khóa, 0 bản sao dư, VND 1150000 và USD 12000; PASS trong fixture B0. Uniqueness của tập khóa lấy DISTINCT không cho biết số dòng vật lý đã bị nhân đôi.

**Bài 2:** 101–103 trả REPLAY; 104/105 được áp dụng mới. B1 có 7 dòng, tổng VND 1300000, USD 12155 minor units. Một delete làm giảm 1 dòng; hai insert làm tăng 2; các update không tăng số khóa. Không cộng số event nhận được vào row count.

**Bài 3:** Tombstone v=2 của A2 vẫn còn trong Map, nên A2 v=1 là STALE dù event ID/seq mới. G có 8 dòng/8 khóa, extra=1, duplicateCopies=0; VND 1100000, USD 12155. Khóa thừa là 0000000102 với -200000 VND. Nếu quên dấu xóa, bản cũ có thể dựng lại A2; replay cùng ID từng an toàn không chứng minh replay qua một ID khác cũng an toàn.

**Bài 4:** H có 7 dòng/7 khóa, missing=1, extra=1, duplicateCopies=0; tổng VND 1300000, USD 12155 vẫn đúng. J có 6 dòng/6 khóa, missing=1, extra=0, các tổng cũng đúng. Có thể bàn giao: “Giữ HOLD vì thiếu khóa bắt buộc, ca H còn có khóa ngoài chuẩn.” Và: “Biên nhận đến 105 chưa thay thế bằng chứng document 0000000108 đã hiện hữu trong sản phẩm đích đúng baseline.”

**Bài 5:** Fixture PASS cho D/E/F tại B1, không phải PASS tenant. Runtime UNKNOWN vì chưa nối được cấu hình có hiệu lực, trạng thái hành động và dữ liệu đọc lại; downstream HOLD. Cần ba nhóm bằng chứng: (1) bản triển khai, settings và phạm vi được duyệt; (2) kết quả yêu cầu trước cùng trạng thái/log object/partition bắt buộc; (3) baseline nguồn và readback đích đối chiếu đủ khóa/payload/dấu/currency. Chủ vận hành có quyền xác minh (1)/(2), chủ nguồn xác nhận baseline và chủ sản phẩm dữ liệu đối chiếu (3); người chỉ đọc không phát lệnh. Given đủ bằng chứng runtime đúng phạm vi và baseline dựng lại được, When đối chiếu đích đạt mọi cổng và các ngoại lệ được giải quyết, Then người có thẩm quyền mới quyết định mở đúng downstream; thiếu một phần vẫn HOLD. Các vai trò này là trách nhiệm của tình huống học tập, không phải tên role template SAP.

</details>

## Câu hỏi tự kiểm tra

Trả lời ngắn trước khi mở đáp án; các câu hỏi kiểm tra cách lập luận, không yêu cầu chạy SAP.

1. Vì sao cùng một từ “restart” chưa đủ xác định tác động của hành động phục hồi? Hồ sơ phải nối những yếu tố nào?
2. Nếu một nguồn chỉ cung cấp thời điểm nhận ở client, có thể dùng nó thay v của fixture không? Điều gì còn phải xác nhận?
3. Một event ID mới có chắc là giao dịch nghiệp vụ mới không? Phân biệt định danh vận chuyển với khóa dữ liệu.
4. Vì sao chuẩn expected1 phải độc lập với hàm apply, dù hai hàm đều cho kết quả chạy được?
5. Bằng chứng nào bị mất nếu biên bản HOLD trước đó được ghi đè bằng PASS của lần sau mà không ghi baseline và thay đổi?
6. Flow không báo lỗi và operation count lớn hơn row count có tự chứng minh mất dữ liệu hay lặp dữ liệu không? Vì sao?
7. Oracle hội tụ trong mọi ca đã thử có cho phép bảo đảm exactly-once và phục hồi sau khi log nguồn quá hạn không? Nêu giới hạn kết luận.

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

**Câu 1.** Phải nối nhãn hành động chính xác với cấp flow/object, trạng thái, bản triển khai và settings có hiệu lực. Tên gọi chung không cho biết đang tiếp tục phần chờ hay bắt đầu lại; thiếu bằng chứng phải giữ UNKNOWN/HOLD thay vì đoán tác động dữ liệu.

**Câu 2.** Không. Thời điểm nhận không bảo đảm thứ tự phiên bản nghiệp vụ theo khóa; mạng có thể giao bản cũ muộn. Cần xác nhận semantics thứ tự, update/delete, nguồn cung cấp và phạm vi bảo đảm. v chỉ là giả định tổng hợp đã công bố, không phải trường mặc định SAP.

**Câu 3.** Không. Ca F nhận một ID vận chuyển khác nhưng vẫn là trạng thái cũ của cùng khóa. Ngược lại ca K có hai khóa chứng từ khác nhau dù amount/currency giống nhau, nên phải giữ hai dòng hợp lệ. Cần dựa đúng hợp đồng, không khử lặp theo tiền hoặc ID vận chuyển riêng lẻ.

**Câu 4.** Nếu dùng chính apply để sinh chuẩn, cùng một lỗi xử lý xóa hoặc amount có thể nằm ở cả actual lẫn expected rồi tự báo khớp. Chuẩn viết độc lập từ hợp đồng và bảng chứng từ tạo một đường kiểm tra khác; vẫn phải tính và rà lại chuẩn, không coi độc lập là tự động đúng.

**Câu 5.** Mất dấu vết dữ liệu và cấu hình nào từng thất bại, nguyên nhân nào được sửa và bằng chứng nào cho phép thay kết luận. Giữ hai biên bản liên kết theo baseline/lần kiểm tra cho phép tái lập; PASS B1 không xóa lịch sử HOLD của một ca khác.

**Câu 6.** Không. Metric và số dòng hiện hữu có thể đo các đại lượng khác nhau: update, delete hoặc nhận lại không tương ứng một-một với dòng cuối. Cần đọc định nghĩa metric và kiểm dữ liệu theo baseline; trạng thái tốt cũng chưa thay thế kiểm khóa/payload và object bắt buộc.

**Câu 7.** Không. Oracle chỉ chứng minh mô hình trong bộ nhớ cho các giả định và ca đã thử; chưa kiểm commit/checkpoint, độ bền, retention, quyền hay runtime SAP. Khi phần log cần bù không còn, chưa có bằng chứng phục hồi đầy đủ; giữ HOLD và bàn giao đánh giá phương án được duyệt, không hứa Resume sẽ tự bù.

</details>

## Checklist nghiệm thu

- [ ] Đã chốt sản phẩm current-state, baseline B0/B1 và phạm vi nguồn; không so hai mốc khác nhau mà gọi là lỗi replay.
- [ ] Nhãn hành động, cấp flow/object, trạng thái và run settings được nối với bằng chứng có hiệu lực; phần chưa biết được ghi UNKNOWN.
- [ ] Khóa đủ bảy trường, document/item giữ dạng chuỗi và số 0 đầu; hai chứng từ cùng tiền không bị gộp.
- [ ] Semantics after-image, version, event ID và delete của fixture được phân biệt với bảo đảm thật của nguồn.
- [ ] Chuẩn B1 viết độc lập; 7 dòng, VND 1300000 và USD 12155 minor units được tính lại theo dấu và currency.
- [ ] Phần giao nhau 101–103 và lần đưa lại toàn bộ delta không làm nhân đôi hoặc làm mất trạng thái hợp lệ.
- [ ] Dòng 0 được kiểm bằng hiện diện khóa; ca H/J bị giữ HOLD dù tổng tiền khớp.
- [ ] Delete và bản cũ được kiểm riêng; A2 không còn trong dữ liệu hiển thị, tombstone không bị đếm như chứng từ.
- [ ] Hai loại xung đột bị phát hiện trước khi sửa trạng thái; không tự chọn bản cuối hay tăng version để vượt kiểm soát.
- [ ] Readback đối chiếu thiếu/thừa/lặp/sai payload và tổng; biên nhận hoặc metric không thay thế tập đích.
- [ ] Biên bản giữ lịch sử, baseline và giới hạn; PASS fixture tách khỏi cổng runtime/downstream thực tế.
- [ ] Không có thao tác SAP thật, bí mật hay dữ liệu cá nhân trong bài; mọi đề xuất áp dụng thật cần đúng quyền và phê duyệt phạm vi.

## Ghi nhớ phạm vi kết luận

Chạy lại an toàn là một thuộc tính của **đầu vào, khóa, semantics cập nhật/xóa, cơ chế phục hồi và sản phẩm đích cụ thể**. Nó không được chứng minh chỉ bằng một nút Run hoặc một tổng tiền.

Sau bài học, sản phẩm có thể bàn giao là ma trận thử, baseline B0/B1, kết quả oracle, bảng chênh lệch và biên bản có giới hạn rõ ràng. Những thứ này giúp chuẩn bị kiểm chứng Datasphere có trách nhiệm; chúng không phải bằng chứng đã chạy hoặc triển khai trên SAP.

## Tài liệu tham khảo

Các trang dưới được đối chiếu ngày **17/12/2026**. Khi áp dụng trong môi trường thật, cần kiểm lại release, connection, source/target và quyền được giao. Nội dung fixture, ngưỡng quyết định và mô hình JavaScript là thiết kế của bài, không phải API hoặc tính năng được các trang này cung cấp.

1. [Working With Existing Replication Flow Runs](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/working-with-existing-replication-flow-runs-da62e1e.md): tham chiếu điều kiện hành động theo flow/object.
2. [Run a Replication Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/run-a-replication-flow-98a26b2.md): tham chiếu chạy và phục hồi.
3. [Configure the Run Settings of a Replication Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/configure-the-run-settings-of-a-replication-flow-3f5ba0c.md): tham chiếu cấu hình có hiệu lực.
4. [Statuses and Substatuses for Replication Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/statuses-and-substatuses-for-replication-flows-fafc1e2.md): tham chiếu cách đọc trạng thái.
5. [Understanding Replication Flow Metrics](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/understanding-replication-flow-metrics-39c116d.md): tham chiếu định nghĩa metric.
6. [Monitoring Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-flows-b661ea0.md): tham chiếu điều kiện quyền và quan sát.
