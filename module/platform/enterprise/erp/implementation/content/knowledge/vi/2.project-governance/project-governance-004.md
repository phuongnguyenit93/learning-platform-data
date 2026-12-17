# Thẩm quyền phê duyệt thiết kế, thay đổi, nghiệm thu và go-live trong dự án ERP

## 1. Vì sao phải xác định thẩm quyền từ đầu?

Trong dự án **ERP_IMPLEMENTATION**, doanh nghiệp lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch, thiết kế, tích hợp, phân quyền, di chuyển và đối soát dữ liệu đến kiểm thử liên phòng ban, nghiệm thu, chuyển đổi hệ thống và hỗ trợ vận hành. Mỗi giai đoạn đều tạo ra những quyết định ảnh hưởng đến nghiệp vụ, chi phí, kiểm soát nội bộ và khả năng vận hành.

Một phương án có thể **đúng về kỹ thuật** nhưng **chưa được chủ quy trình chấp nhận về nghiệp vụ**; một bộ kết quả UAT có thể **đạt tiêu chí nghiệm thu** nhưng **chưa đủ điều kiện go-live** do dữ liệu chuyển đổi hoặc kế hoạch khôi phục còn rủi ro. Vì vậy, dự án cần xác định trước: *ai được quyết định việc gì, dựa trên bằng chứng nào, trong giới hạn nào và khi bất đồng thì chuyển cấp cho ai*.

Sau bài này, người học có thể:

- Phân biệt người đề xuất, người thẩm định, người xác nhận, người phê duyệt và người chấp nhận rủi ro.
- Thiết kế ma trận thẩm quyền cho thiết kế giải pháp, yêu cầu thay đổi, nghiệm thu và go-live.
- Tổ chức các cổng phê duyệt, xử lý ngoại lệ, ủy quyền và leo thang mà vẫn giữ dấu vết kiểm toán.
- Đánh giá một tình huống ERP thực tế để xác định quyết định hợp lệ và các điều kiện còn thiếu.

## 2. Những hành vi thường bị nhầm lẫn

| Hành vi | Câu hỏi cần trả lời | Ví dụ trong ERP | Giá trị quản trị |
|---|---|---|---|
| **Đề xuất (propose)** | Cần làm gì, vì sao? | Trưởng bộ phận mua hàng yêu cầu thêm bước duyệt đơn. | Khởi tạo yêu cầu; chưa cho phép triển khai. |
| **Thẩm định (review/assess)** | Ảnh hưởng đến quy trình, dữ liệu, kiến trúc, kiểm soát, ngân sách và tiến độ ra sao? | Kiến trúc sư giải pháp đánh giá việc bổ sung giao diện với hệ thống ngân hàng. | Cung cấp cơ sở quyết định. |
| **Xác nhận kết quả (verify)** | Sản phẩm hoặc bằng chứng đã đáp ứng một tiêu chí được giao kiểm tra chưa? | Trưởng nhóm kiểm thử xác nhận ca kiểm thử đã chạy và lưu bằng chứng. | Chứng minh sự phù hợp với tiêu chí cụ thể. |
| **Phê duyệt (approve)** | Có được chốt thiết kế, thực hiện thay đổi hoặc chuyển sang cổng tiếp theo không? | Chủ quy trình ký chấp thuận thiết kế nghiệp vụ thuộc phạm vi mình quản lý. | Tạo quyết định có hiệu lực trong giới hạn được giao. |
| **Chấp nhận rủi ro (risk acceptance)** | Ai có quyền chịu trách nhiệm đối với rủi ro còn lại, ở mức nào và đến bao giờ? | Chủ sở hữu rủi ro phê duyệt biện pháp bù đắp cho lỗi mức trung bình. | Không xóa lỗi; ghi nhận trách nhiệm và thời hạn khắc phục. |
| **Cho phép vận hành (go/no-go)** | Toàn tổ chức đã sẵn sàng chuyển sang hệ thống mới chưa? | Ban chỉ đạo ra quyết định go-live sau khi xem xét toàn bộ điều kiện. | Cho phép thực hiện cutover theo phạm vi, thời điểm và phương án đã chốt. |

**Nguyên tắc:** ký biên bản họp, báo cáo tiến độ, xác nhận đã kiểm thử hoặc đồng ý về mặt kỹ thuật **không tự động tương đương** phê duyệt nghiệp vụ, nghiệm thu hợp đồng hay cho phép go-live. Một quyết định chỉ có giá trị khi đúng người có thẩm quyền, đúng phạm vi, đủ căn cứ và được ghi nhận.

## 3. Các vai trò và ranh giới trách nhiệm

Tên chức danh có thể khác nhau giữa các doanh nghiệp. Dự án phải ánh xạ chúng vào **người hoặc chức danh cụ thể** trong điều lệ quản trị dự án (project governance charter).

