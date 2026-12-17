# Lập phương án xử lý khi connection gián đoạn

> **Trọng tâm bài học:** Lập phương án khôi phục một sản phẩm dữ liệu SAP Datasphere khi connection gián đoạn, từ xác định lớp lỗi đến đối chiếu snapshot và quyết định mở cổng báo cáo. **Nguyên tắc cốt lõi:** Kết nối hồi phục chỉ là điều kiện đầu; chỉ chấp nhận sản phẩm khi tính liên tục, khóa và số tiền, downstream, độ mới và quyền của đúng persona đều có bằng chứng đạt.

## Mục tiêu học tập

- Phân biệt lỗi connection với lỗi job, dữ liệu, mô hình và đường tiêu thụ.
- Tách khả dụng, độ mới, tính đầy đủ, tính đúng và phân quyền thành các điều kiện độc lập.
- Viết mục tiêu phục hồi theo tình huống, không gán RPO/RTO của doanh nghiệp thành cam kết sản phẩm SAP.
- Giải thích vì sao retry, resume, restart và tải lại toàn bộ không thể dùng thay nhau.
- Đối chiếu cùng snapshot, đủ khóa chứng từ và từng currency trước khi mở cổng báo cáo.
- Chỉ cho phép fallback đã được phê duyệt; trạng thái chưa biết phải dẫn đến chặn công bố, không dẫn đến đoán là an toàn.

## 1. Bối cảnh: phục hồi sản phẩm dữ liệu, không chỉ phục hồi đường kết nối

Một connection trong SAP Datasphere chuyển sang trạng thái hợp lệ chưa chứng minh rằng báo cáo đã có dữ liệu mới, đủ và đúng quyền. Connection là một mắt xích; người dùng cuối lại nhận kết quả của cả chuỗi trích xuất, sao chép, biến đổi, lưu bền và tiêu thụ. Một bảng đích có thể đọc được nhưng vẫn thiếu thay đổi trong thời gian gián đoạn. Một báo cáo mở được có thể đang dùng bản lưu cũ. Một lần tải thành công có thể chưa bao phủ tất cả object mà chỉ tiêu tài chính cần.

Bài học xây dựng phương án phòng thủ cho sản phẩm dữ liệu từ chứng từ SAP: nhận diện lớp bị ảnh hưởng, chọn nhánh khôi phục phù hợp, bảo toàn bằng chứng và đặt cổng nghiệm thu trước khi cho phép sử dụng lại. Trọng tâm là cách suy luận trong SAP Datasphere; không biến sự cố kết nối thành bài thử mạng hoặc thay đổi hệ thống nguồn.

### Phạm vi an toàn

Toàn bộ tên hệ thống, object, persona, sự cố, thời điểm, dữ liệu và ngưỡng trong tình huống bên dưới đều là giả lập. Không có hướng dẫn tạo gián đoạn, tắt agent, sửa firewall, thử credential, gọi endpoint, mở rộng quyền, vô hiệu TLS hay thực thi trên SAP thật. Mã cuối bài chỉ xử lý mảng dữ liệu trong bộ nhớ. Runbook là thiết kế quyết định và bằng chứng; việc thao tác thực tế thuộc quản trị viên được ủy quyền, trong quy trình thay đổi đã duyệt.

## 2. Đầu tiên phải biết đường dữ liệu nào đang phục vụ người dùng

Đừng chẩn đoán chỉ từ tên connection. Một connection có thể được nhiều object sử dụng, nhưng các object không nhất thiết có cùng cơ chế đọc, cùng lịch, cùng quyền hoặc cùng tuổi dữ liệu.

### 2.1. Các cơ chế không đồng nghĩa

| Cơ chế | Câu hỏi cần trả lời trong runbook | Sai lầm cần tránh |
|---|---|---|
| Remote table đọc liên hợp, federation | Lần đọc này có cần nguồn đang sẵn sàng không? Truy vấn nào, persona nào bị ảnh hưởng? | Tưởng import metadata đã tạo bản sao dữ liệu sẵn dùng khi nguồn mất kết nối |
| Remote table có bản sao cục bộ | Bản sao nào đang được đọc, mốc nguồn cuối cùng nào đã được kiểm chứng? | Tưởng truy vấn chạy được nghĩa là đồng bộ vẫn tiếp tục |
| Replication flow vào bảng đích | Load type, source/target, object, trạng thái runtime và điểm tiến độ nào đang áp dụng? | Tưởng mọi flow đều có cùng khả năng phục hồi hoặc cùng cách xử lý delete |
| View được persistence | Kết quả đang đọc từ lần persistence nào, bao phủ phạm vi nào? | Đồng nhất thời điểm refresh màn hình với thời điểm dữ liệu nguồn |
| Đường báo cáo tiêu thụ | Truy vấn trực tiếp hay dữ liệu đã nhập/cache? Bộ lọc và identity thực tế là gì? | Dùng ảnh chụp báo cáo cũ để khẳng định pipeline đã phục hồi |

SAP mô tả remote table mặc định đọc dữ liệu nguồn theo federation; replication lưu bản sao trong Datasphere khi được hỗ trợ. Một số thao tác replication có thể đổi cách cập nhật, còn xóa dữ liệu sao chép không phải thao tác reconnect vô hại. Vì vậy, runbook phải ghi cơ chế hiện hữu trước khi đề xuất đổi chế độ. [SAP: Replicate Remote Table Data](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/replicate-remote-table-data-7e258a7.md).

`Remote Only` là lựa chọn ngăn replication trực tiếp của remote table; không nên diễn giải thành cấm mọi flow được hỗ trợ. SAP cũng phân biệt việc theo dõi remote query với theo dõi remote table có replication. Không tìm thấy object trong một monitor chưa đủ kết luận object đã bị xóa. [SAP: Remote Only và Remote and Replication](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/remote-tables-in-data-access-remote-only-vs-data-access-remote-and-replication-9b9db14.md).

### 2.2. Bản đồ giả lập của bài học

Tình huống chính sử dụng database space trên SAP HANA; không xét file space, file buffer hay đích Kafka. Nguồn trích xuất được giả định đã được thiết kế và được phê duyệt cho cơ chế delta phù hợp. Bài này không khẳng định một CDS bất kỳ hỗ trợ delta hay có một tên trường watermark dùng chung.

```mermaid
flowchart TD
    SRC["Nguồn SAP giả lập SRC_FIN"] --> ITEMS["Phạm vi trích xuất FIN_ITEMS đã duyệt"]
    ITEMS --> CONN["Connection CONN_FIN_APPROVED"]
    CONN --> RF["Replication flow RF_FIN_ITEMS"]
    RF --> TARGET["Bảng đích T_FIN_ITEMS"]
    TARGET --> VIEW["View báo cáo V_FIN_REPORT"]
    VIEW --> PERSIST["Kết quả persistence P_FIN_REPORT"]
    PERSIST --> REPORT["Báo cáo R_FIN_MONITOR theo persona"]
```

Các tên `P_FIN_REPORT` và `R_FIN_MONITOR` là nhãn trong hồ sơ học tập, không phải kiểu object kỹ thuật bắt buộc của SAP. Persistence là một chặng riêng cần chứng minh mốc dữ liệu; không suy ra từ mốc chạy flow. Nếu triển khai thực tế bỏ persistence hoặc thêm BW/4HANA, SAC hay một cache khác, cần sửa bản đồ và cổng nghiệm thu tương ứng, không giữ sơ đồ này như sự thật mặc định.

Một nhánh so sánh độc lập là remote table federation `RT_FIN_REMOTE`. Nhánh đó minh họa lỗi truy vấn khi nguồn không khả dụng; nó không phải fallback tự động của `R_FIN_MONITOR` và không được cộng số liệu với nhánh replication.

### 2.3. Hồ sơ tối thiểu phải có trước sự cố

| Thuộc tính | Giá trị giả lập | Vì sao cần |
|---|---|---|
| Phạm vi nguồn | Client `100`, fiscal year `2026`, company `1000` và `2000` | Tránh đối chiếu hai tập có bộ lọc khác nhau |
| Hạt dữ liệu | Một dòng cho một item chứng từ theo khóa đầy đủ | Tránh nhân đôi khi join hoặc replay |
| Đích | Bảng trạng thái hiện hành trong database space | Không áp dụng nhầm quy tắc append-only của một kho sự kiện |
| Cách nạp | Initial and Delta theo cấu hình được phê duyệt của ca | Không tự suy ra hành vi từ tên flow |
| Phụ thuộc | Bảng → view → persistence → báo cáo | Xác định chặng nào còn cũ |
| Chủ vận hành | `OPS_SYN`, nhãn vai trò giả lập | Chịu trách nhiệm trạng thái và hành động đã duyệt |
| Chủ dữ liệu | `FIN_OWNER_SYN` | Duyệt đối chiếu chứng từ và ngoại lệ nghiệp vụ |
| Người duyệt quyền | `SEC_OWNER_SYN` | Xác nhận đúng đối tượng tiêu thụ |
| Hồ sơ kiểm chứng | `RECOVERY_CASE_010` | Gắn mốc nguồn, run và quyết định cùng một ca |

Quyền xem monitor, chạy tác vụ một lần và lập lịch là các quyền khác nhau trong mô hình privileges của SAP. Người chỉ có quyền đọc không được coi việc thiếu nút thao tác là lỗi connection; cũng không được cấp vai trò rộng chỉ để bỏ qua trở ngại đó. [SAP: Privileges and Permissions](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Administering/Managing-Users-and-Roles/privileges-and-permissions-d7350c6.md).

## 3. Định nghĩa hợp đồng phục hồi của ca

### 3.1. Năm trục độc lập

| Trục | Câu hỏi nghiệm thu | Bằng chứng không đủ |
|---|---|---|
| Khả dụng | Đường được phê duyệt có thể phục vụ đúng truy vấn không? | Chỉ đăng nhập được tenant |
| Độ mới | Dữ liệu bao phủ đến mốc nguồn nào, tuổi bao nhiêu tại thời điểm quyết định? | `last_checked_at` mới hoặc job vừa kết thúc |
| Đầy đủ và đúng | Khóa, payload, delete và số tiền có khớp cùng snapshot không? | Một tổng duy nhất hoặc một mẫu vài dòng |
| Phân quyền | Mỗi persona chỉ thấy tập được phép trên đúng đường tiêu thụ? | Chạy bằng tài khoản kỹ thuật rồi suy ra người dùng cuối cũng đúng |
| Khả năng lặp an toàn | Sau thao tác được duyệt có tránh trùng/chồng run và kiểm được khoảng thiếu không? | Không còn thông báo lỗi trên trang overview |

