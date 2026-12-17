# Chốt ánh xạ khóa và trường thời gian phục vụ đối soát

> **Trọng tâm bài học:** Chốt grain, ánh xạ khóa và ý nghĩa từng trường thời gian trước khi dùng dữ liệu SAP Datasphere để đối soát chứng từ. **Nguyên tắc cốt lõi:** Chỉ kết luận khớp khi hai tập có cùng phạm vi, cùng mốc trạng thái được chứng minh và cùng quy tắc so sánh; trạng thái chạy tốt, tổng tiền bằng nhau hay timestamp mới nhất đều chưa đủ.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt grain nghiệp vụ, khóa dòng hiện hành, khóa sự kiện thay đổi và khóa nhóm báo cáo.
- Chỉ ra vì sao số chứng từ hoặc timestamp đơn lẻ thường chưa đủ để nhận diện dòng.
- Ánh xạ riêng ngày nghiệp vụ, ngày ghi sổ, thời điểm sự kiện, thay đổi nguồn và nạp đích.
- Ghi rõ múi giờ, độ chính xác, giá trị thiếu và quy tắc chuyển đổi cho từng trường thời gian.
- Xử lý bằng chứng trùng timestamp, đến muộn, gửi lại và thay đổi thuộc kỳ cũ mà không đoán thứ tự.
- Chốt mốc đối soát có bằng chứng hoàn tất, tách khỏi timestamp theo dõi kỹ thuật.

## 1. Bối cảnh và phạm vi hợp đồng

Một luồng nạp có trạng thái chạy tốt vẫn có thể làm hai dòng chứng từ trở thành một, giữ lại phiên bản cũ hoặc bỏ sót bút toán ghi sổ lùi ngày. Muốn kết luận dữ liệu trong SAP Datasphere khớp nguồn, trước hết phải xác định **một dòng đại diện cho điều gì**, **những trường nào nhận diện đúng dòng đó** và **hai phía đang được so tại cùng trạng thái nào**.

Bài này thuộc chương **Luồng nạp Datasphere** của SAP Data Analytics. Trọng tâm là lập hợp đồng ánh xạ phục vụ đối soát, từ chứng từ nguồn đến bảng đích và tập kiểm chứng. Không hướng dẫn triển khai kết nối, thay đổi hệ thống SAP hay tự xây dựng cơ chế delta thay cho cơ chế được SAP hỗ trợ.

Sản phẩm cần bàn giao không chỉ là danh sách `source_column -> target_column`. Nó gồm ba phần gắn với nhau:

| Phần hợp đồng | Câu hỏi phải trả lời | Ví dụ bằng chứng |
|---|---|---|
| Định danh | Hai dòng có cùng thực thể hay chỉ cùng số chứng từ? | Metadata nguồn, hồ sơ grain, kiểm tra duy nhất và không rỗng |
| Thời gian | Trường này mô tả sự kiện gì, theo lịch và múi giờ nào? | Định nghĩa nghiệp vụ, kiểu nguồn/đích, mẫu chuyển đổi |
| Đối soát | Hai tập được chốt tại trạng thái nào và cho ai xem? | Snapshot tham chiếu, phạm vi quyền, mốc hoàn tất, bảng chênh lệch |

Một câu kết luận đạt yêu cầu có dạng: “Đối với phạm vi P, tại mốc nguồn C105, bảng hiện hành đích có cùng tập khóa và cùng thuộc tính nghiệp vụ với snapshot tham chiếu S1; các kiểm tra số dòng, số chứng từ và tổng theo tiền tệ đều đạt.” Câu “đã nạp đến 09:15” không thay thế được kết luận đó.

## 2. Những giới hạn SAP cần kiểm tra trước khi chốt ánh xạ

### 2.1. Ánh xạ không đồng nghĩa với quyền tự thay khóa

Trong phần định nghĩa mappings của Replication Flow, SAP cho phép đổi tên, kiểu và nội dung cột. Cột đánh dấu khóa trong giao diện mappings chỉ cung cấp thông tin, không phải chỗ tùy ý sửa tư cách khóa. Các hàm ngày giờ UTC có thể điền giá trị hiện tại vào cột; vì vậy phải phân biệt giá trị do phép nạp sinh với thời điểm có sẵn ở nguồn. [SAP: Define Mappings in a Replication Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/define-mappings-in-a-replication-flow-2c7948f.md)

Hệ quả thiết kế của bài: nếu cần `loaded_at_utc`, đặt tên và mô tả nó đúng là dấu thời gian kỹ thuật. Không lấy cột `source_changed_at` rồi thay nội dung bằng thời gian hiện tại chỉ để dễ so sánh. Việc đó xóa mất bằng chứng về nguồn, dù kiểu đích vẫn là timestamp.

### 2.2. Nguồn ABAP không phải một dạng dữ liệu duy nhất

Khả năng lấy đối tượng và biểu diễn kiểu phụ thuộc nguồn, phiên bản và loại đối tượng. SAP mô tả lựa chọn Content Type ảnh hưởng chuyển đổi ngày/giờ; cấu hình ở mức cột có thể khác mức flow. Tài liệu cũng chỉ cho phép cấu hình khóa cho một số trường hợp đối tượng thiếu khóa, với yêu cầu giá trị khóa duy nhất và không null. Không suy ra rằng mọi CDS, ODP hay bảng SLT đều dùng được cùng cách. [SAP: SAP S/4HANA and Other ABAP Sources for Replication Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/sap-s-4hana-and-other-abap-sources-for-replication-flows-3f70579.md)

Khi lập hợp đồng thật, ghi rõ tên kỹ thuật đối tượng được phép dùng, loại đối tượng, phiên bản liên quan, kiểu đích và cấu hình Content Type thực tế. Không mặc định mọi trường ngày ABAP đã thành `DATE`, mọi timestamp là UTC, hoặc một cờ khóa trong CDS tự chứng minh grain sau phép join.

### 2.3. Loại nạp không chứng minh tính đầy đủ của tập hiện hành

SAP phân biệt Initial Only, Initial and Delta và Delta Only. Với Delta Only, những dòng không thay đổi sau khi bắt đầu có thể không xuất hiện ở đích; đích vì thế không đương nhiên là snapshot đầy đủ của nguồn. Loại nạp được hỗ trợ còn phụ thuộc cặp nguồn/đích. [SAP: Configure the Run Settings of a Replication Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/configure-the-run-settings-of-a-replication-flow-3f5ba0c.md)

Bài thực hành dưới đây cung cấp sẵn snapshot ban đầu và nhật ký thay đổi giả lập có thứ tự được cam kết. Đây là **oracle học tập**, không phải mô tả cách SAP phát hiện hay phát lại delta. Trong dự án thật, checkpoint có thể là bằng chứng riêng của connector hoặc quy trình chốt được phê duyệt; không tự chế trường sequence nếu nguồn không cung cấp.

## 3. Chốt grain trước khi chọn danh sách cột khóa

### 3.1. Viết grain thành một câu không mơ hồ

Ví dụ hợp đồng cho bảng hiện hành trong bài:

> Một dòng là trạng thái hiện hành của **một khoản mục chứng từ** trong một hệ thống nguồn, client, ledger, công ty và năm tài chính xác định.

Đây là grain **giả lập để học**, không khẳng định mọi nguồn kế toán SAP đều có cùng cấu trúc. Nếu một đối tượng thật còn tách theo loại tiền, valuation hoặc chiều khác, grain và khóa phải phản ánh điều đó. Ngược lại, không tự thêm một trường có thể đổi chỉ vì nó giúp hết trùng ở mẫu thử.

Đối chiếu bốn grain thường bị trộn:

| Lớp dữ liệu | Một dòng đại diện | Khóa phù hợp phải được chứng minh | Không dùng thay thế |
|---|---|---|---|
| Chứng từ đầu mục | Một chứng từ trong ngữ cảnh định danh | Khóa chứng từ, không có số khoản mục | Khóa của từng dòng chứng từ |
| Khoản mục hiện hành | Trạng thái hiện hành của một khoản mục | Khóa ổn định của khoản mục | Timestamp thay đổi |
| Nhật ký thay đổi | Một thông điệp hoặc phiên bản thay đổi | Định danh sự kiện theo hợp đồng nguồn | Chỉ khóa khoản mục |
| Tổng hợp báo cáo | Một nhóm kỳ/công ty/tiền tệ và các chiều đã chọn | Tập chiều GROUP BY thực tế | Khóa raw mà phép tổng hợp đã loại bỏ |

Một khoản mục được cập nhật hai lần vẫn chỉ có một dòng trong bảng hiện hành, nhưng có thể có hai sự kiện khác nhau trong nhật ký. Nếu append cả hai bản cập nhật rồi cộng số tiền như hai nghiệp vụ mới, báo cáo sẽ đếm lặp trạng thái.

### 3.2. Khóa ứng viên và phép thử bắt buộc

Với ví dụ này, khóa hiện hành K là bộ có thứ tự:

```text
K = (source_system, client, ledger, company_code,
     fiscal_year, document_id, item_id)
```

Mỗi thành phần giữ dạng chuỗi chuẩn của hợp đồng. `document_id="0000004711"` và `item_id="001"` không bị ép thành số. Trong hệ thống thật, có thể cần quy tắc chuyển đổi ngoài/trong khác; chỉ áp dụng sau khi đã chứng minh và ghi nhận tính hai chiều hoặc giới hạn mất thông tin.