| Vai trò | Phạm vi chịu trách nhiệm điển hình | Giới hạn cần làm rõ |
|---|---|---|
| **Nhà bảo trợ dự án (Executive Sponsor)** | Bảo đảm mục tiêu kinh doanh, nguồn lực, xử lý quyết định vượt cấp; có thể là người phê duyệt go-live theo ủy quyền. | Không tự miễn trừ yêu cầu pháp lý hoặc kiểm soát mà mình không có thẩm quyền. |
| **Ban chỉ đạo (Steering Committee)** | Quyết định các thay đổi trọng yếu về phạm vi, ngân sách, mốc triển khai và rủi ro liên phòng ban; xác nhận định hướng chương trình. | Quy chế phải nêu ai chủ trì, đủ túc số hay chưa, cách xử lý bất đồng và ai ký kết luận. |
| **Quản lý dự án / PMO** | Kiểm soát kế hoạch, hồ sơ, phiên bản, log quyết định, điều phối đánh giá tác động và leo thang. | Không mặc nhiên có quyền phê duyệt ngân sách, thay đổi quy trình hay go-live. |
| **Chủ quy trình nghiệp vụ (Business Process Owner)** | Chấp nhận thiết kế, kịch bản và kết quả UAT của quy trình thuộc quyền quản lý. | Không thay mặt chủ quy trình khác đối với luồng liên phòng ban nếu chưa được ủy quyền. |
| **Chủ dữ liệu / tài chính (Data Owner / Finance Owner)** | Chấp thuận quy tắc dữ liệu, tiêu chí chất lượng, đối soát số dư và khoản mục thuộc trách nhiệm. | Đạt kiểm thử chức năng không thay thế ký xác nhận đối soát. |
| **Chủ kiến trúc, CNTT và tích hợp (IT / Solution Architect)** | Xác nhận tính khả thi, thiết kế tích hợp, hiệu năng, giám sát, sao lưu và phục hồi. | Chấp thuận kỹ thuật không thay thế sự chấp nhận của người dùng nghiệp vụ. |
| **Chủ kiểm soát, an ninh, tuân thủ (Security / Risk / Compliance Owner)** | Thẩm định phân quyền, xung đột nhiệm vụ (SoD), bảo vệ dữ liệu và yêu cầu tuân thủ; quyết định trong phạm vi kiểm soát được giao. | Những điều kiện bắt buộc không được coi là ngoại lệ có thể tùy ý bỏ qua. |
| **QA / UAT Lead** | Tổ chức kiểm thử độc lập theo kế hoạch, xác minh bằng chứng, phân loại lỗi và báo cáo tiêu chí hoàn tất. | Có thể khuyến nghị nghiệm thu; không đại diện chủ quy trình phê duyệt nghiệp vụ khi chưa có ủy quyền. |
| **Đối tác triển khai (Implementation Partner)** | Đề xuất giải pháp, thực hiện cấu hình, chứng minh kết quả và khắc phục sai lệch theo hợp đồng. | Không tự nghiệm thu sản phẩm do chính mình bàn giao thay cho khách hàng. |
| **Chủ vận hành sau triển khai (Operations / Service Owner)** | Xác nhận năng lực tiếp nhận hỗ trợ, giám sát, xử lý sự cố, tài liệu và điều kiện chuyển giao. | Tiếp nhận vận hành không tự động đóng mọi nghĩa vụ hợp đồng còn tồn tại. |

Với thiết kế xuyên suốt nghiệp vụ như **mua hàng → nhận hàng → công nợ → thanh toán**, nhiều chủ quy trình cần xác nhận phần trách nhiệm của mình. Tuy nhiên, một quyết định *chốt thiết kế liên phòng ban* vẫn cần một **cấp phê duyệt cuối cùng được chỉ định** khi xảy ra xung đột.

## 4. Thiết kế ma trận phân quyền trước khi phê duyệt

Một cơ chế phân quyền dùng được trong dự án phải trả lời đủ các câu hỏi sau:

1. **Đối tượng:** phê duyệt tài liệu, phiên bản thiết kế, yêu cầu thay đổi, kết quả kiểm thử, dữ liệu chuyển đổi, quyết định go-live hay nghiệm thu cuối cùng?
2. **Phạm vi:** một phân hệ, một công ty, một quốc gia hay nhiều đơn vị; có động chạm đến kiểm soát bắt buộc, bảo mật hoặc báo cáo tài chính không?
3. **Cấp quyết định:** ai là người chịu trách nhiệm cuối cùng cho từng quyết định? Khi cấp đó vắng mặt, ai được ủy quyền, trong thời gian và hạn mức nào?
4. **Ngưỡng chuyển cấp:** dựa vào tác động kinh doanh, chi phí, tiến độ, mức độ rủi ro, thay đổi phạm vi hay mốc go-live; các điều kiện được xét bằng logic **hoặc**, không chỉ xét số tiền.
5. **Ý kiến bắt buộc:** ai phải xác nhận trước khi người quyết định ký, chẳng hạn chủ dữ liệu, chủ kiểm soát, tài chính, an ninh hoặc pháp chế?
6. **Bằng chứng:** hồ sơ phiên bản nào, kết quả kiểm thử, phân tích tác động, kế hoạch khắc phục và dấu vết phê duyệt nào là bắt buộc?
7. **Hiệu lực:** quyết định có điều kiện không; có thời hạn, công ty áp dụng, phương án dự phòng và sự kiện buộc xem xét lại không?

Có thể dùng **RACI** để xác định người thực hiện (R), người chịu trách nhiệm cuối cùng (A), người được tham vấn (C) và người được thông báo (I). Với *mỗi quyết định*, nên chỉ rõ **một A cuối cùng**. Những chữ ký bắt buộc từ các chủ kiểm soát khác vẫn được ghi riêng, vì RACI tự nó không thay thế chính sách phê duyệt hoặc quyền phủ quyết đã quy định.

