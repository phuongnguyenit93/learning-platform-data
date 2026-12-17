# Điều chỉnh lộ trình khi phát hiện phụ thuộc chưa được đáp ứng

## 1. Vì sao một phụ thuộc chưa hoàn thành có thể làm lệch cả chương trình ERP?

Kế hoạch triển khai ERP thường được trình bày theo các giai đoạn: khảo sát hiện trạng, thiết kế quy trình đích, cấu hình, tích hợp, chuyển đổi dữ liệu, kiểm thử, đào tạo, cutover và Go-live. Tuy nhiên, công việc thực tế không diễn ra thành các khối độc lập. Đội tích hợp chỉ có thể kiểm thử đầu cuối khi hệ thống nguồn và môi trường đích sẵn sàng; UAT chỉ đáng tin cậy khi dữ liệu, quyền và quy trình đã ổn định; diễn tập cutover chỉ có ý nghĩa khi các giao dịch và đối soát đầu vào đã được chốt.

Một **phụ thuộc (dependency)** là điều kiện, đầu ra hoặc nguồn lực mà một công việc cần nhận từ công việc/đơn vị khác trước khi có thể bắt đầu hoặc hoàn tất. Khi phụ thuộc chưa được đáp ứng, lịch biểu có thể bị ảnh hưởng, nhưng mức ảnh hưởng không phải lúc nào cũng giống nhau. Có phụ thuộc nằm trên đường găng làm ngày Go-live trễ; có phụ thuộc còn độ dự trữ nên chỉ làm giảm khoảng đệm; có phụ thuộc không tác động ngay đến ngày triển khai nhưng làm tăng rủi ro chất lượng, kiểm soát hoặc chi phí vận hành.

Trong phạm vi **ERP_IMPLEMENTATION**, việc điều chỉnh lộ trình phải xét đồng thời lựa chọn giải pháp, khảo sát chênh lệch, thiết kế, tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, chuyển đổi hệ thống, nghiệm thu và hỗ trợ vận hành. Chỉ đổi ngày trong biểu đồ Gantt mà không xác định nguyên nhân, tác động và quyết định xử lý sẽ khiến kế hoạch mới vẫn dựa trên các giả định chưa được kiểm chứng.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt phụ thuộc, giả định, rủi ro, vấn đề và mốc kiểm soát trong kế hoạch ERP.
2. Phát hiện sớm phụ thuộc chưa được đáp ứng, xác định bên cung cấp, bên nhận, điều kiện chấp nhận và bằng chứng hoàn thành.
3. Đánh giá ảnh hưởng đến đường găng, độ dự trữ, nguồn lực, chi phí, phạm vi, chất lượng và các đợt rollout.
4. Lập các phương án khôi phục tiến độ, sắp xếp lại thứ tự, chia đợt hoặc điều chỉnh mốc mà không bỏ qua kiểm soát bắt buộc.
5. Thực hiện quản lý thay đổi baseline, trình đúng thẩm quyền và truyền thông một phiên bản kế hoạch thống nhất.
6. Thiết lập tiêu chí Go/No-Go và theo dõi phụ thuộc còn mở đến khi có bằng chứng được chấp nhận.

## 2. Thuật ngữ cần thống nhất

| Thuật ngữ | Ý nghĩa | Ví dụ ERP |
| --- | --- | --- |
| **Dependency – phụ thuộc** | Quan hệ giữa công việc cần một đầu vào/kết quả từ công việc khác | SIT phụ thuộc môi trường tích hợp và mapping giao diện được duyệt |
| **Predecessor – công việc tiền nhiệm** | Công việc hoặc sự kiện phải xảy ra trước | Cấp quyền sandbox là tiền nhiệm của kiểm thử API |
| **Successor – công việc kế tiếp** | Công việc bị ảnh hưởng bởi đầu ra của công việc trước | Chạy SIT là công việc kế tiếp của cấu hình tích hợp |
| **Assumption – giả định** | Điều tạm coi đúng để lập kế hoạch nhưng chưa được xác nhận | Nhà cung cấp sẽ cấp môi trường kiểm thử trước ngày đã hẹn |
| **Risk – rủi ro** | Sự kiện chưa xảy ra nhưng có khả năng ảnh hưởng mục tiêu | Chứng từ dữ liệu nguồn có thể không đủ trường để mapping |
| **Issue – vấn đề** | Sự kiện đã xảy ra và cần xử lý | Đến hạn nhưng tài khoản dịch vụ vẫn chưa được cấp |
| **Constraint – ràng buộc** | Giới hạn về lịch, nguồn lực, pháp lý, kỹ thuật hoặc vận hành | Không được cutover trong kỳ khóa sổ |
| **Milestone – mốc** | Sự kiện kiểm soát quan trọng, thường không có thời lượng | Thiết kế To-Be được ký duyệt; UAT được chấp thuận |
| **Baseline – kế hoạch cơ sở** | Phiên bản phạm vi/lịch/chi phí được phê duyệt làm mốc đo thay đổi | Lịch tích hợp và Go-live đã được ban chỉ đạo chấp thuận |
| **Float/Slack – độ dự trữ** | Thời gian một công việc có thể trễ mà chưa làm trễ mốc liên quan | Có 3 ngày dự trữ trước mốc Go-live |
| **Critical path – đường găng** | Chuỗi công việc quyết định thời điểm sớm nhất hoàn thành dự án/mốc | Môi trường tích hợp → build → SIT → UAT → cutover |

**Phụ thuộc chưa được đáp ứng** có thể là một rủi ro đã trở thành issue, một giả định bị bác bỏ, hoặc một đầu ra không đạt tiêu chí. Cần ghi đúng bản chất để không dùng cùng một nhãn cho mọi tình huống.

### 2.1. Quan hệ phụ thuộc giữa các công việc

Các loại quan hệ phổ biến trong lập lịch:

- **Finish-to-Start (FS):** công việc B chỉ bắt đầu khi A hoàn tất. Ví dụ SIT chỉ bắt đầu sau khi build giao diện và kiểm thử thành phần đạt tiêu chí.
- **Start-to-Start (SS):** B có thể bắt đầu sau khi A bắt đầu và một điều kiện tối thiểu được đáp ứng. Ví dụ chuẩn bị dữ liệu UAT có thể bắt đầu song song với cấu hình quy trình khi cấu trúc dữ liệu đã ổn định.
- **Finish-to-Finish (FF):** B chỉ hoàn tất khi A đã hoàn tất. Ví dụ tài liệu vận hành phải hoàn thiện cùng thời điểm cấu hình cuối cùng được chốt.
- **Start-to-Finish (SF):** ít gặp; công việc B chỉ kết thúc sau khi A bắt đầu. Có thể xuất hiện khi bàn giao ca trực hoặc chuyển hệ thống trực.

Có thể có **lead/lag**: một công việc bắt đầu trước khi công việc tiền nhiệm kết thúc hoàn toàn, hoặc phải chờ thêm một khoảng sau sự kiện. Mọi quan hệ chạy song song phải có điều kiện rõ ràng; không ghi SS chỉ để làm lịch ngắn nếu đầu vào thực tế chưa sẵn sàng.

## 3. Các nhóm phụ thuộc thường gặp trong triển khai ERP