`available=true` và `fresh=true` là hai mệnh đề khác nhau. Một kết quả có thể đúng với snapshot cũ nhưng không đủ mới cho quyết định hiện tại. Ngược lại, một mốc tiến độ mới không chứng minh mapping amount/currency hoặc quyền truy cập đúng.

### 3.2. Ngưỡng do bài tập quy định, không phải SLA của SAP

Ca này đặt các mục tiêu sau để người học có tiêu chí quyết định cụ thể:

| Chỉ tiêu | Quy định của ca | Cách đánh giá |
|---|---|---|
| Bắt đầu tính gián đoạn | `2026-12-17T02:01:00Z` | Mốc tác động đầu tiên đã được xác nhận trong hồ sơ giả lập |
| RTO sản phẩm dữ liệu | Không quá 30 phút, tức hạn `02:31:00Z` | Tới lúc sản phẩm mở lại sau đủ cổng, không phải tới lúc connection xanh |
| RPO ca phục hồi | Tối đa 5 phút khoảng dữ liệu nguồn chưa được bao phủ tại mốc nguồn `02:08:00Z` | So mốc nguồn được xác nhận với mốc đã bao phủ; phải biết tính liên tục |
| Ngưỡng độ mới khi mở cổng | Tuổi snapshot không quá 15 phút | `decision_at - source_as_of` trên cùng chuẩn UTC |
| Đối chiếu tiền và khóa | Không chấp nhận chênh lệch trên fixture | Tách từng company/currency, kiểm cả tập khóa và payload |
| Quyền | Không có dòng ngoài phạm vi persona | Không dùng sự cố để nới phạm vi |
| Fallback cũ | Chỉ cho màn hình theo dõi không dùng để chốt số; tuổi ≤ 30 phút, có duyệt và nhãn cũ | Không thay thế điều kiện mở lại báo cáo chính |

RPO ở đây là mục tiêu về khoảng bao phủ nguồn trong ca, không phải tuyên bố backup/restore hay bảo đảm không mất dữ liệu của nền tảng. `MAX(posting_date)` không chứng minh RPO vì posting date có thể giữ nguyên khi chứng từ được sửa hoặc đến muộn. Mốc nguồn chỉ có ý nghĩa khi có bằng chứng các thay đổi trước nó đã được xử lý theo cơ chế đã chọn.

Tách hai đại lượng:

```text
uncovered_interval = source_reference_at - proven_covered_source_at
snapshot_age       = decision_at - source_as_of
```

Nếu chưa biết điểm bao phủ liên tục, `uncovered_interval=UNKNOWN`, không gán bằng 0. Nếu mốc được báo nằm trong tương lai so với đồng hồ kiểm tra, đó là lỗi ngữ cảnh thời gian cần làm rõ, không phải dữ liệu siêu mới. UTC dùng trong hồ sơ; giao diện có thể hiển thị UTC+07:00. Ví dụ `02:08:00Z` tương ứng `09:08:00+07:00`, không phải hai lần snapshot.

### 3.3. Các mốc của tình huống

| Thời điểm UTC ngày 17-12-2026 | Sự kiện giả lập | Điều được phép kết luận |
|---|---|---|
| 02:00 | Snapshot S0 đã đối chiếu; checkpoint học tập `100` | Có cơ sở cho một bản được biết là đúng ở mốc cũ |
| 02:01 | Đường kết nối của ca gián đoạn | RTO bắt đầu, chưa kết luận nguồn mất dữ liệu |
| 02:03 | Nhận cảnh báo | Trễ phát hiện 2 phút, không dời điểm bắt đầu RTO tới đây |
| 02:02–02:08 | Nguồn giả lập có bảy thay đổi E101–E107 | Các thay đổi có insert, update và delete |
| 02:08 | Đóng phạm vi đối chiếu S1 tại mốc nguồn này | Không kéo dữ liệu nguồn mới hơn vào một bên so sánh |
| 02:12 | Quản trị xác nhận đường kết nối phục hồi | Chỉ lớp kết nối phục hồi |
| 02:15 | Đích mới chứng minh áp dụng tới E104 | Chưa đủ S1, không mở cổng |
| 02:18 | Đích ứng viên C1 chứng minh bao phủ E107, được đối chiếu | Có thể chuyển sang kiểm downstream, chưa tự công bố |
| 02:20 | Persistence và đường tiêu thụ được kiểm với S1 | Loại trừ chặng downstream còn S0 |
| 02:22 | Hai persona và hồ sơ duyệt đều PASS | Được quyết định mở báo cáo chính của ca |

Tại `02:22`, RTO thực tế là 21 phút, trong mục tiêu 30 phút. Tuổi S1 là 14 phút, trong ngưỡng 15 phút. Khoảng chưa bao phủ tại mốc đối chiếu `02:08` là 0 phút khi đã có bằng chứng liên tục đến S1. Không diễn giải thành dữ liệu được cập nhật đến `02:22`; phần từ `02:08` đến `02:22` nằm ngoài snapshot này. Nếu trì hoãn quyết định tới `02:24`, cùng S1 có tuổi 16 phút và không còn đạt cổng độ mới.

## 4. Phân lớp lỗi trước khi chọn hành động

### 4.1. Ma trận chẩn đoán bằng bằng chứng đã có

Bảng sau đề xuất cách đọc hồ sơ, monitor và thông tin quản trị đã được phép tiếp cận. Đây không phải danh sách lệnh để thử hệ thống đang chạy.

| Lớp | Dấu hiệu giả lập | Bằng chứng cần xin đúng người | Quyết định an toàn ban đầu |
|---|---|---|---|
| Nguồn | Nhiều object cùng nguồn bị gián đoạn; có thông báo bảo trì | Tình trạng dịch vụ và phạm vi ảnh hưởng đã được chủ nguồn xác nhận | Giữ cổng dữ liệu đóng; không quy kết lỗi credential |
| Đường kết nối/trung gian | Các đường phụ thuộc cùng báo không khả dụng | Thời điểm, mã lỗi đã che dữ liệu nhạy cảm, báo cáo quản trị connectivity | Chuyển người phụ trách hạ tầng; không thay cấu hình tùy tiện |
| Xác thực/chứng chỉ | Thông tin quản trị chỉ ra credential/chứng chỉ cần xử lý | Hồ sơ xử lý của chủ bí mật; chỉ ghi kết quả, không lấy giá trị bí mật | Không thử mật khẩu và không vô hiệu kiểm tra bảo mật |
| Phân quyền | Chỉ một object hoặc persona lỗi, các đường khác hoạt động | Identity hiệu lực, đối tượng, phạm vi quyền và thay đổi đã duyệt | Tách khỏi lỗi network; không chuyển sang tài khoản toàn quyền |
| Cấu hình/metadata | Object đổi schema, cột hoặc mapping không tương thích | Phiên bản triển khai và thông báo lỗi của đúng object | Chặn tải lại mù; cần kế hoạch sửa có duyệt |
| Runtime tích hợp | Connection đã phục hồi nhưng flow lỗi/chưa tiến triển | Run ID, object detail, trạng thái hiện tại và checkpoint có thể chứng minh | Xem cơ chế tự phục hồi trước khi tạo thêm run |
| Năng lực xử lý | Backlog còn tăng, tác vụ đang chạy, chưa đạt mốc cần | Xu hướng tiến độ và tài nguyên do quản trị xác nhận | Không tăng tần suất/parallelism theo cảm tính |
| Nội dung dữ liệu | Run xong nhưng khóa, delete hoặc currency lệch | Đối chiếu cùng snapshot, lỗi mapping, bản ghi ngoại lệ | Không mở cổng chỉ vì status thành công |
| Mô hình/downstream | Bảng đúng nhưng persistence/báo cáo còn cũ hoặc nhân dòng | Lineage, mốc từng chặng, cardinality join và bộ lọc | Kiểm chặng sau; không nạp lại nguồn để chữa mọi lỗi |

Lỗi có thể nằm ở nhiều lớp cùng lúc. Ví dụ credential được khôi phục nhưng nguồn đã đổi schema trong thời gian bảo trì. Kết luận “network đã sửa” không loại trừ lỗi mapping. Ghi giả thuyết, chứng cứ ủng hộ, chứng cứ phản bác và người quyết định; không biến giả thuyết đầu tiên thành nguyên nhân cuối cùng.

### 4.2. Chọn đúng màn hình theo artifact

SAP tổ chức monitor theo loại tác vụ: Remote Queries cho hoạt động liên hợp, Remote Tables cho sao chép remote table được hỗ trợ, Flows cho các flow, Views cho persistence và Task Chains cho chuỗi. Chọn space và object cụ thể thay vì chỉ nhìn tổng quan tenant. [SAP: Managing and Monitoring Data Integration](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/managing-and-monitoring-data-integration-4cbf7c7.md).

Trong ca này, hồ sơ điều tra tối thiểu nối được:

```text
incident RECOVERY_CASE_010
  -> CONN_FIN_APPROVED
  -> RF_FIN_ITEMS / run giả lập RUN_REC_01 / object FIN_ITEMS
  -> T_FIN_ITEMS / candidate C1 / source snapshot S1
  -> V_FIN_REPORT / phiên bản hợp đồng MODEL_SYN_V1
  -> P_FIN_REPORT / source_as_of 02:08Z
  -> R_FIN_MONITOR / persona VN và EU / decision 02:22Z
```

Nếu không nối được run với dữ liệu ứng viên đã kiểm, kết quả đối chiếu có thể thuộc lần chạy khác. Nếu nhiều object, cần mốc cho từng object và điểm cắt chung có thể chứng minh. Không lấy checkpoint lớn nhất trong các object làm mốc chung cho toàn báo cáo.

## 5. Retry có điều kiện, không phải bấm lại cho đến khi hết lỗi

### 5.1. Quyết định trước thao tác

Một đề nghị retry cần trả lời đủ các câu hỏi:

1. Tác vụ chính xác nào thất bại? Còn run khác chạy hoặc tự phục hồi không?
2. Nguyên nhân tạm thời đã được người phụ trách xác nhận hết chưa? Có lỗi vĩnh viễn về schema/quyền cần sửa trước không?
3. Đây là replication flow, data flow, remote-table replication, persistence hay task chain?
4. Load type và tùy chọn của chính object là gì? Hành động đề xuất giữ hay xóa trạng thái tiến độ?
5. Đích giữ trạng thái hiện hành, append lịch sử hay có tác động khác? Replay có thể sinh trùng không?
6. Cần bao phủ khoảng nào, có delete và thay đổi đến muộn nào? Bằng chứng cho tính liên tục là gì?
7. Tác động tải, khóa, lịch và downstream đã được chủ vận hành xem xét chưa?
8. Nếu hành động không đạt cổng trong ngân sách thời gian, ai quyết định giữ chặn hoặc dùng fallback đã duyệt?