Trước khi xác nhận khóa:

1. **Đầy đủ:** không null, không rỗng, không chuỗi chỉ gồm khoảng trắng ở thành phần bắt buộc.
2. **Duy nhất tại grain:** không có hai dòng khác nhau cùng K trong một snapshot nguồn hợp lệ.
3. **Ổn định qua cập nhật:** sửa số tiền hay ngày ghi sổ không tự tạo thực thể mới.
4. **Đủ ngữ cảnh:** cùng số chứng từ ở hai hệ thống, công ty, ledger hoặc năm vẫn phân biệt được.
5. **Không mất qua biến đổi:** độ dài đích đủ; không cắt đầu 0, cắt đuôi, gộp hoa/thường hay trim tùy tiện.
6. **Kiểm được sau join:** một bảng tra cứu có nhiều bản ghi hiệu lực có thể nhân dòng dù raw ban đầu duy nhất.

Kiểm tra trên một ngày yên tĩnh chưa chứng minh khóa có hiệu lực cho mọi kỳ. Hồ sơ cần cả định nghĩa nguồn lẫn dữ liệu đối chứng qua ít nhất các trường hợp giao năm, nhiều công ty và cập nhật đã biết. Nếu không có bằng chứng đó, ghi `KEY_UNPROVEN`, không “sửa” bằng `DISTINCT`.

### 3.3. Vì sao các cách vá nhanh thường làm mất chứng cứ?

| Cách chọn khóa sai | Kết quả có vẻ hợp lý | Sai ở đâu? |
|---|---|---|
| Chỉ `document_id, item_id` | Giảm số dòng, hết trùng sau upsert | Gộp các thực thể ở nguồn/công ty/ledger khác nhau |
| Thêm `source_changed_at` vào khóa hiện hành | Mọi phiên bản đều duy nhất | Biến cập nhật thành dòng hiện hành mới |
| Thêm `loaded_at_utc` | Lần nạp nào cũng phân biệt được | Gửi lại tạo bản sao; thời gian nạp không phải danh tính nghiệp vụ |
| Sinh ID ngẫu nhiên ở đích | Không còn lỗi duplicate key | Mất cách cập nhật/xóa đúng dòng nguồn |
| Hash một chuỗi nối thiếu quy tắc | Khóa ngắn, tiện join | Va chạm do mã hóa nhập nhằng hoặc do hash; thiếu truy nguyên |
| `ROW_NUMBER()` theo timestamp rồi lấy 1 | Chỉ còn một dòng mỗi K | Chọn ngẫu nhiên khi timestamp bằng nhau hoặc đã bị làm tròn |

Nếu cần surrogate key để phục vụ mô hình phân tích, vẫn giữ bộ khóa nguồn và quan hệ ánh xạ được kiểm soát. Surrogate key không phải bằng chứng rằng grain đúng. Với hash, lưu danh sách cột, thứ tự, cách mã hóa null, chuẩn hóa và phiên bản thuật toán; vẫn kiểm chứng uniqueness của khóa gốc.

## 4. Hợp đồng thời gian: một tên cột không thể thay sáu ý nghĩa

### 4.1. Phân loại theo sự kiện được mô tả

Các tên sau là **tên logic do bài đặt**, không phải danh mục cột SAP chuẩn dùng chung:

| Trường logic | Nghĩa đã chốt | Dùng chính trong đối soát | Không được suy ra |
|---|---|---|---|
| `event_at` | Thời điểm nghiệp vụ xảy ra theo hệ thống ghi nhận | Phân tích đến muộn, giải thích trình tự nghiệp vụ | Thời điểm đã commit hoặc đã nạp |
| `business_date` | Ngày nghiệp vụ quy ước | Nhóm theo ngày hoạt động đã thống nhất | Mốc kỹ thuật tuyệt đối trên UTC |
| `posting_date` | Ngày ghi sổ của chứng từ | Chọn tập báo cáo kế toán | Ngày chứng từ xuất hiện lần đầu ở đích |
| `fiscal_year`, `fiscal_period` | Năm/kỳ theo lịch tài chính áp dụng | Phân chia kỳ báo cáo | Luôn bằng năm/tháng của posting date |
| `source_changed_at` | Dấu thời gian thay đổi, nếu nguồn có định nghĩa đáng tin | Kiểm tra freshness theo nghĩa đã công bố | Định danh sự kiện, thứ tự commit hay điều kiện delta mặc định |
| `source_checkpoint` | Mốc trạng thái nguồn được quy trình đảm bảo | Chốt snapshot so sánh | Một timestamp có sẵn cho mọi connector |
| `extracted_at_utc` | Thời điểm một bước trích xuất ghi nhận | Truy vết bước lấy dữ liệu | Thời điểm nghiệp vụ phát sinh |
| `loaded_at_utc` | Thời điểm bước ghi đích ghi nhận | Độ trễ kỹ thuật, truy vết lần nạp | Nội dung nguồn đầy đủ tới mốc đó |
| `accepted_at_utc` | Thời điểm bộ kiểm chứng chấp nhận kết quả | Bằng chứng phê duyệt dữ liệu | Mốc commit của nguồn |

Không cần đối tượng nguồn nào cũng có đủ các trường. Trường không tồn tại phải được ghi là không có, kèm giới hạn kiểm chứng. Không đặt thời gian nạp vào chỗ trống của thời gian sự kiện để tạo cảm giác đầy đủ.

`posting_date` thường là giá trị ngày chứ không phải một instant. Với ngày giả lập `2026-11-30`, không tự gắn `00:00:00Z` rồi đổi múi giờ, vì có thể làm đổi ngày khi hiển thị. Kỳ tài chính cũng là nhãn theo lịch nghiệp vụ; phải có định nghĩa lịch nếu suy ra từ ngày.

### 4.2. Mỗi trường instant phải có quy tắc múi giờ

Hợp đồng tối thiểu cần: định dạng nguồn; có offset hay không; múi giờ nghiệp vụ nếu thiếu offset; quy tắc xử lý giờ không tồn tại/nhập nhằng; kiểu đích; độ chính xác; cách giữ giá trị gốc; xử lý lỗi.

Ví dụ chuyển đổi đúng theo dữ kiện có offset:

```text
2026-12-17T16:00:00.123+07:00
= 2026-12-17T09:00:00.123Z
```

Hai biểu diễn đó là cùng một instant, không phải hai lần thay đổi. Ngược lại, `2026-12-17 16:00:00.123` không có thông tin múi giờ thì chưa đủ để tự đổi về UTC. Không dùng múi giờ máy người xem hoặc múi giờ của worker làm giả định ngầm.

Các tình huống cần định trước:

- Có offset rõ: chuyển theo offset, giữ bản gốc và thông tin quy đổi nếu cần truy nguyên.
- Chỉ có ngày và giờ địa phương: yêu cầu múi giờ được chủ nguồn xác nhận cùng quy tắc DST nếu áp dụng.
- Giờ địa phương rơi vào đoạn lặp khi chuyển DST: cần offset hoặc quy tắc phân biệt có bằng chứng; không âm thầm chọn một phía.
- Giá trị không hợp lệ hoặc sentinel: giữ trạng thái lỗi riêng; không đổi thành “hiện tại” hay epoch 0.
- Giá trị null được phép: giữ null và lý do nếu có, không coi null là thay đổi mới nhất/cũ nhất theo mặc định.

SAP HANA cung cấp các hàm thời gian UTC; tài liệu `CURRENT_UTCTIMESTAMP` mô tả tham số độ chính xác phần giây từ 0 đến 7. Điều đó không có nghĩa mọi nguồn hay phép nạp đều cung cấp đủ 7 chữ số hoặc tự mang thông tin múi giờ. [SAP HANA Cloud: CURRENT_UTCTIMESTAMP](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-sql-reference-guide/current-utctimestamp-function-datetime?locale=en-us)

### 4.3. Độ chính xác là một phần của quy tắc chọn phiên bản

Xét hai giá trị UTC đã chuẩn hóa cùng độ dài:

```text
T1 = 2026-12-17T09:00:00.1234000Z
T2 = 2026-12-17T09:00:00.1234001Z
```

Nếu trung gian chỉ giữ millisecond, cả hai thành `.123`. Không được kết luận “nguồn gửi lặp” chỉ vì timestamp đích bằng nhau. Cũng không được pad thêm số 0 rồi tuyên bố đã phục hồi độ chính xác bị mất.

Quy tắc của hợp đồng nên ghi riêng:

| Nội dung | Ví dụ cam kết trong bài | Khi không đạt |
|---|---|---|
| Độ chính xác fixture chính | Millisecond, đúng 3 chữ số | Từ chối giá trị khác định dạng khi chạy oracle chính |
| Bài kiểm tra mất chính xác riêng | Hai giá trị 7 chữ số giữ dưới dạng chuỗi/tick chính xác | Không đưa qua `Date` JavaScript để chọn thứ tự |
| Chuẩn so sánh | Instant đã chuẩn hóa UTC; không so chuỗi local lẫn offset | Chuẩn hóa trước hoặc cách ly |
| Quy tắc làm tròn | Không làm tròn trong khóa hay tie-breaker | Đánh giá lại hợp đồng và khả năng truy nguyên |
| Thiếu thứ tự tin cậy | Đánh dấu xung đột, giữ bằng chứng | Không chọn bằng thời gian đến đích |