| Nhóm | Phụ thuộc điển hình | Dấu hiệu chưa đáp ứng |
| --- | --- | --- |
| **Quyết định và phạm vi** | Sponsor, chủ quy trình, ban chỉ đạo phê duyệt To-Be, chính sách, ngân sách và yêu cầu thay đổi | Tài liệu còn ý kiến trái chiều, chưa có người ký, yêu cầu liên tục thay đổi |
| **Nguồn lực và chuyên gia** | Key user, chủ dữ liệu, kế toán, IT, chuyên gia đối tác có thời gian thực hiện | Người được giao vắng mặt, kiêm nhiệm quá tải, quyết định chờ lâu |
| **Môi trường và nền tảng** | License, sandbox, network, VPN, tài khoản, chứng thư, database, quyền truy cập | Môi trường chưa cấp, kết nối chập chờn, thiếu quyền hoặc dung lượng |
| **Dữ liệu chủ và dữ liệu giao dịch** | Mã hàng, khách hàng, nhà cung cấp, chart of accounts, opening balance, quy tắc làm sạch | Trùng mã, thiếu owner, mapping chưa duyệt, dữ liệu không đối soát |
| **Tích hợp** | API spec, endpoint, message contract, hệ thống nguồn/đích, dữ liệu thử, cơ chế retry | Thiếu API, thiếu mẫu dữ liệu, không có ACK, không xác định nguồn sự thật |
| **Quy trình và kiểm soát** | Quy tắc phê duyệt, SoD, thuế, hạn mức, trạng thái ngoại lệ | Chủ quy trình chưa chốt, quyền chưa duyệt, kiểm soát bị bỏ qua |
| **Kiểm thử** | Script, dữ liệu, môi trường, vai trò, tiêu chí pass/fail, lỗi đã sửa | Test case chưa ký, dữ liệu chưa sẵn, lỗi nghiêm trọng còn mở |
| **Đào tạo và thay đổi** | Nội dung đào tạo, người học, dữ liệu mẫu, tài liệu thao tác, lịch làm việc | Người dùng chưa được phân công, tài liệu không khớp cấu hình |
| **Cutover và vận hành** | Runbook, freeze window, backup/restore, đối soát cuối, support roster | Chưa diễn tập, thiếu đầu mối, không có phương án dừng/rollback |
| **Bên thứ ba** | Nhà cung cấp ngân hàng, hóa đơn điện tử, WMS, CRM, logistics, cloud | Hợp đồng chưa ký, sandbox hoặc đầu mối hỗ trợ chưa có |

Một đầu ra được đánh dấu “đã hoàn tất” chỉ khi **đáp ứng tiêu chí chấp nhận**. Ví dụ, API đã mở kết nối không có nghĩa tích hợp đã sẵn sàng SIT nếu chưa có hợp đồng dữ liệu, mã lỗi, quyền, dữ liệu thử và cơ chế đối soát.

## 4. Phát hiện phụ thuộc chưa được đáp ứng

### 4.1. Không đợi đến khi công việc kế tiếp bị trễ

PMO và trưởng nhóm nên rà soát phụ thuộc ngay ở các điểm:

- Khi lập kế hoạch chi tiết và xác nhận điều kiện bắt đầu của mỗi work package.
- Khi một mốc đến gần nhưng đầu ra tiền nhiệm chưa có người nhận hoặc chưa có bằng chứng.
- Trong họp điều hành tuần, họp thiết kế, họp dữ liệu, họp tích hợp và họp kiểm thử.
- Trước khi phê duyệt cổng chất lượng: design sign-off, SIT exit, UAT exit, cutover rehearsal và Go/No-Go.
- Khi đối tác, nhà cung cấp hoặc phòng ban thay đổi lịch, người phụ trách hay phạm vi cung cấp.

### 4.2. Các dấu hiệu cảnh báo sớm

| Dấu hiệu | Câu hỏi cần xác minh |
| --- | --- |
| Một đầu ra có ngày hoàn thành nhưng không có owner nhận | Ai xác nhận chất lượng và có quyền từ chối nếu chưa đạt? |
| Trạng thái “90% hoàn tất” kéo dài nhiều kỳ báo cáo | 10% còn lại có phải là điều kiện chặn công việc sau không? |
| Nhiều công việc kế tiếp bắt đầu dựa trên dữ liệu tạm | Dữ liệu tạm có được đánh dấu, cách ly và thay thế an toàn không? |
| Phụ thuộc bên ngoài không có lịch cam kết | Có xác nhận bằng văn bản, người liên hệ và phương án dự phòng không? |
| Một key user là người duy nhất biết quy tắc | Có người thay thế và tài liệu quyết định không? |
| Công việc bị dời nhiều lần nhưng không cập nhật forecast | Lý do gốc là thiếu nguồn lực, phạm vi hay đầu vào? |
| Test pass nhưng môi trường khác production | Những khác biệt nào chưa được kiểm chứng? |
| Dữ liệu chuyển đổi chỉ có số tổng, thiếu chi tiết | Có thể truy về chứng từ nguồn và đối soát từng pháp nhân không? |

### 4.3. Phân biệt “chưa xong” với “chưa đủ điều kiện”

Một tác vụ có thể hoàn thành về mặt thao tác nhưng chưa đạt điều kiện để công việc kế tiếp sử dụng. Ví dụ:

- Nhóm dữ liệu đã nạp 100% bản ghi, nhưng chủ dữ liệu chưa xác nhận số dư.
- Nhà cung cấp đã tạo tài khoản API, nhưng chưa cấp quyền đọc/ghi đúng phạm vi.
- Đối tác đã cấu hình role, nhưng bộ phận kiểm soát chưa duyệt SoD.
- Key user đã dự UAT, nhưng chưa chạy các tình huống ngoại lệ trọng yếu.

Trong kế hoạch, nên có các trường **Work completed?** và **Acceptance condition met?** tách biệt. Chỉ trạng thái thứ hai mới quyết định việc mở công việc phụ thuộc khi tiêu chí là bắt buộc.

## 5. Lập sổ đăng ký phụ thuộc (Dependency Register)

Không nên để phụ thuộc chỉ nằm trong biên bản họp hoặc trí nhớ của PM. Mỗi phụ thuộc trọng yếu cần một bản ghi duy nhất, liên kết tới công việc, mốc và rủi ro tương ứng.

### 5.1. Các trường tối thiểu

| Trường | Nội dung |
| --- | --- |
| Dependency ID | Mã duy nhất, ví dụ DEP-INT-014 |
| Mô tả đầu vào/điều kiện | Đầu ra nào cần được cung cấp, ở mức nào |
| Provider / Receiver | Đơn vị cung cấp và đơn vị nhận |
| Owner | Một người chịu trách nhiệm theo dõi đến khi đóng |
| Predecessor / Successor | Mã công việc trước và công việc bị ảnh hưởng |
| Due date / Forecast date | Ngày cam kết ban đầu và ngày dự báo mới nhất |
| Acceptance criteria | Tiêu chí định lượng/chất lượng để chấp nhận |
| Evidence | Tài liệu, kết quả kiểm tra, chữ ký, log hoặc bản ghi liên quan |
| Status | Not started, On track, At risk, Blocked, Met, Accepted exception |
| Impact | Ảnh hưởng lịch, chi phí, phạm vi, dữ liệu, kiểm soát, vận hành |
| Float / Criticality | Độ dự trữ còn lại, có nằm trên đường găng hay không |
| Mitigation / Recovery | Hành động, owner, nguồn lực, hạn và chi phí |
| Escalation / Decision | Cấp cần quyết, hạn ra quyết định, mã change/decision |
| Closure date | Ngày thực tế được người nhận xác nhận |

### 5.2. Mẫu sổ phụ thuộc

| ID | Phụ thuộc | Provider → Receiver | Hạn baseline | Forecast | Công việc bị ảnh hưởng | Trạng thái |
| --- | --- | --- | --- | --- | --- | --- |
| DEP-DATA-006 | Mapping mã hàng và đơn vị tính được chủ dữ liệu ký | Chủ dữ liệu → Data Migration Lead | 08/08 | 12/08 | Nạp thử và đối soát | At risk |
| DEP-INT-014 | API sandbox có endpoint, quyền và dữ liệu thử | Nhà cung cấp → Integration Lead | 12/08 | 19/08 | Build và SIT tích hợp | Blocked |
| DEP-SEC-003 | Ma trận vai trò và SoD được duyệt | Chủ quy trình/kiểm soát → IT Security | 15/08 | 15/08 | UAT quyền | On track |
| DEP-OPS-002 | Đội vận hành có runbook và lịch trực | Đối tác → IT Operations | 05/09 | 10/09 | Diễn tập cutover | At risk |

