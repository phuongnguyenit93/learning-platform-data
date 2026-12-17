# Thứ tự phụ thuộc, thời lượng, mốc kiểm tra và cửa sổ dừng hệ thống

## 1. Mục tiêu của kế hoạch cutover

Cutover là quá trình chuyển hoạt động từ hệ thống hoặc cách vận hành hiện tại sang giải pháp ERP đích tại thời điểm đã được phê duyệt. Kế hoạch cutover biến quyết định chuyển đổi thành một chuỗi công việc có thứ tự, thời lượng, người chịu trách nhiệm, điều kiện bắt đầu, bằng chứng hoàn thành và phương án xử lý khi không đạt.

Cutover không chỉ là nạp dữ liệu hoặc đổi địa chỉ truy cập. Một lần chuyển đổi chỉ thành công khi dữ liệu được chuyển đúng, các giao diện và tác vụ nền hoạt động, người dùng đúng quyền có thể xử lý giao dịch, chủ nghiệp vụ xác nhận số liệu và hệ thống được đưa trở lại phục vụ trong cửa sổ thời gian đã cam kết.

Trong dịch vụ **ERP_IMPLEMENTATION**, kế hoạch cutover nối các hoạt động migration, kiểm thử, đối soát, quản trị thay đổi, vận hành và quyết định go-live. Bài này tập trung vào bốn câu hỏi: công việc nào phải làm trước, mỗi công việc mất bao lâu, mốc nào cần kiểm tra/ra quyết định và hệ thống phải dừng trong khoảng thời gian nào.

### Kết quả học tập

Sau bài này, người học có thể:

1. Xây dựng danh sách công việc cutover từ phạm vi và phụ thuộc kỹ thuật/nghiệp vụ.
2. Xác định thứ tự nạp dữ liệu và thứ tự khởi động dịch vụ.
3. Ước lượng thời lượng, nguồn lực, thời gian dự phòng và đường găng.
4. Tính cửa sổ dừng hệ thống và mốc quyết định quay lui.
5. Thiết kế checkpoint, entry/exit gate và tiêu chí Go/No-Go.
6. Tổ chức freeze, snapshot, migration, reconciliation và mở lại giao dịch.
7. Phân biệt quyết định dự án, nhật ký kỹ thuật và xác nhận nghiệp vụ.
8. Lập kế hoạch rollback, truyền thông và theo dõi sau cutover.

## 2. Cutover plan là gì và bao gồm những gì?

Cutover plan là kế hoạch điều phối toàn bộ hoạt động cần thiết để chuyển hệ thống và quy trình sang trạng thái vận hành mới. Kế hoạch phải đủ chi tiết để một người điều phối có thể biết công việc nào đang chạy, ai đang làm, công việc nào được phép bắt đầu tiếp theo và điều kiện nào buộc phải dừng.

### 2.1. Thành phần của một cutover plan

| Thành phần | Nội dung |
| --- | --- |
| Scope | Pháp nhân, site, module, dữ liệu, giao diện và quy trình chuyển đổi |
| Cutover strategy | Cách chuyển đổi, phương án nạp và công cụ được chọn |
| Work package | Nhóm công việc và task cụ thể |
| Dependency | Quan hệ trước/sau và điều kiện phụ thuộc |
| Duration | Thời lượng dự kiến, thời điểm bắt đầu/kết thúc |
| Resource | Người thực hiện, người kiểm tra, người phê duyệt |
| Checkpoint | Mốc kiểm tra và bằng chứng bắt buộc |
| Downtime window | Thời gian dừng giao dịch, giao diện và tác vụ nền |
| Decision gate | Điều kiện tiếp tục, tạm dừng, quay lui hoặc hoãn |
| Rollback/recovery | Cách khôi phục và thời lượng cần thiết |
| Communication | Kênh thông báo, người nhận và nhịp cập nhật |
| Evidence | Run ID, log, snapshot, reconciliation và sign-off |
| Hypercare | Giám sát sau mở hệ thống, backlog và hỗ trợ người dùng |

### 2.2. Cutover plan khác migration plan

Migration plan mô tả cách trích xuất, chuẩn hóa, ánh xạ, nạp và đối soát dữ liệu. Cutover plan rộng hơn: nó bao gồm migration cùng việc dừng hệ thống cũ, khóa giao dịch, triển khai cấu hình, bật tích hợp, kiểm tra quyền, mở hệ thống, truyền thông và khôi phục nếu không đạt.

Một migration job hoàn tất không có nghĩa cutover đã hoàn tất. Ngược lại, một số hoạt động cutover có thể diễn ra mà không cần nạp dữ liệu, ví dụ đổi endpoint, mở role, chuyển DNS hoặc kích hoạt lịch vận hành.

## 3. Nguyên tắc lập kế hoạch

### 3.1. Bắt đầu từ thời điểm cần mở lại hệ thống

Trước tiên xác định thời điểm hệ thống đã xác minh phải trở lại phục vụ. Từ mốc này tính ngược:

- Thời gian cần để kiểm tra nghiệp vụ và ký xác nhận.
- Thời gian đối soát và sửa lỗi cho phép.
- Thời gian nạp dữ liệu và kiểm tra kỹ thuật.
- Thời gian freeze, snapshot và xác nhận nguồn.
- Thời gian quay lui hoặc phục hồi nếu quyết định không tiếp tục.

Không dùng toàn bộ thời gian còn lại cho migration rồi mới tìm chỗ cho kiểm tra và quyết định.

### 3.2. Lập kế hoạch theo phụ thuộc

Không sắp xếp task chỉ theo tên phòng ban hoặc theo người rảnh. Task chỉ được bắt đầu khi đầu vào và điều kiện phụ thuộc đã đạt. Một công việc có thể chạy song song khi không tranh chấp tài nguyên, không đọc dữ liệu đang thay đổi và không phá vỡ thứ tự nghiệp vụ.

### 3.3. Có bằng chứng ở mỗi mốc

Một task chỉ được đánh dấu hoàn thành khi có bằng chứng: mã lượt chạy, log, số lượng bản ghi, tổng giá trị, kết quả đối chiếu, người kiểm tra và thời điểm. Câu trả lời “đã chạy xong” không đủ để mở gate.

### 3.4. Bảo toàn khả năng quay lui

Kế hoạch phải xác định thời điểm cuối cùng có thể bắt đầu rollback mà vẫn kịp phục hồi và xác minh trước hạn. Khi đã vượt qua mốc đó, quyết định tiếp tục có thể khiến doanh nghiệp mất phương án quay lui trong cửa sổ đã cam kết.

### 3.5. Tách các phương án và nhật ký