## 5. Khóa sự kiện, thứ tự và tie-breaker

### 5.1. Ba khái niệm phải tách

- **Khóa thực thể K:** dòng nghiệp vụ nào bị tác động?
- **Event ID:** đây là cùng thông điệp gửi lại hay một thay đổi khác?
- **Thứ tự nguồn:** nếu hai thay đổi tác động cùng K, trạng thái nào có hiệu lực sau?

Một Event ID là duy nhất không đồng nghĩa nó sắp xếp được theo thời gian. Một UUID hoặc hash payload không tự trở thành tie-breaker nghiệp vụ. Timestamp có thể bằng nhau vì đồng hồ, giao dịch theo lô hoặc giảm độ chính xác.

Trong fixture, người cung cấp dữ liệu giả lập cam kết `seq` là số thứ tự duy nhất, tăng theo trạng thái nguồn trong một luồng duy nhất, và `event_id` nhận diện thông điệp. Vì có cam kết đó, oracle có thể dựng trạng thái C105. **Không khái quát `seq` thành cột có sẵn ở CDS, ODP, SLT hay mọi Replication Flow.**

Nếu nguồn thật chỉ đảm bảo thứ tự trong partition hoặc trên một khóa, hợp đồng checkpoint phải phản ánh đúng phạm vi đó. Không lấy maximum của các partition để tuyên bố mọi partition đã hoàn tất. Có thể cần một vector mốc hoặc snapshot tham chiếu riêng được nguồn hỗ trợ.

### 5.2. Ma trận quyết định cho xung đột

| Quan sát | Diễn giải được phép | Hành động trong hợp đồng |
|---|---|---|
| Cùng Event ID, cùng payload nguồn | Gửi lại cùng một thông điệp theo fixture | Ghi nhận nhận lại, không áp dụng nghiệp vụ lần hai |
| Cùng Event ID, payload khác | Vi phạm định danh sự kiện | Dừng chứng nhận; giữ cả hai bằng chứng |
| Cùng K, khác Event ID, timestamp bằng nhau, có thứ tự nguồn | Hai thay đổi khác nhau vẫn phân biệt được | Dùng thứ tự được cam kết, không theo arrival |
| Cùng K, timestamp bằng nhau, không có thứ tự đủ tin cậy | Chưa biết bản nào sau | `ORDER_UNRESOLVED`; lấy bằng chứng/snapshot chuẩn |
| Cùng K ở hai snapshot có thuộc tính khác | Có thay đổi trạng thái hoặc sai ánh xạ | So với mốc chốt trước khi kết luận |
| Cùng K xuất hiện hai dòng trong snapshot hiện hành | Vi phạm grain hoặc nhân dòng | Không tự deduplicate để che lỗi |
| Hai dòng số tiền đối dấu | Có thể là hai khoản mục hợp lệ | Giữ khóa từng dòng, không xóa vì tổng bằng 0 |

Trường hợp “cập nhật lại khóa” cần quyết định riêng: nguồn xem đó là xóa thực thể cũ và thêm thực thể mới, hay sửa một định danh bên ngoài trong khi có khóa ổn định khác? Không tự biến một thay đổi thành update theo khóa mới rồi để lại dòng cũ.

## 6. Chốt mốc đối soát mà không dùng nhầm watermark

### 6.1. Ba mốc không thay thế nhau

```mermaid
flowchart LR
  A["Trạng thái nguồn C105"] --> B["Snapshot tham chiếu S1"]
  A --> C["Bằng chứng hoàn tất nạp tới C105"]
  C --> D["Tập đích được chốt theo C105"]
  B --> E["So khóa và thuộc tính cùng phạm vi"]
  D --> E
  F["Thời gian chạy và loaded_at"] --> G["Theo dõi độ trễ kỹ thuật"]
  E --> H["Kết luận đối soát"]
```

- **Mốc nghiệp vụ:** ví dụ ngày ghi sổ từ `2026-11-01` đến trước `2026-12-01`.
- **Mốc trạng thái:** nguồn tại C105, trong đó đã có bút toán được nhập muộn nhưng ghi sổ tháng 11.
- **Mốc vận hành:** bước nạp xong lúc `09:15Z`, bước kiểm tra chấp nhận lúc `09:16Z`.

Muốn đối soát tháng 11 tại C105, lấy **trạng thái hiện hành đã chốt C105**, rồi áp dụng điều kiện kỳ nghiệp vụ đúng hợp đồng. Không lọc “chỉ những dòng đã load trong tháng 11”; cách đó bỏ dòng ghi sổ tháng 11 nhưng xuất hiện tháng 12.

### 6.2. Cửa sổ nửa mở có ích nhưng không phải thuật toán delta

Quy ước `[start, end)` giúp hai cửa sổ liền nhau không cùng nhận giá trị đúng tại biên. Ví dụ tập kiểm tra timestamp:

```text
W1 = [2026-12-17T09:00:00.000Z, 2026-12-17T09:00:02.000Z)
W2 = [2026-12-17T09:00:02.000Z, 2026-12-17T09:00:04.000Z)
```

Một sự kiện đúng `09:00:02.000Z` thuộc W2. Đây chỉ là quy tắc **chia tập kiểm tra theo trường thời gian đã nêu**. Nó không chứng minh tất cả thay đổi nguồn đã được lấy, không xử lý tự động delete, không phân biệt được nhiều thay đổi cùng timestamp và không thay cho checkpoint của connector.

Không hướng dẫn Replication Flow bằng cách tự thêm bộ lọc `changed_at > last_max` khi chưa biết semantics nguồn. Nếu nhiều sự kiện có cùng giá trị `last_max`, toán tử `>` có thể bỏ sót; đổi sang `>=` lại cần xử lý gửi lại, thứ tự và các trường hợp khác. Không có một mẹo watermark timestamp chung cho mọi nguồn SAP.

### 6.3. Đến muộn và ghi sổ lùi ngày là hai chuyện khác nhau

| Hiện tượng | Ví dụ | Phép kiểm tra cần dùng |
|---|---|---|
| Đến đích muộn | Nguồn đổi 09:00:01, đích nhận 09:12 | So mốc hoàn tất với phạm vi C105, không chỉ max loaded_at |
| Ghi sổ lùi ngày | Nguồn thêm 17/12, posting date là 30/11 | Đối soát lại kỳ bị tác động tại trạng thái nguồn mới |
| Sự kiện nghiệp vụ xảy ra trước khi ghi nhận | Event 01/12 nhưng nguồn chỉ ghi nhận 17/12 | Giữ riêng event_at và source_changed_at |
| Kỹ thuật đến sai thứ tự | Bản 102 tới trước bản 101 | Dùng semantics thứ tự nguồn đã xác nhận |
| Đồng hồ không khớp | loaded_at nhỏ hơn timestamp nguồn | Kiểm tra clock, múi giờ và định nghĩa; không vội lấy độ trễ âm làm lỗi dữ liệu nghiệp vụ |

Nếu không có snapshot “as of” hay bằng chứng cùng mốc, báo cáo phải ghi `NOT_COMPARABLE_YET` thay vì tự lấy ảnh chụp nguồn mới nhất và so với đích chậm hơn. Có thể chốt theo quy trình được cho phép, nhưng phải ghi giới hạn và không làm thay đổi hệ thống chỉ để tạo số đẹp.

## 7. Sản phẩm mẫu: hợp đồng ánh xạ CA-KEY-TIME-01

Toàn bộ mã hệ thống, công ty, chứng từ và số tiền trong phần thực hành đều tổng hợp. Các cột logic không được coi là tên field tồn tại trong một đối tượng SAP thật. Không cần tài khoản SAP hay kết nối mạng để làm bài.

### 7.1. Phạm vi và định dạng

- Bảng `CURRENT_ITEM` có grain khoản mục hiện hành đã mô tả ở mục 3.
- Khóa K gồm 7 trường; năm tài chính trong fixture là chuỗi `"2026"`, client là `"100"`.
- `document_id` dài 10 chữ số; `item_id` dài 3 chữ số. Giữ nguyên số 0 đầu.
- Có hai tiền tệ USD và EUR, **riêng fixture này** cùng có 2 chữ số thập phân. `amount_minor` là số nguyên cent có dấu, không phải số tiền dấu phẩy động.
- Không đổi ngoại tệ, không cộng USD với EUR, không bỏ dòng bằng 0.
- Snapshot S0 là trạng thái ban đầu hoàn chỉnh. S1 là snapshot tham chiếu được khai báo độc lập tại checkpoint C105.
- Nhật ký là dữ liệu học tập với after-image đầy đủ cho insert/update và đủ khóa cho delete. Không suy diễn rằng mọi nguồn thật phát thông điệp cùng hình dạng.
- Thời gian chính ở UTC với độ chính xác millisecond. Ngày ghi sổ giữ dưới dạng ngày ISO, không đổi múi giờ.
- Chỉ các sự kiện có `seq <= 105` được dùng cho trạng thái C105. Sự kiện 106 thuộc trạng thái tương lai, kể cả khi nó đến sớm.

Phạm vi P dùng cho phép kiểm tra có giới hạn công ty:

```text
source_system = S4A
client        = 100
ledger        = 0L
company_code  = A100
```

