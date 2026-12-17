# Lựa chọn đổi quy trình, cấu hình, mở rộng hoặc giữ hệ thống ngoài trong phân tích fit-gap ERP

## 1. Bản chất của quyết định xử lý gap

Trong dự án **ERP_IMPLEMENTATION**, doanh nghiệp không chỉ lựa chọn và cài đặt phần mềm. Dự án còn khảo sát chênh lệch, thiết kế quy trình, tích hợp, phân quyền, chuyển đổi và đối soát dữ liệu, kiểm thử liên phòng ban, nghiệm thu, chuyển đổi hệ thống và hỗ trợ vận hành. Khi một nhu cầu không được đáp ứng ngay bằng cách vận hành chuẩn của ERP, nhóm triển khai phải quyết định **thay đổi cách làm, cấu hình phần mềm, phát triển thêm khả năng hay duy trì một hệ thống ngoài ERP**.

Một quyết định xử lý gap có thể làm thay đổi nhiều năm vận hành: cấu hình có thể giảm thao tác thủ công; tùy chỉnh thiếu kiểm soát khiến nâng cấp khó khăn; giữ hệ thống cũ có thể bảo toàn năng lực chuyên sâu nhưng tạo thêm giao diện và chi phí đối soát; thay đổi quy trình thiếu đồng thuận có thể khiến người dùng quay lại bảng tính. Vì vậy, **đóng một gap** không có nghĩa chỉ chọn phương án “hệ thống có làm được không”, mà phải chứng minh **quy trình và kiểm soát đầu cuối sẽ đạt kết quả gì, ai chịu trách nhiệm và chi phí/rủi ro vòng đời ra sao**.

Sau bài này, người học có thể:

1. Phân biệt **gap thực sự** với thiếu cấu hình, thiếu quyền, thiếu dữ liệu thử hoặc hiểu nhầm quy trình.
2. Xây dựng và so sánh bốn phương án: **đổi quy trình (process change)**, **cấu hình (configuration)**, **mở rộng/tùy chỉnh (extension/customization)**, **giữ hệ thống ngoài (retain external system)**.
3. Dùng các điều kiện chặn và ma trận đánh giá để quyết định có bằng chứng, thay vì chọn theo sở thích của bộ phận hoặc nhà cung cấp.
4. Phân tích tác động tới dữ liệu, tích hợp, bảo mật/SoD, ngân sách, tiến độ, bảo trì, kiểm thử, cutover và vận hành.
5. Tạo **fit-gap decision record** đủ rõ để chủ quy trình phê duyệt, đội triển khai thực hiện và QA truy vết sang SIT/UAT.

## 2. Không phải mọi khác biệt đều là gap

**Fit** là khi hành vi của giải pháp, với cấu hình và điều kiện triển khai phù hợp, đáp ứng tiêu chí nghiệp vụ đã được phê duyệt. **Gap** là chênh lệch có ý nghĩa giữa kết quả cần đạt và khả năng/quy trình được kiểm chứng, cần một quyết định xử lý. Một “chức năng chưa thấy trong buổi demo” chỉ là **khoảng trống bằng chứng** nếu chưa xác định rõ phiên bản, quyền người dùng và cấu hình.

| Quan sát ban đầu | Phân loại cần kiểm tra | Việc làm trước khi ra quyết định |
|---|---|---|
| Người dùng không thấy nút duyệt trên màn hình | Có thể do role hoặc trạng thái chứng từ | Kiểm tra role matrix, điều kiện workflow, quyền theo pháp nhân. |
| ERP không hiện dữ liệu vật tư của kho thứ hai | Có thể do cấu hình kho hoặc dữ liệu master | Đối chiếu phân quyền, tổ chức kho, mapping và đồng bộ. |
| Người dùng muốn giữ mẫu Excel từng bộ phận | Có thể là thói quen, chưa phải yêu cầu kinh doanh | Xác nhận báo cáo nào bắt buộc, ai dùng và tiêu chí đầu ra. |
| Tài liệu mô tả tính năng nhưng sandbox chưa chạy được | Gap bằng chứng, chưa kết luận product gap | Ghi edition/release, prerequisite, quyền, cấu hình và test còn thiếu. |
| Một chức năng chuẩn gây xung đột quy định hoặc kiểm soát bắt buộc | Có thể là gap thực sự | Chủ kiểm soát và nghiệp vụ thẩm định điều kiện, phương án và rủi ro. |
| Hệ thống cũ hỗ trợ nghiệp vụ rất chuyên biệt, ERP mới chưa có luồng tương đương | Gap có thể dẫn tới extension hoặc hệ thống ngoài | So kết quả nghiệp vụ, khả năng tích hợp, TCO, kế hoạch hỗ trợ lâu dài. |

### 2.1. Mô tả gap đủ rõ

Một gap nên trả lời: **“Trong bối cảnh nào, vai trò nào không đạt được kết quả nào, theo tiêu chí gì, trên phiên bản/cấu hình đã kiểm tra nào, và hệ quả kinh doanh là gì?”**

Ví dụ chưa đạt: “ERP không có duyệt mua hàng.”

Ví dụ có thể kiểm chứng: “Với pháp nhân TM01, yêu cầu mua trên 200 triệu VND phải được người có thẩm quyền cấp điều hành duyệt, đồng thời người tạo không được tự duyệt. Trong sandbox ERP-X giả định, cấu hình kiểm thử hiện mới áp dụng quy tắc theo phòng ban và chưa kiểm tra điều kiện giá trị. Yêu cầu REQ-PR-07 chưa được chứng minh; cần chạy thử điều kiện giá trị và SoD trước khi kết luận đây là product gap.”

**Nguồn sự thật của yêu cầu** là chính sách/quy trình đã được chủ sở hữu xác nhận; **nguồn bằng chứng của khả năng phần mềm** là kết quả thử trên đúng sản phẩm/edition/release hoặc tài liệu có ghi điều kiện áp dụng. Hai nguồn này cần được lưu riêng.

## 3. Bốn hướng xử lý và sự khác nhau

### 3.1. Phương án A – Đổi quy trình để dùng cách làm chuẩn

**Process change** là điều chỉnh thao tác, vai trò, chuỗi phê duyệt hoặc chính sách được phép thay đổi để phù hợp quy trình chuẩn của ERP mà vẫn đạt mục tiêu kinh doanh và yêu cầu kiểm soát.

Ví dụ: trước đây bộ phận bán hàng nhập mã lý do trả hàng bằng mô tả tự do; ERP chuẩn yêu cầu chọn từ danh mục lý do được duyệt. Nếu danh mục bao phủ trường hợp thực tế và chủ quy trình chấp nhận, có thể **chuẩn hóa quy trình** thay vì phát triển một màn hình nhập tự do riêng.