### 4.1. Ma trận thẩm quyền tham khảo

Ma trận sau là **ví dụ thiết kế**, phải được điều chỉnh và phê duyệt theo điều lệ dự án, cơ cấu doanh nghiệp, ủy quyền tài chính và hợp đồng thực tế.

| Quyết định / cổng | Người phê duyệt cuối cùng (A) đề xuất | Xác nhận, tham vấn bắt buộc tùy phạm vi | Bằng chứng tối thiểu |
|---|---|---|---|
| Chốt thiết kế nghiệp vụ trong một quy trình | Chủ quy trình tương ứng | BA, kiến trúc sư, chủ dữ liệu, chủ kiểm soát nếu liên quan | Tài liệu thiết kế phiên bản rõ, luồng chuẩn/ngoại lệ, gap và yêu cầu truy vết |
| Chốt thiết kế xuyên nhiều phòng ban | Sponsor hoặc Ban chỉ đạo theo điều lệ | Các chủ quy trình liên quan; chủ kiến trúc, kiểm soát, dữ liệu | Biên bản thống nhất, vấn đề tồn đọng, tác động tổng thể, quyết định giải quyết xung đột |
| Chốt kiến trúc tích hợp và hạ tầng | Người được giao quyền phê duyệt kiến trúc CNTT | Chủ hệ thống nguồn/đích, an ninh, vận hành, nghiệp vụ liên quan | Sơ đồ luồng, giao thức, bảo mật, điểm lỗi, giám sát, phi chức năng |
| Chốt quy tắc ánh xạ và tiêu chí dữ liệu | Chủ dữ liệu của miền dữ liệu | Tài chính, đội migration, nghiệp vụ nhận dữ liệu, QA | Data mapping, quy tắc biến đổi, ngưỡng chấp nhận và mẫu đối soát |
| Chốt ma trận quyền truy cập và SoD | Chủ kiểm soát / an ninh được phân quyền | Chủ quy trình, quản trị định danh, kiểm toán nội bộ khi cần | Role matrix, phân tích xung đột, kiểm soát bù đắp |
| Phê duyệt thay đổi nhỏ trong hạn mức được ủy quyền | PM hoặc cấp được điều lệ chỉ định | Chủ quy trình, kiến trúc, tài chính nếu dùng dự phòng; các chủ kiểm soát liên quan | Phiếu CR và đánh giá tác động; bằng chứng còn trong hạn mức |
| Phê duyệt thay đổi lớn hoặc tác động liên đơn vị | Ban chỉ đạo hoặc Sponsor theo điều lệ | Chủ quy trình, tài chính, kiến trúc, dữ liệu, an ninh và pháp chế tùy tác động | CR, các phương án, thay đổi ngân sách/mốc, đánh giá rủi ro và ý kiến bắt buộc |
| Nghiệm thu UAT theo quy trình | Chủ quy trình nghiệp vụ | UAT Lead/QA; người dùng chủ chốt; bên triển khai cung cấp minh chứng | Kết quả test, lỗi còn mở, mức ảnh hưởng, điều kiện chấp nhận |
| Ký xác nhận đối soát dữ liệu tài chính | Chủ tài chính/dữ liệu có thẩm quyền | Migration Lead, chủ hệ thống nguồn/đích, kiểm soát | Tổng kiểm soát, số dư, chênh lệch, giải thích và phê duyệt ngoại lệ |
| Xác nhận sẵn sàng kỹ thuật cutover | IT / Cutover Owner | Kiến trúc, vận hành, bảo mật, đối tác tích hợp | Kịch bản cắt chuyển, diễn tập, sao lưu, phục hồi, phân công trực |
| Quyết định **go / no-go** toàn chương trình | Sponsor hoặc Ban chỉ đạo có ủy quyền rõ | Các chủ quy trình, tài chính/dữ liệu, IT, an ninh, QA, vận hành | Go-live readiness pack, điều kiện cổng, log rủi ro và biên bản quyết định |
| Nghiệm thu bàn giao dự án / hợp đồng | Đại diện khách hàng có thẩm quyền theo hợp đồng | Chủ quy trình, vận hành, mua sắm/pháp chế, tài chính | Biên bản nghiệm thu, danh sách bàn giao, nghĩa vụ tồn đọng, điều khoản hợp đồng |

**Lưu ý:** một cá nhân có thể kiêm nhiều vai trò trong doanh nghiệp nhỏ nhưng vẫn cần kiểm soát xung đột lợi ích. Người tạo hoặc thực hiện thay đổi không nên tự kiểm tra, tự xác nhận và tự phê duyệt toàn bộ kết quả; với kiểm soát trọng yếu phải duy trì sự độc lập theo quy định tổ chức.

### 4.2. Ngưỡng ủy quyền thay đổi: một ví dụ có thể vận hành

Giả sử điều lệ dự án quy định:

| Mức | Điều kiện minh họa | Cách quyết định |
|---|---|---|
| **L0 – Thực hiện trong thiết kế đã duyệt** | Điều chỉnh thao tác cấu hình nằm hoàn toàn trong baseline; không đổi hành vi đã cam kết, ngân sách, lịch, kiểm soát hoặc dữ liệu. | Nhóm thực hiện theo quy trình kiểm soát cấu hình; chủ quy trình/kiến trúc xác minh khi cần. Không gọi đây là CR mở rộng phạm vi. |
| **L1 – CR hạn chế** | Tác động trong một quy trình, dùng dự phòng đã được phân bổ, tăng chi phí không quá **50 triệu VND**, trễ không quá **3 ngày làm việc**, không ảnh hưởng mốc go-live, bảo mật, kiểm soát hoặc đơn vị khác. | PM được quyền phê duyệt **chỉ khi** điều lệ có ủy quyền bằng văn bản; chủ quy trình xác nhận tác động và tài chính xác nhận nguồn chi. |
| **L2 – CR trọng yếu** | Vượt **bất kỳ** ngưỡng L1 nào, thay đổi baseline liên phòng ban, dữ liệu dùng chung, tích hợp trọng yếu hoặc mốc go-live. | Ban chỉ đạo/Sponsor phê duyệt sau khi nhận đủ đánh giá tác động. |
| **L3 – Vấn đề kiểm soát/tuân thủ nghiêm trọng** | Có nguy cơ vi phạm pháp lý, lộ dữ liệu, xung đột SoD không được kiểm soát hoặc sai lệch số liệu trọng yếu. | Chuyển cấp kèm đánh giá bắt buộc của chủ sở hữu kiểm soát; không được tự cho phép miễn trừ nếu quy định không cho phép. Có thể buộc loại khỏi phạm vi triển khai hoặc no-go. |

Các con số **50 triệu VND** và **3 ngày làm việc** chỉ để học cách xây ngưỡng, **không phải chuẩn chung** cho mọi dự án ERP. Nếu một CR chỉ tốn 5 triệu VND nhưng thay đổi phân quyền thanh toán trên nhiều công ty, vẫn phải lên cấp cao tương ứng vì tác động kiểm soát.

## 5. Cổng 1: phê duyệt thiết kế (design sign-off)

Thiết kế cần được duyệt khi đã đủ rõ để đội triển khai cấu hình và kiểm thử theo một phiên bản thống nhất. Một hồ sơ thiết kế thường gồm:

- Quy trình **as-is/to-be**, phạm vi chuẩn hóa, khác biệt theo đơn vị, xử lý ngoại lệ và điểm kiểm soát.
- Danh mục yêu cầu, mức ưu tiên, gap, cấu hình chuẩn và tùy chỉnh được đề xuất; truy vết từ yêu cầu đến thiết kế.
- Cấu trúc dữ liệu chủ, trách nhiệm chất lượng dữ liệu, tích hợp, báo cáo, vai trò truy cập và phân nhiệm.
- Các phương án đã xem xét, hệ quả tới chi phí/tiến độ, rủi ro, điểm chưa giải quyết và điều kiện chấp thuận.
- Mã tài liệu, phiên bản, chủ sở hữu và lịch sử chỉnh sửa để đảm bảo đội kiểm thử biết mình đang kiểm thử thiết kế nào.

**Trình tự thực hiện:** nhóm tư vấn lập thiết kế → chủ quy trình và nhóm chuyên môn rà soát → tổng hợp khác biệt và giải quyết xung đột → cấp có thẩm quyền ký theo đúng phạm vi → PMO khóa baseline, công bố quyết định và liên kết đến backlog, kịch bản kiểm thử.

Ví dụ: thiết kế tự động ghi nhận hóa đơn nhà cung cấp khi nhận hàng có thể được trưởng bộ phận mua hàng đề xuất. Tuy nhiên, nếu ảnh hưởng thời điểm ghi nhận công nợ và cơ chế đối soát 3 chiều, **chủ quy trình kế toán công nợ phải tham gia chấp thuận phần nghiệp vụ tài chính**; kiến trúc sư đánh giá tích hợp, còn cấp chốt thiết kế liên phòng ban ra quyết định cuối. Một chữ ký duy nhất của mua hàng không đủ để chốt toàn luồng.

**Đóng băng thiết kế (design baseline)** nghĩa là thay đổi sau đó phải đi qua kiểm soát thay đổi tương ứng; không có nghĩa thiết kế không bao giờ được sửa.

## 6. Cổng 2: phê duyệt yêu cầu thay đổi (change control)

Yêu cầu thay đổi (change request – **CR**) phải được đánh giá trước khi điều chỉnh phạm vi, cấu hình, ngân sách, lịch, quy trình, dữ liệu hoặc kiểm soát đã được phê duyệt.

### 6.1. Hồ sơ CR tối thiểu

| Trường | Nội dung cần ghi |
|---|---|
| Định danh và nguồn gốc | CR-ID, người đề nghị, ngày gửi, hệ thống/quy trình/công ty chịu tác động |
| Lý do và lợi ích | Vấn đề hiện tại, rủi ro nếu không làm, lợi ích có thể đo được |
| Baseline liên quan | Yêu cầu, thiết kế, hợp đồng, test case và phiên bản bị ảnh hưởng |
| Phân tích tác động | Phạm vi, chi phí, nhân sự, lịch, dữ liệu, tích hợp, báo cáo, SoD, bảo mật, đào tạo, cutover |
| Phương án | Thực hiện ngay, hoãn sang đợt sau, giải pháp thay thế; tác động của từng phương án |
| Đánh giá, đề xuất | Ý kiến các chủ sở hữu liên quan, mức CR theo ma trận, người có thẩm quyền |
| Quyết định | Phê duyệt/từ chối/hoãn/phê duyệt có điều kiện; người ký, thời điểm, điều kiện, hạn hoàn thành |
| Hậu kiểm | Cập nhật baseline, phát hành cấu hình, kiểm thử hồi quy, thông báo và xác nhận đóng CR |