P là phạm vi lọc kiểm chứng giả lập, **không phải cấu hình phân quyền SAP**. Khi áp dụng thật, đối soát dưới tài khoản/phạm vi được phép; không tăng quyền hoặc bỏ bộ lọc an ninh để làm hai số bằng nhau. Nếu nguồn và đích nhìn khác phạm vi, kết luận phải ghi rõ không tương đương về quyền.

### 7.2. Bảng ánh xạ logic

| Trường nguồn giả lập | Trường đích logic | Kiểu/biến đổi | Kiểm tra và xử lý lỗi |
|---|---|---|---|
| `src` | `source_system` | Chuỗi, giữ mã | Thành phần K; không suy từ tên file sau khi đã gộp nhiều nguồn |
| `client` | `client` | Chuỗi 3 ký tự | Thành phần K; không đổi `100` thành số để dùng chung tùy tiện |
| `ledger` | `ledger` | Chuỗi, giữ nguyên | Thành phần K; 0L và 2L khác nhau |
| `company` | `company_code` | Chuỗi 4 ký tự | Thành phần K, đồng thời là chiều phạm vi P |
| `fy` | `fiscal_year` | Chuỗi theo hợp đồng | Không lấy năm của loaded_at thay thế |
| `doc` | `document_id` | Chuỗi 10 chữ số | Không cắt số 0 đầu, không tràn độ dài |
| `item` | `item_id` | Chuỗi 3 chữ số | Không dùng số thứ tự dòng trả về làm item |
| `currency` | `currency` | USD/EUR trong fixture | Không null; tổng luôn phân theo tiền tệ |
| `amount_minor` | `amount_minor` | Số nguyên cent có dấu | Giữ số âm, số 0; không dùng trị tuyệt đối làm measure |
| `posting_date` | `posting_date` | Ngày ISO | Hợp lệ theo lịch; không ghép múi giờ |
| `changed_at` | `source_changed_at` | Instant UTC 3 chữ số | Giữ semantics nguồn; không ghi đè bằng thời gian nạp |
| `event_id` | `source_event_id` ở nhật ký | Chuỗi, không đưa vào K hiện hành | Phân biệt gửi lại và thay đổi khác |
| `seq` | `source_seq` trong oracle | Số nguyên theo cam kết fixture | Thứ tự duy nhất trong luồng giả lập này |
| `arrived_at` | Dấu thời gian nhận kỹ thuật | Instant UTC 3 chữ số | Không dùng để chọn phiên bản đúng |
| Không có ở dữ liệu nghiệp vụ | `loaded_at_utc` nếu quy trình ghi thêm | Ghi rõ bước sinh ra | Không giả là timestamp nguồn, không dùng chứng minh completeness |

Hợp đồng thật cần thay cột “nguồn giả lập” bằng tên kỹ thuật và bằng chứng metadata đúng đối tượng. Nếu một phép ánh xạ đổi kiểu, thêm cột hoặc cắt độ dài, ghi phiên bản ánh xạ và phạm vi dữ liệu chịu ảnh hưởng. Không chỉ lưu ảnh giao diện sau cùng mà không biết flow đang dùng bản nào.

### 7.3. Snapshot ban đầu S0

Để bảng gọn, mọi dòng có client `100`, năm `2026`, posting date `2026-12-17`, changed_at `2026-12-17T08:00:00.000Z`. Các số trong cột tiền là **đơn vị tiền chính**, còn oracle lưu cent.

| Nhãn học tập | Hệ thống | Ledger | Công ty | Chứng từ | Khoản mục | Tiền tệ | Số tiền |
|---|---|---|---|---|---|---|---:|
| R1 | S4A | 0L | A100 | 0000004711 | 001 | USD | 100.00 |
| R2 | S4A | 0L | A100 | 0000004711 | 002 | USD | -20.00 |
| R3 | S4A | 0L | A200 | 0000004711 | 001 | USD | 70.00 |
| R4 | S4B | 0L | A100 | 0000004711 | 001 | USD | 90.00 |
| R5 | S4A | 2L | A100 | 0000004711 | 001 | USD | 40.00 |
| R6 | S4A | 0L | A100 | 0000004712 | 001 | EUR | 50.00 |
| R7 | S4A | 0L | A100 | 0000004713 | 001 | USD | 0.00 |
| R8 | S4A | 0L | A100 | 0000004714 | 001 | EUR | -10.00 |

R1, R3, R4, R5 dùng cùng số chứng từ và khoản mục nhưng khác thực thể. R1 và R2 cùng chứng từ nhưng là hai khoản mục. R7 bằng 0 vẫn là một dòng tồn tại, cần được theo dõi khi có delete.

### 7.4. Nhật ký thay đổi và thứ tự nhận

Ngày ở cột giờ UTC đều là `2026-12-17`; dấu thập phân giữ millisecond. `seq` không phải nhãn xếp theo thời gian đến.

| seq / Event ID | Hành động | Khóa tác động | changed_at UTC | arrived_at UTC | Nội dung |
|---|---|---|---|---|---|
| 101 / E101 | Update | R1 | 09:00:00.123 | 09:08:00.000 | USD từ 100.00 thành 110.00 |
| 102 / E102 | Update | R1 | 09:00:00.123 | 09:01:00.000 | USD thành 120.00; cùng timestamp với 101 |
| 103 / E103 | Insert | R9: S4A/100/0L/A100/2026/0000004715/001 | 09:00:01.000 | 09:12:00.000 | USD 30.00; posting date 2026-11-30 |
| 104 / E104 | Delete | R7 | 09:00:01.500 | 09:00:05.000 | Chỉ cần đủ K để nhận diện dòng xóa |
| 105 / E105 | Update | R6 | 09:00:02.000 | 09:13:00.000 | EUR từ 50.00 thành 55.00 |
| 106 / E106 | Insert | R10: S4A/100/0L/A100/2026/0000004716/001 | 09:00:03.000 | 09:00:04.000 | USD 99.00; không thuộc C105 |
| 102 / E102 nhận lại | Gửi lại | R1 | 09:00:00.123 | 09:14:00.000 | Payload nguồn giống E102, không phải update thứ ba |

R9 có ngày ghi sổ trước ngày nó đến đích; bộ dữ liệu không cung cấp `business_date` hay `event_at` riêng. Trong bài chỉ `posting_date` được lưu trong snapshot để tính kiểm chứng; ví dụ event_at ở phần giải thích không được tự thêm vào fixture như dữ kiện đã có. Người học phải phân biệt “không có field” với “có field nhưng null”.

Nếu áp dụng bản đến sau cùng theo arrival, R1 bị kéo lùi về 110.00 khi E101 tới sau E102. Nếu lọc theo max loaded_at, việc đã thấy E106 không chứng minh E103 hoặc E105 đã đủ. Nếu giữ dòng zero rồi chỉ kiểm tổng tiền, việc không xóa R7 sẽ bị che khuất.

### 7.5. Quyết định thiết kế và nhánh ngoại lệ của sản phẩm mẫu

Đầu vào của ca là S0, nhật ký nhận tại mục 7.4, mốc C105 và snapshot độc lập S1 trong oracle. Quy trình đầu-cuối là: xác nhận hợp đồng → dựng trạng thái C105 → so từng khóa/thuộc tính với S1 → tính các tổng kiểm soát ALL và P → lập biên bản mục 9.3. Sản phẩm hoàn chỉnh gồm bảng ánh xạ ở mục 7.2, chương trình và kết quả ở mục 8, cùng biên bản nghiệm thu ở mục 9.3; không dừng ở một danh sách cột.

| Quyết định | Vì sao chọn | Bằng chứng đạt trong ca |
|---|---|---|
| Giữ K 7 thành phần dạng chuỗi; tách Event ID khỏi K hiện hành | Phải phân biệt R1/R3/R4/R5 nhưng không tạo dòng hiện hành mới chỉ vì một update | S1 có 8 K; nếu chỉ dùng chứng từ/khoản mục thì còn 5 định danh khác nhau |
| Giữ ngày ghi sổ là ngày; chuẩn hóa instant về UTC và ghi độ chính xác | R9 cần về kỳ tháng 11, còn hai biểu diễn có offset có thể cùng một instant | R9 giữ `2026-11-30`; phép kiểm offset cho kết quả bằng nhau và phép kiểm tick7 giữ chênh một tick |
| Chốt C105 bằng cam kết fixture, không dùng max thời gian nhận | E106 đến sớm hơn các sự kiện cần thiết nhưng nằm ngoài mốc | Áp dụng 5 sự kiện duy nhất tới C105; không có R10, không còn R7 |
| So tập khóa và thuộc tính trước khi xem tổng có dấu theo tiền tệ | Dòng zero chưa xóa hoặc hai sai lệch bù nhau đều qua được kiểm tổng | Đối chứng âm phát hiện một khóa thừa và hai dòng sai dù tổng vẫn bằng S1 |

**Nhánh ngoại lệ có thể tái hiện:** Giữ E102 gốc rồi thêm thông điệp cùng Event ID nhưng đổi `amount_minor` thành `99999`, đúng dữ kiện đối chứng âm trong oracle. Bước kiểm định danh sự kiện phải phát `EVENT_ID_CONFLICT` trước khi chứng nhận snapshot; không chọn theo arrival, không coi đó là một update hợp lệ mới. Giữ bằng chứng Event ID, K, seq và hai payload để yêu cầu chủ nguồn làm rõ theo quy trình được phép. Nếu chưa có bản chuẩn hoặc snapshot đúng mốc, biên bản không được PASS; sau khi có bằng chứng giải quyết mới dựng và kiểm lại toàn bộ trạng thái liên quan.