**Phù hợp khi:** khác biệt chủ yếu là thói quen/biểu mẫu cũ, quy trình chuẩn có kiểm soát tốt hơn, không vi phạm yêu cầu pháp lý hoặc điều khoản hợp đồng và chi phí đào tạo hợp lý.

**Rủi ro:** người dùng không chấp nhận, thay đổi làm gián đoạn nghiệp vụ liên phòng ban, mất kiểm soát đặc thù hoặc chuyển phần việc sang xử lý thủ công ngoài ERP. Cần cập nhật SOP, mô tả vai trò, đào tạo, KPI và kịch bản UAT. Không “ép người dùng theo chuẩn” khi chuẩn đó không đáp ứng một yêu cầu bắt buộc.

### 3.2. Phương án B – Cấu hình các khả năng có sẵn

**Configuration** sử dụng tham số, workflow, ma trận duyệt, rule, trường dữ liệu hoặc cấu trúc tổ chức đã được sản phẩm hỗ trợ, theo cơ chế nâng cấp của edition đang dùng.

Ví dụ: khai báo ngưỡng duyệt PO theo pháp nhân và giá trị, phân quyền theo cost center, dung sai đối chiếu hóa đơn, tài khoản kế toán hoặc điều kiện khóa kỳ nếu **đã xác minh rằng edition đó hỗ trợ cách cấu hình tương ứng**.

**Phù hợp khi:** sản phẩm có chức năng phù hợp được tài liệu hoặc sandbox xác nhận; cần thay đổi hành vi bằng tham số/workflow có quản trị; mức độ phức tạp và kiểm thử vẫn kiểm soát được.

**Rủi ro:** cấu hình chồng chéo, khó hiểu thứ tự ưu tiên rule, dùng extension ẩn bên trong bộ cấu hình, quản lý phiên bản kém hoặc khi thay đổi ở pháp nhân này ảnh hưởng pháp nhân khác. Cần **configuration workbook**, owner, môi trường kiểm thử, quy trình vận chuyển thay đổi và test hồi quy.

### 3.3. Phương án C – Mở rộng hoặc tùy chỉnh giải pháp

**Extension/customization** là bổ sung khả năng ngoài cấu hình chuẩn đã được xác minh, chẳng hạn phát triển ứng dụng bổ trợ, plugin, API, biểu mẫu tính toán đặc thù hoặc logic xử lý. Có thể chọn mở rộng **được hỗ trợ bởi nền tảng** để giảm tác động lõi, nhưng tính “clean core”, khả năng mở rộng và giới hạn hỗ trợ cần được nhà cung cấp xác nhận cho edition/release cụ thể.

Ví dụ: quy tắc tính giá phí chuyên biệt không có trong cấu hình chuẩn và bắt buộc kiểm soát tự động trước ghi nhận hóa đơn. Sau khi chủ nghiệp vụ và kiến trúc chứng minh giải pháp chuẩn không đạt, nhóm có thể đề xuất một extension với API, test và owner rõ.

**Phù hợp khi:** yêu cầu có giá trị hoặc tính bắt buộc cao, thay đổi quy trình không hợp lệ, cấu hình chưa đáp ứng, phạm vi phát triển được đóng gói và kiểm thử được, còn có khả năng bảo trì/nâng cấp.

**Rủi ro:** tăng thời gian triển khai, phụ thuộc đối tác, lỗi bảo mật, nâng cấp phá tương thích, performance, vận hành và chi phí duy trì. Mỗi extension cần đặc tả, thiết kế kiến trúc, tiêu chí chấp nhận, mã nguồn/tài liệu/quyền sử dụng, kế hoạch kiểm thử, giám sát, hỗ trợ và đường thoát khi sản phẩm chuẩn sau này có chức năng tương đương.

### 3.4. Phương án D – Giữ hệ thống ngoài ERP và tích hợp

**Retain external system** là để một ứng dụng chuyên dụng hoặc hệ thống cũ tiếp tục thực hiện chức năng đã được phê duyệt, còn ERP nhận/chuyển những dữ liệu và sự kiện cần thiết qua giao diện có kiểm soát.

Ví dụ: doanh nghiệp tiếp tục dùng một hệ thống quản lý kho chuyên dụng hỗ trợ thao tác máy quét ngoại tuyến, trong khi ERP giữ PO, công nợ và sổ cái. Quyết định chỉ hợp lý nếu xác định rõ **hệ thống chủ của tồn kho/giao dịch**, thời điểm chuyển quyền sở hữu dữ liệu, cơ chế phát lại an toàn và đối soát.

**Phù hợp khi:** chức năng chuyên sâu đã vận hành ổn định, ERP không có khả năng tương đương trong phạm vi/tiến độ, chi phí hoặc rủi ro thay thế cao, hệ thống ngoài còn vòng đời hỗ trợ và có thể tích hợp đáng tin cậy.

**Rủi ro:** hai nguồn sự thật, chênh lệch giao dịch, trễ tích hợp, chi phí hai hệ thống, nhiều hợp đồng SLA, phân quyền xuyên hệ thống và phụ thuộc nền tảng cũ. Phải có **target architecture**, hợp đồng dữ liệu, monitoring, đối soát, cơ chế khôi phục và chiến lược ngừng dùng về sau.

### 3.5. Bảng so sánh nhanh

| Tiêu chí | Đổi quy trình | Cấu hình | Mở rộng/tùy chỉnh | Giữ hệ thống ngoài |
|---|---|---|---|---|
| Đối tượng thay đổi chính | Cách làm, vai trò, SOP | Tham số/rule/workflow có sẵn | Logic hoặc ứng dụng được phát triển | Ranh giới hệ thống và tích hợp |
| Tác động người dùng | Thường đáng kể | Từ thấp đến trung bình | Tùy thiết kế UX | Thêm thao tác hoặc điểm phối hợp giữa hệ thống |
| Phụ thuộc kỹ thuật | Thường ít hơn | Phụ thuộc tính năng edition | Phụ thuộc mã, API, kỹ sư và nâng cấp | Phụ thuộc interface, SLA, vòng đời hệ thống ngoài |
| Bằng chứng cần có | Đồng thuận quy trình, UAT, đào tạo | Workbook cấu hình và test rule | Đặc tả, code review, bảo mật, test, vận hành | Kiến trúc, data ownership, SIT E2E, đối soát |
| Chi phí vòng đời | Đào tạo, vận hành quy trình | Quản trị cấu hình, kiểm thử | Xây dựng, nâng cấp, bảo trì, hỗ trợ | Giấy phép hai bên, tích hợp, vận hành, nâng cấp |
| Điều kiện không thể bỏ qua | Không vi phạm bắt buộc | Sản phẩm thực sự hỗ trợ rule | Có chủ sở hữu và khả năng bảo trì | Có nguồn sự thật, idempotency, SLA và đối soát |