Các dòng trên là **ví dụ minh họa**, không phải tiến độ thực tế của dự án. Trong sổ thật phải ghi rõ năm, múi giờ, lịch làm việc, mã work package và bằng chứng xác nhận. Một phụ thuộc chỉ chuyển sang **Met** khi người nhận kiểm tra và chấp nhận đầu ra; nếu được miễn theo ngoại lệ, dùng trạng thái riêng **Accepted exception** và lưu người phê duyệt.

### 5.3. Tiêu chí đóng một phụ thuộc

Một dependency được đóng khi:

1. Đầu ra đã được cung cấp đúng phiên bản, đúng phạm vi và đúng môi trường.
2. Người nhận đã kiểm tra đủ tiêu chí chất lượng, bảo mật, dữ liệu và khả năng sử dụng.
3. Công việc kế tiếp có thể bắt đầu mà không cần giả định chưa được duyệt.
4. Các issue còn lại đã được ghi rõ, có owner và được chấp nhận theo thẩm quyền nếu ảnh hưởng chưa thể loại bỏ.
5. Ngày thực tế, bằng chứng và trạng thái đã được cập nhật vào kế hoạch tích hợp.

Không đóng dependency chỉ vì provider nói “đã gửi email” hoặc vì file đã được upload; phải xác nhận nội dung có thể dùng được.

## 6. Phân tích tác động đến lộ trình

Khi một phụ thuộc không đạt, không nên lập tức cộng số ngày trễ của nó vào ngày Go-live. Trước hết phải xác định **nó chặn công việc nào, có thể chạy song song phần nào, còn bao nhiêu float và có ảnh hưởng cổng chất lượng hay không**.

### 6.1. Phân tích theo mạng công việc

1. Xác định dependency và công việc tiền nhiệm/kế tiếp.
2. Kiểm tra quan hệ FS/SS/FF, lead/lag và tiêu chí bắt đầu.
3. Xác định đường găng hiện tại và đường găng sau khi thay ngày dự báo.
4. Tính độ dự trữ của từng công việc bị ảnh hưởng.
5. Kiểm tra công việc kế tiếp có thể tách thành phần độc lập hay không.
6. Đánh giá ảnh hưởng dây chuyền đến mốc nghiệm thu, cutover, Go-live và đợt rollout tiếp theo.

### 6.2. Công thức cơ bản

Với lịch đơn giản theo ngày làm việc:

\[
\text{Total Float} = \text{Late Start} - \text{Early Start}
\]

hoặc tương đương:

\[
\text{Total Float} = \text{Late Finish} - \text{Early Finish}.
\]

Nếu công việc có **float bằng 0** theo mô hình lịch đang xét, công việc thường nằm trên đường găng. Khi một tiền nhiệm trễ, phần trễ trước hết tiêu thụ float của chuỗi; chỉ phần vượt float và không được bù bằng sắp xếp hợp lệ mới làm dịch mốc hoàn thành.

Đây là mô hình lập lịch; lịch thực tế phải xét **ngày nghỉ, lịch nguồn lực, thời gian chờ phê duyệt, cửa sổ hệ thống, phụ thuộc ngoài và giới hạn cổng chất lượng**. Không lấy công thức ngày lịch để tính trực tiếp nếu dự án dùng ngày làm việc.

### 6.3. Bốn chiều tác động cần đánh giá

| Chiều | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Thời gian** | Mốc nào bị ảnh hưởng, bao nhiêu ngày float còn lại, đường găng có đổi không? | API trễ làm dịch build, SIT, UAT |
| **Chi phí/nguồn lực** | Cần giữ chuyên gia lâu hơn, làm ngoài giờ hay mua thêm dịch vụ? | Gia hạn chuyên gia tích hợp, thuê sandbox |
| **Phạm vi/chất lượng** | Có yêu cầu bỏ bớt chức năng, đổi đợt hay giảm mức kiểm thử không? | Một báo cáo chưa sẵn sàng nhưng không được bỏ kiểm soát đối soát |
| **Rủi ro/vận hành** | Có tạo workaround, dữ liệu tạm, quyền tạm hoặc gánh nặng BAU không? | Nhập tay giao dịch khi API chưa hoạt động |

Tác động còn có thể đến **thuế, bảo mật, kiểm toán, hợp đồng và quan hệ nhà cung cấp**. Phải đưa các bộ phận liên quan vào đánh giá nếu phụ thuộc ảnh hưởng đến nghĩa vụ của họ.

## 7. Ví dụ tính tác động: API sandbox bàn giao muộn

Ví dụ dưới đây dùng **ngày làm việc tương đối** (Ngày 1, Ngày 2…), không gắn với lịch nghỉ cụ thể. Các thời lượng và ngày là giả định để minh họa cách tính.

### 7.1. Kế hoạch cơ sở

| Công việc | Điều kiện | Thời lượng | Kế hoạch cơ sở |
| --- | --- | ---: | --- |
| Chốt mapping giao diện | Chủ quy trình và IT duyệt | 5 ngày | Hoàn tất Ngày 10 |
| API sandbox sẵn sàng | Vendor cấp endpoint, quyền và dữ liệu mẫu | Mốc | Ngày 8 |
| Build tích hợp | Mapping đã duyệt **và** sandbox sẵn sàng | 6 ngày | Ngày 11–16 |
| SIT tích hợp | Build đạt tiêu chí kỹ thuật | 4 ngày | Ngày 17–20 |
| UAT đầu cuối | SIT đạt, dữ liệu và vai trò UAT sẵn sàng | 6 ngày | Ngày 21–26 |
| Diễn tập cutover | UAT và đối soát bắt buộc đạt | 3 ngày | Ngày 27–29 |
| Khoảng đệm trước Go-live | Dành cho điều phối/khắc phục được phép | 3 ngày | Ngày 30–32 |
| Go-live dự kiến | Go/No-Go được phê duyệt | Mốc | Ngày 33 |

Ở kế hoạch này, API sandbox dự kiến sẵn sàng Ngày 8 nhưng mapping hoàn tất Ngày 10, nên **mapping là tiền nhiệm quyết định ngày bắt đầu build**. API có khoảng dự trữ 2 ngày so với mốc build Ngày 11.

### 7.2. Thực tế phát hiện phụ thuộc trễ

Nhà cung cấp chỉ cấp sandbox đầy đủ vào **Ngày 13**, muộn 5 ngày so với Ngày 8. Mapping vẫn hoàn tất Ngày 10. Build chỉ có thể bắt đầu **Ngày 14** vì phải chờ cả hai đầu vào; build hoàn tất Ngày 19, SIT Ngày 20–23, UAT Ngày 24–29, diễn tập cutover Ngày 30–32.

| Mốc | Baseline | Forecast sau phát hiện | Dịch chuyển |
| --- | ---: | ---: | ---: |
| API sandbox | 8 | 13 | +5 ngày |
| Build bắt đầu | 11 | 14 | +3 ngày |
| Build hoàn tất | 16 | 19 | +3 ngày |
| SIT hoàn tất | 20 | 23 | +3 ngày |
| UAT hoàn tất | 26 | 29 | +3 ngày |
| Cutover rehearsal hoàn tất | 29 | 32 | +3 ngày |
| Go-live | 33 | 33 | 0 ngày |

**Giải thích:** 2 ngày đầu của việc sandbox trễ được hấp thụ bởi float của nhánh API; 3 ngày tiếp theo làm dịch chuỗi tích hợp. Khoảng đệm 3 ngày trước Go-live hấp thụ phần dịch chuyển đó. Vì vậy, ngày Go-live chưa thay đổi **trong ví dụ này**, nhưng toàn bộ khoảng đệm đã bị tiêu thụ.