Đối chứng âm được bọc bằng `mustFail` để chương trình học tập vẫn chạy hết và xác nhận **đã bắt đúng lỗi**. Điều đó không có nghĩa một flow thật được phép bỏ qua lỗi rồi chứng nhận dữ liệu còn lại.

## 8. Oracle cục bộ: dựng trạng thái và kiểm chứng bằng dữ liệu độc lập

Đoạn JavaScript sau chạy bằng Node.js, chỉ dùng dữ liệu trong bộ nhớ, không đọc/ghi tệp, không gọi API và không truy cập SAP. Nó kiểm tra tính nhất quán của **fixture và hợp đồng đã cho**, không chứng nhận kết nối thật.

Snapshot kỳ vọng S1 được liệt kê riêng, không được tạo bằng cách sao chép kết quả hàm `replay`. Điều đó giúp phát hiện lỗi chọn khóa, thứ tự và phép áp dụng sự kiện. Các số tiền là số nguyên an toàn nhỏ của fixture; với dữ liệu lớn cần kiểu số chính xác tương ứng và kiểm soát tràn.

```javascript
'use strict';
const assert = (ok, message) => {
  if (!ok) throw new Error(message);
};
const K = ['source_system', 'client', 'ledger', 'company_code',
  'fiscal_year', 'document_id', 'item_id'];
const business = ['currency', 'amount_minor', 'posting_date',
  'source_changed_at'];
const initialTime = '2026-12-17T08:00:00.000Z';
const t101 = '2026-12-17T09:00:00.123Z';
const t103 = '2026-12-17T09:00:01.000Z';
const t104 = '2026-12-17T09:00:01.500Z';
const t105 = '2026-12-17T09:00:02.000Z';
const t106 = '2026-12-17T09:00:03.000Z';

function row(sys, ledger, company, doc, item, ccy, amount,
  posting = '2026-12-17', changed = initialTime) {
  return {source_system: sys, client: '100', ledger,
    company_code: company, fiscal_year: '2026',
    document_id: doc, item_id: item, currency: ccy,
    amount_minor: amount, posting_date: posting,
    source_changed_at: changed};
}
function key(r, fields = K) {
  const values = fields.map(f => {
    assert(typeof r[f] === 'string' && r[f].trim().length > 0,
      'NULL_OR_EMPTY_KEY:' + f);
    return r[f];
  });
  // JSON array giữ ranh giới các thành phần, không nối bằng dấu tùy ý.
  return JSON.stringify(values);
}
function validate(r) {
  key(r);
  assert(/^\d{10}$/.test(r.document_id), 'DOCUMENT_FORMAT');
  assert(/^\d{3}$/.test(r.item_id), 'ITEM_FORMAT');
  assert(['USD', 'EUR'].includes(r.currency), 'CURRENCY');
  assert(Number.isSafeInteger(r.amount_minor), 'AMOUNT_NOT_EXACT');
  assert(/^\d{4}-\d{2}-\d{2}$/.test(r.posting_date), 'DATE_FORMAT');
  const d = new Date(r.posting_date + 'T00:00:00.000Z');
  assert(!Number.isNaN(d.getTime()) &&
    d.toISOString().slice(0, 10) === r.posting_date, 'DATE_INVALID');
  assert(/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$/
    .test(r.source_changed_at), 'TIMESTAMP_FORMAT');
  const ts = new Date(r.source_changed_at);
  assert(!Number.isNaN(ts.getTime()) &&
    ts.toISOString() === r.source_changed_at, 'TIMESTAMP_INVALID');
}
function index(rows) {
  const m = new Map();
  for (const r of rows) {
    validate(r);
    const k = key(r);
    assert(!m.has(k), 'DUPLICATE_CURRENT_KEY:' + k);
    m.set(k, {...r});
  }
  return m;
}
const S0 = [
  row('S4A','0L','A100','0000004711','001','USD',10000),
  row('S4A','0L','A100','0000004711','002','USD',-2000),
  row('S4A','0L','A200','0000004711','001','USD',7000),
  row('S4B','0L','A100','0000004711','001','USD',9000),
  row('S4A','2L','A100','0000004711','001','USD',4000),
  row('S4A','0L','A100','0000004712','001','EUR',5000),
  row('S4A','0L','A100','0000004713','001','USD',0),
  row('S4A','0L','A100','0000004714','001','EUR',-1000)
];
const r1v101 = {...S0[0], amount_minor:11000, source_changed_at:t101};
const r1v102 = {...S0[0], amount_minor:12000, source_changed_at:t101};
const r9 = row('S4A','0L','A100','0000004715','001','USD',3000,
  '2026-11-30',t103);
const r6v105 = {...S0[5], amount_minor:5500, source_changed_at:t105};
const r10 = row('S4A','0L','A100','0000004716','001','USD',9900,
  '2026-12-17',t106);
function event(seq, op, r, changed, arrived) {
  return {event_id:'E'+seq, seq, op, entity_key:key(r),
    after:op === 'D' ? null : {...r}, changed_at:changed,
    arrived_at:'2026-12-17T'+arrived+'Z'};
}
const e101 = event(101,'U',r1v101,t101,'09:08:00.000');
const e102 = event(102,'U',r1v102,t101,'09:01:00.000');
const e103 = event(103,'I',r9,t103,'09:12:00.000');
const e104 = event(104,'D',S0[6],t104,'09:00:05.000');
const e105 = event(105,'U',r6v105,t105,'09:13:00.000');
const e106 = event(106,'I',r10,t106,'09:00:04.000');
// Danh sách đúng thứ tự nhận, không phải thứ tự trạng thái nguồn.
const arrivals = [e106,e104,e102,e101,e103,e105,
  {...e102,arrived_at:'2026-12-17T09:14:00.000Z'}];
function payload(e) {
  // Thời gian nhận lại có thể khác, không thuộc payload nguồn.
  return JSON.stringify([e.seq,e.op,e.entity_key,e.after,e.changed_at]);
}
function uniqueEvents(events) {
  const byId = new Map(), bySeq = new Map();
  for (const e of events) {
    assert(Number.isSafeInteger(e.seq), 'SEQ_INVALID');
    assert(['I','U','D'].includes(e.op), 'OP_INVALID');
    if (e.op !== 'D') {
      validate(e.after);
      assert(key(e.after) === e.entity_key, 'EVENT_KEY_MISMATCH');
      assert(e.after.source_changed_at === e.changed_at,
        'EVENT_TIME_MISMATCH');
    }
    if (byId.has(e.event_id)) {
      assert(payload(byId.get(e.event_id)) === payload(e),
        'EVENT_ID_CONFLICT');
      continue;
    }
    assert(!bySeq.has(e.seq), 'SEQ_CONFLICT');
    byId.set(e.event_id,e);
    bySeq.set(e.seq,e.event_id);
  }
  return [...byId.values()];
}
function replay(base, events, checkpoint) {
  const state = index(base);
  const selected = uniqueEvents(events)
    .filter(e => e.seq <= checkpoint).sort((a,b) => a.seq-b.seq);
  for (const e of selected) {
    const exists = state.has(e.entity_key);
    if (e.op === 'I') assert(!exists, 'INSERT_EXISTING_KEY');
    if (e.op === 'U' || e.op === 'D')
      assert(exists, 'CHANGE_WITHOUT_BASE');
    if (e.op === 'D') state.delete(e.entity_key);
    else state.set(e.entity_key,{...e.after});
  }
  return [...state.values()];
}
// Snapshot tham chiếu S1 tại C105: khai báo độc lập với replay.
const S1 = [
  row('S4A','0L','A100','0000004711','001','USD',12000,
    '2026-12-17',t101),
  row('S4A','0L','A100','0000004711','002','USD',-2000),
  row('S4A','0L','A200','0000004711','001','USD',7000),
  row('S4B','0L','A100','0000004711','001','USD',9000),
  row('S4A','2L','A100','0000004711','001','USD',4000),
  row('S4A','0L','A100','0000004712','001','EUR',5500,
    '2026-12-17',t105),
  row('S4A','0L','A100','0000004714','001','EUR',-1000),
  row('S4A','0L','A100','0000004715','001','USD',3000,
    '2026-11-30',t103)
];
const inP = r => r.source_system === 'S4A' && r.client === '100'
  && r.ledger === '0L' && r.company_code === 'A100';
function totals(rows) {
  const out = {EUR:0,USD:0};
  for (const r of rows) out[r.currency] += r.amount_minor;
  return out;
}
function docCount(rows) {
  return new Set(rows.map(r => key(r,K.slice(0,-1)))).size;
}
function differences(source, target) {
  const s = index(source), t = index(target), out = [];
  for (const [k,r] of s) {
    if (!t.has(k)) {out.push({key:k,kind:'MISSING_TARGET'}); continue;}
    const fields = business.filter(f => r[f] !== t.get(k)[f]);
    if (fields.length) out.push({key:k,kind:'CHANGED',fields});
  }
  for (const k of t.keys()) if (!s.has(k))
    out.push({key:k,kind:'UNEXPECTED_TARGET'});
  return out;
}
function mustFail(fn, expected) {
  let failed = false;
  try {fn();} catch (e) {failed = e.message.includes(expected);}
  assert(failed,'NEGATIVE_TEST_DID_NOT_FAIL:'+expected);
}
const result = replay(S0,arrivals,105);
assert(differences(S1,result).length === 0,'ROW_LEVEL_DIFF');
assert(result.length === 8 && docCount(result) === 7,'GLOBAL_COUNTS');
assert(JSON.stringify(totals(result)) ===
  JSON.stringify({EUR:4500,USD:33000}),'GLOBAL_TOTALS');
const p = result.filter(inP);
assert(p.length === 5 && docCount(p) === 4,'P_COUNTS');
assert(JSON.stringify(totals(p)) ===
  JSON.stringify({EUR:4500,USD:13000}),'P_TOTALS');
assert(uniqueEvents(arrivals).length === 6,'REDELIVERY_NOT_REMOVED');
assert(!result.some(r => r.document_id === '0000004713'),
  'ZERO_ROW_DELETE_MISSED');
assert(!result.some(r => r.document_id === '0000004716'),
  'FUTURE_EVENT_INCLUDED');
// Khóa rút gọn làm 8 dòng chỉ còn 5 định danh khác nhau.
assert(new Set(S1.map(r => key(r,['document_id','item_id']))).size
  === 5,'BAD_KEY_DEMO');
// Hai lần đổi khác nhau, cùng timestamp: không dùng changed_at làm Event ID.
assert(e101.changed_at === e102.changed_at && e101.seq < e102.seq,
  'TIE_FIXTURE');
const w1 = uniqueEvents(arrivals).filter(e =>
  e.changed_at >= '2026-12-17T09:00:00.000Z' &&
  e.changed_at < '2026-12-17T09:00:02.000Z');
assert(w1.length === 4 && !w1.some(e => e.seq === 105),'HALF_OPEN');
assert(Date.parse('2026-12-17T16:00:00.123+07:00') ===
  Date.parse(t101),'OFFSET_CONVERSION');
// Demo riêng: giữ 7 chữ số, Date chỉ dùng cho phần giây nguyên.
function tick7(s) {
  const m = /^(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})\.(\d{7})Z$/.exec(s);
  assert(m,'TICK7_FORMAT');
  return BigInt(Date.parse(m[1]+'Z')) * 10000n + BigInt(m[2]);
}
const highA = '2026-12-17T09:00:00.1234000Z';
const highB = '2026-12-17T09:00:00.1234001Z';
assert(tick7(highB)-tick7(highA) === 1n,'PRECISION_LOST');
assert(Date.parse(highA) === Date.parse(highB),'DATE_LIMIT_DEMO');
// Đối chứng âm: tổng bằng nhau vẫn có hai dòng sai số tiền.
const balancedError = S1.map((r,i) => ({...r,amount_minor:
  r.amount_minor + (i === 0 ? 100 : i === 1 ? -100 : 0)}));
assert(JSON.stringify(totals(balancedError)) ===
  JSON.stringify(totals(S1)),'BALANCED_TOTAL');
assert(differences(S1,balancedError).length === 2,'ROW_DIFF_NOT_FOUND');
// Quên delete dòng zero: tổng vẫn đúng, số dòng và tập khóa sai.
const missedZeroDelete = [...result,S0[6]];
assert(JSON.stringify(totals(missedZeroDelete)) ===
  JSON.stringify(totals(S1)),'ZERO_TOTAL');
assert(differences(S1,missedZeroDelete).length === 1,'ZERO_KEY_DIFF');
mustFail(() => index([...S0,S0[0]]),'DUPLICATE_CURRENT_KEY');
mustFail(() => index([{...S0[0],item_id:null}]),'NULL_OR_EMPTY_KEY');
mustFail(() => uniqueEvents([e102,{...e102,
  after:{...r1v102,amount_minor:99999}}]),'EVENT_ID_CONFLICT');
console.log(JSON.stringify({case:'CA-KEY-TIME-01',checkpoint:'C105',
  unique_events:6,applied_events:5,current_rows:result.length,
  documents:docCount(result),totals_minor:totals(result),
  scope_P:{rows:p.length,documents:docCount(p),totals_minor:totals(p)},
  row_differences:differences(S1,result).length,
  checks:'PASS'},null,2));
```