**Không có một thứ tự “luôn ưu tiên A rồi B rồi C rồi D” áp dụng cho mọi gap.** Khả năng chuẩn có thể là phương án tốt nếu đạt yêu cầu, nhưng một chức năng kiểm soát bắt buộc vẫn cần được giữ đúng dù phải cấu hình hay mở rộng. Mức ưu tiên được xác định theo bằng chứng, ảnh hưởng và ràng buộc thực tế.

## 4. Quy trình ra quyết định fit-gap có kiểm soát

~~~mermaid
flowchart TD
    A["Ghi GAP-ID, nhu cầu, quy trình và tiêu chí"] --> B["Xác minh trên đúng edition/release, role và cấu hình"]
    B --> C{"Đủ bằng chứng xác nhận gap thực sự?"}
    C -->|Chưa| D["Ghi Evidence gap; bổ sung demo/tài liệu/test"]
    D --> B
    C -->|Có| E["Đề xuất A: đổi quy trình; B: cấu hình; C: mở rộng; D: giữ ngoài"]
    E --> F["Thẩm định nghiệp vụ, kiểm soát, kiến trúc, dữ liệu, tài chính"]
    F --> G{"Phương án đạt mọi điều kiện bắt buộc?"}
    G -->|Không| H["Loại hoặc sửa phương án và thử lại"]
    H --> E
    G -->|Có| I["So sánh chi phí vòng đời, rủi ro, thời gian và giá trị"]
    I --> J["Cấp có thẩm quyền chọn và ghi điều kiện"]
    J --> K["Cập nhật baseline, SOW/CR, kiến trúc, backlog, test, đào tạo"]
    K --> L["SIT/UAT và xác minh điều kiện trước go-live"]
~~~

Quy trình thực tế:

1. **Thu thập yêu cầu:** ghi mã, chủ quy trình, nguyên nhân, tình huống chuẩn/ngoại lệ, tiêu chí chấp nhận, pháp nhân liên quan.
2. **Kiểm chứng hiện trạng:** khảo sát as-is, tác động tài chính/kiểm soát, dữ liệu mẫu, thời điểm và tần suất nghiệp vụ.
3. **Xác minh khả năng giải pháp:** demo/sandbox trên đúng phiên bản, cấu hình và phân quyền; tách kết quả đã chạy với nội dung chỉ có trong tài liệu.
4. **Tạo các phương án khả thi:** tối thiểu xem xét bốn hướng ở mức hợp lý, nêu lý do loại sớm nếu một hướng rõ ràng không phù hợp.
5. **Thẩm định liên chức năng:** chủ quy trình, CNTT/kiến trúc, dữ liệu, an ninh/kiểm soát, tài chính, vận hành và đối tác đánh giá các ảnh hưởng.
6. **Loại phương án không đáp ứng điều kiện bắt buộc**, sau đó đánh giá các phương án còn lại theo cùng thang và giả định.
7. **Phê duyệt và đóng baseline:** người có thẩm quyền quyết định, ghi điều kiện chấp nhận, phiên bản thiết kế, chủ xử lý và mốc kiểm chứng.
8. **Triển khai và hậu kiểm:** liên kết quyết định tới cấu hình/mã nguồn/giao diện, SIT/UAT, migration, cutover, hypercare và KPI vận hành.

Với gap xuyên phòng ban, một chủ quy trình chỉ có thể xác nhận phần mình quản lý. Cấp chốt thiết kế liên phòng ban phải được điều lệ dự án chỉ định; quyết định có thể cần các chữ ký bắt buộc từ tài chính hoặc chủ kiểm soát trước khi có hiệu lực.

## 5. Đánh giá điều kiện bắt buộc trước khi dùng điểm số

Một phương án có giá thành thấp và chức năng hấp dẫn vẫn **không hợp lệ** nếu gây vi phạm pháp lý, không bảo vệ dữ liệu hoặc không đáp ứng kiểm soát trọng yếu. Dùng **gate pass/fail** trước khi chấm điểm:

| Nhóm điều kiện | Câu hỏi bắt buộc | Người xác nhận |
|---|---|---|
| Pháp lý và địa phương hóa | Phương án có đáp ứng nghĩa vụ chứng từ, lưu trữ, thuế, báo cáo hoặc bảo vệ dữ liệu thực sự áp dụng không? | Pháp chế/thuế/tài chính và người chịu trách nhiệm tuân thủ. |
| Kiểm soát nội bộ và phân quyền | Có duy trì phê duyệt, SoD, audit trail, phân tách người lập và người duyệt, kiểm soát thông tin nhạy cảm không? | Chủ quy trình, kiểm soát nội bộ, an ninh. |
| Dữ liệu tài chính và đối soát | Có bảo toàn định danh, số dư, open items, lịch sử, quyền sở hữu dữ liệu và đối soát nguồn–đích không? | Finance/Data Owner. |
| An toàn thông tin | API, lưu trữ, quyền tài khoản dịch vụ, nhật ký, bí mật và năng lực phục hồi đạt chính sách được áp dụng không? | IT Security/Architecture. |
| Khả năng vận hành cốt lõi | Quy trình trọng yếu có người chịu trách nhiệm, SLA/khả năng phục hồi và xử lý lỗi đủ để vận hành không? | Chủ nghiệp vụ/IT Operations. |
| Mốc thời gian và phạm vi tối thiểu | Phương án có thể sẵn sàng cho phạm vi go-live được phê duyệt hoặc có lộ trình phân kỳ hợp lệ không? | PMO/Sponsor theo thẩm quyền. |

Không tự chọn “chấp nhận rủi ro” cho một yêu cầu pháp lý không được phép miễn trừ. Nếu một rủi ro được phép chấp nhận có điều kiện, phải xác định **chủ rủi ro có thẩm quyền, biện pháp bù đắp, thời hạn, bằng chứng và điều kiện mở lại quyết định**.

## 6. Khung đánh giá phương án bằng bằng chứng và chi phí vòng đời

### 6.1. Tiêu chí cần thống nhất trước khi chấm

| Tiêu chí | Câu hỏi cần trả lời | Bằng chứng tối thiểu |
|---|---|---|
| **Business fit** | Hành vi có đạt luồng chuẩn/ngoại lệ và KPI nghiệp vụ không? | Kịch bản demo, policy mapping, kết quả thử, ý kiến chủ quy trình. |
| **Control fit** | Quyền duyệt, SoD, kiểm toán, bảo mật và tuân thủ có đạt không? | Role matrix, kiểm thử âm tính, báo cáo kiểm soát và xác nhận bắt buộc. |
| **TCO vòng đời** | Tổng chi phí xây dựng, chuyển đổi, đào tạo, vận hành, nâng cấp, hỗ trợ và ngừng hệ thống là bao nhiêu? | Báo giá cùng phạm vi, lịch đầu tư, giả định khối lượng và chi phí rủi ro. |
| **Khả năng giao đúng hạn** | Phụ thuộc, kỹ năng, tiến độ SIT/UAT/cutover và độ không chắc chắn ra sao? | Ước lượng có cơ sở, kế hoạch nguồn lực, các mốc kiểm thử. |
| **Khả năng vận hành/nâng cấp** | Ai hỗ trợ, phát hiện lỗi, sửa nhanh, bảo trì sau nâng cấp và thay nhà cung cấp? | RACI vận hành, SLA, tài liệu kiến trúc, dự kiến regression/upgrade. |