Nếu UAT phát hiện lỗi cần thêm 2 ngày, hoặc cutover cần một ngày diễn tập lại, dự án sẽ không còn buffer và có thể phải dời Go-live. Không nên tuyên bố “không ảnh hưởng tiến độ” mà không nói rõ **đã tiêu thụ hết khoảng đệm**.

### 7.3. Phần việc có thể tiếp tục trong lúc chờ

Trong 5 ngày chờ sandbox, nhóm có thể làm các việc **không phụ thuộc trực tiếp**:

- Rà soát mapping, data dictionary, quy tắc lỗi và tiêu chí đối soát.
- Chuẩn bị dữ liệu thử đã ẩn danh, test script và expected result.
- Kiểm tra quyền, chứng thư, firewall và cấu hình môi trường nội bộ.
- Kiểm thử đơn vị các module độc lập và mock contract nếu được chấp nhận.
- Chuẩn bị kịch bản UAT, lịch key user, tài liệu đào tạo và runbook lỗi.

Mock test hoặc unit test giúp giảm việc phải chờ nhưng **không thay thế SIT trên kết nối và dữ liệu thực tế**. Khi sandbox đến, phải kiểm tra tương thích, quyền, log và chạy lại các bước tích hợp bắt buộc. Nếu đầu vào API thay đổi so với contract, cần đánh giá lại thời lượng và rủi ro.

## 8. Phương pháp chọn phương án điều chỉnh

Khi phụ thuộc chưa đạt, PMO cùng chủ dự án và trưởng nhóm xây dựng **nhiều phương án có thể thực hiện**, thay vì chỉ hỏi “có kịp ngày không?”.

### 8.1. Các nhóm phương án

| Phương án | Khi phù hợp | Điều kiện và rủi ro |
| --- | --- | --- |
| **Khôi phục đầu vào gốc** | Provider có thể hoàn tất trong thời gian ngắn, nguyên nhân rõ | Phải có owner, hạn cam kết và bằng chứng; không tiếp tục dựa vào ngày hứa miệng |
| **Sắp xếp lại thứ tự** | Có công việc độc lập có thể làm trước | Không khởi động công việc khi thiếu điều kiện an toàn/chất lượng bắt buộc |
| **Chạy song song có kiểm soát** | Hai nhánh không phụ thuộc trực tiếp và đầu ra có thể ghép sau | Quản lý version, dữ liệu giả lập, điểm tích hợp và công việc làm lại |
| **Dùng phương án tạm/đường vòng** | Workaround được kiểm soát, thời gian ngắn, có thể đối soát | Có người duyệt, giới hạn, log, hoàn nguyên và hạn kết thúc |
| **Tăng nguồn lực hoặc ca làm** | Có thể rút ngắn công việc bằng thêm chuyên gia/năng lực | Kiểm tra khả năng onboarding, chất lượng, chi phí và điểm nghẽn phê duyệt |
| **Chia phạm vi/rollout theo đợt** | Một đơn vị/phân hệ độc lập có thể đạt đủ tiêu chí | Phải kiểm soát giao dịch liên công ty, dữ liệu chung, tích hợp và hỗ trợ song song |
| **Dời mốc hoặc Go-live** | Phụ thuộc trọng yếu không thể khắc phục an toàn trong buffer | Đánh giá chi phí, lịch kinh doanh, hợp đồng, truyền thông và rủi ro duy trì hệ thống cũ |
| **Loại bỏ yêu cầu khỏi phạm vi** | Yêu cầu thực sự không còn cần thiết và có thể được thay đổi hợp lệ | Phải có phê duyệt thay đổi phạm vi; không dùng để loại bỏ kiểm soát bắt buộc |

### 8.2. Không rút ngắn thời gian bằng cách bỏ cổng chất lượng

Các cách “tăng tốc” sau cần bị loại nếu làm mất kiểm soát bắt buộc:

- Cho UAT chạy trên dữ liệu không được chủ dữ liệu xác nhận rồi ký đạt toàn bộ.
- Bỏ kiểm thử quyền, SoD, đối soát tài chính hoặc kiểm thử tích hợp trọng yếu.
- Cho phép tồn âm, tự bỏ chặn hạn mức, bỏ bước QC hoặc tự duyệt thay đổi nhạy cảm.
- Chuyển sang Go-live trong khi chưa có runbook, backup/restore hoặc người trực cần thiết.
- Dùng tài khoản quản trị chung để hoàn thành test rồi coi phân quyền đã được nghiệm thu.

Có thể **giảm phạm vi rollout** nếu phần được đưa vào sử dụng vẫn có kiến trúc và kiểm soát hoàn chỉnh, dữ liệu được phân định, không làm hỏng các giao dịch liên đơn vị và có kế hoạch cho phần còn lại. Quyết định này phải qua thẩm quyền thay đổi phạm vi và Go/No-Go.

## 9. Quy trình điều chỉnh lộ trình từng bước

~~~mermaid
flowchart TD
    A["Phát hiện đầu vào/phụ thuộc chưa đạt"] --> B["Ghi dependency ID, owner, provider và receiver"]
    B --> C["Xác minh nguyên nhân, tiêu chí và ngày forecast"]
    C --> D["Tính lại mạng công việc, đường găng và float"]
    D --> E["Đánh giá lịch, chi phí, phạm vi, chất lượng và vận hành"]
    E --> F["So sánh phương án phục hồi, chạy song song, chia đợt hoặc dời mốc"]
    F --> G{"Có đổi baseline hoặc vượt thẩm quyền?"}
    G -- "Có" --> H["Trình CR và cấp phê duyệt phù hợp"]
    G -- "Không" --> I["Chủ dự án/PMO chấp thuận trong phạm vi ủy quyền"]
    H --> J["Cập nhật kế hoạch, RAID, nguồn lực và truyền thông"]
    I --> J
    J --> K["Theo dõi bằng chứng đến khi dependency được chấp nhận"]
~~~

### Bước 1 – Ghi nhận phụ thuộc và bảo vệ kế hoạch hiện hành

Tạo hoặc cập nhật Dependency ID; liên kết work package, baseline, provider, receiver, ngày cam kết, ngày dự báo và tiêu chí. Nếu đầu vào đang gây sai dữ liệu hoặc rủi ro an toàn, dừng/cô lập công việc liên quan theo quyền và quy trình.

### Bước 2 – Xác minh nguyên nhân và ngày có thể đáp ứng

Yêu cầu provider đưa bằng chứng về nguyên nhân, việc còn lại, người thực hiện, điều kiện bên thứ ba, ngày dự báo và độ tin cậy. Phân biệt **ngày hứa**, **ngày dự báo có cơ sở** và **ngày đã hoàn tất được nghiệm thu**.

### Bước 3 – Xác định tác động và các mốc chịu ảnh hưởng

PMO cập nhật mạng công việc, đường găng, float, lịch nguồn lực, chi phí, hợp đồng, rủi ro, phạm vi và các đợt rollout. Trưởng nhóm nghiệp vụ/kỹ thuật đánh giá chất lượng đầu ra bị ảnh hưởng.

### Bước 4 – Xây dựng phương án và đánh đổi

Ít nhất so sánh:

1. Giữ ngày Go-live, phục hồi phụ thuộc và dùng buffer.
2. Giữ ngày bằng cách sắp xếp lại công việc độc lập hoặc tăng nguồn lực.
3. Chia rollout/giới hạn phạm vi một cách an toàn.
4. Dời mốc để bảo đảm tiêu chí bắt buộc.

Mỗi phương án phải có ngày forecast, chi phí, nguồn lực, rủi ro, điều kiện, người chịu trách nhiệm và điều kiện thất bại.

### Bước 5 – Trình quyết định đúng thẩm quyền