### 6.2. Luồng ra quyết định

~~~mermaid
flowchart TD
    A["Đề xuất thay đổi"] --> B["PMO đăng ký CR và xác định baseline"]
    B --> C["Phân tích tác động liên quan"]
    C --> D{"Thay đổi có ảnh hưởng kiểm soát hoặc tuân thủ?"}
    D -->|Có| E["Lấy xác nhận bắt buộc của chủ sở hữu kiểm soát"]
    D -->|Không| F["Xác định cấp phê duyệt theo ngưỡng"]
    E --> F
    F --> G{"Hồ sơ đủ bằng chứng và đúng thẩm quyền?"}
    G -->|Không| H["Bổ sung hoặc chuyển cấp"]
    H --> C
    G -->|Có| I["Cấp có thẩm quyền quyết định"]
    I --> J{"Kết quả"}
    J -->|Duyệt hoặc duyệt có điều kiện| K["Cập nhật baseline, triển khai, test và theo dõi điều kiện"]
    J -->|Từ chối hoặc hoãn| L["Ghi lý do, thông báo, giữ baseline hiện hành"]
    K --> M["Xác nhận hoàn tất và lưu vết"]
~~~

**Phê duyệt có điều kiện** phải chỉ ra chính xác điều kiện, chủ sở hữu, thời hạn và điều gì chưa được phép thực hiện trước khi điều kiện hoàn tất. Ví dụ: chấp thuận thiết kế giao diện thanh toán với điều kiện hoàn thành kiểm thử mã hóa **không** đồng nghĩa cho phép đưa giao diện vào production ngay.

Những thay đổi phát sinh khẩn cấp trong cutover cần một cơ chế khẩn cấp đã được ủy quyền, có đánh giá rủi ro, ghi log, kiểm tra sau thay đổi và báo cáo lại cho cấp quản trị. Tình trạng gấp không tự tạo quyền phê duyệt mới.

## 7. Cổng 3: phê duyệt nghiệm thu

Trong ERP, từ **nghiệm thu** có thể chỉ những đối tượng khác nhau; cần ghi rõ trên từng biên bản:

| Loại nghiệm thu | Điều đang được chấp nhận | Người có thẩm quyền điển hình |
|---|---|---|
| **Nghiệm thu thiết kế** | Tài liệu mô tả giải pháp đúng nhu cầu và quy tắc đã thống nhất. | Chủ quy trình / cấp chốt thiết kế. |
| **Nghiệm thu UAT** | Người dùng kiểm chứng quy trình đáp ứng tiêu chí chấp nhận đã chốt. | Chủ quy trình chịu trách nhiệm nghiệp vụ. |
| **Xác nhận dữ liệu chuyển đổi** | Dữ liệu được nạp đầy đủ và đúng theo bộ tiêu chí đối soát; chênh lệch đã xử lý hoặc chấp thuận hợp lệ. | Chủ dữ liệu / tài chính theo miền dữ liệu. |
| **Nghiệm thu hạng mục bàn giao** | Bên triển khai đã hoàn thành deliverable theo điều khoản liên quan. | Đại diện được ủy quyền trong hợp đồng. |
| **Nghiệm thu dự án hoặc kết thúc hợp đồng** | Các nghĩa vụ nghiệm thu cuối, tài liệu, chuyển giao và điều kiện thanh toán/đóng dự án được đáp ứng. | Người có thẩm quyền theo hợp đồng và quy định nội bộ. |

### 7.1. Cơ sở ký UAT

Trước khi ký, chủ quy trình cần xem được **tiêu chí đầu ra (exit criteria)**, phạm vi kịch bản nghiệp vụ, kết quả thực thi, liên kết bằng chứng, lỗi còn mở, mức độ nghiêm trọng, giải pháp tạm thời và rủi ro còn lại. Quyền phê duyệt UAT có thể phân theo miền nghiệp vụ; nếu một luồng end-to-end chưa đạt vì lỗi tại hệ thống khác, việc các phân hệ riêng lẻ đạt test **không đủ** để khẳng định luồng end-to-end đã được nghiệm thu.

Không nên yêu cầu mặc định “không có bất kỳ lỗi nào” nếu điều lệ kiểm thử đã quy định mức tồn đọng chấp nhận được. Thay vào đó, quy định rõ lỗi nào là **blocking**, lỗi nào có thể chấp nhận có điều kiện, biện pháp bù đắp, thời hạn sửa và người có quyền chấp nhận rủi ro. Lỗi làm sai lệch báo cáo tài chính trọng yếu hoặc làm mất kiểm soát thanh toán không được hạ mức chỉ để kịp tiến độ.

### 7.2. Ngoại lệ nghiệm thu phải có cấu trúc

Một biên bản “nghiệm thu có điều kiện” tối thiểu phải nêu:

1. Tiêu chí nào chưa đạt, mức ảnh hưởng và tài liệu minh chứng.
2. Vì sao ngoại lệ được phép chấp nhận theo chính sách/hợp đồng, ai là chủ rủi ro có thẩm quyền.
3. Biện pháp bù đắp, người thực hiện, ngày đến hạn, cách kiểm tra lại.
4. Hệ quả nếu không hoàn tất đúng hạn (chặn cổng tiếp theo, giữ lại khoản nghiệm thu, hoãn bàn giao hoặc biện pháp khác theo hợp đồng).