Nếu dự án có nhiều phương án chuyển đổi, mỗi phương án phải có công cụ, dữ liệu đầu vào, run ID và nhật ký riêng. Không trộn kết quả của hai phương án. Không dùng một công cụ nạp khác để nạp chồng vào hệ thống vừa chuyển đổi nếu thiết kế không cho phép.

## 4. Xác định phạm vi và chiến lược cutover

### 4.1. Chốt phạm vi

Phạm vi cần nêu:

- Công ty/pháp nhân, nhà máy, kho và địa điểm.
- Module và quy trình đưa vào vận hành.
- Master data và quan hệ tham chiếu.
- Số dư đầu kỳ và open items.
- Tồn kho, tài sản và dữ liệu lịch sử.
- Tích hợp, file, API, queue và batch.
- Người dùng, role, approval matrix.
- Báo cáo, dashboard và nguồn dữ liệu.
- Các hệ thống giữ nguyên hoặc tiếp tục chạy song song.

### 4.2. Lựa chọn chiến lược

| Chiến lược | Mô tả | Điểm cần cân nhắc |
| --- | --- | --- |
| Big bang | Chuyển toàn bộ phạm vi trong một cửa sổ | Cần chuẩn bị và kiểm soát phụ thuộc chặt |
| Phased by site | Chuyển từng site/đơn vị theo đợt | Cần quản lý giao dịch liên site và dữ liệu dùng chung |
| Phased by module/process | Chuyển từng nhóm quy trình | Cần kiểm soát giao diện giữa hệ thống cũ và mới |
| Parallel run | Hai hệ thống cùng vận hành trong thời gian giới hạn | Cần xác định system of record và đối soát kép |
| Pilot then rollout | Chuyển một nhóm thí điểm rồi mở rộng | Cần tiêu chí học hỏi và điều kiện nhân rộng |

Không có chiến lược phù hợp cho mọi doanh nghiệp. Quyết định phải dựa trên phạm vi, mức phụ thuộc, khả năng dừng, nguồn lực, chất lượng dữ liệu và rủi ro vận hành.

### 4.3. Chốt hệ thống có thẩm quyền

Tại từng mốc phải biết hệ thống nào là nguồn ghi nhận chính. Trong giai đoạn freeze, có thể ngừng ghi ở hệ thống cũ và chỉ cho phép ghi ở hệ thống đích sau khi được mở. Nếu có giao dịch ngoại tuyến, phải có sổ theo dõi và quy trình nhập bù để tránh bỏ sót hoặc ghi hai lần.

## 5. Xây dựng bản đồ phụ thuộc

Dependency map mô tả quan hệ giữa các task, dữ liệu, hệ thống và quyết định. Đây là cơ sở để xác định thứ tự và đường găng.

### 5.1. Các loại phụ thuộc

- **Technical dependency:** database phải sẵn sàng trước ứng dụng; identity phải hoạt động trước khi người dùng đăng nhập.
- **Data dependency:** mã khách hàng phải được chuẩn hóa trước khi nạp khoản phải thu.
- **Business dependency:** owner phải xác nhận mapping trước khi nạp số dư.
- **Control dependency:** snapshot và backup phải được xác nhận trước khi freeze được coi là an toàn.
- **Resource dependency:** cùng một chuyên gia hoặc môi trường không thể thực hiện hai task đồng thời.
- **External dependency:** ngân hàng, nhà cung cấp, dịch vụ hóa đơn hoặc đối tác phải sẵn sàng.

### 5.2. Sơ đồ chuỗi cutover tham khảo

~~~mermaid
flowchart TD
    A["Approve cutover plan and readiness"] --> B["Freeze transactions and interfaces"]
    B --> C["Capture source snapshot and recovery point"]
    C --> D["Validate mappings and master data"]
    D --> E["Load balances and open items by dependency"]
    E --> F["Technical validation and reconciliation"]
    F --> G{"Critical controls pass?"}
    G -- "No" --> H["Correct within decision window or rollback"]
    G -- "Yes" --> I["Business sign-off"]
    I --> J["Enable interfaces, jobs and user access"]
    J --> K["Open transactions"]
    K --> L["Monitor backlog and hypercare"]
~~~

Sơ đồ là mẫu logic. Thứ tự thực tế phải điều chỉnh theo phương án migration, kiến trúc và quy trình của dự án.

### 5.3. Ví dụ phụ thuộc dữ liệu

| Đối tượng | Phụ thuộc trước khi nạp | Kiểm tra sau nạp |
| --- | --- | --- |
| Business partner | Khóa đích, loại đối tác, company data | Không trùng khóa; quan hệ khách hàng/nhà cung cấp đúng |
| AR open items | BP, company code, currency, payment terms | Đúng đối tác, chứng từ, hạn và số tiền |
| AP open items | BP, vendor data, GL mapping | Đúng vendor, trạng thái thanh toán và số tiền |
| Inventory | Material, plant, storage location, UOM, valuation | Đúng lượng, kho, lô và giá trị |
| Fixed assets | Asset class, GL account, depreciation settings | Đúng nguyên giá, hao mòn và giá trị còn lại |
| Bank balances | Bank account/GL mapping, statement cut-off | Khớp sao kê và số dư nguồn |

Không tải open item khi khóa đối tác hoặc tài khoản đối chiếu chưa sẵn sàng. Nếu phương án yêu cầu thứ tự khác, phải ghi rõ căn cứ và kiểm chứng bằng rehearsal.

## 6. Phân rã công việc thành work package

Một cutover task nên đủ nhỏ để người thực hiện biết đầu vào, hành động, kết quả và điều kiện hoàn tất.

### 6.1. Nhóm work package

1. Governance và readiness.
2. Communication và business freeze.
3. Technical freeze, dừng interface và batch.
4. Source snapshot, backup và recovery verification.
5. Data preparation, key normalization và mapping.
6. Master data load.
7. Opening balances và open items load.
8. Technical validation và reconciliation.
9. Security, roles và approval validation.
10. Integration, scheduler và reporting activation.
11. Business smoke test và sign-off.
12. Open for business, backlog processing và hypercare.
13. Rollback/recovery nếu gate không đạt.

### 6.2. Cấu trúc task

| Trường | Nội dung |
| --- | --- |
| Task ID | Mã duy nhất |
| Work package | Nhóm công việc |
| Task description | Hành động cụ thể |
| Predecessor | Task phải hoàn thành trước |
| Input | File, snapshot, mapping, approval hoặc trạng thái |
| Owner | Người chịu trách nhiệm thực hiện |
| Checker/approver | Người kiểm tra/phê duyệt |
| Duration | Thời lượng ước lượng |
| Start/finish | Mốc dự kiến |
| Resource | Nhân sự, hệ thống và công cụ |
| Checkpoint | Bằng chứng và điều kiện đạt |
| Failure action | Retry, hold, fix, rollback hoặc escalate |