**Tổng chi phí sở hữu (TCO)** nên so trên cùng kỳ, ví dụ ba hoặc năm năm, cùng tiền tệ, quy tắc thuế, số pháp nhân, khối lượng giao dịch và tỷ lệ tăng trưởng. Đừng so chi phí phát triển một lần của extension với chi phí thuê bao hằng năm của hệ thống ngoài mà quên vận hành, đào tạo, nâng cấp và chuyển giao.

### 6.2. Công thức chấm minh họa

Chọn thang **0–5** cho từng tiêu chí: 0 = không có bằng chứng/không đạt; 1 = rất yếu; 2 = đáp ứng một phần lớn còn thiếu; 3 = đạt có điều kiện; 4 = tốt với bằng chứng; 5 = đáp ứng rõ và có kiểm chứng. Chỉ chấm những phương án đã **qua gate bắt buộc**.

Giả sử hội đồng chốt trọng số:

| Nhóm | Trọng số |
|---|---:|
| Business fit | **30%** |
| Control fit | **25%** |
| TCO | **15%** |
| Khả năng giao đúng hạn | **15%** |
| Vận hành và nâng cấp | **15%** |
| **Tổng** | **100%** |

**Điểm quy đổi = (điểm tiêu chí / 5) × trọng số tiêu chí**. Tổng điểm tối đa 100. Số liệu minh họa tiếp theo chỉ là mô hình học cách đánh giá, không phải kết quả so sánh sản phẩm ERP thương mại.

## 7. Ví dụ 1: phê duyệt yêu cầu mua nhiều pháp nhân

### 7.1. Bối cảnh giả định của công ty Ánh Dương

Doanh nghiệp **Ánh Dương** triển khai ERP cho **3 pháp nhân**, trung bình **1.200 PR mỗi tháng**. Quy chế mua hàng đã được các bên xác nhận:

- PR có giá trị **đến 50 triệu VND**: quản lý trực tiếp duyệt.
- PR **trên 50 đến 200 triệu VND**: quản lý trực tiếp và đại diện tài chính cùng duyệt.
- PR **trên 200 triệu VND**: cấp điều hành được ủy quyền duyệt theo quy chế; các ý kiến bắt buộc khác vẫn áp dụng.
- **Không người tạo PR nào được tự phê duyệt PR của chính mình**, kể cả khi người đó giữ hai vai trò.
- Người dùng chỉ xem và xử lý chứng từ trong phạm vi **pháp nhân, cost center và quyền** được cấp.

Trong **sandbox ERP-X giả định**, nhóm triển khai xác nhận thông qua test rằng tính năng workflow **có thể cấu hình** tuyến duyệt theo pháp nhân, giá trị, cost center và người duyệt, đồng thời ngăn tự duyệt theo chính sách của bài. Đây là **giả định cụ thể cho ví dụ học**, không phải kết luận về một sản phẩm ERP thực tế.

Chủ quy trình đề nghị “giữ nguyên mẫu Excel cũ và một màn hình duyệt viết riêng”, nhưng chưa có yêu cầu pháp lý nào bắt buộc giữ màn hình đó. Nhóm cần so bốn phương án.

### 7.2. Các phương án

| Phương án | Cách xử lý | Giá trị và giới hạn |
|---|---|---|
| **A – Đổi quy trình** | Bỏ Excel và dùng luồng duyệt ERP chuẩn đơn giản, kết hợp chuẩn hóa SOP. | Ít kỹ thuật, nhưng với giả định của bài **một số ngưỡng nhiều cấp chưa được phản ánh** nếu giữ cấu hình đơn giản; phải kiểm lại gate kiểm soát trước khi chọn. |
| **B – Cấu hình** | Cấu hình workflow theo ngưỡng, pháp nhân/cost center, quyền và quy tắc ngăn tự duyệt. | Đáp ứng chi tiết chính sách trong giả định đã thử; cần quản lý rule và test từng nhánh. |
| **C – Mở rộng** | Viết ứng dụng duyệt chuyên biệt và kết nối ERP. | Có thể bắt chước giao diện Excel nhưng thêm mã, an ninh và chi phí nâng cấp. |
| **D – Giữ ngoài** | Duy trì ứng dụng phê duyệt cũ, đồng bộ PR/trạng thái vào ERP. | Giảm thay đổi người dùng ban đầu nhưng cần đối soát trạng thái và chịu chi phí hai hệ thống. |

Trong ví dụ này, **A ở dạng workflow đơn giản** không được đưa qua gate nếu bỏ sót cấp duyệt trên 200 triệu hoặc cho phép tự duyệt. Có thể sửa A thành một quy trình nghiệp vụ khác **chỉ khi chủ kiểm soát phê duyệt và vẫn đạt quy chế**; nếu không, A chỉ để minh họa phương án phải loại. B, C và D phải chứng minh đầy đủ gate bằng thử nghiệm, đặc biệt dữ liệu pháp nhân và SoD.

### 7.3. So sánh TCO giả định

Đơn vị **triệu VND**, chu kỳ **3 năm**, dữ liệu **giả định để học**. Mục “dự phòng rủi ro” là chi phí dự trù riêng, không phải xác suất rủi ro đã lượng hóa:

| Phương án | Thiết lập và đào tạo ban đầu | Vận hành/bảo trì 3 năm | Dự phòng | Tổng minh họa |
|---|---:|---:|---:|---:|
| A – Đổi quy trình | 80 | 36 | 12 | **128** |
| B – Cấu hình | 120 | 45 | 15 | **180** |
| C – Mở rộng | 240 | 150 | 60 | **450** |
| D – Giữ ngoài | 140 | 210 | 50 | **400** |

Kết quả **128 < 180** không cho phép kết luận A rẻ nhất nên được chọn, bởi A **chưa đạt gate kiểm soát theo mô tả**. Một phương án vi phạm điều kiện chặn không trở thành hợp lệ nhờ chi phí thấp.

### 7.4. Chấm các phương án đáp ứng gate

Giả sử sau PoC đầy đủ, **B, C và D** đều đạt những điều kiện bắt buộc. Hội đồng cho điểm theo rubric ở mục 6. Bảng giữ A để nhận diện nhưng **không chấm chọn** khi chưa đạt gate:

| Nhóm (trọng số) | B – Cấu hình | C – Mở rộng | D – Giữ ngoài |
|---|---:|---:|---:|
| Business fit (30) | 5 → **30** | 5 → **30** | 4 → **24** |
| Control fit (25) | 5 → **25** | 4 → **20** | 3 → **15** |
| TCO (15) | 4 → **12** | 2 → **6** | 3 → **9** |
| Tiến độ (15) | 4 → **12** | 2 → **6** | 3 → **9** |
| Vận hành/nâng cấp (15) | 5 → **15** | 2 → **6** | 2 → **6** |
| **Tổng** | **94/100** | **68/100** | **63/100** |

**Quyết định minh họa:** ưu tiên **B – cấu hình** theo bằng chứng PoC và đánh giá TCO/rủi ro; chủ quy trình và chủ kiểm soát chấp thuận phương án, cấp chốt thiết kế phê duyệt theo điều lệ. Quyết định có điều kiện phải nêu rõ cấu hình workflow, test âm tính về tự duyệt, test ngưỡng 50/200 triệu VND, xác minh quyền theo pháp nhân, trách nhiệm cập nhật SOP và regression sau nâng cấp.

Điểm số không thay thế quyết định quản trị: nếu giả định về khả năng cấu hình trên edition thực không được chứng minh, phải **trả GAP-ID về trạng thái cần xác minh** thay vì sao chép “94/100” sang dự án thật.

## 8. Ví dụ 2: giữ hệ thống quản lý kho bên ngoài có điều kiện

### 8.1. Bối cảnh riêng

Doanh nghiệp **Bình Minh** có kho thường xuyên cần máy quét hoạt động **ngoại tuyến** tại khu vực mất kết nối. Ứng dụng WMS hiện tại thực hiện ghi nhận quét ngoại tuyến và đồng bộ khi có mạng. ERP mới trong phạm vi thử **chưa chứng minh** cách làm tương đương; dữ liệu kho phải chuyển sang ERP để ghi nhận tồn, tính giá, đối soát và báo cáo.

Yêu cầu nghiệp vụ được chủ kho/IT xác nhận trong ví dụ:

- Quét ngoại tuyến phải lưu được **mã giao dịch duy nhất**, mã vật tư, số lượng, lô và thời điểm thực.
- Khi khôi phục mạng, trong **5 phút sau kết nối lại** các giao dịch đủ điều kiện phải được đẩy tới luồng tích hợp; đây là **mục tiêu giả định**, cần đo dưới tải và điều kiện mạng chốt trước.
- Gửi lại cùng một sự kiện không được tạo hai lần nhập/xuất kinh tế.
- Có báo cáo đối soát số lượng theo **kho, mã hàng, lô, giao dịch và ngày nghiệp vụ**; sự kiện lỗi có owner và cách phát lại.

Thay đổi quy trình để bỏ việc quét ngoại tuyến **không khả thi** nếu vùng kho vẫn không có mạng và yêu cầu kiểm đếm tại điểm phát sinh là bắt buộc. Cấu hình ERP chỉ được chọn khi nhà cung cấp chứng minh được offline scanning trong đúng edition/cấu hình. Mở rộng cần đánh giá thời gian phát triển thiết bị, bảo mật và hỗ trợ; giữ WMS ngoài có thể là phương án hợp lý **nếu tích hợp đáng tin cậy**.

### 8.2. Quyết định giữ ngoài cần những ranh giới nào?

| Chủ đề | Quyết định thiết kế bắt buộc |
|---|---|
| **System of record** | Ai sở hữu sự kiện quét vật lý, ai là nguồn chính thức của tồn kế toán, sự kiện nào tạo bút toán? Không để hai hệ cùng tự điều chỉnh tồn mà thiếu quy tắc. |
| **Khóa định danh** | Mỗi lần quét có event ID bất biến; ánh xạ vật tư/kho/lô, số lượng và đơn vị tính ổn định. |
| **Thời điểm nghiệp vụ** | Phân biệt thời điểm quét khi mất mạng với thời điểm ERP nhận dữ liệu để quản lý kỳ kế toán. |
| **Idempotency** | Gửi lại cùng event ID phải được nhận diện, không tạo thêm GR/GI hoặc bút toán. |
| **Thứ tự và lỗi** | Có xử lý cập nhật trái thứ tự, hủy/đảo, mạng chập chờn, hàng đợi lỗi và cơ chế kiểm soát phát lại. |
| **Bảo mật** | Tài khoản dịch vụ quyền tối thiểu, xác thực API, mã hóa, log truy cập và thu hồi credential. |
| **Đối soát** | Báo cáo nguồn–đích theo số lượng và giá trị; chỉ rõ ai xử lý chênh lệch, ngưỡng và thời hạn. |
| **Hỗ trợ** | SLA của đội WMS, tích hợp và ERP, người chịu trách nhiệm end-to-end, escalation khi có sự cố. |
| **Lộ trình thoát** | Điều kiện đánh giá lại sau go-live, khả năng export dữ liệu, thời điểm ngừng WMS nếu phù hợp. |

Ví dụ WMS đã gửi **GR-EVT-105** ghi nhận 25 chiếc. ERP tạo GR thành công nhưng phản hồi timeout. WMS gửi lại **cùng event ID**; kết quả đúng là **một** GR 25 chiếc, không phải 50. Nếu lô khác có một lần nhận thực tế nữa, phải mang **event ID mới**. Kiểm thử cả hai trường hợp trước khi gọi tích hợp đạt.

### 8.3. Kết luận phương án

**Giữ WMS ngoài** chỉ được phê duyệt **có điều kiện**: hoàn thành thiết kế sở hữu dữ liệu, test mất mạng/phát lại, báo cáo reconciliation, SLA giữa hai đội và diễn tập cutover. Nếu những điều kiện này chưa đạt, trạng thái đúng là **phương án đề xuất/chưa đủ bằng chứng**, không phải “đã xử lý xong gap”.

Không dùng ví dụ Bình Minh cộng dồn với dữ kiện Ánh Dương ở mục 7; đây là **hai tình huống độc lập** minh họa hai loại quyết định khác nhau.

## 9. Tác động xuyên hệ thống của từng lựa chọn

### 9.1. Dữ liệu và chuyển đổi

Mỗi lựa chọn đều có câu hỏi dữ liệu riêng:

- **Đổi quy trình:** trường dữ liệu cũ nào bị loại, thông tin bắt buộc nào phải bổ sung, ai làm sạch dữ liệu và có giữ lịch sử không?
- **Cấu hình:** các code list, cost center, pháp nhân, hạn mức hoặc master data nào cần chuẩn hóa và nạp trước?
- **Mở rộng:** extension có tạo thêm bảng/đối tượng dữ liệu không, ai sở hữu, backup, export và chuyển đổi phiên bản thế nào?
- **Giữ ngoài:** master nào là nguồn sự thật, mapping khóa nguồn–đích, thứ tự đồng bộ, chênh lệch dữ liệu và reconciliation ra sao?