**Điểm phân biệt:** UAT được ký không làm mất nhu cầu kiểm tra dữ liệu thật, hạ tầng production, kế hoạch cutover, vận hành và quyết định go-live.

## 8. Cổng 4: quyết định go-live / no-go

**Go-live** là quyết định chấp nhận chuyển từ trạng thái dự án sang vận hành hệ thống ERP trong **phạm vi, đơn vị và khung thời gian cụ thể**. Đây là quyết định tổ chức, thường do Sponsor/Ban chỉ đạo được ủy quyền ra quyết định trên cơ sở khuyến nghị từ các chủ sở hữu nghiệp vụ và kỹ thuật.

### 8.1. Bộ hồ sơ sẵn sàng go-live (readiness pack)

| Nhóm bằng chứng | Nội dung kiểm tra trước hội đồng |
|---|---|
| Nghiệp vụ và UAT | Quy trình trọng yếu có người ký, kịch bản end-to-end đạt tiêu chí, danh sách lỗi mở và chủ rủi ro |
| Dữ liệu | Kết quả nạp thử/đối soát, số dư đầu kỳ, giao dịch đang mở, master data, chênh lệch và giới hạn cho phép |
| Tích hợp và phi chức năng | Giao diện trọng yếu, giám sát, tải/hiệu năng, backup/restore, kiểm thử an ninh theo rủi ro |
| Quyền truy cập và kiểm soát | Role/SoD đã xác nhận, cấp quyền người dùng production, nhật ký và kiểm soát giao dịch nhạy cảm |
| Cutover và rollback | Runbook theo giờ, người thực hiện, mốc kiểm tra, điểm quyết định dừng, kịch bản phục hồi và kết quả diễn tập |
| Con người và hỗ trợ | Đào tạo, tài liệu thao tác, truyền thông, helpdesk, phân công trực hypercare, quy trình xử lý sự cố |
| Rủi ro và phụ thuộc | Danh mục rủi ro còn mở, quyết định ngoại lệ có thẩm quyền, phương án dự phòng, phụ thuộc bên ngoài |

Ví dụ tiêu chí có thể là **không còn lỗi Sev-1**, các lỗi Sev-2 còn mở có biện pháp bù đắp và được chủ rủi ro chấp thuận, các số dư kế toán đối soát theo mức sai lệch bằng 0 hoặc ngưỡng đã được **tài chính phê duyệt từ trước**. Những tiêu chí này phải được chốt trước giai đoạn quyết định; không tự giảm ngưỡng vào phút cuối. Với khoản mục trọng yếu, chỉ tiêu “99% bản ghi thành công” không chứng minh phần 1% còn lại là chấp nhận được.

### 8.2. Cơ chế họp quyết định

Nên tổ chức cổng **T-7 / T-2 / T-0** (chỉ là lịch minh họa) để phát hiện sớm vấn đề:

- **T-7:** rà soát điều kiện còn thiếu, giao chủ sở hữu và thời hạn xử lý; đây chưa phải quyền cho phép cutover.
- **T-2:** các chủ nghiệp vụ, dữ liệu, kỹ thuật, an ninh và vận hành xác nhận lĩnh vực của mình; PMO khóa tập hồ sơ đưa ra quyết định.
- **T-0:** người có thẩm quyền xác nhận điều kiện còn hiệu lực ngay trước thực thi, thời gian bắt đầu và các điểm kiểm soát dừng.

Quyết định có thể là **GO**, **GO CÓ ĐIỀU KIỆN** trong giới hạn được cho phép, hoặc **NO-GO**. Nếu có điều kiện, phải xác định rõ điều kiện nào cần đóng **trước khi** bắt đầu cắt chuyển và điều kiện nào được theo dõi trong hypercare. Quy chế có thể yêu cầu một số chủ sở hữu kiểm soát có quyền ngăn go-live khi tồn tại điều kiện chặn; người chủ trì không thể bỏ qua nếu không có thẩm quyền miễn trừ hợp lệ.

Biên bản go-live cần ghi: **phạm vi công ty/phân hệ**, mốc triển khai, phiên bản hồ sơ, người tham dự và ý kiến khác biệt, kết quả quyết định, điều kiện, người chịu trách nhiệm, hạn xử lý, **điểm dừng/rollback**, kênh truyền đạt và người thực hiện lệnh cutover. Một thông báo “hệ thống đã sẵn sàng” của đối tác chỉ là đầu vào, không thay thế quyết định này.

### 8.3. Khi nào phải no-go hoặc đưa lên cấp cao?

Các dấu hiệu thường buộc giữ cổng và đánh giá lại gồm: chênh lệch dữ liệu tài chính trọng yếu chưa đối soát; lỗi end-to-end làm ngưng quy trình cốt lõi; chưa có khả năng phục hồi hệ thống; lỗ hổng nghiêm trọng chưa được xử lý theo chính sách; thiếu người vận hành; thiếu chữ ký bắt buộc; hoặc điều kiện go-live đã thay đổi sau khi phê duyệt.