PMO tổng hợp tác động; chủ dự án đề xuất; ban chỉ đạo hoặc người được ủy quyền phê duyệt nếu thay đổi baseline, ngân sách, phạm vi, nguồn lực trọng yếu, rủi ro chấp nhận hoặc ngày Go-live. Các quyết định thuộc nghiệp vụ, dữ liệu, bảo mật và kế toán vẫn cần chữ ký chuyên môn tương ứng.

### Bước 6 – Cập nhật baseline/forecast và các công cụ liên quan

Ghi phiên bản lịch, ngày baseline, ngày forecast, lý do thay đổi, phê duyệt, tác động và các liên kết. Cập nhật kế hoạch tích hợp, dependency register, RAID log, change log, lịch nguồn lực, lịch vendor, kế hoạch test, đào tạo, cutover và báo cáo điều hành.

### Bước 7 – Truyền thông và theo dõi đến khi đóng

Thông báo đúng các nhóm bị ảnh hưởng: phòng ban, key user, IT, đối tác, nhà cung cấp, vận hành, tài chính và lãnh đạo. Nêu **điều gì thay đổi, điều gì không thay đổi, ai phải làm gì, hạn nào và quyết định nào đang chờ**. Theo dõi bằng chứng đầu vào, không chỉ ngày hứa.

## 10. Đánh giá khả năng tách đợt rollout

Chia đợt có thể giảm ảnh hưởng khi một đơn vị hoặc quy trình đã sẵn sàng trong khi phần khác còn phụ thuộc. Tuy nhiên, ERP thường chia sẻ **master data, chart of accounts, kho, tích hợp, báo cáo và công nợ liên công ty**. Nếu tách sai, doanh nghiệp có thể vận hành hai nguồn dữ liệu và hai cách kiểm soát không thống nhất.

### 10.1. Điều kiện xem xét chia đợt

- Đơn vị/phân hệ được đưa trước có **quy trình end-to-end khép kín** và dữ liệu/đối tác được phân định.
- Các giao dịch với đơn vị chưa chuyển đổi có cách kết nối và đối soát được thiết kế, kiểm thử.
- Phân quyền và báo cáo không để người dùng ghi nhận sai pháp nhân hoặc truy cập vượt phạm vi.
- Có quy trình vận hành song song, nguồn sự thật cho từng loại dữ liệu và ngày kết thúc hệ thống cũ.
- Đội hỗ trợ có đủ năng lực cho nhiều phiên bản/quy trình đang cùng hoạt động.
- Ban chỉ đạo chấp thuận thay đổi phạm vi, chi phí, hợp đồng và tiêu chí nghiệm thu theo đợt.

### 10.2. Các trường hợp không nên tách tùy tiện

| Tình huống | Lý do |
| --- | --- |
| Một quy trình mua–nhận–hóa đơn–thanh toán phụ thuộc chung dữ liệu nhà cung cấp và kho | Một nửa chuyển đổi có thể tạo giao dịch không thể đối soát |
| Giao dịch liên công ty giữa đơn vị đã Go-live và đơn vị chưa Go-live chưa được kiểm thử | AR/AP, hóa đơn và tồn kho hai phía có thể lệch |
| Master data chung chưa có chủ sở hữu và quy tắc đồng bộ | Mã hàng/đối tác khác nhau giữa hệ thống cũ và mới |
| Kế toán hợp nhất cần dữ liệu từ tất cả pháp nhân cùng kỳ nhưng chưa có cơ chế chuyển tiếp | Không đủ cơ sở lập báo cáo hợp nhất và loại trừ |
| Chưa xác định được nguồn sự thật và quy trình xử lý khi hai hệ thống ghi nhận khác nhau | Dễ phát sinh ghi trùng hoặc mất giao dịch |

### 10.3. Mẫu bảng quyết định rollout

| Tiêu chí | Đợt 1 | Đợt 2 | Điều kiện chung |
| --- | --- | --- | --- |
| Pháp nhân/phạm vi | Đơn vị A, kho K1 | Đơn vị B, kho K2 | Quy tắc pháp nhân và mã đối ứng thống nhất |
| Quy trình | P2P, O2C, tồn kho, GL | P2P, O2C, tồn kho, GL | Giao dịch liên công ty có kiểm thử |
| Dữ liệu | Master và opening balance của A | Master và opening balance của B | Chủ dữ liệu ký đối soát |
| Tích hợp | Kết nối hệ thống dùng chung | Kết nối hệ thống dùng chung | Version, quyền, retry và giám sát |
| Vận hành | BAU A sẵn sàng | BAU B sẵn sàng | Service desk và escalation xuyên đơn vị |

Đây là mẫu để đánh giá, không phải khuyến nghị mặc định phải triển khai theo hai đợt. Phải dựa vào **mức độc lập thật của quy trình và dữ liệu**, không chỉ số lượng công ty.

## 11. Quản trị baseline và yêu cầu thay đổi

### 11.1. Phân biệt forecast với baseline

- **Baseline** là cam kết được phê duyệt dùng để đo hiệu quả và quản lý thay đổi.
- **Forecast** là dự báo mới nhất dựa trên tiến độ và điều kiện thực tế.
- **Actual** là kết quả đã xảy ra và có bằng chứng.

Khi API dự kiến bàn giao trễ, PMO cập nhật forecast ngay để thấy nguy cơ. Việc cập nhật forecast **không tự động thay đổi baseline**. Baseline chỉ đổi khi đúng cấp phê duyệt chấp thuận thay đổi theo quy chế; giữ lịch sử baseline cũ để so sánh.

### 11.2. Khi nào cần Change Request?

Thường cần CR nếu thay đổi:

- Ngày Go-live, mốc nghiệm thu hoặc đường găng đã được phê duyệt.
- Phạm vi module, pháp nhân, quy trình, báo cáo, tích hợp hoặc kiểm soát.
- Ngân sách, đơn giá, hợp đồng, thời gian hỗ trợ hoặc phân bổ nguồn lực.
- Tiêu chí chất lượng, điều kiện Go/No-Go hoặc mức rủi ro được chấp nhận.
- Cách chia đợt, mô hình vận hành song song hoặc trách nhiệm của bên thứ ba.

### 11.3. Mẫu nội dung Change Request

| Trường | Nội dung |
| --- | --- |
| CR ID / ngày | CR-ERP-026 / ngày lập |
| Nguyên nhân | API sandbox bàn giao trễ 5 ngày làm việc |
| Dependency liên quan | DEP-INT-014 |
| Baseline hiện tại | Build ngày 11–16; SIT 17–20; UAT 21–26; cutover 27–29; Go-live 33 |
| Forecast mới | Build 14–19; SIT 20–23; UAT 24–29; cutover 30–32; Go-live 33 nếu buffer đủ |
| Phương án | Dùng buffer; chạy chuẩn bị dữ liệu/test script song song; không rút SIT/UAT bắt buộc |
| Tác động chi phí/nguồn lực | Duy trì đội tích hợp lâu hơn; xác nhận chi phí trực/đối tác nếu có |
| Rủi ro còn lại | Buffer trước Go-live hết; lỗi UAT có thể làm dời mốc |
| Tiêu chí và điều kiện | Sandbox phải đạt kết nối, quyền, dữ liệu và log; SIT exit theo tiêu chí |
| Người đề xuất/đánh giá | PMO, Integration Lead, IT, chủ quy trình |
| Người phê duyệt | Chủ dự án/ban chỉ đạo theo ngưỡng ủy quyền |
| Ngày hiệu lực và phiên bản | Sau khi ký duyệt; baseline phiên bản mới nếu được chấp thuận |

### 11.4. Lưu lịch sử quyết định

Decision log nên ghi **vấn đề, phương án đã cân nhắc, dữ kiện, người quyết, lý do, điều kiện kèm theo, ngày hiệu lực và người thực hiện**. Không sửa lại biên bản cũ để thay quyết định; bổ sung phiên bản hoặc quyết định mới có tham chiếu.

## 12. Ma trận trách nhiệm khi điều chỉnh kế hoạch