### 6.3. Tránh task quá lớn

“Migration complete” không phải một task đủ chi tiết. Nên tách thành chuẩn hóa khóa, kiểm tra mapping, nạp master, nạp open items, kiểm tra số lượng, đối soát giá trị và xác nhận owner. Khi một bước lỗi, việc phân rã giúp xác định chính xác điểm cần dừng hoặc chạy lại.

## 7. Xác định thứ tự phụ thuộc và task song song

### 7.1. Quy tắc sắp thứ tự

- Dữ liệu tham chiếu phải sẵn sàng trước dữ liệu phụ thuộc.
- Nguồn phải được khóa hoặc snapshot trước khi trích xuất cuối.
- Mapping phải được phê duyệt trước khi nạp dữ liệu.
- Nạp dữ liệu phải hoàn tất trước reconciliation.
- Reconciliation trọng yếu phải đạt trước business sign-off.
- Role và tích hợp phải được xác nhận trước khi mở giao dịch.
- Chỉ mở giao dịch khi owner và ban chỉ đạo cho phép.

### 7.2. Task có thể chạy song song

Một số hoạt động có thể song song nếu không dùng chung tài nguyên hoặc làm thay đổi dữ liệu đầu vào:

- Chuẩn bị tài liệu truyền thông và lịch hỗ trợ.
- Kiểm tra role matrix trong khi nhóm khác xác minh mapping.
- Chuẩn bị runbook và contact tree.
- Đối chiếu độc lập các nhóm dữ liệu không phụ thuộc nhau.
- Kiểm tra dashboard tĩnh khi nguồn giao dịch đã được đóng băng.

Trước khi song song hóa, phải xác nhận không có xung đột dữ liệu, môi trường, quyền hoặc chuyên gia.

### 7.3. Đường găng

Đường găng là chuỗi task quyết định thời điểm hoàn thành sớm nhất. Chậm một task trên đường găng sẽ làm trễ mốc cuối nếu không có biện pháp rút ngắn hợp lệ.

Không phải task dài nhất luôn nằm trên đường găng. Task 10 phút có thể nằm trên đường găng nếu nó chặn một chuỗi công việc khác.

## 8. Ước lượng thời lượng và nguồn lực

### 8.1. Cơ sở ước lượng

Ước lượng dựa trên:

- Kết quả rehearsal cùng quy mô và cùng công cụ.
- Số lượng bản ghi, kích thước dữ liệu và tốc độ xử lý đo được.
- Thời gian kiểm tra trước/sau.
- Khả năng xử lý lỗi và retry.
- Số người thực hiện và khả năng làm song song.
- Thời gian chờ phê duyệt hoặc hệ thống bên ngoài.
- Thời lượng dự phòng được phê duyệt.

Không lấy thời gian chạy migration thuần làm toàn bộ thời lượng task. Phải tính chuẩn bị, xác nhận đầu vào, kiểm tra đầu ra, xử lý ngoại lệ và ghi bằng chứng.

### 8.2. Tách thời lượng theo cấu phần

\[
\text{Task Duration} =
\text{Preparation} +
\text{Execution} +
\text{Validation} +
\text{Evidence/Approval}
\]

Ví dụ một lần nạp dữ liệu có thể chạy 20 phút, nhưng cần thêm thời gian kiểm tra control total và phê duyệt. Kế hoạch chỉ ghi 20 phút sẽ đánh giá thấp cửa sổ cutover.

### 8.3. Ước lượng theo dữ liệu rehearsal

Nếu một lần rehearsal nạp 100.000 dòng mất 25 phút trong điều kiện ổn định, không nên tuyến tính hóa máy móc cho mọi khối lượng. Cần kiểm tra index, network, số lượng quan hệ, batch size, validation và tải đồng thời. Dùng khoảng ước lượng và ghi giả định.

### 8.4. Ghi độ tin cậy

| Mức | Cơ sở |
| --- | --- |
| High | Đã diễn tập nhiều lần với dữ liệu và môi trường tương đương |
| Medium | Có một lần đo gần tương đương, còn phụ thuộc nhỏ |
| Low | Ước lượng chuyên gia hoặc thay đổi lớn chưa rehearsal |

Task độ tin cậy thấp trên đường găng cần thêm thời gian dự phòng hoặc rehearsal bổ sung.

## 9. Tính cửa sổ dừng hệ thống

Downtime window là khoảng thời gian hệ thống hoặc quy trình không thể xử lý giao dịch bình thường. Cần phân biệt thời gian freeze, thời gian migration, thời gian kiểm tra và thời gian phục hồi.

### 9.1. Các mốc thời gian

- **Freeze start:** bắt đầu ngừng thay đổi/giao dịch ở nguồn.
- **Last transaction time:** thời điểm giao dịch cuối được chấp nhận.
- **Snapshot time:** thời điểm chụp dữ liệu nguồn.
- **Migration start/end:** bắt đầu và kết thúc nạp dữ liệu.
- **Validation complete:** hoàn tất đối soát và kiểm tra.
- **Business sign-off:** chủ nghiệp vụ ký xác nhận.
- **Open time:** cho phép giao dịch mới.
- **Normalized time:** backlog và dịch vụ trở lại mức vận hành bình thường.

### 9.2. Công thức lập cửa sổ

\[
\text{Downtime} =
\text{Open for business time} -
\text{Freeze start}
\]

Thời gian cần dành cho cutover:

\[
\text{Cutover Window} =
\text{Freeze} +
\text{Snapshot} +
\text{Migration} +
\text{Validation} +
\text{Decision} +
\text{Reopen}
\]

Các công việc song song không được cộng hai lần, nhưng chỉ được coi là song song nếu có thể thực hiện an toàn và không chặn nhau.

### 9.3. Phân biệt downtime và service restoration

Hệ thống có thể mở đăng nhập nhưng chưa cho ghi giao dịch; có thể cho giao dịch nhưng interface chưa hoạt động; hoặc ứng dụng đã mở nhưng backlog còn lớn. Kế hoạch cần công bố rõ mức dịch vụ tại từng mốc thay vì chỉ dùng một trạng thái “up”.

## 10. Freeze, snapshot và kiểm soát giao dịch cuối

### 10.1. Chuẩn bị freeze

- Thông báo người dùng và đối tác theo lịch.
- Xác định giao dịch nào phải hoàn tất trước freeze.
- Xác định giao dịch nào được giữ lại hoặc hủy.
- Dừng hoặc khóa scheduler, interface và batch theo thứ tự.
- Chốt giao dịch đang xử lý và hàng đợi.
- Xác định quy trình cho giao dịch ngoại tuyến.
- Ghi nhận người có quyền cho phép ngoại lệ.