Trong dự án ERP, **“dữ liệu đã import thành công” không đồng nghĩa “đã đối soát chính xác”**. Với AP/AR/open PO/open GR hoặc số dư đầu kỳ, phải chốt tổng kiểm soát, tỷ lệ khớp, chênh lệch, ngưỡng trọng yếu, người xác nhận và cách sửa.

### 9.2. Tích hợp, vận hành và quan sát

Với extension hoặc hệ thống ngoài, các yếu tố cần thiết kế:

1. **Hợp đồng giao diện:** event/API/file, schema version, trường bắt buộc, mã pháp nhân, đơn vị tính, tiền tệ và định danh giao dịch.
2. **Kiểm soát tính nhất quán:** phát lại an toàn, xử lý trùng, thứ tự sự kiện, bù trừ/đảo giao dịch và đối soát định kỳ.
3. **Điểm lỗi và phục hồi:** timeout, unavailable, sai mapping, hỏng dữ liệu, chậm xử lý, dead-letter queue và người xử lý.
4. **Bảo mật:** service account, phân quyền, secrets, mã hóa, lưu log, retention theo chính sách, kiểm thử truy cập trái phép.
5. **Hiệu năng và giám sát:** tải giao dịch, độ trễ thực, dashboard, cảnh báo theo SLA/SLO đã duyệt.
6. **Cutover/rollback:** đóng băng thay đổi, xử lý giao dịch đang chuyển, chọn hệ thống nhận lệnh cuối, điểm dừng/khôi phục và đối soát lại.

Đối với phương án cấu hình, cũng phải kiểm việc rule thay đổi có tác động đến giao diện hoặc báo cáo không. “Không viết code” **không đồng nghĩa không cần SIT hồi quy**.

### 9.3. Bảo mật và phân quyền

Một quy trình chạy qua nhiều ứng dụng có thể tạo lỗ hổng khi tài khoản dịch vụ được cấp quá rộng, người duyệt trong hệ thống ngoài không tương ứng vai trò ERP hoặc giao dịch đồng bộ bỏ qua approval. Cần áp dụng nguyên tắc **least privilege**, phân nhiệm (SoD), dấu vết audit và quản trị quyền theo pháp nhân/đơn vị.

Khi hệ thống ngoài là nơi phê duyệt nghiệp vụ, cần xác minh **bằng chứng phê duyệt nào được truyền sang ERP**, trạng thái có thể bị sửa sau đồng bộ không, cách kiểm tra chữ ký/định danh người duyệt và điểm nào phát sinh giao dịch kế toán. Không thể tuyên bố tuân thủ chỉ vì “đã tích hợp API”.

## 10. Từ quyết định fit-gap đến baseline, SOW và kiểm thử

### 10.1. Mẫu Fit-Gap Decision Record

| Trường | Nội dung cần có |
|---|---|
| **GAP-ID / Requirement ID** | Mã duy nhất, liên kết nguồn yêu cầu và kịch bản nghiệp vụ. |
| **Business owner** | Người chịu trách nhiệm giá trị và cách vận hành sau triển khai. |
| **Phạm vi** | Pháp nhân, quy trình, phân hệ, dữ liệu, giao diện, người dùng và release. |
| **As-is / To-be** | Hiện trạng, kết quả mục tiêu, ngoại lệ và kiểm soát bắt buộc. |
| **Chứng cứ fit-gap** | Edition/release, cấu hình, test case, actual vs expected, tài liệu/ảnh/log và giới hạn. |
| **Phương án A/B/C/D** | Mô tả giải pháp, điều kiện loại, ưu/nhược, chi phí vòng đời và phụ thuộc. |
| **Phân tích tác động** | Thiết kế, bảo mật/SoD, dữ liệu, tích hợp, thời gian, chi phí, đào tạo, vận hành. |
| **Phương án chọn** | Cách xử lý và lý do; phương án bị loại cùng căn cứ. |
| **Quyết định/điều kiện** | Người/cấp phê duyệt, ngày, phiên bản, chữ ký bắt buộc, rủi ro còn lại. |
| **Triển khai** | Owner, deliverable, backlog item, milestone, cấu hình/code/interface cần xây. |
| **Nghiệm thu** | Tiêu chí chấp nhận, test case SIT/UAT, bằng chứng, điều kiện chuyển cổng. |
| **Hậu kiểm** | Chỉ số hoạt động, SLA, việc còn mở, ngày đánh giá lại và phương án thoát. |

Kết quả không chỉ là “chọn B”. Với ví dụ Ánh Dương, một dòng quyết định có thể là:

| Trường | Ví dụ |
|---|---|
| GAP-ID | **GAP-PR-014** |
| Yêu cầu | **REQ-PR-07** – duyệt PR theo ngưỡng và pháp nhân; cấm tự duyệt. |
| Bằng chứng | **POC-PR-03**, sandbox ERP-X giả định, cấu hình và phiên bản được lưu trong log. |
| Phương án chọn | **B – Configuration**, qua điều kiện kiểm soát; điểm giả định **94/100**. |
| Phạm vi | 3 pháp nhân, workflow PR, vai trò quản lý/tài chính/điều hành. |
| Điều kiện | Kiểm thử ngưỡng 50/200 triệu, chống tự duyệt và quyền theo cost center; hoàn tất SOP, đào tạo. |
| Phê duyệt | Chủ quy trình mua hàng, chủ kiểm soát và cấp chốt thiết kế theo điều lệ ký trong hồ sơ thực tế. |
| Thực hiện | Functional Lead cấu hình, IT Security soát SoD, Test Lead liên kết SIT/UAT. |
| Kiểm tra lại | Sau thay đổi rule hoặc upgrade phải chạy bộ test hồi quy; giải pháp có owner vận hành. |

### 10.2. Tác động thương mại và hợp đồng

Quyết định fit-gap có thể thay đổi SOW của đối tác:

| Phương án | Những thứ cần khóa vào SOW, backlog hoặc phụ lục |
|---|---|
| Đổi quy trình | SOP, truyền thông, đào tạo, tổ chức vai trò, UAT và tiêu chí áp dụng tại các đơn vị. |
| Cấu hình | Danh mục rule/cấu hình, version, chuyển môi trường, tiêu chí test, trách nhiệm bảo trì. |
| Mở rộng | Thiết kế, sản phẩm bàn giao, mã nguồn/quyền sử dụng, bảo mật, API, regression, bảo hành/nâng cấp. |
| Giữ ngoài | Chủ sở hữu hệ thống, scope integration, data mapping, SLA, đối soát, công cụ vận hành, exit plan. |

Nếu giải pháp đã được chốt baseline mà phát hiện một yêu cầu mới hoặc thay đổi phạm vi, phải dùng **change request (CR)** theo ngưỡng thẩm quyền. Không coi mọi điều chỉnh cấu hình là “miễn phí” hoặc mọi extension là “phát sinh được thanh toán” khi chưa xác minh nội dung hợp đồng.