SAP nêu replication flow có thể tự tiếp tục từ điểm thất bại với nguyên nhân tạm thời; lỗi vĩnh viễn cần xử lý và resume thủ công. Điều này không phải bảo đảm mọi cấu hình nguồn/đích đều đạt exactly-once cho toàn bộ báo cáo. Runbook vẫn cần đối chiếu kết quả và quyền. [SAP: Creating a Replication Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/creating-a-replication-flow-25e2bd7.md).

### 5.2. Ý nghĩa của tên hành động phụ thuộc cơ chế

Không áp dụng một quy tắc “Stop rồi Run luôn là resume” cho mọi trường hợp. Theo tài liệu SAP:

- Pause giữ việc theo dõi thay đổi tại nguồn; thời gian pause dài có thể tạo backlog lớn. Flow chạy theo schedule phải quản lý pause ở schedule.
- Với Initial Only, Stop xóa runtime state, lần sau bắt đầu lại.
- Với delta-capable và `Delta Load Run = At Scheduled Time`, `Stop Run with Clean Up` xóa state; `Stop Run without Clean Up` giữ state để tiếp tục.

Chỉ chủ vận hành được ủy quyền mới chọn hành động theo đúng tùy chọn thực tế; bài học không yêu cầu thực hiện chúng. [SAP: Working With Existing Replication Flow Runs](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/working-with-existing-replication-flow-runs-da62e1e.md).

Không đồng nhất “resume”, “restart object” và “reinitialize”. Một kế hoạch tạo lại trạng thái hoặc tải toàn bộ cần đánh giá riêng về dữ liệu đích, khoảng delta, thời gian nguồn, năng lực xử lý, rollback và phê duyệt. Nếu không chứng minh được tính liên tục, chặn công bố và chuyển kế hoạch phục hồi cho người có quyền; không xóa object hoặc checkpoint để làm status sạch.

Các tùy chọn run settings phụ thuộc load type và đích; chẳng hạn `Delete All Before Loading` có tác động xóa dữ liệu đích. Đổi cấu hình tải không phải sửa kết nối thuần túy. Runbook phải ghi cấu hình đã duyệt, không đưa thao tác xóa hoặc chuyển chế độ thành bước xử lý mặc định. [SAP: Configure the Run Settings of a Replication Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/configure-the-run-settings-of-a-replication-flow-3f5ba0c.md).

### 5.3. Tránh hai sai lầm quan sát runtime

`Active` của replication flow dài hạn không đồng nghĩa “đã bắt kịp”. Trang tổng quan có thể cập nhật chậm; cần xem run detail. SAP cũng không hỗ trợ các run đồng thời của cùng flow; thông báo `Run Already in Progress` không phải lời mời khởi tạo thêm. Không biến số metric chưa hiện thành số 0. [SAP: Monitoring Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-flows-b661ea0.md).

Chính sách của ca: một người điều phối đề nghị hành động, một run được chỉ định làm ứng viên kiểm chứng, mọi hành động mới đều cần biết trạng thái hành động trước. Nếu chưa rõ lần trước đã kết thúc chưa, ghi `UNKNOWN` và điều tra, không retry song song. Không đặt một khoảng retry cố định cho mọi sự cố; ngân sách quan sát và tải phải do chủ vận hành quy định theo cơ chế thực tế.

### 5.4. Task chain không phải giao dịch nguyên khối

SAP mô tả `Retry Latest Run` tiếp tục từ child task thất bại và bỏ qua các child task trước đó đã thành công, kể cả trong nested chain. Do đó phải kiểm tra chặng nào thực sự được chạy lại; không giả định toàn chuỗi đã nạp lại một snapshot mới. [SAP: Monitoring Task Chains](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-task-chains-4142201.md).

Ví dụ nguyên bản của ca: tác vụ nạp bảng đã thành công với S0; tác vụ persistence thất bại. Trong lúc gián đoạn, nguồn chuyển sang S1. Retry tác vụ sau không tự chứng minh bảng đã thành S1. Ngược lại, nếu bảng đã được một đường khác cập nhật tới S1, persistence chạy lại có thể dùng đầu vào khác lần trước. Hồ sơ phải ghi snapshot thực tế của từng chặng và kiểm tra đầu ra, không kết luận từ chữ “retry” trên chain.

## 6. Checkpoint, watermark và lặp an toàn

### 6.1. Các từ này không tự tạo ra một giao thức chung

Trong bài, `seq=100..107` là dãy thứ tự của nguồn giả lập một luồng duy nhất. Nó không phải cột có sẵn trên mọi CDS, timestamp SAP hay API để người dùng sửa. Với triển khai thật, cơ chế delta có thể có trạng thái và phạm vi riêng; phải dùng tài liệu đúng source/connector/load type và xác nhận của người quản trị.

Phân biệt ba mốc:

| Mốc | Ý nghĩa trong ca | Không được suy ra |
|---|---|---|
| Seen `107` | Có biết sự kiện 107 tồn tại | 101–106 đều đã tới đích |
| Applied `107` theo một bản ghi log | Có thông báo áp dụng mốc đó | Tất cả object/downstream cùng mốc |
| Proven covered through `107` | Có bằng chứng liên tục, đúng phạm vi và đối chiếu S1 | Những thay đổi sau 02:08 cũng đã được phục vụ |

Nếu nhận 101, 102, 104 mà thiếu 103, `MAX(seq)=104` che mất lỗ hổng. Chỉ nâng điểm bao phủ liên tục khi xác nhận không có khoảng thiếu trong phạm vi của cơ chế. Một timestamp có nhiều bản ghi đồng thời cũng cần quy tắc biên và xử lý thay đổi đến muộn; `WHERE changed_at > last_time` không tự đủ để không mất dòng.

### 6.2. Không lấy số lần event làm số dòng nghiệp vụ

Ở đích trạng thái hiện hành, update thay thế payload theo khóa; delete loại trạng thái cũ hoặc được diễn giải theo hợp đồng delta đã chọn; insert tạo trạng thái mới. Bảy event không có nghĩa thêm bảy dòng. Cùng một event tới hai lần cũng không được trở thành hai chứng từ hợp lệ.

Bài minh họa idempotency bằng tập event ID đã áp dụng và phép upsert theo khóa trong bộ nhớ. Đây là oracle học tập, không phải hướng dẫn tự triển khai CDC thay cho SAP. Trong hệ thống thật, yêu cầu nghiệp vụ phải kiểm được từ kết quả: cùng phạm vi phục hồi không tạo thêm khóa trùng, không cộng tiền update hai lần và không làm sống lại dòng đã xóa. Delete cần bằng chứng riêng; “upsert hoạt động” không chứng minh delete đã được xử lý.

### 6.3. Ràng buộc cần ghi trong phương án

- Khóa gồm đủ trường phân biệt chứng từ: không chỉ document number.
- Phạm vi thời gian lấy theo snapshot nguồn và semantics thay đổi, không chỉ ngày hạch toán.
- Một mốc bao phủ thuộc đúng object/phân vùng; nhiều luồng cần cách tạo điểm cắt nhất quán.
- Phân biệt số event, số dòng hiện hành, số chứng từ và số dòng sau join.
- Nếu downstream join bảng tham chiếu, chứng minh cardinality và phiên bản bảng tham chiếu; recovery nguồn không sửa được join nhân bản.
- Khi replay, kiểm cả event đã lặp và payload cuối, không chỉ tổng sau một lần chạy thuận lợi.
- Không tự sửa watermark hoặc đánh dấu đã xử lý để bỏ qua backlog.

## 7. Bộ dữ liệu giả lập S0, delta và S1

### 7.1. Hợp đồng dữ liệu

Tất cả dòng cùng client `100`, fiscal year `2026`, item `10`. Khóa đầy đủ là `(client, company, fiscal_year, document, item)`. Document là chuỗi có phân biệt A/B/C; không tự ép thành số. Ca giả định mỗi document chỉ có một item nên số document bằng số dòng; triển khai khác phải đếm hai đại lượng riêng.

`amount_minor` là số nguyên có dấu theo đơn vị nhỏ nhất của **hợp đồng fixture**: VND có scale 0; USD và EUR có scale 2. Ví dụ USD `120050` tương ứng `1.200,50 USD`. Đây là dữ liệu chuẩn hóa giả lập, không phải quy tắc đọc trực tiếp trường CURR của mọi nguồn SAP. Không cộng các currency với nhau và không tự quy đổi tỷ giá.

### 7.2. S0 ở 02:00Z, checkpoint học tập 100

| company | document | currency | amount_minor | version |
|---|---|---|---:|---:|
| 1000 | A001 | VND | 100000000 | 100 |
| 1000 | A002 | VND | 25000000 | 100 |
| 1000 | A003 | VND | -5000000 | 100 |
| 1000 | B001 | USD | 120050 | 100 |
| 1000 | B002 | USD | -20000 | 100 |
| 1000 | B003 | USD | 30000 | 100 |
| 2000 | C001 | EUR | 70000 | 100 |
| 2000 | C002 | EUR | 10000 | 100 |
| 2000 | C003 | EUR | -5000 | 100 |

### 7.3. Thay đổi nguồn trong thời gian gián đoạn

`U` trong fixture là upsert toàn bộ payload mới theo khóa. `D` là xóa trạng thái hiện hành của khóa. Không suy diễn U/D này thành tên cột delta kỹ thuật của một connector SAP.

| seq | source_time UTC | op | company | document | currency | amount_minor mới |
|---:|---|---|---|---|---|---:|
| 101 | 02:02:00Z | U | 1000 | A002 | VND | 27000000 |
| 102 | 02:03:00Z | D | 1000 | A003 | VND | — |
| 103 | 02:04:00Z | U | 1000 | A004 | VND | -3000000 |
| 104 | 02:05:00Z | U | 1000 | B001 | USD | 125050 |
| 105 | 02:06:00Z | D | 2000 | C002 | EUR | — |
| 106 | 02:07:00Z | U | 2000 | C004 | EUR | 20000 |
| 107 | 02:08:00Z | U | 1000 | B004 | USD | -5000 |

### 7.4. S1 kỳ vọng tại nguồn, đóng phạm vi 02:08Z