### 10.2. Snapshot nguồn

Snapshot cần có:

- Thời điểm và timezone.
- Source system/environment.
- Run ID hoặc snapshot ID.
- Control totals theo nhóm dữ liệu.
- Số lượng bản ghi và khóa duy nhất.
- Tổng giá trị theo currency/pháp nhân.
- Trạng thái interface, batch và giao dịch đang chờ.
- Người tạo, người kiểm tra và vị trí lưu.

### 10.3. Xác nhận khả năng phục hồi

Trước khi nạp cuối, xác nhận backup/recovery point có thể sử dụng theo kế hoạch. Có bản backup nhưng chưa kiểm tra khả năng phục hồi không đủ để coi rollback đã sẵn sàng.

### 10.4. Giao dịch sau cut-off

Giao dịch phát sinh sau thời điểm snapshot phải được ghi vào sổ theo dõi riêng hoặc hệ thống được chỉ định. Khi mở lại, phải kiểm tra giao dịch đã được đồng bộ tự động hay chưa trước khi nhập bù. Không cộng giao dịch sau cut-off vào ảnh số dư chốt trước đó.

## 11. Thiết kế các checkpoint và decision gate

Checkpoint là mốc xác minh một phần công việc. Decision gate là mốc có thẩm quyền quyết định tiếp tục, dừng, quay lui hoặc hoãn.

### 11.1. Checkpoint tối thiểu

| Gate | Nội dung kiểm tra | Bằng chứng |
| --- | --- | --- |
| G0 – Readiness | Scope, owner, plan, environment, rehearsal và resource | Readiness sign-off |
| G1 – Freeze | Giao dịch và interface đã dừng đúng phạm vi | Freeze log, last transaction |
| G2 – Snapshot | Snapshot và recovery point hợp lệ | Snapshot ID, control totals |
| G3 – Load | Master, balances và open items hoàn tất | Run ID, load log, row counts |
| G4 – Reconciliation | Khóa, lượng, tiền và quan hệ chứng từ khớp | Variance report |
| G5 – Business validation | Owner xác nhận dữ liệu và quy trình | Business sign-off |
| G6 – Technical readiness | Role, interface, job, report và monitoring đạt | Smoke test/technical checklist |
| G7 – Go/No-Go | Đủ điều kiện mở giao dịch | Decision record |
| G8 – Hypercare | Backlog, issue và dịch vụ được theo dõi | Hypercare dashboard |

### 11.2. Mỗi gate cần có người quyết định

Không để người chạy migration tự quyết định rằng số liệu đã đúng. Người thực hiện cung cấp bằng chứng; người kiểm tra xác nhận kỹ thuật/đối soát; chủ nghiệp vụ xác nhận số liệu; ban chỉ đạo hoặc người được ủy quyền đưa ra quyết định cuối theo governance.

### 11.3. Tiêu chí dừng

Phải dừng hoặc chuyển sang nhánh xử lý khi:

- Snapshot không xác định hoặc không thể khôi phục.
- Mapping trọng yếu chưa được duyệt.
- Có khóa đích bị trùng hoặc bị hoán đổi.
- Số dư, số lượng hoặc giá trị lệch ngoài tolerance.
- Open item gắn sai đối tác hoặc sai hạn.
- Tài khoản đối chiếu bị ghi trùng.
- Không đủ thời gian để hoàn tất xác minh và giữ cửa sổ rollback.
- Người có thẩm quyền không ký số liệu.

## 12. Rollback, restore và quyết định hoãn

Rollback là chuyển về trạng thái trước cutover theo kế hoạch. Restore là khôi phục dữ liệu/hệ thống từ recovery point. Hoãn go-live là quyết định chưa mở hệ thống đích cho giao dịch thật. Ba khái niệm có liên quan nhưng không đồng nghĩa.

### 12.1. Khi nào phải quay lui?

- Dữ liệu trọng yếu không khớp và không thể sửa an toàn trong cửa sổ.
- Không xác định được trạng thái giao dịch.
- Không thể bảo đảm quyền, tích hợp hoặc quy trình trọng yếu.
- Recovery path còn đủ thời gian và được phê duyệt.
- Business owner không chấp nhận số liệu.

### 12.2. Thời lượng rollback

Tính đủ:

1. Thời gian khôi phục hệ thống/dữ liệu nguồn.
2. Thời gian xác minh dữ liệu và khả năng đăng nhập/giao dịch.
3. Thời gian dự phòng cho sai lệch phát sinh.

\[
\text{Rollback Duration} =
\text{Restore} +
\text{Validation} +
\text{Buffer}
\]

### 12.3. Mốc quyết định cuối

Nếu hạn hệ thống phải phục vụ là \(T_d\), thời lượng rollback là \(T_r\), mốc cuối để bắt đầu quay lui là:

\[
T_{\text{rollback decision}} = T_d - T_r
\]

Mọi quyết định tiếp tục sau mốc này phải được đánh giá rất cẩn trọng vì có thể không còn đủ thời gian khôi phục trước deadline. Không chờ migration chạy hết rồi mới xem còn thời gian rollback hay không.

### 12.4. Không rollback mù

Trước khi quay lui, xác định giao dịch nào đã phát sinh trên hệ thống đích, giao dịch nào ở nguồn, giao dịch ngoại tuyến và message đang chờ. Phải có kế hoạch bảo toàn và nhập lại các giao dịch hợp lệ. Nếu không, rollback có thể tạo mất dữ liệu hoặc ghi trùng khi hệ thống cũ mở lại.

## 13. Cutover runbook và điều phối tại thời điểm chuyển đổi

### 13.1. Runbook

Runbook phải trình bày theo thứ tự thời gian và dùng mã task nhất quán với cutover plan. Mỗi dòng nên có:

- Task ID và thời gian bắt đầu dự kiến.
- Người thực hiện và người kiểm tra.
- Điều kiện trước.
- Lệnh/thao tác hoặc hướng dẫn tham chiếu đã phê duyệt.
- Kết quả mong đợi.
- Bằng chứng cần lưu.
- Điều kiện chuyển task tiếp theo.
- Hành động khi thất bại.

### 13.2. Cutover command center

Trong cửa sổ cutover, cần một điểm điều phối thống nhất để:

- Theo dõi timeline và trạng thái task.
- Ghi quyết định và người phê duyệt.
- Điều phối nhóm kỹ thuật và nghiệp vụ.
- Theo dõi thời gian dự phòng và mốc rollback.
- Cập nhật trạng thái cho người dùng và lãnh đạo.
- Ngăn các nhóm tự ý chạy lại task hoặc thay đổi phạm vi.