| Hoạt động | Sponsor/Ban chỉ đạo | Chủ dự án | PMO | Trưởng nhóm nghiệp vụ/IT/dữ liệu | Đối tác/vendor |
| --- | :---: | :---: | :---: | :---: | :---: |
| Xác nhận đầu vào chưa đạt và tác động chuyên môn | I | C | C | **A/R** | R/C |
| Cập nhật dependency register và forecast | I | A | **R** | C | C |
| Đề xuất phương án phục hồi | I | **A** | R | R | C |
| Đánh giá tác động phạm vi/chi phí hợp đồng | I | **A** | R | C | R/C |
| Phê duyệt thay đổi baseline trọng yếu | **A** | R | C | C | I |
| Phê duyệt thay đổi trong ngưỡng được ủy quyền | I | **A** | R | C | I |
| Xác nhận đầu vào đã đạt tiêu chí | I | C | C | **A/R** | R |
| Truyền thông kế hoạch mới | I | A | **R** | C | C |
| Đánh giá Go/No-Go | **A** | R | C | R/C | C |

Ma trận là ví dụ tổ chức; phải điều chỉnh theo điều lệ dự án và thẩm quyền thực tế. Với từng đầu ra cụ thể, cần **một A duy nhất**. Chẳng hạn, chủ dữ liệu chịu trách nhiệm xác nhận dữ liệu; ban chỉ đạo chịu trách nhiệm quyết định Go/No-Go theo điều lệ; hai việc không nên gộp thành một hàng mơ hồ.

## 13. Các phụ thuộc đặc biệt trong từng giai đoạn ERP

### 13.1. Lựa chọn giải pháp và khảo sát fit–gap

**Phụ thuộc:** tiêu chí lựa chọn được thống nhất, người ra quyết định tham gia, nhà cung cấp cung cấp tài liệu/phiên bản rõ, dữ liệu demo đủ đại diện, yêu cầu tích hợp được xác định.

**Nếu chưa đạt:** có thể kéo dài vòng đánh giá hoặc chạy PoC mục tiêu. Không chốt giải pháp chỉ vì lịch mua sắm đến hạn nếu các yêu cầu bắt buộc chưa được chứng minh. Ghi rõ phần nào là DOC-only, demo, lab hoặc claim.

### 13.2. Thiết kế To-Be và phê duyệt quy trình

**Phụ thuộc:** chủ quy trình, kế toán, kiểm soát, dữ liệu và IT cùng tham gia; chính sách ngoại lệ, quyền, thuế, giá và báo cáo được xác nhận.

**Nếu chưa đạt:** chia phiên thiết kế theo quy trình độc lập; ghi quyết định mở, owner và hạn. Không cấu hình sâu trên một quy tắc đang tranh cãi vì sẽ tạo rework và kiểm thử lại.

### 13.3. Cấu hình và phát triển

**Phụ thuộc:** thiết kế được ký, môi trường/phiên bản, license, API, dữ liệu master, quyền và tài nguyên chuyên gia.

**Nếu chưa đạt:** có thể chuẩn bị unit test, cấu trúc dữ liệu, test harness hoặc cấu hình phần độc lập; không đánh dấu build hoàn tất nếu chưa tích hợp được đầu vào bắt buộc.

### 13.4. Tích hợp và dữ liệu

**Phụ thuộc:** contract API, mapping, hệ thống nguồn, quyền kết nối, mã đối tác, dữ liệu thử và owner đối soát.

**Nếu chưa đạt:** mock interface, chuẩn bị dữ liệu ẩn danh, kiểm tra mapping và xử lý lỗi; sau khi đầu vào thật sẵn sàng phải chạy SIT end-to-end và đối soát lại. Không dùng mock làm bằng chứng kết nối production-ready.

### 13.5. SIT/UAT và đào tạo

**Phụ thuộc:** môi trường ổn định, test data, script, vai trò, tiêu chí pass/fail, lỗi đã phân loại, key user có lịch.

**Nếu chưa đạt:** phân tích và chuẩn bị test độc lập; không rút các ca trọng yếu hoặc ký UAT thay người dùng. Lịch UAT phải phản ánh ngày dữ liệu và quyền thực tế sẵn sàng.

### 13.6. Cutover, Go-live và hỗ trợ

**Phụ thuộc:** đối soát cuối, backup/restore, runbook, cửa sổ dừng, quyết định Go/No-Go, lịch trực, đầu mối vendor và BAU.

**Nếu chưa đạt:** diễn tập phần độc lập, kiểm tra tài liệu và nguồn lực; giữ quyết định Go/No-Go mở cho đến khi tiêu chí bắt buộc có bằng chứng. Không chuyển rủi ro chưa xử lý sang đội vận hành bằng một dòng ghi chú.

## 14. Theo dõi kế hoạch sau khi điều chỉnh

### 14.1. Báo cáo tích hợp cần có

- Baseline và forecast hiện tại cho các mốc quan trọng.
- Các dependency đang At risk/Blocked, owner, hạn, forecast và tiêu chí còn thiếu.
- Đường găng hiện tại, float đã tiêu thụ và buffer còn lại.
- Việc đã hoàn tất có bằng chứng, việc đang làm và việc phụ thuộc chưa thể mở.
- Tác động đến chi phí, nguồn lực, scope, chất lượng, vendor và lịch rollout.
- Quyết định đang chờ, người có thẩm quyền và hạn ra quyết định.
- Các cổng chất lượng bị ảnh hưởng và điều kiện để khôi phục.

### 14.2. Chỉ số cảnh báo

| Chỉ số | Cách theo dõi | Ý nghĩa |
| --- | --- | --- |
| Số dependency quá hạn | Đếm dependency có forecast sau due date | Nhìn thấy phụ thuộc chưa đáp ứng |
| Dependency trên đường găng | Số dependency ảnh hưởng critical path | Ưu tiên điều phối |
| Float còn lại | Ngày dự trữ của chuỗi công việc/mốc | Đánh giá khả năng hấp thụ chậm trễ |
| Thời gian chờ quyết định | Từ lúc trình đến lúc có quyết định hợp lệ | Phát hiện điểm nghẽn quản trị |
| Tỷ lệ dependency đóng đúng hạn | Số dependency đạt tiêu chí trước hạn / tổng đến hạn | Đo chất lượng cam kết và phối hợp |
| Số lần thay đổi baseline | Đếm theo nguyên nhân, giai đoạn và mốc | Phát hiện lập kế hoạch yếu hoặc phạm vi bất ổn |
| Rework do đầu vào chưa ổn định | Giờ/công việc phải làm lại vì phụ thuộc sai/chưa duyệt | Lượng hóa chi phí gián tiếp |
| Buffer đã tiêu thụ | Số ngày đệm đã dùng và còn lại | Cảnh báo Go-live không còn khoảng dự phòng |

Không đánh giá nhà cung cấp chỉ bằng tỷ lệ giao đúng hạn nếu tiêu chí chất lượng chưa rõ. Một đầu vào giao đúng ngày nhưng sai cấu trúc dữ liệu vẫn là dependency chưa đạt.

### 14.3. Nhịp họp và nguyên tắc escalations

- **Hằng ngày ở giai đoạn cao điểm:** xem các dependency chặn công việc trong 1–3 ngày tới, phân công hành động.
- **Hằng tuần:** PMO cập nhật mạng công việc, forecast, RAID và quyết định cần chuyển cấp.
- **Theo cổng chất lượng:** xác nhận bằng chứng của phụ thuộc bắt buộc trước khi ký SIT/UAT/cutover.
- **Đột xuất:** chuyển cấp khi ảnh hưởng đường găng, an toàn dữ liệu, tài chính trọng yếu, hợp đồng hoặc Go-live.

Mỗi escalated item phải có **người quyết định, câu hỏi cần quyết, phương án, hạn ra quyết định và hậu quả nếu không quyết**. Không dùng cuộc họp để chỉ đọc danh sách việc trễ.