Kết quả đúng:

```json
{
  "case": "CA-KEY-TIME-01",
  "checkpoint": "C105",
  "unique_events": 6,
  "applied_events": 5,
  "current_rows": 8,
  "documents": 7,
  "totals_minor": {"EUR": 4500, "USD": 33000},
  "scope_P": {
    "rows": 5,
    "documents": 4,
    "totals_minor": {"EUR": 4500, "USD": 13000}
  },
  "row_differences": 0,
  "checks": "PASS"
}
```

Lưu ý giới hạn của oracle: fixture giả định đã có toàn bộ sự kiện cần tới C105 và thứ tự nguồn là duy nhất; chương trình không khám phá được một sự kiện bị mất ngoài bộ dữ liệu đã cho. Trong dự án, bằng chứng completeness phải đến từ nguồn/connector/quy trình chốt được hỗ trợ. Việc sắp xếp lại mảng nhỏ trong bộ nhớ không phải hướng dẫn xử lý stream sản xuất.

## 9. Đọc kết quả từ tập khóa đến số tiền

### 9.1. Tự tính để không phụ thuộc mỗi dòng PASS

| Phạm vi | Trạng thái | Số dòng | Số chứng từ | USD | EUR |
|---|---|---:|---:|---:|---:|
| Toàn bộ fixture | S0 | 8 | 7 | 280.00 | 40.00 |
| Toàn bộ fixture | C105/S1 | 8 | 7 | 330.00 | 45.00 |
| Chỉ P | S0 | 5 | 4 | 80.00 | 40.00 |
| Chỉ P | C105/S1 | 5 | 4 | 130.00 | 45.00 |

Giải thích thay đổi từ S0 tới C105:

- R1 tăng ròng 20.00 USD, không phải tăng 10.00 + 20.00 rồi cộng cả hai after-image.
- R9 thêm 30.00 USD; dòng này vẫn thuộc kỳ ghi sổ tháng 11.
- R7 bị xóa, làm giảm một dòng nhưng không đổi tổng USD.
- R6 tăng 5.00 EUR.
- E106 không tham gia C105; E102 nhận lại không tạo thay đổi nghiệp vụ mới.

Số dòng ròng bằng 0 vì có một insert và một delete. Do đó “count S0 bằng count S1” không chứng minh không có thay đổi. `COUNT(DISTINCT document_id)` cũng không phải số chứng từ của toàn bộ fixture: phải dùng đầy đủ ngữ cảnh chứng từ, tức K bỏ `item_id` trong hợp đồng này.

### 9.2. Trình tự đối soát được đề xuất cho hợp đồng này

1. **Khả năng so sánh:** cùng đối tượng/grain, phiên bản ánh xạ, phạm vi nghiệp vụ và phạm vi nhìn thấy theo quyền.
2. **Mốc:** snapshot nguồn đúng C105; đích có bằng chứng hoàn tất tới C105, loại trừ tương lai nếu tập so sánh yêu cầu.
3. **Chất lượng khóa:** đủ thành phần, duy nhất, không mất ký tự; kiểm tra trước khi join hai phía.
4. **Tập khóa:** source-only, target-only, matched. Không gán số tiền 0 để che dòng bị thiếu.
5. **Thuộc tính:** so currency, số tiền, ngày ghi sổ và timestamp nguồn theo quy tắc đã chốt.
6. **Kiểm soát nhóm:** count dòng, count chứng từ, số zero, min/max ngày, tổng có dấu theo tiền tệ và các chiều nghiệp vụ cần thiết.
7. **Ngoại lệ:** ghi khóa, loại lỗi, giá trị hai phía, mốc chốt và người/nhóm xử lý; chỉ chấp nhận trong phạm vi đã giải thích được.

Khi so số tiền, định nghĩa dấu chênh nhất quán, ví dụ `delta = target - source`. Với thuộc tính tiền tệ đổi giữa hai phía, không trừ số USD khỏi EUR để tạo một delta giả. Ghi lỗi thuộc tính tiền tệ và đối chiếu riêng theo semantics nghiệp vụ.

### 9.3. Mẫu biên bản đối soát

```text
Case                : CA-KEY-TIME-01
Grain               : Current document item
Mapping version     : MAP-KEY-TIME-01
Reference           : S1, checkpoint C105 (fixture guarantee)
Target comparison   : State reconstructed at C105
Scope              : ALL; thêm kiểm tra riêng P
Expected key fields : 7 trường K đã công bố
Key null/blank      : 0
Duplicate K         : 0
Missing target      : 0
Unexpected target   : 0
Changed attributes  : 0
Rows / documents    : 8 / 7
USD / EUR           : 330.00 / 45.00, không cộng chéo tiền tệ
Scope P             : 5 dòng, 4 chứng từ, USD 130.00, EUR 45.00
Technical arrivals  : Có nhận sai thứ tự, nhận lại và sự kiện tương lai
Conclusion          : PASS cho fixture tại C105; không là kết luận SAP thật
```