| company | document | currency | amount_minor | version |
|---|---|---|---:|---:|
| 1000 | A001 | VND | 100000000 | 100 |
| 1000 | A002 | VND | 27000000 | 101 |
| 1000 | A004 | VND | -3000000 | 103 |
| 1000 | B001 | USD | 125050 | 104 |
| 1000 | B002 | USD | -20000 | 100 |
| 1000 | B003 | USD | 30000 | 100 |
| 1000 | B004 | USD | -5000 | 107 |
| 2000 | C001 | EUR | 70000 | 100 |
| 2000 | C003 | EUR | -5000 | 100 |
| 2000 | C004 | EUR | 20000 | 106 |

Không tạo S1 chỉ bằng cách lấy dữ liệu đích rồi tự gắn nhãn “nguồn”. Trong fixture, bảng S1 là đáp án độc lập; mã sẽ so kết quả replay với đáp án đó. Trong thực tế, bằng chứng nguồn phải do đường kiểm tra được cho phép tạo ra, cùng thời điểm và cùng bộ lọc với bằng chứng đích.

### 7.5. Tổng đối chiếu độc lập theo currency

| Phạm vi | S0: số dòng | S0: amount_minor | S1: số dòng | S1: amount_minor | Chênh tiền S1 − S0 |
|---|---:|---:|---:|---:|---:|
| 1000 / VND | 3 | 120000000 | 3 | 124000000 | 4000000 |
| 1000 / USD | 3 | 130050 | 4 | 130050 | 0 |
| 2000 / EUR | 3 | 75000 | 3 | 85000 | 10000 |

S0 có 9 khóa; S1 có 10 khóa. USD có tổng không đổi dù B001 đã đổi giá trị và có thêm B004. Vì thế kiểm tổng USD bằng nhau sẽ bỏ sót dữ liệu cũ. EUR vẫn có 3 dòng nhưng C002 phải biến mất và C004 phải xuất hiện; kiểm số dòng bằng nhau cũng không đủ. VND vẫn có 3 dòng nhưng A003 không được còn tồn tại. Cần kiểm cả tập khóa lẫn payload.

### 7.6. Đích đang bắt kịp mới đến E104

| Phạm vi | Số dòng đích E104 | amount_minor đích E104 | Chênh đích − S1 | Kết luận |
|---|---:|---:|---:|---|
| 1000 / VND | 3 | 124000000 | 0 | Chỉ nhóm này đã khớp về số lượng và tiền; vẫn kiểm khóa/payload |
| 1000 / USD | 3 | 135050 | 5000 | Thiếu B004 dù B001 đã cập nhật |
| 2000 / EUR | 3 | 75000 | -10000 | C002 còn, C004 chưa có |

Đích này có thể đọc bình thường sau `02:12`; nó vẫn không phải S1. Không dùng việc nhóm VND khớp để mở cả sản phẩm. Nếu thiết kế sản phẩm cho phép phát hành theo nhóm, đó phải là hợp đồng khác có phạm vi, nhãn và phê duyệt riêng, không phải kết luận ngầm của ca này.

## 8. Cổng nghiệm thu theo trạng thái, có nhánh UNKNOWN

### 8.1. Máy trạng thái do bài học thiết kế

```text
IMPACT_CONFIRMED
   -> CONTAINED
   -> CONNECTIVITY_RESTORED
   -> CATCHING_UP
   -> CANDIDATE_RECONCILED
   -> CONSUMPTION_VERIFIED
   -> RELEASE_APPROVED

Bất kỳ chặng nào thiếu chứng cứ hoặc có sai lệch:
   -> HOLD
HOLD không tự chuyển thành RELEASE_APPROVED khi hết thời gian chờ.
```

Đây là trạng thái của hồ sơ phục hồi, không phải tên trạng thái UI SAP. Một flow có thể `Active` trong lúc hồ sơ còn `CATCHING_UP` hoặc `HOLD`. Trạng thái run và trạng thái chấp nhận nghiệp vụ cùng tồn tại nhưng không thay thế nhau.

| Gate | Điều kiện PASS trong ca | FAIL hoặc UNKNOWN dẫn đến |
|---|---|---|
| G1: ngữ cảnh | Đúng artifact, phạm vi, model version, source snapshot và identity | Giữ chặn, làm rõ ngữ cảnh |
| G2: runtime | Không có run xung đột; hành động có người chịu trách nhiệm; trạng thái được xác minh | Không đề nghị thêm retry |
| G3: tính liên tục | Có bằng chứng bao phủ đến E107 và đúng phạm vi S1 | Không báo RPO đạt chỉ dựa trên max seq |
| G4: nội dung | 10 khóa độc nhất, đúng tập, payload khớp, tổng riêng từng currency | Giữ ứng viên không công bố |
| G5: downstream | Persistence và truy vấn tiêu thụ chứng minh cùng S1, không fan-out | Không lấy bảng đích đúng thay cho báo cáo đúng |
| G6: quyền | Persona VN và EU đều đúng phạm vi, không dòng ngoài quyền | Không nới quyền để đạt availability |
| G7: thời gian | Snapshot age ≤ 15 phút; RTO được tính đúng | Không ghi đạt ngưỡng bằng thời gian kiểm tra mới |
| G8: quyết định | Chủ dữ liệu và người chịu trách nhiệm phát hành duyệt hồ sơ của đúng ứng viên | Giữ trạng thái HOLD, ghi rõ việc còn thiếu |

### 8.2. Không tự loại dòng ngoài quyền để làm phép thử PASS

Hai persona giả lập:

| Persona | Phạm vi được phép | S1 kỳ vọng |
|---|---|---|
| `P_VN` | Chỉ company `1000` | 7 dòng: VND 3, USD 4 |
| `P_EU` | Chỉ company `2000` | 3 dòng: EUR 3 |

Expected được xây từ quyền đã duyệt. Observed phải là đầu ra nguyên trạng của đường tiêu thụ được phép dưới đúng persona; không lọc bỏ company khác sau khi lấy observed. Nếu `P_VN` nhận thêm C001, lỗi rò phạm vi phải làm phép kiểm thất bại, kể cả tổng VND/USD hoàn toàn đúng.

SAP Data Access Controls bảo vệ ở ranh giới tiêu thụ/chia sẻ được thiết kế; người có quyền chỉnh sửa trong source space là một ranh giới tin cậy khác. Không dùng preview của người xây mô hình hoặc tài khoản kỹ thuật làm bằng chứng thay cho persona tiêu thụ. [SAP: Securing Data with Data Access Controls](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Access-Control/securing-data-with-data-access-controls-a032e51.md).

### 8.3. Persistence cần bằng chứng riêng

SAP phân biệt view virtual, persisted và partially persisted; thay đổi mô hình/phụ thuộc có thể ảnh hưởng persistence. Do đó hồ sơ phải ghi trạng thái và phạm vi thực tế, không giả định lần persistence cũ chắc chắn còn dùng được sau lỗi hoặc redeploy. [SAP: Persisting and Monitoring Views](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/persisting-and-monitoring-views-9af04c9.md).

Vị trí áp dụng DAC và khả năng persistence phải được xác nhận theo thiết kế được duyệt; không mặc định mọi chuỗi có nguồn được bảo vệ bởi DAC đều có thể persistence. Ca chỉ yêu cầu chứng minh đúng snapshot và quyền trên đường tiêu thụ đã chọn, không yêu cầu đổi vị trí DAC hay bỏ bảo vệ để tạo persistence.

Chính sách ca: `T_FIN_ITEMS=S1` nhưng `P_FIN_REPORT=S0` thì G4 có thể PASS, G5 FAIL. Không tải lại nguồn chỉ để sửa nhãn thời gian downstream. Kiểm dữ liệu đang được phục vụ, thời điểm của đầu vào và phiên bản hợp đồng mô hình; nếu chưa chứng minh được, giữ chặn. Bộ lọc báo cáo cũng thuộc G5: chọn nhầm company hoặc kỳ làm hai phép tổng không còn so được.

## 9. Runbook phòng thủ mẫu cho RECOVERY_CASE_010

### Bước 1 — Khoanh phạm vi và bảo toàn bằng chứng

Người điều phối ghi mốc tác động đầu tiên, mốc phát hiện, sản phẩm liên quan, artifact bị ảnh hưởng và snapshot cuối cùng được biết là đúng. Không chép credential, token, connection string có bí mật hay nguyên bộ chứng từ vào ticket. Chỉ ghi mã object, run ID, thời điểm, mã lỗi đã làm sạch và số liệu tổng hợp trong phạm vi người nhận được phép thấy.

Đầu ra cần có: “`R_FIN_MONITOR` chưa đủ điều kiện chốt số từ `02:01Z`; S0 tại `02:00Z` là bản đối chiếu cuối; đang xác minh lớp kết nối và runtime”. Không ghi “dữ liệu mất” khi mới thấy đường truyền gián đoạn.

### Bước 2 — Đặt trạng thái phục vụ theo chính sách đã duyệt

Sản phẩm chính cần số liệu mới nên giữ `HOLD`. Ghi người duyệt và phạm vi chặn. Bài học chỉ soạn quyết định này, không yêu cầu người học thao tác xuất bản, thu hồi báo cáo hay thay quyền trên tenant.

Nếu có nhiều người dùng, thông báo trạng thái cần nằm đúng kênh đã duyệt. Một thông báo mẫu không thay cho phê duyệt gửi ra bên ngoài. Không tự công bố nguyên nhân chưa xác nhận.

### Bước 3 — Xác nhận lớp lỗi với chủ trách nhiệm

Đối chiếu ma trận ở mục 4. Xác nhận rằng các chứng cứ thuộc cùng connection, space, object và thời gian. Quản trị connectivity báo đường phục hồi tại `02:12Z`; hồ sơ chuyển `CONNECTIVITY_RESTORED`, còn sản phẩm tiếp tục `HOLD` vì chưa có bằng chứng S1.

Nếu chủ nguồn chưa xác nhận phạm vi ảnh hưởng, ghi giả thuyết còn mở. Không dùng một truy vấn thành công trên object khác để phủ nhận lỗi của object tài chính đang xét.

### Bước 4 — Kiểm runtime và đề nghị nhánh phục hồi phù hợp

Với ca chính, giả định runtime giữ khả năng tiếp tục và chủ vận hành xác nhận cơ chế hiện hữu đang bắt kịp. Không tạo run thứ hai. Nếu thực tế không như giả định, dừng nhánh này và yêu cầu phương án được duyệt cho cấu hình thực tế; không tự reinitialize.

Tại `02:15Z`, bằng chứng mới tới E104. Ghi rõ backlog và ba nhóm đối chiếu ở mục 7.6. Không thay mốc nguồn tham chiếu từ `02:08Z` thành `02:05Z` để hợp thức hóa kết quả đang thiếu.

### Bước 5 — Đóng ứng viên và đối chiếu cùng snapshot