### 10.3. Truy vết đến UAT và go-live

~~~mermaid
flowchart LR
    A["REQ-PR-07"] --> B["GAP-PR-014"]
    B --> C["DEC: Configuration"]
    C --> D["Config workbook + thiết kế workflow"]
    D --> E["SIT: ngưỡng và lỗi quyền"]
    E --> F["UAT: chủ quy trình chấp nhận"]
    F --> G["Readiness: training, role, support"]
    G --> H["Go / no-go theo thẩm quyền"]
~~~

**Fit-gap sign-off không thay thế nghiệm thu UAT.** Người quyết định xử lý gap đồng ý với hướng giải pháp và điều kiện; người nghiệm thu phải dựa trên **kết quả đã triển khai và bằng chứng test**. Go-live còn cần dữ liệu đã đối soát, tích hợp, bảo mật, kế hoạch cutover và vận hành sẵn sàng.

## 11. Ma trận kiểm thử theo bốn lựa chọn

| Lựa chọn | Trọng tâm SIT | Trọng tâm UAT | Việc xác nhận trước vận hành |
|---|---|---|---|
| **A – Đổi quy trình** | Đúng luồng mới, trạng thái, phân quyền, dữ liệu chuẩn. | Người dùng xử lý được ca chuẩn/ngoại lệ, không quay lại Excel thiếu kiểm soát. | SOP, đào tạo, trách nhiệm, truyền thông, chỉ số theo dõi. |
| **B – Cấu hình** | Ranh giới rule, ngưỡng, điều kiện ưu tiên, multi-entity và negative test. | Chủ nghiệp vụ chấp nhận hành vi workflow/báo cáo theo policy. | Config baseline, phân quyền, cách thay rule, regression. |
| **C – Mở rộng** | Chức năng custom, API, security, performance, retry, rollback, test hồi quy. | Nghiệp vụ end-to-end và ngoại lệ được đáp ứng, UX/đào tạo hợp lý. | Source/version, support owner, giám sát, tài liệu và năng lực bảo trì. |
| **D – Giữ ngoài** | Đồng bộ nguồn–đích, retry/idempotency, đối soát, lỗi mạng, mapping, security. | Người dùng thao tác xuyên hệ, không nhập trùng, truy được chứng từ. | SLA hai bên, reconciliation, runbook cutover, event ownership, plan exit. |

**Những phép thử âm tính đặc biệt quan trọng:** người không có quyền tự duyệt; giao dịch từ pháp nhân khác không được thấy; event gửi trùng không tạo hai chứng từ; dữ liệu sai cấu trúc không âm thầm đi tiếp; thanh toán timeout không phát lại thành hai lần chi.

## 12. Khi nào cần xem xét lại quyết định?

Một quyết định fit-gap không bất biến. Cần mở lại khi:

- **Edition/release hoặc điều kiện license** thay đổi khiến khả năng cấu hình/extension khác so với bằng chứng ban đầu.
- Quy trình, yêu cầu tuân thủ, chính sách kiểm soát hoặc phạm vi pháp nhân thay đổi.
- PoC/SIT/UAT chứng minh phương án đã duyệt không đạt tiêu chí chấp nhận.
- Tổng chi phí, năng lực đối tác hoặc ngày giao thực tế vượt ngưỡng CR/steering approval.
- Hệ thống ngoài sắp hết hỗ trợ, rủi ro bảo mật tăng, không đạt SLA/đối soát, hoặc sản phẩm ERP có khả năng mới đã được kiểm chứng.
- Khối lượng giao dịch tăng làm hiệu năng, độ trễ hoặc thiết kế dữ liệu không còn phù hợp.

Khi mở lại, giữ lịch sử **quyết định cũ → sự kiện làm thay đổi giả định → phân tích tác động → quyết định mới**, cập nhật baseline và lịch test. Không sửa nội dung cũ trong decision log khiến người kiểm toán không biết vì sao dự án thay hướng.

## 13. Những sai lầm thường gặp và cách phòng ngừa

| Sai lầm | Hệ quả | Cách làm tốt hơn |
|---|---|---|
| Gọi “gap” vì một màn hình không có nút | Phát triển dư thừa, sai phạm vi. | Kiểm đúng role, edition, cấu hình và trạng thái trước. |
| Chọn extension chỉ để giữ giao diện cũ | Tăng chi phí, khó nâng cấp, ít giá trị. | Xác định kết quả nghiệp vụ thật; thử đổi quy trình hoặc cấu hình. |
| Ép dùng chuẩn bất chấp quy định bắt buộc | Mất kiểm soát, không được nghiệm thu. | Gate compliance/SoD trước khi chấm giải pháp. |
| Lấy giá triển khai ban đầu làm TCO | Chọn phương án rẻ ngắn hạn nhưng vận hành đắt. | Tính license, hỗ trợ, nâng cấp, tích hợp, dữ liệu, đào tạo và exit. |
| Coi “có tài liệu” là “đã thử” | Đánh giá sai khả năng edition/tenant. | Phân biệt DOCUMENTED, OBSERVED, PARTIAL, UNVERIFIED. |
| Giữ hệ thống ngoài không xác định source of truth | Chênh lệch tồn kho/công nợ, phát lại trùng. | Có chủ dữ liệu, event ID, idempotency, reconciliation và SLA. |
| Chỉ ghi “chọn cấu hình”, không có tiêu chí test | Không biết khi nào gap đã đóng thật. | Chốt rule, ngưỡng, kịch bản, negative test và chủ nghiệm thu. |
| Bỏ qua chi phí của người dùng khi đổi quy trình | UAT khó đạt, người dùng tạo shadow IT. | Đào tạo, quản trị thay đổi và đo áp dụng sau go-live. |
| Đối tác tự phê duyệt phương án mình sẽ xây | Xung đột lợi ích và trách nhiệm khó truy. | Chủ nghiệp vụ, kiến trúc, kiểm soát và cấp có quyền ký độc lập. |
| Đưa nhiều thay đổi phát sinh vào “gap” chung | Mất truy vết CR, ngân sách và SOW. | Mỗi GAP-ID có scope, quyết định, owner, backlog và điều kiện đóng. |

## 14. Bài thực hành: chọn hướng xử lý cho ba gap

**Các tình huống dưới đây độc lập**. Dữ kiện được dựng để học cách quyết định, không đại diện khả năng của một phần mềm thương mại cụ thể.

### Đề bài A – Quy trình duyệt mua

Công ty có **2 pháp nhân** và chính sách bắt buộc: PR từ **0 đến 30 triệu VND** do trưởng nhóm duyệt; PR **trên 30 triệu** cần thêm Finance Owner; người tạo không được tự duyệt. Hệ thống ERP trong sandbox được tài liệu mô tả có workflow theo ngưỡng nhưng nhóm thử **chưa được cấp quyền cấu hình**; demo hiện tại mới thấy người tạo PR có thể gửi duyệt.