## 15. Tiêu chí Go/No-Go khi phụ thuộc vẫn chưa đạt

Không phải mọi dependency phải đóng tuyệt đối trước Go-live. Một số việc có thể chuyển sang backlog vận hành nếu không ảnh hưởng an toàn, pháp lý, dữ liệu trọng yếu hoặc quy trình cốt lõi và có biện pháp kiểm soát được phê duyệt. Tuy nhiên, tiêu chí phải được xác định trước, không miễn trừ tùy tiện vào ngày cutover.

### 15.1. Bảng đánh giá

| Nhóm | Câu hỏi Go/No-Go | Bằng chứng |
| --- | --- | --- |
| Quy trình trọng yếu | Giao dịch đầu cuối có chạy được và chủ quy trình chấp nhận không? | UAT, kết quả nghiệp vụ và chữ ký |
| Dữ liệu | Master, số dư và dữ liệu mở có đầy đủ/chính xác, chênh lệch có giải thích không? | Biên bản đối soát, báo cáo nguồn–đích |
| Tích hợp | Giao diện quan trọng có giám sát, retry, chống trùng và owner không? | SIT, log, diễn tập lỗi |
| Phân quyền/kiểm soát | Quyền nhạy cảm và SoD đã được kiểm tra, ngoại lệ có phê duyệt không? | Ma trận role, kết quả test và phê duyệt |
| Vận hành | Runbook, người trực, escalation, backup/restore và hỗ trợ vendor sẵn sàng không? | Diễn tập, lịch trực, biên bản bàn giao |
| Phụ thuộc bên ngoài | Các cam kết vendor, hóa đơn điện tử, ngân hàng, WMS có sẵn sàng không? | Xác nhận kỹ thuật và đầu mối hỗ trợ |
| Rủi ro tồn | Có issue trọng yếu nào chưa được giải quyết hoặc chấp nhận đúng thẩm quyền? | Risk acceptance, owner, hạn và kiểm soát bù |

### 15.2. Không dùng “Go có điều kiện” để lách kiểm soát

Một quyết định Go có điều kiện chỉ hợp lệ khi:

- Điều kiện chưa đạt **không phải** tiêu chí bắt buộc theo quy định/chính sách hoặc gate đã phê duyệt.
- Rủi ro, tác động và phạm vi được mô tả rõ; người có thẩm quyền chấp nhận.
- Có biện pháp bù, owner, hạn, cách theo dõi và phương án dừng/khôi phục.
- Các bên vận hành và hỗ trợ biết rõ trách nhiệm, không bị nhận một nghĩa vụ chưa được cấp nguồn lực.

Nếu thiếu đối soát số dư trọng yếu, không kiểm soát được quyền nhạy cảm hoặc chưa có cách khôi phục dữ liệu cần thiết, cần đánh giá No-Go hoặc dời mốc theo thẩm quyền, không đổi tên trạng thái để báo cáo xanh.

## 16. Tình huống tổng hợp: dữ liệu và tích hợp cùng trễ trước SIT

### 16.1. Bối cảnh giả định

Một dự án ERP thương mại có các luồng mua hàng, kho, bán hàng, tài chính và kết nối WMS. Theo kế hoạch, SIT liên phòng ban bắt đầu sau khi mapping dữ liệu và API WMS được chấp nhận. Trước ngày SIT:

- Chủ dữ liệu chưa ký mapping 12 mã đơn vị tính; trong đó 3 mã ảnh hưởng mặt hàng đang có giao dịch.
- Nhà cung cấp WMS đã mở endpoint nhưng chưa cấp quyền gửi bản tin nhận hàng ở sandbox.
- Key user kho đã được mời UAT nhưng đang tham gia kiểm kê, chỉ có thể tham gia sau 5 ngày làm việc.
- PMO thấy build một phần hoàn tất và đề nghị vẫn giữ ngày SIT ban đầu.

### 16.2. Cách phân tích

**Bước 1 – Tách ba dependency.** DEP-DATA: mapping đơn vị tính; DEP-INT: quyền và dữ liệu gửi/nhận ở WMS; DEP-RES: thời gian key user kho. Không gộp thành một issue “SIT bị trễ” vì owner và phương án khác nhau.

**Bước 2 – Đánh giá mức chặn.** Mapping của 3 mã đang có giao dịch là điều kiện để số lượng/tồn kho chính xác; quyền gửi bản tin là điều kiện để SIT tích hợp thực sự; key user kho là điều kiện để UAT nghiệp vụ được xác nhận. Các phần test độc lập khác có thể chuẩn bị, nhưng không thay thế ba điều kiện này.

**Bước 3 – Phân loại công việc có thể chạy song song.** Nhóm IT có thể kiểm tra endpoint, chứng thư và log; nhóm dữ liệu có thể làm sạch các mã không tranh chấp; PMO chuẩn bị script và test case; nhóm kho bố trí người thay thế có đủ thẩm quyền hoặc chốt lại lịch. Không được dùng đơn vị tính giả để chạy pass rồi áp dụng cho dữ liệu thật mà không kiểm tra.

**Bước 4 – Cập nhật forecast và phương án.** Nếu mapping và quyền sandbox hoàn tất trong 3 ngày, có thể giữ phần SIT kỹ thuật theo lịch mới nhưng dời các ca phụ thuộc kho. Nếu key user không thể tham gia, cần bố trí người thay thế được chủ quy trình xác nhận hoặc điều chỉnh lịch UAT. PMO tính lại đường găng và buffer trước khi kết luận ngày Go-live.

**Bước 5 – Trình quyết định.** Chủ dự án chọn phương án dựa trên chi phí, thời gian và rủi ro. Nếu thay đổi mốc baseline hoặc phân bổ nguồn lực vượt quyền, trình ban chỉ đạo. Không ký SIT exit cho phần WMS chưa có bản tin thật và không ký UAT kho nếu chưa có người dùng hợp lệ xác nhận.

### 16.3. Bằng chứng để đóng từng dependency

| Dependency | Bằng chứng đóng |
| --- | --- |
| DEP-DATA | Bảng mapping có phiên bản, 12 mã được owner xác nhận, 3 mã ảnh hưởng giao dịch được test quy đổi |
| DEP-INT | Tài khoản/quyền sandbox, bản tin mẫu gửi/nhận, log và phản hồi; thử retry/chống trùng |
| DEP-RES | Lịch tham gia được xác nhận, người thay thế được ủy quyền, script và thời gian thực hành |

Kết luận không dựa vào phần trăm build. Chỉ khi các dependency đã được đáp ứng hoặc được xử lý theo ngoại lệ hợp lệ mới có thể mở các ca phụ thuộc và cập nhật cổng chất lượng.

## 17. Mẫu biên bản điều chỉnh lộ trình

Một biên bản gọn nhưng đủ dùng có thể gồm:

1. **Thông tin:** mã dự án, ngày họp, phiên bản baseline, các bên tham gia.
2. **Phụ thuộc:** ID, mô tả, provider/receiver, hạn, trạng thái, bằng chứng còn thiếu.
3. **Nguyên nhân:** sự kiện, thời điểm phát hiện, điều kiện chưa đạt, ai xác minh.
4. **Tác động:** công việc trước/sau, đường găng, float, Go-live, rollout, chi phí, nguồn lực, chất lượng và vận hành.
5. **Phương án:** ít nhất hai phương án, ưu/nhược, rủi ro và điều kiện.
6. **Đề xuất:** phương án PMO/chủ dự án khuyến nghị, lý do và tiêu chí thành công.
7. **Quyết định:** người có thẩm quyền, kết quả, điều kiện, ngày hiệu lực, baseline mới nếu có.
8. **Hành động:** owner, deadline, bằng chứng, người nhận và lịch rà soát.
9. **Truyền thông:** nhóm bị ảnh hưởng, thông điệp, kênh và thời điểm thông báo.