### 13.3. Nhật ký cutover

Nhật ký cần ghi thời gian thực tế, task, người thực hiện, run ID, kết quả, ngoại lệ và quyết định. Không sửa đè log gốc để làm đẹp timeline; bổ sung ghi chú điều chỉnh có người xác nhận.

## 14. Thời lượng, buffer và đường găng

### 14.1. Không dùng buffer chung chung

Buffer nên gắn với rủi ro cụ thể:

- Data load có độ biến động cao.
- Đối soát cần người nghiệp vụ xác nhận.
- Chờ hệ thống bên ngoài.
- Thời gian khởi động và health check.
- Thời gian nhập bù hoặc drain backlog.
- Rollback/restore và xác minh.

### 14.2. Phân biệt buffer và thời gian dự phòng rollback

Buffer trong task giúp hấp thụ biến động thời lượng. Thời gian rollback là khoảng bắt buộc phải được giữ để còn lựa chọn phục hồi. Không dùng buffer chung để chiếm mất khoảng rollback đã cam kết.

### 14.3. Theo dõi sai lệch thời gian

Tại mỗi checkpoint, so sánh:

- Planned start/finish.
- Actual start/finish.
- Variance.
- Tác động tới task kế tiếp.
- Thời gian còn lại đến deadline.
- Thời gian còn lại cho rollback.

Nếu task đường găng chậm, phải cập nhật forecast và quyết định ngay; không tiếp tục dùng timeline ban đầu khi dữ kiện đã thay đổi.

## 15. Quản lý dữ liệu và đối soát trong cutover

### 15.1. Các cấp đối soát

- **Record count:** số dòng nguồn/đích theo object và trạng thái.
- **Key reconciliation:** mỗi khóa nguồn ánh xạ đúng một khóa đích.
- **Quantity reconciliation:** số lượng theo UOM, kho, lô và trạng thái.
- **Value reconciliation:** giá trị theo currency và tài khoản.
- **Open item reconciliation:** đối tác, chứng từ, hạn và số dư còn mở.
- **Control account reconciliation:** tổng open item khớp số dư tài khoản đối chiếu.
- **Relationship reconciliation:** liên kết giữa master, document và object đích.

### 15.2. Không chỉ kiểm tra tổng

Hai danh sách có thể có cùng số dòng và tổng tiền nhưng khóa bị hoán đổi. Cần đối chiếu theo từng khóa nghiệp vụ và thuộc tính quan trọng. Với AR/AP, kiểm tra đối tác và hạn thanh toán; với tồn kho, kiểm tra kho, lô, UOM; với tài sản, kiểm tra nguyên giá và hao mòn.

### 15.3. Kiểm soát số dư tài khoản

Nếu open items khi nạp đã tự tạo số dư tài khoản đối chiếu, không nạp thêm số dư tổng tương ứng. Nếu vừa nạp chi tiết vừa nạp tổng, GL có thể cân nhưng số dư bị nhân đôi. Kế hoạch phải ghi rõ phương pháp được chọn và đối soát theo thiết kế.

### 15.4. Tài sản cố định

Phân biệt nguyên giá, hao mòn lũy kế và giá trị còn lại:

\[
\text{Net Book Value} = \text{Gross Cost} - \text{Accumulated Depreciation}
\]

Giá trị còn lại là kết quả tính, không tự động là một số dư Nợ bổ sung. Đối chiếu sổ tài sản và GL theo cấu trúc hạch toán đã duyệt.

## 16. Truyền thông và kiểm soát thay đổi trong cửa sổ cutover

### 16.1. Truyền thông trước cutover

- Thời điểm freeze và hệ thống bị ảnh hưởng.
- Giao dịch nào phải hoàn tất trước freeze.
- Kênh xử lý giao dịch khẩn cấp/ngoại tuyến.
- Thời điểm dự kiến mở lại.
- Người liên hệ và nhịp cập nhật.
- Các công việc người dùng không được tự thực hiện.

### 16.2. Truyền thông trong cutover

Thông báo theo trạng thái đã xác nhận: freeze, migration, validation, decision pending, go/no-go, open và hypercare. Không công bố thành công khi mới có log kỹ thuật mà chưa có business sign-off.

### 16.3. Quản lý thay đổi

Trong cửa sổ cutover, mọi thay đổi ngoài kế hoạch phải có:

- Change/incident ID.
- Lý do và tác động.
- Người đề nghị và người duyệt.
- Phạm vi task/dữ liệu bị ảnh hưởng.
- Kế hoạch kiểm tra và rollback.
- Cập nhật timeline và người liên quan.

Không cho phép thao tác ngoài runbook chỉ vì muốn tiết kiệm thời gian nếu chưa đánh giá ảnh hưởng.

## 17. RACI và vai trò quyết định

| Hoạt động | Cutover Manager | Data/Migration Lead | Technical Lead | Business Owner | Finance/Warehouse Owner | Steering Committee |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Lập cutover plan | A/R | R | R | C | C | I |
| Duyệt scope và chiến lược | R | C | C | A | C | A theo governance |
| Freeze và snapshot | A | R | R | C | C | I |
| Nạp dữ liệu | C | A/R | R | I | C | I |
| Kiểm tra kỹ thuật | C | R | A/R | I | I | I |
| Đối soát nghiệp vụ | C | R | C | A | R | I |
| Quyết định rollback | R | C | C | C | C | A theo thẩm quyền |
| Business sign-off | C | C | C | A/R | R | I |
| Go/No-Go cuối | R | C | C | R | R | A |
| Mở giao dịch | A/R | C | R | A theo quy trình | C | I |

RACI phải được điều chỉnh cho cơ cấu dự án. Với mỗi quyết định quan trọng cần chỉ rõ một người có thẩm quyền cuối cùng; tránh để nhiều nhóm cùng nghĩ nhóm khác sẽ quyết định.

## 18. Bài thực hành CD-09: diễn tập chuyển đổi và quyết định vận hành

### 18.1. Phạm vi và giả định

**Mã ngữ cảnh thực hành:** id=chuyen-doi.

Công ty CT09 sử dụng VND. Thời gian theo giờ Việt Nam. Nguồn được chốt lúc **20:00 ngày 30/09/2026**; đích là môi trường thử có thể đặt lại. Các số tiền dưới đây tính bằng triệu đồng. Bộ dữ liệu dùng để kiểm tra di chuyển đối tượng và đối chiếu trước/sau chuyển đổi. Hai phương án chuyển đổi có công cụ và nhật ký riêng; không nạp lại bằng Migration Cockpit vào hệ thống vừa chuyển đổi.