Tại `02:18Z`, ứng viên C1 được gắn phạm vi S1. Người kiểm chứng đối chiếu toàn bộ 10 khóa, payload, số dòng và tổng từng company/currency. Kiểm A003/C002 đã được loại, A004/C004/B004 có mặt, A002/B001 có payload mới. Kết quả còn lệch phải có danh sách khóa thiếu/thừa/sai, không chỉ một cờ đỏ tổng quát.

Nếu nguồn tiếp tục thay đổi sau mốc đối chiếu, giữ snapshot/reference đã thống nhất hoặc tạo một ứng viên mới có chứng cứ mới. Không trộn đầu nguồn lấy lúc `02:18` với đích chỉ bao phủ `02:08` rồi gọi chênh lệch là lỗi replication.

### Bước 6 — Kiểm downstream và persona

Chứng minh persistence/đường tiêu thụ dùng S1, kiểm cardinality một item thành một dòng trong hợp đồng ca. Sau đó lấy kết quả theo `P_VN` và `P_EU` trên đường được duyệt. Đếm cả dòng ngoài phạm vi trước mọi phép so expected. Kết quả thiếu dữ liệu có thể là lọc sai hoặc quyền thiếu; kết quả thừa có thể là quyền hoặc join sai; không quy mọi sai lệch về connection.

### Bước 7 — Tính lại thời gian ở thời điểm quyết định

Tại `02:22Z`, G1–G6 PASS, tuổi S1 là 14 phút, RTO là 21 phút. Hồ sơ ghi người duyệt cho chính C1. Nếu có thêm 3 phút chờ phê duyệt, phải tính lại tuổi; không giữ kết quả 14 phút từ lần kiểm trước. Nếu quá ngưỡng, cần ứng viên mới hoặc quyết định ngoại lệ riêng, không sửa đồng hồ hay nhãn.

### Bước 8 — Kết thúc có điều kiện và theo dõi sau phục hồi

Quyết định mở lại chỉ áp dụng đúng sản phẩm/phạm vi đã duyệt. Hồ sơ ghi kiểm tra sau phục hồi cần xác nhận tiến độ tiếp tục, không có khóa trùng và người dùng không còn bị phục vụ nhầm bản cũ. Một lỗi mới sau đó mở lại `HOLD` theo chính sách, không bị che bởi trạng thái “đã đóng” của incident trước.

Bài học không tự lên lịch hoặc thực hiện giám sát hệ thống. Trong vận hành thực, người được giao phải có lịch kiểm, nơi nhận kết quả và tiêu chí đóng theo quy trình tổ chức.

## 10. Fallback được duyệt và fail-closed

### 10.1. Hai quyết định khác nhau

Fail-closed nghĩa là khi chưa chứng minh được điều kiện an toàn, hệ thống/quy trình không cho dùng kết quả như dữ liệu hiện hành. Nó không đồng nghĩa phải xóa dữ liệu cũ. Một bản cũ có thể được giữ trong ranh giới được phép để kiểm toán hoặc phục vụ mục đích hạn chế đã duyệt.

Fallback không phải đổi connection sang nguồn khác, cấp tài khoản rộng, tháo bộ lọc quyền hay bật replication tùy tiện. Fallback của ca là một **bản S0 đã được đối chiếu trước**, có cùng phạm vi quyền, chỉ dùng cho màn hình theo dõi tham khảo và được chủ dữ liệu phê duyệt. Không được sử dụng để chốt số hoặc phát hành báo cáo tài chính chính thức.

| Điều kiện | Quyết định của ca |
|---|---|
| Không biết nguồn gốc/mốc của bản cũ | Không fallback |
| Bản cũ chưa từng đối chiếu hoặc sai quyền | Không fallback |
| Bản cũ có tuổi ≤ 30 phút, đúng audience, có duyệt, mục đích tham khảo | Có thể đề nghị dùng kèm nhãn cũ |
| Mục đích chốt số/ra quyết định cần dữ liệu hiện hành | Giữ chặn dù còn bản cũ |
| Người dùng không nhìn thấy nhãn độ cũ hoặc nhãn chỉ ghi “đã kiểm tra” | Chưa đạt điều kiện fallback |
| Cần thay đổi mode hoặc lưu dữ liệu ở nơi mới | Cần đánh giá và duyệt riêng; không thuộc fallback sẵn có |

### 10.2. Nhãn fallback đủ rõ

```text
DỮ LIỆU CŨ — CHỈ THAM KHẢO
Nguồn dữ liệu bao phủ đến: 17-12-2026 02:00 UTC (09:00 UTC+07)
Kiểm tra trạng thái lúc: 17-12-2026 02:15 UTC (09:15 UTC+07)
Phạm vi: client 100, năm 2026, theo quyền company của người xem
Hạn chế: không dùng để chốt số; thay đổi sau 02:00 UTC chưa được bao phủ
Phê duyệt fallback: hồ sơ giả lập FB_010, đúng audience đã duyệt
```

Ở `02:15`, tuổi S0 là 15 phút, có thể đạt ngưỡng tuổi fallback nếu các điều kiện khác PASS. Nhưng nó không đạt cổng phục hồi báo cáo chính: chưa bao phủ S1, USD tổng dù bằng vẫn sai nội dung. Ở `02:31`, tuổi S0 là 31 phút, fallback cũng hết điều kiện theo ca; ghi “vừa kiểm tra” không làm bản cũ trẻ lại.

### 10.3. Không phát tán thêm dữ liệu trong sự cố

Không tải một bảng toàn quyền ra máy cá nhân rồi gửi người dùng như giải pháp tạm. Không thay DAC bằng file Excel không cùng phân quyền. Một file có đúng tổng nhưng chứa dòng company ngoài audience vẫn là chia sẻ sai. Bằng chứng kỹ thuật và bằng chứng nghiệp vụ cần mức chi tiết khác nhau; danh sách khóa có thể nhạy cảm, chỉ trao đúng người được phép, còn thông báo rộng chỉ nêu phạm vi ảnh hưởng và trạng thái phục vụ.

## 11. Oracle in-memory: kiểm chứng số liệu, replay và cổng dữ liệu

### 11.1. Cách dùng và giới hạn

Đoạn JavaScript dưới đây chạy trong môi trường học tập có Node.js và chỉ xử lý hằng số/mảng trong bộ nhớ. Không cần package ngoài, endpoint, credential hay truy cập SAP. Có thể dán nguyên khối vào Node để xem kết quả. Nó không nối monitor và không xác nhận tính liên tục của SAP; `continuityProven` là một chứng cứ giả lập được đưa vào phép quyết định, không được suy từ max seq.

Mã có hai bộ dữ liệu độc lập: S0 và bảng expected S1 được khai báo trực tiếp. Bộ event tạo ứng viên; expected không được sinh từ cùng phép replay nên việc replay bỏ event không tự làm đáp án sai theo. Phép kiểm cố ý không lọc observed theo quyền.