**Yêu cầu:** Có thể kết luận “ERP thiếu khả năng” chưa? Bạn sẽ đặt GAP-ID ở trạng thái nào, ai cần tham gia, cần thử những ca nào và khi nào mới chốt cấu hình hay extension?

### Đề bài B – Nghiệp vụ kho đặc thù

Kho có **máy quét offline** vì mạng không ổn định. ERP trong edition dự kiến chưa có bằng chứng chạy được offline. WMS hiện tại đang hỗ trợ quét ngoại tuyến và còn hợp đồng bảo trì **24 tháng**. Dự án có thời gian **10 tuần** trước SIT; tích hợp WMS–ERP đã có bản prototype nhưng **chưa thử retry cùng event ID**.

**Yêu cầu:** So bốn phương án, nêu điều kiện loại và chọn hướng xử lý **tạm thời**. Liệt kê tối thiểu năm điều kiện phải đạt trước khi đóng gap và hai trường hợp kiểm thử tích hợp âm tính.

### Đề bài C – Báo cáo định dạng riêng

Bộ phận quản lý muốn xuất một bảng báo cáo tuần có vị trí các cột giống hệt Excel cũ. KPI quan trọng là **doanh số thuần theo pháp nhân và theo nhóm hàng**, người quản lý cần dữ liệu đúng và truy vết được; chưa có quy định bắt buộc giữ đúng thứ tự cột. ERP đã cho xuất dữ liệu đúng KPI nhưng theo bố cục khác.

**Yêu cầu:** Nên ưu tiên phương án nào? Khi nào mới cân nhắc extension? Chủ quy trình cần ký xác nhận điều gì và UAT phải kiểm chứng những nội dung nào?

### 14.1. Gợi ý tự đối chiếu

**Đề A:** chưa đủ căn cứ gọi product gap; ghi **Evidence gap / UNVERIFIED** và giao nhóm chức năng/kiến trúc xin quyền, xác định edition/release/cấu hình, chạy thử các mốc **30 triệu** và **trên 30 triệu**, hai pháp nhân, tự duyệt và vượt quyền. Chỉ khi workflow chuẩn không thể đáp ứng bằng cấu hình trên edition đã xác minh và không thể thay đổi policy hợp lệ thì mới đánh giá extension hoặc giải pháp ngoài.

**Đề B:** chưa thể loại extension/cấu hình chỉ dựa vào việc chưa thấy chức năng, nhưng có thể tạm đề xuất **giữ WMS ngoài** vì năng lực offline đang vận hành và mốc SIT gần. Điều kiện đóng gồm: chọn system of record; mapping vật tư/kho/lô; event ID/idempotency; test gửi trùng sau timeout; test sự kiện đến sai thứ tự/mất mạng; đối soát nguồn–đích; SLA/owner; bảo mật API; runbook cutover; cam kết vòng đời hỗ trợ. Hai negative test có thể là **gửi lại cùng event ID không làm tăng tồn lần hai** và **gói dữ liệu thiếu mã kho bị giữ trong hàng đợi lỗi, không ghi sang pháp nhân/kho mặc định**. Nếu không đạt các điều kiện, giữ gap mở và leo thang tác động lên SIT/go-live.

**Đề C:** ưu tiên **đổi quy trình báo cáo/đào tạo người dùng** nếu dữ liệu, chỉ tiêu, quyền và kỳ báo cáo đúng; có thể **cấu hình mẫu xuất** khi sản phẩm hỗ trợ và đem lại lợi ích hợp lý. Không xây extension chỉ vì thói quen về vị trí cột. Nếu có đối tượng nhận bên ngoài yêu cầu bố cục chuẩn bắt buộc hoặc khối lượng thao tác thủ công gây chi phí đáng kể, hãy đo tác động và xem xét extension theo TCO. UAT phải kiểm doanh số thuần, phân loại nhóm hàng, quyền theo pháp nhân, đối chiếu với nguồn, lịch làm mới dữ liệu và việc người dùng có thể thực hiện công việc.

## 15. Checklist trước khi phê duyệt một quyết định fit-gap

- [ ] **GAP-ID** có yêu cầu nguồn, chủ quy trình, phạm vi pháp nhân, kịch bản chuẩn/ngoại lệ và kết quả mong muốn.
- [ ] Đã kiểm sản phẩm, **edition/release**, role, dữ liệu, cấu hình và phân biệt gap thực với khoảng trống bằng chứng.
- [ ] Đã cân nhắc hợp lý bốn hướng **đổi quy trình / cấu hình / mở rộng / giữ ngoài**; có căn cứ cho hướng bị loại.
- [ ] Phương án chọn qua được gate pháp lý, tài chính, kiểm soát, phân quyền, bảo mật và khả năng vận hành.
- [ ] Mọi phương án được so theo **cùng kỳ TCO**, cùng khối lượng, phạm vi và giả định rủi ro.
- [ ] Người dùng/chủ quy trình đã đồng thuận với thay đổi SOP, vai trò, dữ liệu và thao tác nếu có.
- [ ] Với configuration: rule, thứ tự ưu tiên, baseline, quyền duyệt, phiên bản và kiểm thử âm tính rõ ràng.
- [ ] Với extension: đặc tả, kiến trúc, bảo mật, code ownership, regression, khả năng nâng cấp và support owner.
- [ ] Với hệ thống ngoài: **system of record**, mapping, idempotency, xử lý lỗi, đối soát, SLA, cutover và exit plan.
- [ ] Có owner, người có quyền phê duyệt, ý kiến bắt buộc, điều kiện rủi ro và lưu vết quyết định.
- [ ] Quyết định liên kết sang SOW/CR, backlog, cấu hình/thiết kế, SIT/UAT, đào tạo, cutover và hỗ trợ sau go-live.
- [ ] Có tiêu chí **mở lại quyết định** khi edition, chính sách, chi phí, phạm vi hoặc kết quả kiểm thử thay đổi.

**Kết luận:** phân tích fit-gap chỉ tạo giá trị khi mỗi chênh lệch được biến thành **một quyết định có căn cứ, có người chịu trách nhiệm và có tiêu chí kiểm chứng**. Đổi quy trình giúp chuẩn hóa cách vận hành; cấu hình khai thác năng lực chuẩn; mở rộng đáp ứng nhu cầu đặc thù có kiểm soát; giữ hệ thống ngoài bảo toàn năng lực chuyên sâu nhưng đòi hỏi kiến trúc và đối soát chặt chẽ. Lựa chọn phù hợp là phương án đáp ứng điều kiện bắt buộc, giải quyết được nhu cầu end-to-end và có tổng chi phí cùng rủi ro vòng đời mà doanh nghiệp có thể quản trị.