| Khóa nguồn | Khóa đích đúng | Loại | Giá trị | Dữ kiện kiểm tra |
| --- | --- | --- | ---: | --- |
| AR-01 | BP-A | Phải thu | 80 | Khách A-09, hạn 25/09, đã quá hạn |
| AR-02 | BP-B | Phải thu | 50 | Khách B-09, hạn 12/10, chưa đến hạn |
| AP-01 | BP-C | Phải trả | 70 | Chưa thanh toán |
| ST-01 | PL1/K01/M01/L01 | Tồn kho | 60 | 100 chiếc × 600.000 đồng |
| FA-01 | TS-01 | Tài sản | 90 | Nguyên giá 120, hao mòn lũy kế 30 |
| BK-01 | NH-01 | Tiền gửi | 40 | Số dư đã đối chiếu sao kê |

### 18.2. Bảng cân đối thử nguồn

Bên Nợ:

- Phải thu: 130.
- Tồn kho: 60.
- Nguyên giá tài sản cố định: 120.
- Tiền gửi: 40.

Bên Có:

- Hao mòn lũy kế: 30.
- Phải trả: 70.
- Vốn: 250.

Tổng Nợ và Có đều bằng **350 triệu đồng**. Dòng tài sản cố định 90 triệu trong bảng dữ liệu là giá trị còn lại, được tính từ nguyên giá 120 trừ hao mòn lũy kế 30. Không ghi thêm 90 vào sổ cái. Nếu nạp open items đã tạo số dư tài khoản đối chiếu thì không nạp thêm số dư tổng tương ứng.

### 18.3. Lỗi cần tái hiện

Ở lượt R1, bước chuẩn hóa sai đã rút hai mã khách A-09 và B-09 thành cùng khóa 09. Bảng ánh xạ được sửa tay nhưng ghép nhầm:

- AR-01 bị gán sang BP-B thay vì BP-A.
- AR-02 bị gán sang BP-A thay vì BP-B.

Hệ thống vẫn có hai khoản phải thu, tổng 130 triệu và sổ cái vẫn cân. Tuy nhiên, đối chiếu theo quy ước **đích trừ nguồn** cho kết quả:

| Đối tác | Số dư nguồn đúng | Số dư R1 | Chênh lệch R1 − nguồn |
| --- | ---: | ---: | ---: |
| BP-A | 80 | 50 | −30 |
| BP-B | 50 | 80 | +30 |
| **Tổng** | **130** | **130** | **0** |

Khoản AR-01 quá hạn thuộc nhầm khách hàng; AR-02 chưa đến hạn cũng bị gán sai. Đây là lỗi khóa và thuộc tính nghiệp vụ trọng yếu, dù tổng phải thu và trial balance không đổi. Không được chấp nhận lệch khóa, số lượng hoặc tiền trên bất kỳ khoản mở nào trong bài thử.

### 18.4. Timeline diễn tập

| Giờ Việt Nam | Mốc và bằng chứng |
| --- | --- |
| 20:00–20:30 | Khóa giao dịch, dừng tác vụ và giao diện, chụp số dư nguồn và xác nhận bản phục hồi |
| 20:30–21:40 | Chuẩn hóa khóa, nạp dữ liệu chủ, số dư và khoản mở theo thứ tự phụ thuộc của phương án thử |
| 21:40–22:10 | Đối chiếu R1, phát hiện hai khóa khách hàng bị hoán đổi |
| 22:10 | Ước lượng sửa và chạy R2 mất 40 phút; kiểm chứng lại mất 20 phút |
| 00:00 ngày 01/10 | Hạn đưa hệ thống đã xác minh trở lại phục vụ |

Quay lui cần 45 phút khôi phục, 15 phút xác minh và 15 phút dự phòng. Trưởng vận hành báo không còn đủ cửa sổ dự phòng nếu tiếp tục theo ước lượng ban đầu; chủ nghiệp vụ không ký số liệu R1. Ban chỉ đạo phải quyết định hoãn và bắt đầu khôi phục trước hoặc tại mốc cuối, không chờ tới lúc R2 dự kiến hoàn tất.

### 18.5. Nhiệm vụ thực hành

1. Xây dựng dependency list cho business partner, AR/AP, inventory, fixed assets và bank balance.
2. Viết cutover task cho freeze, snapshot, chuẩn hóa khóa, nạp dữ liệu và reconciliation.
3. Tính tổng Nợ/Có nguồn và giải thích cách trình bày tài sản cố định.
4. Xác định lỗi R1 dù tổng phải thu vẫn bằng 130 triệu.
5. Tính chênh lệch theo BP-A và BP-B theo quy ước đích trừ nguồn.
6. Tính thời điểm R2 dự kiến được xác nhận nếu bắt đầu từ 22:10.
7. Tính thời lượng rollback và mốc cuối để bắt đầu quay lui.
8. Đưa ra quyết định tại 22:45 theo dữ kiện vận hành và business sign-off.
9. Nêu cách giữ log R1, sửa mapping và đặt lại môi trường thử trước R2.
10. Thiết kế nhánh test riêng khi thiếu trường bắt buộc của BP-B.
11. Xác định bằng chứng cần có trước khi mở lại giao dịch.

## 19. Tự đối chiếu kết quả CD-09

### 19.1. Kiểm tra bảng cân đối thử

\[
\text{Nợ} = 130 + 60 + 120 + 40 = 350
\]

\[
\text{Có} = 30 + 70 + 250 = 350
\]

Trial balance cân 350/350. Giá trị còn lại của tài sản cố định là:

\[
120 - 30 = 90
\]

Giá trị 90 đã được thể hiện bằng nguyên giá và hao mòn lũy kế; không nạp thêm 90 như một tài khoản Nợ.

### 19.2. Kiểm tra R1

- BP-A đúng phải là 80 nhưng R1 chỉ có 50: chênh lệch −30.
- BP-B đúng phải là 50 nhưng R1 có 80: chênh lệch +30.
- Tổng chênh lệch bằng 0 không có nghĩa từng đối tác đúng.
- Aging bị sai vì khoản quá hạn của A-09 bị chuyển sang BP-B.

### 19.3. Tính đồng hồ R2 và rollback

R2 cần 40 phút sửa/chạy và 20 phút kiểm chứng:

\[
22{:}10 + 40 + 20 = 23{:}10
\]

Quay lui cần:

\[
45 + 15 + 15 = 75\ \text{phút}
\]

Hạn phục vụ là 00:00 ngày 01/10. Mốc cuối để bắt đầu quay lui:

\[
00{:}00 - 75\ \text{phút} = 22{:}45
\]