```javascript
// Oracle học tập thuần bộ nhớ. Không có I/O, network hoặc lệnh SAP.
const assert = (condition, label) => {
  if (!condition) throw new Error(label);
};
const row = (company, document, currency, amount, version) => ({
  client: '100', company, fiscal_year: '2026', document, item: '10',
  currency, amount_minor: BigInt(amount), version
});
const key = r => JSON.stringify([
  r.client, r.company, r.fiscal_year, r.document, r.item
]);
const S0 = [
  row('1000', 'A001', 'VND', '100000000', 100),
  row('1000', 'A002', 'VND', '25000000', 100),
  row('1000', 'A003', 'VND', '-5000000', 100),
  row('1000', 'B001', 'USD', '120050', 100),
  row('1000', 'B002', 'USD', '-20000', 100),
  row('1000', 'B003', 'USD', '30000', 100),
  row('2000', 'C001', 'EUR', '70000', 100),
  row('2000', 'C002', 'EUR', '10000', 100),
  row('2000', 'C003', 'EUR', '-5000', 100)
];
const S1 = [
  row('1000', 'A001', 'VND', '100000000', 100),
  row('1000', 'A002', 'VND', '27000000', 101),
  row('1000', 'A004', 'VND', '-3000000', 103),
  row('1000', 'B001', 'USD', '125050', 104),
  row('1000', 'B002', 'USD', '-20000', 100),
  row('1000', 'B003', 'USD', '30000', 100),
  row('1000', 'B004', 'USD', '-5000', 107),
  row('2000', 'C001', 'EUR', '70000', 100),
  row('2000', 'C003', 'EUR', '-5000', 100),
  row('2000', 'C004', 'EUR', '20000', 106)
];
const event = (seq, op, company, document, currency, amount) => ({
  id: `E${seq}`, seq, op,
  data: row(company, document, currency, amount ?? '0', seq)
});
const events = [
  event(101, 'U', '1000', 'A002', 'VND', '27000000'),
  event(102, 'D', '1000', 'A003', 'VND'),
  event(103, 'U', '1000', 'A004', 'VND', '-3000000'),
  event(104, 'U', '1000', 'B001', 'USD', '125050'),
  event(105, 'D', '2000', 'C002', 'EUR'),
  event(106, 'U', '2000', 'C004', 'EUR', '20000'),
  event(107, 'U', '1000', 'B004', 'USD', '-5000')
];
function indexRows(rows) {
  const indexed = new Map();
  for (const r of rows) {
    assert(!indexed.has(key(r)), `Duplicate key: ${key(r)}`);
    assert(['VND', 'USD', 'EUR'].includes(r.currency), 'Unknown currency');
    indexed.set(key(r), { ...r });
  }
  return indexed;
}
function replay(base, batch) {
  const state = indexRows(base);
  const seen = new Map();
  let lastSeq = 100;
  for (const e of batch) {
    const signature = JSON.stringify([
      e.seq, e.op, key(e.data), e.data.currency,
      e.data.amount_minor.toString(), e.data.version
    ]);
    if (seen.has(e.id)) {
      assert(seen.get(e.id) === signature, 'Conflicting event ID');
      continue;
    }
    assert(e.seq > lastSeq, 'Out-of-order novel event');
    assert(['U', 'D'].includes(e.op), 'Unknown op');
    if (e.op === 'D') state.delete(key(e.data));
    else state.set(key(e.data), { ...e.data });
    seen.set(e.id, signature);
    lastSeq = e.seq;
  }
  return [...state.values()];
}
function reconcile(expected, observed) {
  const e = indexRows(expected);
  const o = indexRows(observed); // Không lọc observed theo persona ở đây.
  const missing = [], extra = [], changed = [];
  for (const [k, r] of e) {
    if (!o.has(k)) { missing.push(k); continue; }
    const a = o.get(k);
    if (a.currency !== r.currency || a.amount_minor !== r.amount_minor ||
        a.version !== r.version) changed.push(k);
  }
  for (const k of o.keys()) if (!e.has(k)) extra.push(k);
  return { ok: !missing.length && !extra.length && !changed.length,
    missing, extra, changed };
}
function totals(rows) {
  indexRows(rows);
  const g = new Map();
  for (const r of rows) {
    const k = `${r.company}/${r.currency}`;
    const a = g.get(k) ?? { count: 0, amount: 0n };
    a.count += 1; a.amount += r.amount_minor; g.set(k, a);
  }
  return [...g].sort(([a], [b]) => a.localeCompare(b)).map(([k, a]) =>
    [k, a.count, a.amount.toString()]);
}
const sameTotals = (a, b) => JSON.stringify(totals(a)) === JSON.stringify(b);
const minutes = (a, b) => (Date.parse(a) - Date.parse(b)) / 60000;
function releaseGate(c) {
  const flags = ['contextPass', 'runtimePass', 'continuityProven',
    'dataPass', 'downstreamPass', 'accessPass', 'approvalPass'];
  if (!flags.every(k => c[k] === true)) return 'HOLD';
  const age = minutes(c.decisionAt, c.sourceAsOf);
  const rto = minutes(c.decisionAt, c.impactAt);
  const gap = minutes(c.sourceReferenceAt, c.coveredSourceAt);
  if (![age, rto, gap].every(Number.isFinite)) return 'HOLD';
  if (age < 0 || rto < 0 || gap < 0) return 'HOLD';
  return age <= 15 && rto <= 30 && gap <= 5 ? 'RELEASE' : 'HOLD';
}
const good = replay(S0, events);
const partial = replay(S0, events.slice(0, 4));
const replayed = replay(S0, [...events, ...events]);
assert(reconcile(S1, good).ok, 'Full replay must match independent S1');
assert(reconcile(S1, replayed).ok, 'Repeated events must not duplicate rows');
assert(!reconcile(S1, S0).ok, 'Stale S0 must fail');
assert(!reconcile(S1, partial).ok, 'E104 target must fail');
assert(sameTotals(S0, [
  ['1000/USD', 3, '130050'], ['1000/VND', 3, '120000000'],
  ['2000/EUR', 3, '75000']
]), 'S0 totals');
assert(sameTotals(S1, [
  ['1000/USD', 4, '130050'], ['1000/VND', 3, '124000000'],
  ['2000/EUR', 3, '85000']
]), 'S1 totals');
assert(sameTotals(partial, [
  ['1000/USD', 3, '135050'], ['1000/VND', 3, '124000000'],
  ['2000/EUR', 3, '75000']
]), 'Partial totals');
const expectedVN = S1.filter(r => r.company === '1000');
const expectedEU = S1.filter(r => r.company === '2000');
const observedVN = good.filter(r => r.company === '1000');
const observedEU = good.filter(r => r.company === '2000');
assert(expectedVN.length === 7 && expectedEU.length === 3, 'Persona counts');
assert(reconcile(expectedVN, observedVN).ok, 'P_VN clean fixture');
assert(reconcile(expectedEU, observedEU).ok, 'P_EU clean fixture');
assert(!reconcile(expectedVN, [...observedVN, expectedEU[0]]).ok,
  'Leaked company must fail without cleaning observed');
let duplicateRejected = false;
try { reconcile(S1, [...good, good[0]]); }
catch { duplicateRejected = true; }
assert(duplicateRejected, 'Duplicate observed key must fail');
const hole = replay(S0, events.filter(e => e.seq !== 103));
assert(!reconcile(S1, hole).ok, 'Max seq 107 does not prove no gap');
let orderRejected = false;
try { replay(S0, [events[1], events[0]]); }
catch { orderRejected = true; }
assert(orderRejected, 'Oracle rejects out-of-order novel events');
const context = {
  contextPass: true, runtimePass: true, continuityProven: true,
  dataPass: true, downstreamPass: true, accessPass: true, approvalPass: true,
  impactAt: '2026-12-17T02:01:00Z', decisionAt: '2026-12-17T02:22:00Z',
  sourceAsOf: '2026-12-17T02:08:00Z',
  sourceReferenceAt: '2026-12-17T02:08:00Z',
  coveredSourceAt: '2026-12-17T02:08:00Z'
};
assert(releaseGate(context) === 'RELEASE', 'C1 at 02:22');
assert(releaseGate({ ...context, continuityProven: undefined }) === 'HOLD',
  'Unknown continuity is not true');
assert(releaseGate({ ...context, downstreamPass: false }) === 'HOLD',
  'Stale persistence blocks');
assert(releaseGate({ ...context, decisionAt: '2026-12-17T02:24:00Z' }) === 'HOLD',
  'Snapshot exceeds 15 minutes');
assert(releaseGate({ ...context, sourceAsOf: '2026-12-17T02:30:00Z' }) === 'HOLD',
  'Future source time blocks');
console.log('S0', JSON.stringify(totals(S0)));
console.log('S1', JSON.stringify(totals(S1)));
console.log('E104', JSON.stringify(totals(partial)));
console.log('PASS: replay, keys, amounts, personas, unknown and time gates');
```

Kết quả mong đợi:

```text
S0 [["1000/USD",3,"130050"],["1000/VND",3,"120000000"],["2000/EUR",3,"75000"]]
S1 [["1000/USD",4,"130050"],["1000/VND",3,"124000000"],["2000/EUR",3,"85000"]]
E104 [["1000/USD",3,"135050"],["1000/VND",3,"124000000"],["2000/EUR",3,"75000"]]
PASS: replay, keys, amounts, personas, unknown and time gates
```

### 11.2. Đọc đúng giới hạn của oracle

- `replay` cố ý yêu cầu các event mới đi theo thứ tự. Nó không phải thuật toán xử lý event phân tán; nếu đổi thứ tự sẽ từ chối thay vì đoán.
- `seen` thuộc một lần mô phỏng và giúp minh họa replay trùng trong cùng batch thử. Nó không phải durable checkpoint, không có transaction hay cơ chế khôi phục sau process crash.
- Hàm vẫn có thể nhận một dãy tăng nhưng thiếu seq, nên có test “hole”. Cổng `continuityProven` không được tự đặt true từ `lastSeq`.
- So `version` là quy định fixture. Hệ thống thật cần xác định payload nghiệp vụ, delete semantics và bằng chứng phiên bản tương ứng, không bắt buộc có cột cùng tên.
- Hai mảng `observedVN`/`observedEU` được tạo từ hằng số để chạy demo. Khi kiểm thực tế, đầu vào observed phải đến từ đúng persona trên đường tiêu thụ được phép, không phải lọc một kết quả toàn quyền rồi giả làm kiểm phân quyền.
- Mã không chứng minh snapshot isolation, source retention, quyền hoặc runtime của SAP. Nó chỉ giúp kiểm tính nhất quán của số liệu và logic quyết định trong ca giả lập.

## 12. Ma trận kiểm thử phương án, không gây lỗi hệ thống

Các phép thử sau là bàn giấy hoặc trên fixture trong bộ nhớ. Thay cờ/tập dữ liệu giả lập; không tạo sự cố thật để đạt ô kiểm thử.

| ID | Đầu vào giả lập | Kết quả mong đợi | Lý do |
|---|---|---|---|
| T01 | Connection phục hồi nhưng đích S0 | HOLD | Khả dụng không chứng minh dữ liệu S1 |
| T02 | Đích đến E104, runtime Active | HOLD | USD/EUR và khóa chưa khớp |
| T03 | Đích S1, downstream S0 | HOLD | Báo cáo vẫn phục vụ mốc cũ |
| T04 | Đủ S1, mọi gate true, quyết định 02:22 | RELEASE theo ca | Tuổi 14 phút, RTO 21 phút, quyền và dữ liệu đều đạt |
| T05 | Cùng S1 nhưng quyết định 02:24 | HOLD | Tuổi 16 phút vượt 15 phút |
| T06 | Chỉ so tổng USD của S0 và S1 | Phép thử bị coi là không đủ | Tổng bằng nhau nhưng số dòng và payload khác |
| T07 | Chỉ so số dòng EUR của S0 và S1 | Phép thử bị coi là không đủ | C002 và C004 khác nhau |
| T08 | Replay bảy event hai lần theo oracle | Vẫn đúng 10 khóa của S1 | Không biến retry thành giao dịch mới |
| T09 | Bỏ E103 nhưng vẫn có E107 | HOLD | Max seq không chứng minh liên tục |
| T10 | Thêm một khóa trùng vào observed | Từ chối đối chiếu | Không cho Map âm thầm che trùng |
| T11 | P_VN thấy thêm C001 | HOLD | Dữ liệu ngoài company được phép |
| T12 | P_EU thiếu C004 | HOLD | Đúng quyền không có nghĩa đủ dữ liệu |
| T13 | Source_as_of ở tương lai | HOLD | Sai ngữ cảnh đồng hồ không phải freshness tốt |
| T14 | Không có continuity evidence | HOLD | UNKNOWN không phải PASS |
| T15 | Đang có run chưa rõ kết thúc | Không đề nghị chạy song song | Cần xác định trạng thái và chủ hành động |
| T16 | Bản S0 được duyệt fallback lúc 02:15 | Chỉ tham khảo nếu đủ điều kiện | Không nâng thành báo cáo chính |
| T17 | Cùng fallback S0 lúc 02:31 | Không còn được dùng theo ngưỡng ca | Tuổi 31 phút |
| T18 | Chỉ số tổng đúng nhưng model join nhân một dòng và mất dòng khác | HOLD | Tập khóa/payload/cardinality phải được kiểm |

T18 cần kiểm raw rows trước aggregate. Nếu chỉ lưu kết quả đã tổng hợp, không còn đủ bằng chứng để phân biệt thiếu một dòng với nhân một dòng khác. Runbook nên yêu cầu cấp bằng chứng phù hợp dưới quyền người kiểm, không yêu cầu mọi người tải chi tiết.

## 13. Sản phẩm mẫu: hồ sơ quyết định và bàn giao

**Đầu vào của sản phẩm:** hồ sơ `RECOVERY_CASE_010` dùng S0 chín khóa tại `02:00Z`, bảy event E101–E107 và snapshot nguồn độc lập S1 tại `02:08Z` ở mục 7. Phạm vi là client `100`, năm `2026`, hai company `1000/2000`; hợp đồng yêu cầu RTO ≤ 30 phút, khoảng chưa bao phủ tại reference ≤ 5 phút và tuổi snapshot khi duyệt ≤ 15 phút. Không thêm nguồn, event hoặc quyền ngoài dữ kiện này.