Không nên chuyển một rủi ro không thể chấp nhận thành “đã được chấp nhận” chỉ bằng việc đổi nhãn Severity hay ghi chú trong biên bản. Nếu phải lùi go-live, Ban chỉ đạo chọn thời điểm mới và chỉ đạo truyền thông, tài chính, kế hoạch hợp đồng, dữ liệu và nguồn lực phù hợp.

## 9. Tình huống xuyên suốt: ai có quyền quyết?

**Bối cảnh giả định:** doanh nghiệp ABC triển khai ERP cho **ba pháp nhân**, các quy trình mua hàng, kho và kế toán. Dự kiến go-live ngày **20/06/2027**. Điều lệ áp dụng ngưỡng CR minh họa tại mục 4.2; Sponsor được ủy quyền chốt go/no-go sau khi xem xét báo cáo của Ban chỉ đạo. Tài chính là chủ sở hữu đối soát số dư đầu kỳ.

**Tình huống A – Thay đổi sau design sign-off.** Đội mua hàng đề nghị thêm trường mã thuế vào giao diện nhận hóa đơn, ảnh hưởng cả ba pháp nhân và ánh xạ dữ liệu kế toán; chi phí dự tính 12 triệu VND. Dù chi phí dưới 50 triệu, tác động **xuyên pháp nhân và dữ liệu tài chính** khiến CR không thuộc L1. PMO phải lấy đánh giá của kế toán, dữ liệu, tích hợp và tuân thủ thuế (nếu liên quan), rồi trình cấp L2 hoặc L3 tùy rủi ro. PM không được tự phê duyệt chỉ vì số tiền nhỏ.

**Tình huống B – Đối tác báo UAT đạt.** Đối tác gửi báo cáo 98% test case đã pass, nhưng chưa có xác nhận của chủ quy trình công nợ cho luồng nhận hàng → hóa đơn → thanh toán. Kết luận: **chưa thể ghi nhận nghiệm thu UAT của luồng này**. UAT Lead cần cung cấp danh sách ca thất bại/chưa chạy và chủ quy trình đánh giá các tiêu chí đầu ra trước khi ký.

**Tình huống C – Chênh lệch dữ liệu trước cutover.** Hai ngày trước go-live, dữ liệu công nợ phải trả sau nạp lệch **120 triệu VND** so với bảng tổng hợp nguồn. Báo cáo kỹ thuật cho biết toàn bộ bản ghi đã nhập thành công. Kết luận: “import thành công” không chứng minh “đối soát đạt”; chủ tài chính phải xác minh nguyên nhân, mức trọng yếu và khả năng sửa, còn cấp go-live đánh giá điều kiện chặn. Nếu chênh lệch vượt ngưỡng đã duyệt hoặc chưa thể giải trình hợp lệ thì **NO-GO** cho phạm vi chịu ảnh hưởng, trừ khi quy trình cho phép một phương án tách phạm vi đã được phê duyệt đầy đủ.

**Tình huống D – Lỗi xuất hiện sau khi đã có biên bản GO.** Trong lúc cutover, kiểm tra giao dịch phát hiện người dùng kho có thể duyệt thanh toán vượt quyền. Biên bản GO trước đó không còn phản ánh trạng thái rủi ro hiện tại. Cutover Lead phải kích hoạt **điểm dừng**, báo chủ kiểm soát và người có quyền go/no-go để quyết định theo cơ chế khẩn cấp; không được tiếp tục chỉ vì đã qua cuộc họp trước đó.

### 9.1. Mẫu quyết định để truy vết

| Trường | Ví dụ minh họa |
|---|---|
| Mã quyết định | DEC-ERP-041 |
| Cổng | CR-027 – bổ sung mã thuế trên giao diện hóa đơn |
| Phạm vi và baseline | Ba pháp nhân ABC, design version 1.3, integration mapping version 2.0 |
| Đánh giá bắt buộc | Chủ kế toán, chủ dữ liệu, kiến trúc sư tích hợp, chủ tuân thủ thuế (nếu áp dụng) |
| Cấp phê duyệt | Ban chỉ đạo, theo mức L2 vì ảnh hưởng nhiều pháp nhân |
| Kết quả | **Duyệt có điều kiện**: kiểm thử hồi quy và đối soát mẫu phải hoàn tất trước khi phát hành |
| Người chịu trách nhiệm và hạn | Integration Lead kiểm thử; Data Owner ký kết quả đối soát; ngày hạn xác định trong log CR |
| Dấu vết | Biên bản họp có người ký, CR-ID, phiên bản hồ sơ, liên kết test evidence và lịch sử thay đổi |

Từ mã CR hoặc quyết định, người kiểm toán cần có thể truy ngược về **yêu cầu ban đầu → thiết kế/baseline → đánh giá tác động → người duyệt → cấu hình/kiểm thử → kết quả đóng**. Khi hệ thống lưu chữ ký điện tử, cần bảo toàn danh tính, thời điểm, quyền của người ký và phiên bản đối tượng tại thời điểm ký.

## 10. Xử lý bất đồng, ủy quyền và ngoại lệ

**Bất đồng giữa các phòng ban:** ghi rõ phương án, lợi ích và tác động của mỗi bên; chuyển đến cấp chốt thiết kế liên phòng ban. Nếu có ý kiến phản đối vì kiểm soát bắt buộc, chủ trì phải giải quyết theo quy định kiểm soát trước khi cho thực hiện, không giải quyết chỉ bằng biểu quyết đơn giản.