Tại 22:45, nếu tiếp tục R2 theo dự báo thì kết quả chỉ được xác nhận lúc 23:10, tức là đã vượt mốc cuối để còn đủ 75 phút quay lui. Vì R1 sai khóa và chủ nghiệp vụ không ký, quyết định phù hợp theo dữ kiện là **hoãn và bắt đầu khôi phục trước hoặc tại 22:45**. Không chờ đến 23:10 mới quyết định.

### 19.4. Cách xử lý R1 trước R2

- Giữ nguyên nhật ký R1 để bảo toàn bằng chứng.
- Đánh dấu hai dòng sai và ghi rõ khóa nguồn/khóa đích.
- Sửa bảng ánh xạ đã được owner xác nhận.
- Dùng thủ tục đặt lại hoặc đảo hợp lệ trong môi trường thử.
- Xác nhận dữ liệu R1 đã được xử lý trước khi chạy R2.
- Chạy lại cùng đầu vào; mỗi khóa nguồn chỉ có đúng một dòng kết quả.
- Đối chiếu theo đối tác, chứng từ, hạn thanh toán và tài khoản.

Không nạp chồng hai khoản mới lên hai khoản sai. Không xóa nhật ký R1 hoặc thay đổi log gốc để che lỗi.

### 19.5. Nhánh kiểm tra trường bắt buộc

Trong một nhánh thử riêng, bỏ trường bắt buộc của BP-B để xác nhận đối tượng bị từ chối. Kiểm tra:

- BP-B không được tạo thành bản ghi hợp lệ thiếu dữ liệu.
- Lỗi được ghi với khóa nguồn và lý do rõ ràng.
- Các đối tượng phụ thuộc không được nạp sai thứ tự.
- Có thể sửa dữ liệu và chạy lại theo cơ chế được thiết kế.
- Retry không tạo trùng bản ghi đã nạp thành công.

Nhánh âm này phải tách khỏi lượt R2 thành công để không làm bẩn số liệu nghiệm thu.

## 20. Kiểm tra sau R2 và giao dịch phát sinh sau cut-off

### 20.1. Bản sao kiểm tra thu tiền

Trong bản sao sau R2, thử thu 20 triệu cho AR-01. Kết quả mong đợi:

| Chỉ tiêu | Trước giao dịch thử | Sau thu 20 triệu |
| --- | ---: | ---: |
| BP-A / AR-01 | 80 | 60 |
| BP-B / AR-02 | 50 | 50 |
| Tổng AR | 130 | 110 |
| Tiền gửi NH-01 | 40 | 60 |

Đây là giao dịch thử trên bản sao sau R2, không được cộng vào biên bản số dư tại thời điểm chốt 20:00 ngày 30/09/2026.

### 20.2. Đơn ngoại tuyến OFF-09

Đơn OFF-09 phát sinh lúc **21:55 ngày 30/09/2026**, sau thời điểm snapshot nguồn. Cần:

- Ghi nhận OFF-09 trong sổ giao dịch ngoại tuyến với mã tham chiếu duy nhất.
- Không cộng OFF-09 vào ảnh chốt 20:00.
- Sau khi hệ thống được chọn mở giao dịch, xác định OFF-09 đã được đồng bộ tự động hay chưa.
- Nhập đúng một lần trên hệ thống được chọn.
- Lưu original reference và người nhập/kiểm tra.
- Đối chiếu trạng thái sau nhập và theo dõi trong hypercare.

Không nhập OFF-09 vào cả hệ thống cũ và mới. Không nhập trước khi có quyết định mở giao dịch.

## 21. Diễn tập độc lập tiếp theo và điều kiện phê duyệt

Ở lần diễn tập độc lập tiếp theo, R2 đã đúng khóa và thử giao dịch hoàn tất trước **22:35**. Đây là kết quả của một lượt diễn tập riêng, không làm thay đổi quyết định hoãn ở lượt R1 trước đó.

Chỉ phê duyệt khi đồng thời xác nhận:

- Số dư và open items đúng theo khóa, đối tác, chứng từ và hạn.
- Số lượng và giá trị tồn kho đúng theo kho/vị trí/vật tư.
- Nguyên giá, hao mòn và giá trị còn lại tài sản đúng.
- Tiền gửi khớp số dư đã đối chiếu sao kê.
- Phân quyền và approval hoạt động đúng.
- Kết nối, interface, batch và tác vụ nền sẵn sàng.
- Khả năng phục hồi và cửa sổ thời gian đáp ứng kế hoạch.
- Nhân sự trực và người ra quyết định có mặt.
- Business owner ký số liệu; ban chỉ đạo ký quyết định cuối.

R2 đúng khóa là điều kiện cần nhưng chưa đủ để phê duyệt. Các kiểm soát vận hành, phân quyền, kết nối, phục hồi và nhân sự trực vẫn phải đạt.

## 22. Tiêu chí Go/No-Go và quyền quyết định

### 22.1. Go

Chỉ đề xuất Go khi:

- Các task đường găng hoàn tất.
- Snapshot và recovery point hợp lệ.
- Mapping và dữ liệu trọng yếu đúng theo từng khóa.
- Control totals, số lượng, tiền và open items khớp.
- Role, interface, job và báo cáo đã kiểm tra.
- Business owner đã ký.
- Vẫn còn phương án xử lý rủi ro theo kế hoạch.
- Ban chỉ đạo phê duyệt mở giao dịch.

### 22.2. No-Go/hoãn

Hoãn nếu:

- Sai khóa hoặc sai đối tác trên open item.
- Có chênh lệch tiền/số lượng ngoài tolerance.
- Không xác định được trạng thái giao dịch hoặc khả năng phục hồi.
- Không còn đủ thời gian quay lui theo kế hoạch.
- Owner không ký số liệu.
- Thiếu người trực hoặc thiếu quyền quyết định.
- Tích hợp hoặc tác vụ nền trọng yếu chưa sẵn sàng.

### 22.3. Conditional Go

Chỉ dùng với ngoại lệ được đánh giá không làm mất kiểm soát trọng yếu, có workaround an toàn, owner, thời hạn, giám sát và phê duyệt rủi ro. Không dùng Conditional Go để chấp nhận sai khóa đối tác, sai số dư hoặc thiếu bằng chứng cho số liệu trọng yếu.

## 23. RACI và bàn giao quyết định cutover

| Hoạt động | Data/Migration Lead | Finance Owner | Warehouse Owner | Operations Lead | Cutover Manager | Steering Committee |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Chuẩn hóa và nạp dữ liệu | A/R | C | C | C | R | I |
| Đối chiếu công nợ và GL | R | A/R | I | C | C | I |
| Đối chiếu lượng/giá trị tồn | R | C | A/R | C | C | I |
| Xác nhận thời lượng/khả năng phục hồi | C | I | I | A/R | R | I |
| Đề xuất rollback/hoãn | C | C | C | R | R | A |
| Business sign-off | C | A/R | A/R theo phạm vi | R | C | I |
| Go/No-Go cuối | C | R | R | R | R | A |
| Mở giao dịch và theo dõi | C | C | C | R | A/R | I |