**Đường xử lý đầu-cuối:** giữ HOLD khi connection gián đoạn, xác nhận connectivity tại `02:12Z`, không mở khi mới tới E104, đối chiếu C1 với S1 lúc `02:18Z`, kiểm downstream cùng S1 lúc `02:20Z`, rồi kiểm hai persona và tính lại thời gian lúc `02:22Z`. Tám bước mục 9 là runbook tạo ra hồ sơ hoàn chỉnh bên dưới; hồ sơ không phải lệnh thực thi hoặc phê duyệt trên SAP thật.

### 13.1. Manifest giả lập

Đây là cấu trúc hồ sơ học tập, không phải payload API SAP và không dùng để cập nhật trạng thái runtime.

```yaml
case_id: RECOVERY_CASE_010
artifact_path: RF_FIN_ITEMS -> T_FIN_ITEMS -> V_FIN_REPORT -> P_FIN_REPORT
candidate_id: C1
model_contract: MODEL_SYN_V1
scope:
  client: '100'
  fiscal_year: '2026'
  companies: ['1000', '2000']
source_snapshot: S1
source_as_of: '2026-12-17T02:08:00Z'
covered_source_at: '2026-12-17T02:08:00Z'
continuity_evidence: SYN_E101_E107_COMPLETE
impact_at: '2026-12-17T02:01:00Z'
decision_at: '2026-12-17T02:22:00Z'
connection_restored_at: '2026-12-17T02:12:00Z'
row_count: 10
unique_key_count: 10
reconciliation: PASS
runtime_evidence: SINGLE_VERIFIED_RUN_REC_01
downstream_snapshot: S1
gate_results: {G1: PASS, G2: PASS, G3: PASS, G4: PASS, G5: PASS, G6: PASS, G7: PASS, G8: PASS}
totals_amount_minor:
  '1000/VND': 124000000
  '1000/USD': 130050
  '2000/EUR': 85000
personas:
  P_VN: PASS_7_ROWS_COMPANY_1000
  P_EU: PASS_3_ROWS_COMPANY_2000
snapshot_age_minutes: 14
product_rto_minutes: 21
uncovered_interval_at_reference_minutes: 0
release_decision: APPROVED_FOR_THIS_CASE
approvals: [FIN_OWNER_SYN, RELEASE_OWNER_SYN]
```

`continuity_evidence` là mã hồ sơ giả lập, không là bằng chứng thật nếu chỉ tự gõ vào YAML. Trong vận hành, phải truy được bằng chứng và người xác nhận có thẩm quyền. Không nhúng secret, cookie hoặc bản ghi cá nhân vào manifest. Quyết định duyệt phải gắn với ứng viên và snapshot cụ thể; ứng viên thay đổi thì cần kiểm lại điều kiện liên quan.

### 13.2. Mẫu ghi khi chưa đạt

```text
Trạng thái: HOLD — chưa đủ điều kiện sử dụng báo cáo như dữ liệu hiện hành.
Đã xác nhận: kết nối phục hồi 02:12Z; đích hiện mới chứng minh đến E104.
Còn thiếu: E105–E107; EUR chưa xử lý thay C002 bằng C004; USD thiếu B004.
Phạm vi ảnh hưởng: R_FIN_MONITOR, company 1000/2000 của ca.
Không thay đổi: quyền người dùng và cơ chế cập nhật đã được phê duyệt.
Bước tiếp: chủ vận hành xác nhận tiến độ; kiểm lại ứng viên và downstream.
```

Mẫu trên phân biệt sự thật đã xác nhận với việc còn chờ. Không hứa “sẽ xong trong vài phút” khi không có dự báo đáng tin. Nếu RTO có nguy cơ vượt, báo đúng rủi ro và phương án duyệt fallback/giữ chặn; không mở cổng sớm để làm đẹp chỉ số.

### 13.3. Phân công theo quyết định

| Vai trò giả lập | Chịu trách nhiệm | Không thay thế cho |
|---|---|---|
| Điều phối incident | Mốc thời gian, phạm vi, hành động đang chờ, giao tiếp đã duyệt | Chủ bí mật hoặc người cấp quyền |
| Quản trị connectivity | Chứng cứ lớp kết nối, xử lý trong thẩm quyền | Nghiệm thu số liệu tài chính |
| Chủ vận hành tích hợp | Runtime, load type, tiến độ, đề nghị phục hồi và tác động tải | Phê duyệt chốt số |
| Chủ nguồn | Xác nhận semantics thay đổi và phạm vi snapshot | Quyền của người tiêu thụ báo cáo |
| Người kiểm dữ liệu | Khóa, payload, currency, delete, cardinality | Xác nhận hạ tầng chỉ từ dữ liệu mẫu |
| Chủ bảo mật/quyền | Phạm vi identity và đường tiêu thụ | Cấp tạm quyền rộng cho nhanh |
| Chủ dữ liệu/người duyệt phát hành | Mục đích sử dụng, ngoại lệ, quyết định mở cổng | Tự sửa trạng thái kỹ thuật không có bằng chứng |

### 13.4. Ba quyết định thiết kế và nhánh ngoại lệ

1. **Khóa một ứng viên, một snapshot và một phiên bản mô hình.** `C1`, `S1` và `MODEL_SYN_V1` cùng xuất hiện trong hồ sơ để kết quả đối chiếu, persistence và quyết định duyệt không thuộc các lần chạy khác nhau. Nguồn tiếp tục thay đổi không làm reference `02:08Z` tự trượt theo đồng hồ.
2. **Kiểm khóa và payload trước khi dựa vào tổng.** Manifest ghi 10 dòng và 10 khóa độc nhất, cùng ba tổng theo company/currency; bằng chứng chi tiết ở mục 7 và oracle ở mục 11 chứng minh cả insert/update/delete. Thiết kế này bắt được USD tổng không đổi và EUR số dòng không đổi nhưng sai chứng từ; không cộng lẫn currency để tạo một tổng giả.
3. **Tách runtime, downstream, persona và quyền duyệt thành các cổng độc lập.** Một run đã xác minh không tự cấp PASS cho báo cáo; `downstream_snapshot`, hai kết quả persona và G1–G8 phải cùng đạt. Vì vậy, connection xanh hoặc tài khoản kỹ thuật đọc đúng không thể thay quyền của người tiêu thụ.

**Ngoại lệ có đầu ra xác định:** nếu chỉ đổi thời điểm quyết định thành `02:24Z` trong khi vẫn dùng S1, giữ nguyên `source_as_of=02:08Z` và mọi bằng chứng khác. RTO trở thành 23 phút, khoảng chưa bao phủ tại reference vẫn là 0 khi có chứng cứ liên tục, nhưng tuổi snapshot thành 16 phút; G7 FAIL và `release_decision=HOLD`. Không tái dùng quyết định APPROVED lúc `02:22Z`. Muốn xem xét ứng viên mới phải có mốc nguồn, đối chiếu, downstream và phê duyệt tương ứng; không sửa nhãn của S1 cho mới hơn.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Mở báo cáo ngay khi connection xanh hoặc flow Active | Chỉ xác nhận một lớp; đích có thể còn E104 và persistence còn S0 | Giữ HOLD cho tới khi đúng ứng viên đạt G1–G8; ghi riêng connectivity, mốc bao phủ và snapshot đang phục vụ |
| Chỉ so tổng USD hoặc số dòng EUR rồi kết luận dữ liệu đúng | Hai thay đổi bù tiền hoặc thay khóa có thể che sai lệch; USD vẫn 130050 và EUR vẫn ba dòng | So tập khóa đầy đủ, payload, delete và số dòng trước aggregate; tách từng company/currency |
| Ghi RPO bằng 0 vì đã thấy seq 107 | Max seq che event bị thiếu như E103, nên chưa chứng minh bao phủ liên tục | Kiểm bằng chứng khoảng liên tục và S1 độc lập; thiếu A004 thì ghi chưa chứng minh được RPO và giữ HOLD, không sửa watermark |
| Retry chồng run hoặc dùng Stop/Clean Up như reconnect vô hại | Chưa biết hành động trước đã kết thúc; tùy chọn có thể xóa runtime state hoặc tác động dữ liệu đích | Xác định run, load type và tác động trước; người được ủy quyền chọn nhánh theo tài liệu, không tạo run thứ hai khi trạng thái còn UNKNOWN |
| Cho rằng retry task chain sẽ nạp lại toàn chuỗi | Chặng thành công có thể bị bỏ qua, khiến persistence vẫn dùng bảng S0 | Ghi tác vụ nào thực sự chạy lại, snapshot từng chặng và kết quả tiêu thụ; không coi retry là transaction replay toàn bộ |
| Lọc bỏ company 2000 khỏi observed của P_VN để phép thử xanh | Làm sạch observed che lỗi rò phạm vi của đường cung cấp | So đầu ra nguyên trạng dưới đúng persona với expected đã duyệt; bất kỳ dòng ngoài quyền đều làm kiểm thất bại và cần xử lý đúng chủ trách nhiệm |
| Đổi source_as_of thành giờ refresh/giờ duyệt hoặc giữ kết quả tuổi cũ | Bản S1 không trẻ hơn; quyết định lúc 02:24 có thể vượt freshness dù vẫn đạt RTO | Tính lại tuổi tại thời điểm quyết định từ mốc nguồn có chứng cứ; nếu 16 > 15 phút thì HOLD, fallback chỉ theo mục đích và tuổi đã duyệt |

## Bài thực hành

Bảy bài độc lập dưới đây đi từ đọc bằng chứng và đối chiếu đến thời gian, ngoại lệ và thiết kế runbook. Chỉ lập luận trên fixture/hồ sơ giả lập; không thay đổi SAP hoặc gửi dữ liệu cho người khác.

### Bài 1 — Đích đã đọc được nhưng chỉ đến E104

Tại `02:15Z`, connection hợp lệ, flow đang Active và đích có đúng số liệu mục 7.6. Người dùng đề nghị mở báo cáo vì VND đã khớp. Hãy viết kết luận hai câu và nêu hai bằng chứng còn thiếu.

### Bài 2 — Tổng USD không đổi

Một phép kiểm chỉ nhận `SUM(amount_minor)` theo currency và kết luận S0 bằng S1 ở USD nên USD không chịu tác động. Dùng hai khóa cụ thể để phản bác. Nêu phép kiểm tối thiểu cần bổ sung.

### Bài 3 — Chọn hành động cho task chain