Nếu chưa có bằng chứng mốc, ghi rõ `WAITING_FOR_CUT` hoặc `NOT_COMPARABLE_YET`; nếu khóa chưa chứng minh, ghi `KEY_UNPROVEN`; nếu trùng thứ tự không phân giải được, ghi `ORDER_UNRESOLVED`. Những trạng thái này không được đổi thành PASS chỉ vì tổng tiền đang bằng nhau.

## Lỗi thường gặp và cách sửa

| Biểu hiện sai / hệ quả | Nguyên nhân cần kiểm tra | Bằng chứng phân biệt | Cách sửa cụ thể |
|---|---|---|---|
| Mất ba dòng nhưng tổng thay đổi khó giải thích | Dùng khóa chứng từ/khoản mục thiếu ngữ cảnh | Nhóm trùng của R1/R3/R4/R5 | Sửa hợp đồng khóa sau xác nhận metadata; chưa chứng nhận kết quả cũ |
| Count tăng sau cập nhật | Timestamp hoặc load ID bị đưa vào K hiện hành | Cùng K nghiệp vụ có nhiều phiên bản | Tách grain lịch sử khỏi hiện hành; không chỉ xóa dòng tùy ý |
| R1 là 110.00 thay vì 120.00 | Chọn theo arrival | E101 tới sau E102 nhưng thứ tự nguồn thấp hơn | Dùng thứ tự đã cam kết; nếu nguồn thiếu thì cách ly xung đột |
| Tổng đúng, còn 9 dòng | Bỏ sót delete zero | R7 xuất hiện ngoài tập khóa S1 | Ghi target-only, kiểm cơ chế delete đúng loại nguồn |
| Thiếu USD 30.00 ở kỳ tháng 11 | Chỉ lấy kỳ theo load date hoặc chưa đủ late event | R9 posting 30/11, đổi nguồn 17/12, nhận 09:12 | Đối soát kỳ cũ ở mốc mới; không chuyển posting date thành tháng 12 |
| Đích có thêm USD 99.00 | Lẫn trạng thái sau mốc | E106 tới sớm nhưng thuộc C106 | Tách tập đúng mốc, không sửa snapshot tham chiếu để khớp |
| Hai timestamp khác nhau bị xem là một | Mất phần lẻ | So giá trị gốc 7 chữ số với đích millisecond | Ghi nhận mất chính xác và đánh giá tie-breaker |
| Chênh đúng 7 giờ | Gắn sai hoặc chuyển múi giờ hai lần | So raw có offset với giá trị UTC và metadata chuyển đổi | Chuẩn hóa một lần theo hợp đồng, không cộng trừ thủ công toàn bảng |
| Một phía không có công ty A200 | Khác phạm vi quyền hoặc bộ lọc | Biên bản phạm vi nguồn/đích | So cùng phạm vi được phép hoặc báo không tương đương |

Không dùng retry như một cách sửa khóa sai. Chạy lại cùng ánh xạ không đảm bảo kết quả đúng, và còn có thể làm khó truy nguyên. Bài học chỉ yêu cầu nêu bước xác minh và bằng chứng cần lấy; không thực hiện xóa/nạp lại trên hệ thống thật.

## Bài thực hành

Năm bài dưới đây dùng đúng fixture tổng hợp CA-KEY-TIME-01, không cần truy cập SAP. Mỗi bài nộp một kết quả độc lập; không lấy thay đổi giả định của bài trước làm dữ kiện cho bài sau.

### Bài A: khóa và grain

Một đồng nghiệp đề nghị đặt khóa hiện hành là `(document_id, item_id, source_changed_at)` vì kiểm tra trên một công ty không thấy trùng. Hãy viết phản biện bằng dữ liệu của bài, nêu ít nhất hai lỗi độc lập và chỉ ra phép kiểm tra giúp phát hiện từng lỗi. Đầu ra: một bảng hai hàng gồm khóa đề xuất, lỗi grain/ngữ cảnh, dẫn chứng và phép kiểm; kết thúc bằng bộ K hiện hành đúng của fixture.

### Bài B: cửa sổ thời gian

Cho W1 ở mục 6.2. Hãy liệt kê các seq duy nhất thuộc W1, xác định E105 ở cửa sổ nào, và giải thích tại sao kết quả đó chưa đủ chứng minh snapshot C105 đã hoàn tất. Không thay câu trả lời bằng quy tắc trích delta. Đầu ra: tập seq của W1, cửa sổ của E105 và một câu nêu bằng chứng completeness còn phải có.

### Bài C: lệch một dòng nhưng tổng bằng nhau

Giữ lại R7 sau C105. Hãy tính lại số dòng, số chứng từ, tổng USD/EUR toàn bộ và trong P. Chỉ ra kiểm tra nào thất bại và kiểm tra nào vẫn đạt. Đề xuất cách ghi lỗi không làm mất dấu dòng zero. Đầu ra: bảng hai hàng ALL/P với bốn chỉ tiêu và một bản ghi lỗi có K của R7, loại chênh và mốc C105.

### Bài D: nguồn thiếu thứ tự

Giả sử bỏ `seq` và nguồn chỉ còn E101/E102 với cùng K, cùng timestamp nhưng số tiền khác nhau. Người vận hành chọn bản tới cuối cùng. Bạn có chấp nhận không? Cần bằng chứng gì để giải quyết? Nếu chưa có, trạng thái kiểm chứng nên là gì? Đầu ra: một quyết định chấp nhận/từ chối có lý do, danh sách bằng chứng cần bổ sung và trạng thái biên bản khi chưa giải quyết.

### Bài E: ngày ghi sổ và trạng thái nguồn

Sau khi có R9, bộ phận báo cáo hỏi “Số tháng 11 đã chốt hôm qua có sai không?”. Hãy trả lời sao cho phân biệt kết quả tháng 11 **tại mốc hôm qua** với kết quả tháng 11 **tại C105**, nêu điều kiện cần để so lại và không quy kết lỗi nguồn chỉ vì có bút toán lùi ngày. Đầu ra: đoạn trả lời 4–6 câu phân biệt hai mốc nguồn, chính sách kỳ cũ và điều kiện đối soát lại.

<details>
<summary>Đáp án gợi ý cho Bài A–E</summary>

### Đáp án bài thực hành

**A. Khóa và grain**

| Khóa đề xuất | Lỗi độc lập | Dẫn chứng và phép kiểm |
|---|---|---|
| `(document_id, item_id, source_changed_at)` | Thiếu ngữ cảnh nguồn/client/ledger/công ty/năm | S0 có R1/R3/R4/R5 cùng ba giá trị đề xuất nhưng là bốn thực thể. Nhóm S0 theo khóa đề xuất và đếm sẽ phát hiện nhóm có 4 dòng, dù một mẫu chỉ trong một công ty có thể chưa lộ hết lỗi |
| `(document_id, item_id, source_changed_at)` | Đưa thuộc tính thay đổi vào khóa thực thể | So R1 trong S0 với R1 sau E101: đổi timestamp sẽ tạo định danh mới nếu dùng khóa đề xuất. Ngược lại, E101/E102 cùng timestamp nhưng khác số tiền; kiểm lịch sử của cùng K chứng minh timestamp cũng không đủ làm khóa sự kiện |

K đúng của bảng hiện hành trong fixture là `(source_system, client, ledger, company_code, fiscal_year, document_id, item_id)`. Grain cần một trạng thái hiện hành trên K; Event ID và thứ tự nguồn được kiểm riêng trong nhật ký, không thêm vào K để che lỗi.

**B. Cửa sổ thời gian**

W1 có seq duy nhất `{101, 102, 103, 104}`; E102 nhận lại không tăng số sự kiện duy nhất. E105 đúng biên `09:00:02.000Z` nên thuộc W2, không thuộc W1. Cách chia tập này chưa chứng minh đã nhận đủ sự kiện: vẫn cần snapshot tham chiếu cùng C105 và bằng chứng hoàn tất nguồn/connector trên đúng toàn bộ phạm vi; việc đã thấy E106 không thay thế được bằng chứng đó.

**C. Dòng zero chưa xóa**

| Phạm vi sau khi giữ sai R7 | Số dòng | Số chứng từ | USD | EUR |
|---|---:|---:|---:|---:|
| ALL | 9 | 8 | 330.00 | 45.00 |
| P | 6 | 5 | 130.00 | 45.00 |

Tổng tiền vẫn đạt vì R7 có số tiền 0, nhưng count và tập khóa thất bại. Bản ghi lỗi phải giữ `K=(S4A,100,0L,A100,2026,0000004713,001)`, `kind=UNEXPECTED_TARGET`, `checkpoint=C105`, nguồn không có dòng và đích có USD 0.00. Không thay dòng nguồn thiếu bằng một dòng số 0 để làm matched.

**D. Nguồn thiếu thứ tự**

Không chấp nhận arrival làm bằng chứng thứ tự nghiệp vụ: E101 tới sau E102 nhưng nếu theo cam kết ban đầu thì E101 là bản cũ hơn. Khi đã bỏ seq, cần phiên bản/thứ tự có semantics được chủ nguồn xác nhận hoặc snapshot nguồn đúng mốc. Chưa có bằng chứng thì giữ hai payload, ghi `ORDER_UNRESOLVED` và chưa chứng nhận trạng thái đúng; không chọn ngẫu nhiên một bản để tiếp tục PASS.