### 23.1. Ba loại bằng chứng phải phân biệt

- **Project decision record:** quyết định Go/No-Go/hoãn, lý do, người có thẩm quyền và thời điểm.
- **Technical run log:** mã lượt chạy, task, thời gian, số dòng, lỗi và trạng thái job.
- **Business sign-off:** xác nhận công nợ/GL, số lượng/giá trị, quy trình và khả năng vận hành.

Ba loại bằng chứng liên kết với nhau nhưng không thay thế nhau.

### 23.2. Hồ sơ bàn giao

Lưu:

- Run ID và phương án/công cụ đã sử dụng.
- Thời điểm từng checkpoint.
- Khóa nguồn, khóa đích sai và đúng.
- Báo cáo chênh lệch trước/sau.
- Người thực hiện và người kiểm tra.
- Quyết định của chủ nghiệp vụ và ban chỉ đạo.
- Trạng thái OFF-09.
- Tác vụ nền, interface và số dư sau khi mở lại.
- Known issues, owner và hạn xử lý.

## 24. Chỉ số theo dõi cutover

| Chỉ số | Cách đo | Ý nghĩa |
| --- | --- | --- |
| Task completion | Task hoàn tất đúng điều kiện / tổng task đến hạn | Tiến độ thực |
| Critical path variance | Thời gian thực tế trừ kế hoạch trên đường găng | Rủi ro trễ |
| Data load success | Bản ghi được nạp hợp lệ / bản ghi dự kiến | Chất lượng nạp |
| Key match rate | Khóa nguồn ánh xạ đúng khóa đích / tổng khóa | Độ chính xác mapping |
| Reconciliation variance | Đích trừ nguồn theo khóa/giá trị | Sai lệch dữ liệu |
| Open exception count | Số ngoại lệ chưa xử lý theo mức độ | Rủi ro còn lại |
| Rollback time remaining | Thời gian đến deadline trừ thời lượng rollback | Khả năng quay lui |
| Downtime actual | Open time trừ freeze start | Thời gian gián đoạn |
| Backlog age | Tuổi giao dịch chưa xử lý | Mức ổn định sau mở |
| Sign-off coverage | Owner đã ký / owner cần ký | Mức hoàn tất phê duyệt |

Đặc biệt phải theo dõi **rollback time remaining** tại mỗi decision gate. Nếu thời gian còn lại giảm xuống bằng hoặc thấp hơn thời lượng rollback, cửa sổ quyết định đã đóng.

## 25. Sai lầm thường gặp khi lập kế hoạch cutover

| Sai lầm | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Chỉ lập danh sách task, không có dependency | Task chạy sai thứ tự | Xây dependency graph và predecessor |
| Ước lượng theo thời gian chạy tool | Thiếu thời gian kiểm tra và phê duyệt | Tách preparation, execution, validation |
| Không tính đường găng | Phát hiện trễ quá muộn | Theo dõi critical path variance |
| Dùng hết cửa sổ cho migration | Không còn thời gian xác minh/rollback | Tính ngược từ deadline |
| Chỉ đối chiếu tổng | Bỏ sót khóa bị hoán đổi | Đối chiếu theo từng object/key |
| Nạp cả open item và số dư tổng | Nhân đôi tài khoản đối chiếu | Ghi rõ phương pháp balance load |
| Trộn công cụ/nhật ký các phương án | Không truy vết được nguồn kết quả | Mỗi phương án có run ID và log riêng |
| Nạp chồng sau khi mapping sai | Tạo duplicate và làm bẩn dữ liệu | Reset/đảo hợp lệ trước lượt chạy lại |
| Quyết định rollback quá muộn | Không kịp phục hồi trước deadline | Tính latest rollback decision |
| Coi tổng Nợ=Có là đủ | Sai đối tác vẫn có thể cân sổ | Reconcile theo partner/document/due date |
| Mở giao dịch trước sign-off | Phát sinh dữ liệu trên nền chưa được xác nhận | Business gate trước open |
| Nhập bù giao dịch sau cut-off vào snapshot | Sai số dư chốt | Sổ offline riêng và nhập đúng một lần |
| Không theo dõi job/interface sau mở | Backlog và lỗi lặp không được phát hiện | Hypercare monitoring |

## 26. Checklist nghiệm thu kế hoạch cutover

- [ ] Phạm vi, chiến lược và system of record được phê duyệt.
- [ ] Cutover task có ID, owner, predecessor, duration và evidence.
- [ ] Dependency map bao phủ dữ liệu, ứng dụng, tích hợp và con người.
- [ ] Thứ tự master, balances và open items được xác nhận.
- [ ] Ước lượng có cơ sở rehearsal và tính thời gian validation.
- [ ] Đường găng và task song song được xác định.
- [ ] Downtime window và freeze start/open time rõ ràng.
- [ ] Snapshot, backup và recovery point được xác minh.
- [ ] Control totals theo khóa, số lượng và giá trị được xác định.
- [ ] Checkpoint và decision gate có owner/approver.
- [ ] Mốc cuối rollback được tính từ deadline và thời lượng phục hồi.
- [ ] Rollback/restore và cách bảo toàn giao dịch phát sinh có runbook.
- [ ] Các phương án chuyển đổi có công cụ, run ID và nhật ký riêng.
- [ ] Không có kế hoạch nạp chồng bằng công cụ không thuộc phương án đã chọn.
- [ ] Business owner xác nhận mapping và số liệu trọng yếu.
- [ ] Role, interface, batch, report và monitoring được kiểm tra.
- [ ] Giao dịch ngoại tuyến sau cut-off có sổ riêng và quy tắc nhập đúng một lần.
- [ ] Go/No-Go có người quyết định và điều kiện rõ ràng.
- [ ] Truyền thông, nhân sự trực và escalation đã sẵn sàng.
- [ ] Closeout pack phân biệt decision record, technical log và business sign-off.

**Nguyên tắc cần nhớ:** cutover phải được điều hành theo phụ thuộc, thời lượng thực tế và các mốc quyết định có bằng chứng. Luôn tính ngược từ hạn mở lại hệ thống, giữ đủ thời gian xác minh và quay lui, đối chiếu theo từng khóa nghiệp vụ thay vì chỉ nhìn tổng, và chỉ mở giao dịch khi dữ liệu, quyền, kết nối, nhân sự trực cùng chủ nghiệp vụ đã sẵn sàng.