## 18. Bài tập thực hành

### 18.1. Đề bài

Một dự án ERP có mốc Go-live dự kiến **ngày làm việc 31**. Kế hoạch tích hợp gồm:

| Công việc | Thời lượng | Quan hệ |
| --- | ---: | --- |
| Chốt mapping dữ liệu | 5 ngày | Ngày 1–5 |
| Môi trường API sẵn sàng | Mốc | Dự kiến ngày 6 |
| Build giao diện | 6 ngày | Ngày 7–12, sau mapping và API |
| SIT | 4 ngày | Ngày 13–16, sau build |
| UAT | 7 ngày | Ngày 17–23, sau SIT, dữ liệu và key user sẵn sàng |
| Diễn tập cutover | 3 ngày | Ngày 24–26, sau UAT exit và đối soát |
| Buffer | 4 ngày | Ngày 27–30 |
| Go-live | Mốc | Ngày 31 |

Trước ngày build, nhà cung cấp thông báo API sandbox chỉ sẵn sàng vào **ngày làm việc 11**. Mapping hoàn tất ngày 5. Kế hoạch còn **4 ngày buffer** trước Go-live. Nhóm dữ liệu đề xuất chạy mock test trong lúc chờ; nhóm nghiệp vụ muốn bỏ một số ca ngoại lệ để giữ lịch.

Hãy trả lời:

1. Build có thể bắt đầu sớm nhất ngày nào nếu cần cả mapping và API?
2. API trễ bao nhiêu ngày so với kế hoạch, và có bao nhiêu ngày float giữa API và ngày bắt đầu build theo dữ kiện?
3. Nếu build, SIT, UAT và cutover giữ nguyên thời lượng, hãy tính ngày kết thúc mới và xem buffer còn đủ không.
4. Những công việc nào có thể chạy song song khi chờ API? Những ca nào mock test không thay thế được?
5. Có nên bỏ các ca ngoại lệ để giữ ngày Go-live không? Vì sao?
6. Hãy lập một dependency register cho API và đề xuất phương án cùng điều kiện chuyển cấp.

### 18.2. Gợi ý tự đối chiếu

- Mapping hoàn tất ngày 5, API theo baseline sẵn sàng ngày 6, nên build bắt đầu ngày 7. API thực tế ngày 11; **build sớm nhất ngày 12** nếu tính ngày làm việc kế tiếp sau khi nhận đủ đầu vào.
- API muộn **5 ngày** so với mốc ngày 6. Nhánh API không có float trước khi build vì build dự kiến bắt đầu ngay ngày kế tiếp; mapping hoàn tất sớm hơn một ngày nhưng không làm tăng float của API.
- Nếu build bắt đầu ngày 12, 6 ngày build kết thúc ngày 17; SIT 4 ngày kết thúc ngày 21; UAT 7 ngày kết thúc ngày 28; cutover 3 ngày kết thúc ngày 31. Buffer 4 ngày của baseline (ngày 27–30) đã bị tiêu thụ hết và còn thiếu 1 ngày; theo quy ước ngày làm việc liên tục, Go-live sớm nhất chuyển sang **ngày 32**, trễ 1 ngày so với baseline. Lịch thật cần tính lại theo ngày nghỉ và nguồn lực.
- Có thể chuẩn bị script, test data, quyền, mapping, kiểm tra kết nối nội bộ và mock contract. Mock không chứng minh API thật, quyền thật, retry, hiệu năng và đối soát nguồn–đích.
- Không bỏ ca ngoại lệ trọng yếu chỉ để giữ ngày. Có thể sắp xếp lại hoặc chia đợt nếu quy trình còn lại khép kín và được phê duyệt; nếu không, phải dời mốc.
- Dependency register cần provider, receiver, endpoint/quyền/dữ liệu mẫu, due/forecast, owner, công việc successor, tiêu chí nhận, float, phương án, escalation và bằng chứng đóng.

## 19. Sai lầm thường gặp khi điều chỉnh lộ trình

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ đổi ngày trong Gantt | Không xử lý nguyên nhân, phụ thuộc tiếp tục trễ | Cập nhật dependency register, owner, tiêu chí và forecast |
| Cộng toàn bộ số ngày trễ vào Go-live | Đánh giá sai float và buffer | Tính lại mạng công việc và đường găng |
| Giữ baseline bằng cách bỏ test | Rủi ro dữ liệu, tích hợp và vận hành chuyển sang production | Bảo vệ gate chất lượng; chọn phương án hợp lệ |
| Cho công việc chạy song song dù đầu vào chưa ổn định | Rework, sai dữ liệu và kiểm thử không có giá trị | Xác định điều kiện đầu vào tối thiểu, version và phạm vi mock |
| Dựa vào ngày hứa của vendor | Forecast thiếu căn cứ | Yêu cầu evidence, owner và ngày có cơ sở |
| Không cập nhật lịch key user và BAU | UAT, đào tạo và vận hành thiếu người | Đưa nguồn lực nghiệp vụ vào mạng phụ thuộc |
| Chia rollout chỉ để né phụ thuộc | Hai hệ thống và dữ liệu không đối soát được | Kiểm tra tính độc lập end-to-end và phê duyệt |
| Thay đổi baseline không có quyết định | Mất khả năng kiểm soát cam kết | Duy trì baseline version, CR và decision log |
| Không truyền thông cho đơn vị bị ảnh hưởng | Các nhóm vẫn làm theo lịch cũ | Phát hành một kế hoạch tích hợp được kiểm soát |
| Đóng dependency khi mới nhận file | Đầu vào chưa chắc dùng được | Người nhận kiểm tra và ký tiêu chí chấp nhận |

## 20. Checklist điều chỉnh lộ trình khi phụ thuộc chưa đạt

- [ ] Đã ghi rõ dependency ID, đầu vào, provider, receiver, owner và công việc bị ảnh hưởng.
- [ ] Đã xác minh nguyên nhân, ngày cam kết, forecast và bằng chứng còn thiếu.
- [ ] Đã phân biệt assumption, risk, issue, constraint và dependency.
- [ ] Đã xác định quan hệ công việc, đường găng, float và buffer.
- [ ] Đã đánh giá tác động đến lịch, chi phí, nguồn lực, phạm vi, chất lượng, dữ liệu và vận hành.
- [ ] Đã xác định phần công việc có thể chạy song song và điều kiện sử dụng mock/workaround.
- [ ] Không bỏ kiểm thử, đối soát, phân quyền hoặc gate bắt buộc để giữ ngày.
- [ ] Đã so sánh phương án khôi phục, sắp xếp lại, tăng nguồn lực, chia đợt hoặc dời mốc.
- [ ] Có đánh giá rủi ro và chi phí của từng phương án.
- [ ] Quyết định được trình đúng cấp và có biên bản/change request.
- [ ] Baseline, forecast, dependency register, RAID, lịch nguồn lực và kế hoạch rollout được cập nhật nhất quán.
- [ ] Các phòng ban, vendor, đối tác và đội vận hành đã nhận lịch mới.
- [ ] Dependency chỉ được đóng sau khi người nhận chấp nhận đầu ra bằng chứng.
- [ ] Go/No-Go phản ánh các phụ thuộc bắt buộc còn mở và rủi ro được chấp nhận hợp lệ.

**Nguyên tắc cần nhớ:** khi một phụ thuộc chưa được đáp ứng, trước hết phải biết **đầu vào nào thiếu, ai chịu trách nhiệm cung cấp, công việc nào thật sự bị chặn và còn bao nhiêu độ dự trữ**. Sau đó mới chọn cách phục hồi, sắp xếp lại, chia rollout hoặc dời mốc. Một lộ trình mới chỉ đáng tin khi có mạng công việc cập nhật, quyết định đúng thẩm quyền, tiêu chí chất lượng được bảo vệ và bằng chứng xác nhận từng phụ thuộc đã được đáp ứng.