**E. Kỳ ghi sổ và mốc nguồn**

Chưa thể kết luận số tháng 11 chốt hôm qua là sai vì nó mô tả trạng thái nguồn tại mốc hôm qua. R9 bổ sung USD 30.00 có ngày ghi sổ tháng 11 nhưng chỉ có mặt trong trạng thái nguồn mới đang xét tại C105. Muốn so lại, cần snapshot/bằng chứng đúng hai mốc, cùng grain và cùng phạm vi nhìn thấy được phép. Chính sách tiếp nhận bút toán muộn và mở lại kỳ quyết định cách trình bày phần thay đổi; không tự chuyển R9 sang kỳ tháng 12 để giữ số cũ. Nếu không còn bằng chứng tại mốc hôm qua, ghi giới hạn so sánh thay vì quy kết lỗi nguồn hoặc khẳng định lại kết quả cũ.

</details>

## Câu hỏi tự kiểm tra

1. Một Event ID duy nhất có tự chứng minh được thứ tự các thay đổi không? Vì sao?
2. Vì sao không nên biến `posting_date` thành nửa đêm UTC rồi đổi múi giờ để chọn kỳ ghi sổ?
3. Nếu nguồn không cung cấp `source_changed_at`, có thể điền `loaded_at_utc` vào đó để đáp ứng hợp đồng không?
4. Khi connector chỉ bảo đảm thứ tự theo partition, tại sao maximum checkpoint của một partition không chứng minh toàn tập đã hoàn tất?
5. Nếu cùng K có currency khác nhau giữa nguồn và đích, có nên trừ hai số tiền để tạo một delta duy nhất không?
6. Sau khi hai instant 7 chữ số bị giảm xuống millisecond, việc thêm lại bốn số 0 có khôi phục được thứ tự ban đầu không?

<details>
<summary>Đáp án gợi ý cho câu hỏi 1–6</summary>

1. **Không.** Event ID phân biệt cùng thông điệp với thông điệp khác; chỉ một cam kết thứ tự riêng của nguồn mới cho phép dùng nó để chọn phiên bản. UUID ngẫu nhiên hoặc hash không mặc nhiên có thứ tự nghiệp vụ.
2. **Không phải cùng loại dữ liệu.** Ngày ghi sổ là ngày theo lịch nghiệp vụ, không phải một instant. Tự thêm múi giờ rồi chuyển đổi có thể làm lệch sang ngày trước/sau và chọn sai kỳ.
3. **Không.** Thời gian ghi đích mô tả một bước kỹ thuật khác với thay đổi nguồn. Phải ghi nguồn không có field, nêu giới hạn freshness và giữ `loaded_at_utc` với tên, định nghĩa riêng.
4. **Vì tiến độ có phạm vi.** Một partition đã tới mốc cao không bảo đảm partition khác đã tới mốc tương ứng. Cần bằng chứng hoàn tất cho từng phạm vi có liên quan hoặc snapshot/checkpoint được nguồn hỗ trợ với semantics toàn tập.
5. **Không.** Đơn vị đo đã khác nhau nên phép trừ trực tiếp không có nghĩa. Ghi chênh thuộc tính currency ở cấp K, giữ hai giá trị và xử lý theo quy tắc nghiệp vụ; không tự đổi ngoại tệ để che lỗi ánh xạ.
6. **Không.** Thông tin phần lẻ đã bị mất; thêm 0 chỉ đổi cách biểu diễn. Cần giữ giá trị gốc chính xác hoặc thứ tự nguồn được xác nhận; nếu không đủ thì đánh dấu xung đột, không đoán theo thời gian nhận.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ grain của bảng hiện hành, grain của nhật ký và phiên bản ánh xạ; không trộn after-image với nghiệp vụ phát sinh mới.
- [ ] Bộ K đủ 7 thành phần trong fixture; số khóa null/blank và số khóa lặp trong mỗi snapshot đều bằng 0, không mất số 0 đầu.
- [ ] Kiểm riêng Event ID gửi lại cùng payload, Event ID khác payload và hai sự kiện cùng timestamp; không đưa thời gian nạp vào K hiện hành.
- [ ] Mỗi trường thời gian có định nghĩa sự kiện, kiểu nguồn/đích, độ chính xác và quy tắc null/sentinel; trường không tồn tại không bị điền giả.
- [ ] Phép đổi `16:00:00.123+07:00` sang `09:00:00.123Z` đạt; hợp đồng có cách xử lý local time thiếu offset hoặc nhập nhằng DST trước khi nhận dữ liệu đó.
- [ ] Phép kiểm 7 chữ số giữ chênh một tick; ngày ghi sổ của R9 vẫn là `2026-11-30`, không bị đổi theo múi giờ nạp.
- [ ] Bằng chứng mốc C105 được phân biệt với ngày ghi sổ và max `loaded_at`; E106 không tham gia, E103/E105 không bị bỏ vì đến muộn.
- [ ] Phạm vi ALL và P được mô tả riêng; nếu áp dụng thật thì nguồn/đích có cùng phạm vi nhìn thấy được phép, không nâng quyền để khớp số.
- [ ] Oracle đạt 8 dòng/7 chứng từ toàn bộ và 5 dòng/4 chứng từ trong P; số chênh cấp khóa và thuộc tính với S1 bằng 0.
- [ ] Tổng ALL đạt USD 330.00/EUR 45.00 và P đạt USD 130.00/EUR 45.00; giữ số âm, số zero và không cộng chéo tiền tệ.
- [ ] Đối chứng âm bắt được duplicate K, null key và Event ID xung đột; kiểm cấp dòng còn phát hiện sai lệch bù nhau và delete zero bị bỏ sót.
- [ ] Biên bản ghi snapshot tham chiếu, mốc, phiên bản mapping, trạng thái ngoại lệ và giới hạn fixture; PASS học tập không bị trình bày là kết quả SAP thật.

## 10. Điểm cần nhớ khi bàn giao cho người triển khai

Khóa tốt nhận diện đúng một thực thể ở grain đã chốt, không chỉ làm cho bảng hết duplicate. Timestamp tốt có định nghĩa, múi giờ, độ chính xác và quy tắc lỗi, không chỉ parse thành công. Mốc đối soát tốt chứng minh hai tập có thể so sánh được, không chỉ là thời gian job kết thúc.

Bàn giao tối thiểu phải kèm:

- Câu mô tả grain, danh sách khóa theo thứ tự và bằng chứng duy nhất/không rỗng.
- Bảng ánh xạ có kiểu nguồn/đích, độ dài, chuẩn hóa, giá trị thiếu và phiên bản thay đổi.
- Từ điển thời gian, gồm trường nào là ngày nghiệp vụ và trường nào là instant.
- Quy tắc Event ID, tie-breaker và giới hạn thứ tự thực sự được nguồn bảo đảm.
- Phạm vi nguồn/đích theo quyền, chính sách kỳ cũ và late event, định nghĩa mốc hoàn tất.
- Snapshot tham chiếu, bảng chênh cấp khóa và các tổng kiểm soát tách theo tiền tệ.

Trong SAP Data Analytics, những cam kết này bảo vệ toàn bộ chuỗi phía sau: mô hình Datasphere, BW/4HANA, sản phẩm dữ liệu và báo cáo SAC đều không thể tự sửa một khóa đã gộp sai hay thời gian đã mất nghĩa ở đầu vào. Chốt đúng ngay ở luồng nạp làm cho câu “báo cáo khớp chứng từ SAP” trở thành một kết luận có thể kiểm chứng.

## Tài liệu tham khảo

Các nguồn SAP chính thức dưới đây dùng để kiểm tra giới hạn sản phẩm, không phải bằng chứng cho dữ kiện tổng hợp của fixture. Khi áp dụng, đối chiếu phiên bản và cặp nguồn/đích thực tế; bài học không yêu cầu thực hiện thay đổi hay triển khai trên SAP.

1. [SAP Datasphere: Define Mappings in a Replication Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/define-mappings-in-a-replication-flow-2c7948f.md)  
   Tra đổi tên/kiểu/nội dung cột, giới hạn cột Primary Key trong mappings và các hàm thời gian UTC được dùng khi sinh nội dung.
2. [SAP Datasphere: SAP S/4HANA and Other ABAP Sources for Replication Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/sap-s-4hana-and-other-abap-sources-for-replication-flows-3f70579.md)  
   Tra Content Type, chuyển đổi kiểu ABAP và điều kiện cấu hình khóa cho đối tượng thiếu khóa; không áp dụng một cấu hình cho mọi loại nguồn.
3. [SAP Datasphere: Configure the Run Settings of a Replication Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/configure-the-run-settings-of-a-replication-flow-3f5ba0c.md)  
   Tra Initial Only, Initial and Delta, Delta Only và giới hạn hỗ trợ theo nguồn/đích để xác định liệu đích có đủ tập nền phục vụ đối soát hay không.
4. [SAP HANA Cloud SQL Reference: CURRENT_UTCTIMESTAMP Function](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-sql-reference-guide/current-utctimestamp-function-datetime?locale=en-us)  
   Tra nghĩa thời gian UTC của hệ thống và tham số độ chính xác phần giây; không suy ra độ chính xác hay múi giờ của trường nguồn từ khả năng của hàm này.