Một chain giả lập gồm nạp bảng, persistence, kiểm báo cáo. Nạp bảng thành công với S0, persistence thất bại. Sau đó nguồn đã có S1. Có được ghi “retry chain sẽ làm tất cả dữ liệu thành S1” không? Viết điều kiện cần kiểm trước khi nghiệm thu.

### Bài 4 — RTO, RPO và tuổi snapshot

C1 bao phủ S1 tại nguồn `02:08Z`; tác động bắt đầu `02:01Z`. Tất cả cổng khác đạt, nhưng người duyệt chỉ có thể quyết định lúc `02:24Z`. Tính RTO, tuổi snapshot và khoảng chưa bao phủ so với reference `02:08Z`. Có được mở theo hợp đồng ca không?

### Bài 5 — Rò phạm vi trong fallback

Bản S0 đã được duyệt cho `P_VN`, nhưng một file xuất ra chứa cả chín dòng của S0 được đề nghị gửi tạm. Tổng VND/USD đúng và tuổi bản là 15 phút. Hãy chỉ ra điều kiện không đạt và một cách xử lý không mở rộng quyền.

### Bài 6 — Checkpoint lớn nhất che lỗ hổng

Ứng viên có các event 101, 102, 104, 105, 106, 107 nhưng thiếu 103. Một người đặt watermark 107 và báo RPO bằng 0. Tìm khóa bị thiếu, số dòng ứng viên, nhóm tiền bị lệch và quyết định của cổng.

### Bài 7 — Lập mini-runbook cho nhánh federation

Chỉ dùng nhánh giả lập `RT_FIN_REMOTE`, không nhập số liệu với nhánh replication. Hãy liệt kê bốn điều cần có trước khi tuyên bố truy vấn đã phục hồi. Không đề xuất tạo replica mới hoặc thay credential như thao tác mặc định.

<details>
<summary>Đáp án gợi ý cho 7 bài thực hành</summary>

### Đáp án 1

Giữ HOLD: connection phục hồi và Active không chứng minh bao phủ S1. VND khớp không cho phép mở cả sản phẩm đang có USD/EUR sai. Cần bằng chứng liên tục đến E107 và đối chiếu đầy đủ 10 khóa/payload; sau đó vẫn cần kiểm downstream, hai persona, độ mới và phê duyệt. EUR còn C002, thiếu C004; USD thiếu B004.

### Đáp án 2

B001 tăng từ `120050` lên `125050`, còn B004 mới có `-5000`; hai biến động bù nhau nên USD vẫn `130050`. Số dòng USD tăng 3 lên 4. Bổ sung so tập khóa đầy đủ, payload theo khóa và số dòng; không chỉ bổ sung một tổng khác rồi bỏ kiểm chi tiết.

### Đáp án 3

Không. Retry có thể chỉ chạy từ tác vụ lỗi, không tải lại chặng đã thành công. Cần xác nhận bảng mà persistence thực sự đọc thuộc snapshot nào, mốc nguồn bao phủ, phiên bản mô hình, kết quả persistence và kết quả dưới từng persona. Nếu bảng vẫn S0 thì persistence chạy thành công cũng chưa tạo S1. Không coi task chain là transaction tự rollback/replay tất cả.

### Đáp án 4

RTO là 23 phút, còn trong mục tiêu 30 phút. Tuổi snapshot là 16 phút, vượt ngưỡng 15 phút. Khoảng chưa bao phủ so với reference `02:08Z` là 0 nếu có chứng cứ liên tục, nhưng không có nghĩa bao phủ tới `02:24Z`. Cổng vẫn HOLD vì độ mới không đạt. Không sửa `source_as_of` thành giờ chạy hoặc giờ duyệt.

### Đáp án 5

`P_VN` không được nhận dòng company `2000`; file chín dòng có ba dòng ngoài phạm vi. Tuổi và số tiền đúng không bù được lỗi audience. Giữ chặn việc gửi file đó; chỉ xem xét đường fallback đã được duyệt, áp dụng đúng quyền và nhãn cũ. Không lọc observed trong phép kiểm để che việc đường cung cấp đang rò quyền.

### Đáp án 6

Thiếu A004 company `1000`, amount `-3000000 VND`. Ứng viên còn 9 dòng thay vì 10. VND thành `127000000`, lớn hơn S1 `3000000`; USD/EUR có thể đúng. Max seq 107 không chứng minh không có khoảng thiếu, nên RPO chưa được chứng minh và cổng HOLD. Không sửa watermark thủ công để hợp thức hóa.

### Đáp án 7

Cần đúng object/phạm vi và persona; bằng chứng lớp kết nối được chủ trách nhiệm xác nhận; truy vấn tiêu thụ được phép chạy đúng với ngữ cảnh dữ liệu đã thống nhất; đối chiếu đầu ra và quyền trên đường tiêu thụ. Không dùng cache cũ hoặc query của object khác để thay chứng cứ. Nhánh federation không tự có bản sao offline và không tự được phép đổi sang replication để “chữa” sự cố.

</details>

## Câu hỏi tự kiểm tra

1. Connection xanh có chứng minh dữ liệu mới không?
2. RTO bắt đầu khi nhận cảnh báo hay khi tác động bắt đầu?
3. Có thể cộng 124000000 VND với 130050 minor USD không?
4. Vì sao số dòng bằng nhau chưa đủ?
5. Trạng thái UNKNOWN có được xem là PASS khi sắp hết RTO?
6. Một tài khoản kỹ thuật đọc đúng toàn bộ dữ liệu có chứng minh DAC của P_VN đúng không?
7. Khi bảng đích đúng nhưng persistence cũ, nên mặc định tải lại toàn nguồn không?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Không; phải kiểm tiến độ, snapshot và toàn đường phục vụ.
2. Theo hợp đồng ca này, từ mốc tác động `02:01Z`; cảnh báo `02:03Z` không làm mất hai phút ảnh hưởng.
3. Không; khác currency và scale, không có hợp đồng quy đổi.
4. Một khóa có thể bị thay bằng khóa khác; EUR S0/S1 là ví dụ.
5. Không; phải giữ chặn hoặc xin ngoại lệ đúng quy trình, không che thiếu chứng cứ.
6. Không; phải kiểm đúng persona và đường tiêu thụ.
7. Không; xác định chặng downstream và dùng phương án phù hợp đã duyệt.

</details>

## Checklist nghiệm thu

- [ ] Sơ đồ artifact và phạm vi source/target được ghi rõ; không đồng nhất federation với replication.
- [ ] Các trạng thái runtime được tách khỏi trạng thái chấp nhận sản phẩm dữ liệu.
- [ ] Có snapshot cuối biết là đúng, source reference, source_as_of và mốc bao phủ có chứng cứ.
- [ ] RTO/RPO/freshness có định nghĩa và người duyệt; không gắn thành bảo đảm mặc định của SAP.
- [ ] Có nhánh cho lỗi tạm thời, lỗi lâu dài, cấu hình/schema, quyền và downstream.
- [ ] Mọi đề nghị retry/resume/restart biết cơ chế và load type, không tạo run chồng hoặc xóa state mù.
- [ ] Kiểm insert/update/delete, lặp event, lỗ hổng tiến độ, khóa trùng và payload.
- [ ] Số tiền được đối chiếu từng company/currency bằng đơn vị rõ ràng, không làm tròn hoặc quy đổi ngầm.
- [ ] Hai persona có expected riêng và observed không bị làm sạch để giấu dòng ngoài quyền.
- [ ] Persistence, bộ lọc, model version và cardinality của đường tiêu thụ đã được kiểm.
- [ ] Fallback có nguồn gốc, tuổi, audience, mục đích và phê duyệt; thiếu điều kiện thì fail-closed.
- [ ] Bằng chứng không chứa secret; danh sách khóa/chi tiết chỉ đến người được phép.
- [ ] Quyết định mở cổng gắn đúng ứng viên, snapshot, thời điểm và người duyệt; có tiêu chí kiểm sau phục hồi.

## Ghi nhớ

**Kết luận:** kết nối hồi phục chỉ mở đầu giai đoạn kiểm chứng. Phương án tốt phải chứng minh dữ liệu đã bắt kịp tới mốc nguồn xác định, không thiếu/trùng/sai tiền, không phục vụ nhầm snapshot và không nới quyền. Khi chưa chứng minh được, giữ cổng đóng hoặc dùng fallback đúng phê duyệt; không biến trạng thái kỹ thuật xanh thành lời bảo đảm số liệu.

## Tài liệu tham khảo

Các liên kết dưới đây là tài liệu sản phẩm trong kho `SAP-docs/sap-datasphere` của SAP. Giao diện, tùy chọn và hỗ trợ nguồn/đích có thể thay đổi theo phiên bản; khi vận hành cần đối chiếu tài liệu hiện hành cho đúng tenant và connector. Các ngưỡng, fixture, persona, máy trạng thái, manifest và chính sách cổng trong bài là thiết kế học tập nguyên bản, không phải hành vi được SAP bảo đảm.

1. [Replicate Remote Table Data](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/replicate-remote-table-data-7e258a7.md): phân biệt cơ chế đọc và sao chép remote table.
2. [Remote Tables: Remote Only vs Remote and Replication](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/remote-tables-in-data-access-remote-only-vs-data-access-remote-and-replication-9b9db14.md): tránh suy diễn phạm vi của lựa chọn Remote Only.
3. [Managing and Monitoring Data Integration](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/managing-and-monitoring-data-integration-4cbf7c7.md): chọn monitor theo artifact.
4. [Privileges and Permissions](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Administering/Managing-Users-and-Roles/privileges-and-permissions-d7350c6.md): phân biệt quyền theo nhiệm vụ.
5. [Creating a Replication Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/creating-a-replication-flow-25e2bd7.md): ngữ cảnh replication flow và phục hồi gián đoạn tạm thời.
6. [Working With Existing Replication Flow Runs](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/working-with-existing-replication-flow-runs-da62e1e.md): ngữ nghĩa pause/resume và stop theo tùy chọn.
7. [Configure the Run Settings of a Replication Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/configure-the-run-settings-of-a-replication-flow-3f5ba0c.md): xem tác động cấu hình trước hành động phục hồi.
8. [Monitoring Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-flows-b661ea0.md): giải thích trạng thái và chi tiết run.
9. [Monitoring Task Chains](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-task-chains-4142201.md): hiểu phạm vi retry của chuỗi.
10. [Securing Data with Data Access Controls](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Access-Control/securing-data-with-data-access-controls-a032e51.md): kiểm ranh giới quyền trên đường tiêu thụ.
11. [Persisting and Monitoring Views](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/persisting-and-monitoring-views-9af04c9.md): kiểm persistence như một chặng độc lập.