**Vắng người có thẩm quyền:** dùng ủy quyền bằng văn bản, chỉ rõ người được thay, phạm vi quyết định, giá trị tối đa, thời hạn và các giới hạn không được ủy quyền tiếp. Không suy ra quyền từ việc người đó thường chủ trì họp.

**Quyết định ngoài phiên họp:** nếu quy chế cho phép ký vòng qua hệ thống quản lý công việc hoặc chữ ký điện tử, vẫn phải đạt đủ ý kiến bắt buộc, xác thực người ký, định danh hồ sơ và lưu lịch sử. Tin nhắn đồng ý rời rạc không đủ nếu thiếu tiêu chí kiểm chứng.

**Phê duyệt theo giai đoạn hoặc từng pháp nhân:** chỉ hợp lệ nếu giới hạn phạm vi, phụ thuộc dùng chung, giao dịch liên công ty, phân quyền và dữ liệu đã được đánh giá. Chấp nhận của một pháp nhân không tự mở quyền vận hành cho pháp nhân còn lại.

**Xung đột lợi ích:** khi người quyết định đồng thời là người thực hiện hạng mục, dự án phải dùng kiểm tra độc lập hoặc chuyển thẩm quyền theo chính sách. Việc ủy quyền không làm mất trách nhiệm giải trình của đơn vị quản trị.

**Hết hiệu lực quyết định:** phải xem xét lại khi baseline, thời điểm cutover, trạng thái lỗi nghiêm trọng, dữ liệu, phạm vi hoặc nhân sự chịu trách nhiệm thay đổi đến mức ảnh hưởng các giả định đã phê duyệt.

## 11. Thực hành: lập ma trận phê duyệt cho một cổng ERP

Giả sử bạn là PMO cho tình huống ABC tại mục 9. Hãy xây một bảng cho **bốn quyết định**: (1) chốt luồng mua hàng đến công nợ, (2) phê duyệt CR bổ sung trường thuế, (3) ký UAT luồng nhận hàng đến thanh toán, (4) go/no-go ngày 20/06/2027. Với từng quyết định, điền **một người/cấp phê duyệt cuối**, các xác nhận bắt buộc, bằng chứng, ngưỡng chuyển cấp và điều kiện chặn.

Tự đối chiếu bằng các câu hỏi: Người có thẩm quyền có thực sự được ghi trong điều lệ hay hợp đồng không? Có bỏ sót chủ dữ liệu, chủ quy trình khác hoặc chủ kiểm soát không? Các chữ ký đang chứng minh đúng loại nghiệm thu không? Có thể truy vết phiên bản tài liệu và thời điểm quyết định không? Nếu dữ liệu công nợ lệch 120 triệu VND chưa được giải quyết, điều kiện nào ngăn phát lệnh cutover?

**Gợi ý đáp án:** thiết kế liên phòng ban do cấp được điều lệ chỉ định quyết định trên cơ sở đồng thuận của các chủ quy trình; CR thuộc cấp L2 ít nhất; UAT do các chủ quy trình liên quan chấp nhận phần của họ, có bằng chứng luồng end-to-end; quyết định go/no-go do Sponsor có ủy quyền ký sau khi có xác nhận bắt buộc, trong đó kết quả đối soát tài chính là đầu vào không thể thay bằng tỷ lệ import thành công. Một thiết kế quản trị tốt còn chỉ ra cách xử lý khi chủ quy trình không đồng ý và người phê duyệt cuối cùng vắng mặt.

## 12. Checklist rà soát trước khi ghi “đã phê duyệt”

- [ ] Quyết định thuộc **loại cổng** nào: thiết kế, CR, UAT, dữ liệu, cutover, go-live hay nghiệm thu hợp đồng?
- [ ] Người ký có quyền đối với **đúng phạm vi, mức tác động và thời điểm** theo điều lệ/ủy quyền/hợp đồng không?
- [ ] Đã có đủ ý kiến và chữ ký bắt buộc từ chủ nghiệp vụ, dữ liệu, kỹ thuật, an ninh, kiểm soát và tài chính khi liên quan chưa?
- [ ] Có tiêu chí chấp nhận đã chốt trước, bằng chứng kiểm tra và phiên bản baseline rõ ràng chưa?
- [ ] Mọi lỗi, rủi ro và điều kiện còn mở đã có chủ sở hữu, hạn xử lý, phương án bù đắp và quyền chấp nhận hợp lệ chưa?
- [ ] Người thực hiện thay đổi và người kiểm tra/phê duyệt đã được phân tách phù hợp chưa?
- [ ] Quyết định, bất đồng, điều kiện hiệu lực, điểm dừng và lịch sử cập nhật có truy vết được không?
- [ ] Nếu rủi ro hoặc phạm vi đổi sau chữ ký, đã có quy tắc **mở lại cổng** và thông báo đúng người chưa?

**Kết luận:** quản trị phê duyệt ERP là hệ thống phân định **trách nhiệm quyết định, bằng chứng và giới hạn rủi ro** xuyên suốt các cổng. Chốt thiết kế tạo baseline; kiểm soát thay đổi bảo vệ baseline; nghiệm thu chứng minh kết quả theo tiêu chí; còn go-live là quyết định vận hành của tổ chức dựa trên các xác nhận và điều kiện còn hiệu lực.
