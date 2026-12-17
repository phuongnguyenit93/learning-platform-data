# Nguyên tắc sử dụng chức năng chuẩn trước khi phát triển thêm

## 1. Vì sao phải ưu tiên chức năng chuẩn của ERP?

Trong phạm vi **ERP_IMPLEMENTATION**, doanh nghiệp lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch (*fit–gap*) đến nghiệm thu và hỗ trợ vận hành. Công việc bao gồm tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Một quyết định phát triển thêm có thể ảnh hưởng không chỉ đến màn hình đang được yêu cầu mà còn đến dữ liệu, quy trình đầu cuối, tích hợp, bảo mật, kiểm thử, nâng cấp và chi phí vận hành trong nhiều năm.

**Chức năng chuẩn (standard functionality)** là khả năng đã được nhà cung cấp ERP hỗ trợ và duy trì như một phần của sản phẩm, có tài liệu, cơ chế cấu hình, kiểm soát và lộ trình cập nhật. **Phát triển thêm (extension/customization)** là việc bổ sung hoặc thay đổi hành vi của hệ thống để đáp ứng nhu cầu chưa được chức năng chuẩn đáp ứng đầy đủ. Tùy nền tảng, phần phát triển thêm có thể là cấu hình nâng cao, workflow, báo cáo, low-code, extension qua API hoặc mã tùy biến.

Nguyên tắc **standard-first / fit-to-standard** yêu cầu nhóm dự án hiểu và đánh giá cách quy trình chuẩn của ERP vận hành trước khi quyết định thay đổi sản phẩm. Mục tiêu là tận dụng quy trình đã được kiểm chứng, giảm độ phức tạp và giữ khả năng nâng cấp, đồng thời vẫn cho phép mở rộng khi có nhu cầu kinh doanh, pháp lý hoặc kiểm soát thật sự cần thiết.

Ưu tiên chức năng chuẩn thường đem lại:

- **Triển khai nhanh hơn:** giảm thời gian thiết kế, phát triển, kiểm thử và xử lý lỗi riêng.
- **Dễ nâng cấp:** ít phụ thuộc vào mã tùy biến và các điểm can thiệp sâu vào lõi.
- **Giảm tổng chi phí sở hữu (TCO):** giảm chi phí xây dựng, tài liệu, regression, bảo trì và hỗ trợ.
- **Dữ liệu và quy trình nhất quán:** thuận lợi cho báo cáo xuyên pháp nhân, đào tạo và luân chuyển nhân sự.
- **Hỗ trợ tốt hơn:** dễ trao đổi với nhà cung cấp và đối tác vì sử dụng các cơ chế được hỗ trợ chính thức.
- **Kiểm soát tốt hơn:** giảm các luồng ngoài hệ thống, bảng tính trung gian và quyền đặc biệt khó giám sát.

Tuy nhiên, “dùng chuẩn” không có nghĩa là bỏ qua yêu cầu bắt buộc hoặc ép người dùng chấp nhận một quy trình không phù hợp. Nếu chức năng chuẩn không đáp ứng luật, kiểm soát trọng yếu, đặc thù sản phẩm hoặc mục tiêu kinh doanh đã được chứng minh, dự án cần đánh giá cấu hình, extension, tích hợp hoặc tùy biến theo một quy trình có thẩm quyền.

**Nguyên tắc ra quyết định:** Trước tiên xác định vấn đề và kết quả cần đạt; sau đó chứng minh chức năng chuẩn không đáp ứng trong điều kiện thực tế; cuối cùng mới chọn phương án mở rộng nhỏ nhất có thể duy trì và kiểm thử được.

## 2. Phân biệt chức năng chuẩn, cấu hình, extension và customization

Các thuật ngữ có thể được nhà cung cấp sử dụng khác nhau. Dự án nên định nghĩa rõ để mọi yêu cầu fit–gap được phân loại nhất quán.

| Cách đáp ứng | Mô tả | Ví dụ ERP | Tác động thường gặp |
|---|---|---|---|
| **Dùng chuẩn (standard adoption)** | Sử dụng quy trình và hành vi có sẵn theo cách sản phẩm thiết kế. | Dùng quy trình mua hàng chuẩn với phê duyệt theo vai trò đã hỗ trợ. | Ít thay đổi kỹ thuật; có thể cần thay đổi cách làm và đào tạo. |
| **Cấu hình (configuration)** | Thiết lập tham số, rule, tổ chức, ngưỡng, trạng thái hoặc workflow bằng công cụ được hỗ trợ. | Cấu hình hạn mức duyệt theo giá trị, company code và cost center. | Thường dễ bảo trì hơn mã riêng nhưng vẫn cần quản lý phiên bản và regression. |
| **Cá nhân hóa (personalization)** | Điều chỉnh trải nghiệm cá nhân hoặc nhóm người dùng trong giới hạn sản phẩm hỗ trợ. | Bố trí trường hiển thị, bộ lọc hoặc layout theo vai trò. | Tác động nghiệp vụ thấp nếu không thay đổi logic và quyền. |
| **Extension** | Bổ sung hành vi qua điểm mở rộng, API, event, workflow, app hoặc cơ chế được nhà cung cấp hỗ trợ. | Ứng dụng phụ trợ tính điểm rủi ro nhà cung cấp và trả kết quả về ERP qua API. | Cần quản lý giao diện, bảo mật, phiên bản, monitoring và tương thích. |
| **Tích hợp hệ thống** | Kết nối ERP với ứng dụng khác để sử dụng năng lực ở hệ thống phù hợp. | Dùng nền tảng ký số hoặc hóa đơn điện tử chuyên dụng. | Cần quản lý dữ liệu, lỗi, retry, đồng bộ và trách nhiệm hai đầu. |
| **Customization/tùy biến mã** | Viết mã hoặc thay đổi sâu hành vi sản phẩm ngoài khả năng cấu hình thông thường. | Thay đổi logic xử lý đặc thù bằng mã riêng khi không có extension phù hợp. | Có thể tăng chi phí nâng cấp, kiểm thử và phụ thuộc chuyên gia. |
| **Workaround/giải pháp tạm** | Quy trình tạm thời để xử lý khoảng trống, có giới hạn và thời hạn. | Bảng kiểm có kiểm soát trong giai đoạn chờ API chính thức. | Rủi ro thao tác ngoài hệ thống; phải có owner, đối soát và ngày kết thúc. |

Không nên đánh đồng cấu hình với tùy biến mã. Một rule cấu hình có thể thay đổi mạnh hành vi nghiệp vụ nhưng vẫn dùng cơ chế sản phẩm hỗ trợ. Ngược lại, một đoạn mã ngắn can thiệp trực tiếp vào lõi có thể tạo rủi ro nâng cấp lớn.

### 2.1. Phân biệt “fit”, “gap” và “extension”

- **Fit:** chức năng chuẩn đáp ứng yêu cầu sau khi quy trình và dữ liệu được hiểu đúng; có thể cần đào tạo hoặc cấu hình nhỏ.
- **Gap:** có khác biệt giữa nhu cầu hợp lệ và khả năng chuẩn, cần ghi rõ mức độ, phạm vi, nguyên nhân và tác động.
- **Extension candidate:** gap đã được xác minh, có lý do giữ lại và đang được đánh giá phương án mở rộng.

Không phải mọi gap đều cần code. Gap có thể được giải quyết bằng cách chuẩn hóa quy trình, thay đổi chính sách, dùng báo cáo khác, bổ sung dữ liệu, tích hợp hệ thống phù hợp hoặc chia giai đoạn.

## 3. Thực hiện fit-to-standard trước khi thiết kế giải pháp

### 3.1. Chuẩn bị workshop theo quy trình đầu cuối

Workshop không nên chỉ hỏi người dùng muốn màn hình có những trường nào. Cần chuẩn bị:

- Mục tiêu kinh doanh và vấn đề hiện tại, có dữ liệu nếu có.
- Phạm vi quy trình đầu cuối, pháp nhân, đơn vị, loại giao dịch và nhóm người dùng.
- Mô tả chức năng chuẩn của ERP theo phiên bản/edition đang xem xét.
- Quy trình As-Is, chính sách, kiểm soát và các ngoại lệ thực tế.
- Danh mục dữ liệu, nguồn dữ liệu, báo cáo và hệ thống liên quan.
- Người có quyền quyết định nghiệp vụ, tài chính, dữ liệu, bảo mật và kiến trúc.

Nhà cung cấp hoặc đối tác cần trình diễn **một kịch bản hoàn chỉnh**, gồm điều kiện đầu vào, trạng thái, phân quyền, chứng từ đầu ra và các trường hợp ngoại lệ. Trình diễn một màn hình riêng lẻ không đủ chứng minh khả năng đáp ứng quy trình.

### 3.2. Các bước đánh giá fit-to-standard

1. **Mô tả tình huống kinh doanh:** ai thực hiện, khi nào, trên đối tượng nào, kết quả cần đạt và rủi ro nếu không đạt.
2. **Trình diễn cách chuẩn:** cho thấy quy trình, rule, trạng thái, báo cáo, quyền và khả năng xử lý lỗi của ERP.
3. **So sánh với yêu cầu:** đánh giá từng tiêu chí chấp nhận, không chỉ dựa vào cảm nhận “giống/khác”.
4. **Tìm nguyên nhân gap:** do quy trình cũ, chính sách nội bộ, dữ liệu thiếu, cấu hình chưa đúng, hiểu nhầm chức năng hay sản phẩm thực sự thiếu khả năng.
5. **Thử cấu hình trong phạm vi hỗ trợ:** kiểm tra rule, workflow, role, tham số, biểu mẫu và báo cáo chuẩn.
6. **Đánh giá phương án khác:** thay đổi cách làm, tích hợp, extension, báo cáo ngoài hoặc tùy biến.
7. **Ghi quyết định và bằng chứng:** chủ sở hữu, lý do, chi phí, rủi ro, kiểm thử, phiên bản và ngày xem xét lại.

### 3.3. Câu hỏi giúp tránh phát triển theo thói quen

- Vấn đề nào đang xảy ra và mức độ ảnh hưởng được đo bằng gì?
- Yêu cầu này có phải nghĩa vụ pháp lý, kiểm soát bắt buộc hay chỉ là cách làm hiện tại?
- Người dùng đã xem và thử chức năng chuẩn trên đúng kịch bản chưa?
- Có thể đạt kết quả bằng thay đổi quy trình, vai trò hoặc dữ liệu không?
- Khác biệt chỉ xảy ra ở một đơn vị hay là nhu cầu chung toàn doanh nghiệp?
- Nếu không phát triển thêm, rủi ro hoặc chi phí cụ thể là gì?
- Nếu phát triển thêm, ai sở hữu, vận hành, kiểm thử và bảo trì?
- Khi nâng cấp ERP, giải pháp sẽ tiếp tục hoạt động bằng cơ chế nào?

### 3.4. Sơ đồ quyết định fit-to-standard

~~~~mermaid
flowchart TD
    A[Thu thập nhu cầu và kịch bản nghiệp vụ] --> B[Trình diễn chức năng chuẩn ERP]
    B --> C{Đáp ứng tiêu chí?}
    C -- Có --> D[Áp dụng chuẩn và đào tạo]
    C -- Chưa --> E[Xác minh nguyên nhân gap]
    E --> F{Có thể giải quyết bằng quy trình hoặc cấu hình?}
    F -- Có --> G[Điều chỉnh quy trình/cấu hình]
    F -- Không --> H[Đánh giá tích hợp hoặc extension]
    H --> I{Có cơ chế được hỗ trợ phù hợp?}
    I -- Có --> J[Thiết kế extension/tích hợp]
    I -- Không --> K[Đánh giá customization có điều kiện]
    K --> L{Lợi ích, rủi ro và TCO được duyệt?}
    L -- Không --> M[Đổi yêu cầu, chia giai đoạn hoặc từ chối]
    L -- Có --> N[Phê duyệt ngoại lệ và kiểm soát vòng đời]
    D --> O[Kiểm thử, nghiệm thu và theo dõi]
    G --> O
    J --> O
    N --> O
    M --> O
~~~~

## 4. Thứ tự ưu tiên khi lựa chọn phương án đáp ứng

Khi chức năng chuẩn chưa đáp ứng, nhóm giải pháp nên đánh giá theo thứ tự dưới đây. Đây là thứ tự xem xét để giảm độ phức tạp; không phải quy tắc cứng nếu kiến trúc hoặc nghĩa vụ cụ thể yêu cầu cách khác.

| Thứ tự | Phương án | Khi nên xem xét |
|---:|---|---|
| 1 | **Chuẩn hóa quy trình và áp dụng chức năng chuẩn** | Khác biệt chủ yếu do thói quen, biểu mẫu cũ hoặc cách phân công chưa thống nhất. |
| 2 | **Cấu hình trong phạm vi hỗ trợ** | ERP có rule, workflow, tham số, vai trò, biểu mẫu hoặc báo cáo đáp ứng yêu cầu. |
| 3 | **Cá nhân hóa trải nghiệm** | Người dùng cần cách hiển thị/điều hướng phù hợp nhưng không cần thay đổi logic cốt lõi. |
| 4 | **Dùng công cụ hoặc hệ thống chuyên dụng qua tích hợp** | Năng lực thuộc lĩnh vực mà hệ thống khác hỗ trợ tốt hơn, ví dụ ký số, hóa đơn hoặc quản lý vận tải. |
| 5 | **Extension qua API/event/side-by-side** | Có gap nghiệp vụ rõ, cơ chế mở rộng được hỗ trợ và có thể giữ ranh giới kiến trúc. |
| 6 | **Customization trong ứng dụng ERP** | Chỉ khi phương án ít can thiệp hơn không đáp ứng yêu cầu hợp lệ và lợi ích vòng đời đã được chứng minh. |
| 7 | **Workaround có thời hạn** | Chỉ dùng chuyển tiếp khi có kiểm soát bù trừ, người sở hữu, đối soát và kế hoạch kết thúc. |

Một phương án ở thứ tự thấp hơn không mặc nhiên sai. Ví dụ, tích hợp nền tảng hóa đơn chuyên dụng có thể là lựa chọn đúng ngay từ đầu nếu ERP không phải hệ thống phù hợp để thực hiện nghĩa vụ đó. Điều cần chứng minh là **phương án được chọn phù hợp với yêu cầu, kiến trúc và chi phí vòng đời**, không chỉ tiện cho nhóm triển khai hiện tại.

## 5. Tiêu chí quyết định khi nào nên phát triển thêm

### 5.1. Những lý do có thể biện minh cho extension/customization

Một yêu cầu có thể đáng xem xét nếu thuộc một hoặc nhiều trường hợp:

- **Tuân thủ bắt buộc:** chức năng chuẩn không đáp ứng yêu cầu pháp lý/thuế/kế toán áp dụng đã được người có chuyên môn xác nhận.
- **Kiểm soát rủi ro trọng yếu:** cần một kiểm soát mà nếu thiếu sẽ tạo rủi ro tài chính, bảo mật, an toàn hoặc gian lận không thể chấp nhận.
- **Khác biệt sản phẩm/mô hình kinh doanh:** có đặc điểm nghiệp vụ cốt lõi mà quy trình chuẩn không thể đáp ứng bằng cấu hình hợp lý.
- **Năng lực tạo giá trị rõ ràng:** cải thiện đáng kể trải nghiệm khách hàng, năng suất hoặc hiệu quả có thể đo, đủ bù chi phí vòng đời.
- **Ràng buộc hệ sinh thái:** cần kết nối với hệ thống/đối tác bắt buộc và không có cơ chế chuẩn đáp ứng.

Ngay cả khi có lý do hợp lệ, cần đánh giá liệu thay đổi có thể nằm ở lớp tích hợp hoặc extension bên ngoài lõi hay không.

### 5.2. Những lý do chưa đủ để phát triển thêm

- “Đơn vị đã làm như vậy nhiều năm” nhưng không có nghĩa vụ hoặc lợi ích được chứng minh.
- Người dùng muốn màn hình giống hệt hệ thống cũ dù chức năng chuẩn đạt cùng kết quả.
- Một báo cáo chỉ cần thêm bộ lọc có thể đáp ứng bằng công cụ báo cáo chuẩn.
- Một cấp quản lý muốn duyệt tất cả giao dịch vì chưa thống nhất ma trận thẩm quyền.
- Dữ liệu chủ chưa sạch, người dùng yêu cầu viết code để bù lỗi dữ liệu.
- Đối tác ước tính phát triển nhanh hơn thời gian thay đổi quy trình nhưng chưa tính bảo trì và nâng cấp.
- Một ngoại lệ chỉ xuất hiện do phân quyền hoặc cấu hình sai.

### 5.3. Cổng phê duyệt trước khi phát triển

Trước khi chấp thuận, hồ sơ nên chứng minh:

1. Gap đã được xác minh trên phiên bản ERP và cấu hình dự kiến.
2. Chức năng chuẩn và các lựa chọn ít can thiệp hơn đã được đánh giá.
3. Chủ quy trình xác nhận nhu cầu và tiêu chí nghiệm thu.
4. Tác động đến kiến trúc, dữ liệu, tích hợp, bảo mật, SoD và báo cáo đã được phân tích.
5. Có ước tính chi phí ban đầu và chi phí vòng đời, bao gồm nâng cấp.
6. Có owner nghiệp vụ và owner kỹ thuật sau go-live.
7. Có kế hoạch kiểm thử, tài liệu, monitoring, support và rollback.
8. Có phê duyệt đúng thẩm quyền và liên kết với baseline/CR nếu cần.

Nếu chưa có đủ thông tin, trạng thái phù hợp là **pending assessment** hoặc **defer**, không tự đưa vào backlog phát triển như một cam kết đã duyệt.

## 6. Kiến trúc mở rộng: giữ ranh giới và khả năng nâng cấp

### 6.1. Nguyên tắc clean core

**Clean core** là định hướng giữ lõi ERP gần với sản phẩm chuẩn, hạn chế can thiệp làm thay đổi mã nguồn hoặc hành vi nội bộ không được hỗ trợ. Phần mở rộng được đặt ở cơ chế cấu hình, extension point, API, event hoặc ứng dụng bên ngoài theo kiến trúc nhà cung cấp khuyến nghị.

Clean core không có nghĩa là không có extension. Mục tiêu là phần mở rộng có ranh giới, giao diện và trách nhiệm rõ, để nâng cấp ERP không buộc phải sửa lại mọi chức năng riêng.

Các nguyên tắc thực hành:

- Ưu tiên API/event/extension point được công bố và hỗ trợ.
- Tránh sửa trực tiếp đối tượng lõi, bảng nội bộ hoặc mã chuẩn nếu nhà cung cấp không hỗ trợ.
- Không phụ thuộc vào cấu trúc dữ liệu nội bộ không có cam kết ổn định.
- Đặt logic riêng ở lớp phù hợp, giảm trùng lặp dữ liệu và quy tắc.
- Quản lý phiên bản API, schema, mapping, secret và quyền dịch vụ.
- Có timeout, retry, idempotency, dead-letter/error handling và đối soát khi tích hợp.
- Tách cấu hình theo môi trường; không hard-code endpoint hoặc thông tin xác thực.
- Theo dõi mức sử dụng extension và đánh giá lại khi ERP bổ sung chức năng chuẩn.

### 6.2. So sánh các kiểu mở rộng

| Kiểu mở rộng | Ưu điểm | Rủi ro/điều kiện cần kiểm tra |
|---|---|---|
| **In-app extension** | Gần quy trình và dữ liệu ERP, trải nghiệm liền mạch. | Giới hạn extension point, phụ thuộc phiên bản và quyền truy cập. |
| **Side-by-side extension** | Tách vòng đời triển khai, dễ dùng công nghệ/dịch vụ riêng. | Cần quản lý API, độ trễ, đồng bộ, vận hành và bảo mật giữa hai hệ thống. |
| **Low-code/workflow platform** | Có thể cấu hình nhanh biểu mẫu, luồng và ứng dụng phụ trợ. | Tránh tạo một hệ thống nghiệp vụ thứ hai, kiểm soát license, dữ liệu và governance. |
| **Integration platform** | Kết nối nhiều hệ thống, mapping và điều phối thông điệp. | Cần quản lý retry, duplicate, lỗi một phần, version và reconciliation. |
| **Custom code trong lõi** | Có thể đáp ứng hành vi rất đặc thù khi không còn lựa chọn phù hợp. | Tăng rủi ro tương thích, regression, phụ thuộc chuyên gia và chi phí nâng cấp. |

Lựa chọn phải theo khả năng cụ thể của nền tảng ERP. Không phải mọi sản phẩm đều có cùng khái niệm extension, API, event hay clean core; cần kiểm tra tài liệu chính thức và cam kết hỗ trợ của nhà cung cấp.

### 6.3. Tránh tạo “ERP thứ hai” bên ngoài

Một ứng dụng phụ trợ có thể dần chứa quy tắc giá, ngân sách, phê duyệt, dữ liệu nhà cung cấp và trạng thái giao dịch riêng. Khi đó doanh nghiệp phải duy trì hai nguồn sự thật, hai bộ quyền và hai luồng đối soát. Trước khi xây side-by-side, cần trả lời:

- Dữ liệu nào là master và hệ thống nào sở hữu?
- Hệ thống nào quyết định trạng thái cuối cùng của giao dịch?
- Quy tắc nghiệp vụ nào được phép nằm ngoài ERP?
- Khi hai hệ thống lệch trạng thái, hệ thống nào có quyền sửa và cách đối soát ra sao?
- Có thể dừng ứng dụng mở rộng hoặc thay thế mà không mất lịch sử nghiệp vụ không?

## 7. Đánh giá chi phí vòng đời và TCO

Không so sánh chỉ bằng chi phí phát triển ban đầu. Một extension nhỏ có thể tạo ra chi phí lớn nếu phải kiểm thử lại mỗi lần nâng cấp, phụ thuộc một nhà phát triển hoặc làm tăng độ phức tạp vận hành.

### 7.1. Các thành phần chi phí

| Thành phần | Nội dung cần tính |
|---|---|
| Khảo sát/thiết kế | BA, kiến trúc, workshop, phân tích gap và tài liệu. |
| Phát triển/cấu hình | Thiết kế kỹ thuật, code, license, môi trường và công cụ. |
| Kiểm thử | Unit, SIT, UAT, regression, bảo mật, hiệu năng và test data. |
| Triển khai | Release, cutover, migration, đào tạo và hỗ trợ ban đầu. |
| Vận hành | Monitoring, support, xử lý lỗi, hạ tầng, license và trực vận hành. |
| Nâng cấp | Phân tích tương thích, sửa code, cập nhật API, regression và chứng nhận. |
| Thay đổi nghiệp vụ | Điều chỉnh extension khi quy trình, tổ chức, luật hoặc dữ liệu thay đổi. |
| Rủi ro phụ thuộc | Chi phí chuyển giao, thay nhà cung cấp, thiếu chuyên gia hoặc tài liệu không đầy đủ. |

### 7.2. Công thức TCO tham khảo

\[
\text{TCO trong kỳ} =
\text{Chi phí ban đầu}
+ \sum_{t=1}^{n}\text{Chi phí vận hành}_t
+ \sum_{k=1}^{m}\text{Chi phí nâng cấp}_k
\]

Khi so sánh phương án, phải dùng cùng thời hạn, phạm vi và giả định. Ví dụ so sánh cấu hình chuẩn với extension trong 5 năm cần tính cả số lần nâng cấp dự kiến, mức hỗ trợ, license và chi phí kiểm thử. Nếu chưa có số liệu, ghi khoảng ước tính và mức độ tin cậy thay vì tạo độ chính xác giả.

### 7.3. Đánh giá lợi ích và rủi ro

Lợi ích có thể đo bằng:

- Giảm thời gian xử lý giao dịch.
- Giảm lỗi và tỷ lệ làm lại.
- Tăng tỷ lệ xử lý tự động hoặc giảm thao tác nhập liệu.
- Giảm rủi ro tuân thủ, gian lận hoặc sai lệch dữ liệu.
- Tăng khả năng đáp ứng khách hàng hoặc quy mô giao dịch.

Rủi ro cần xét:

- Phụ thuộc vào API/extension point thay đổi theo phiên bản.
- Khó nâng cấp hoặc phải duy trì song song nhiều nhánh code.
- Tăng bề mặt tấn công và quyền truy cập.
- Tạo dữ liệu trùng hoặc trạng thái lệch giữa ERP và ứng dụng ngoài.
- Thiếu người hiểu mã hoặc không có tài liệu vận hành.
- Mở rộng phạm vi không kiểm soát sau khi đã nghiệm thu.

Một quyết định có thể được chấp thuận dù TCO cao hơn nếu giảm được rủi ro bắt buộc hoặc tạo lợi ích chiến lược đủ lớn. Tuy nhiên, lý do phải được ghi nhận và phê duyệt đúng cấp.

## 8. Quản trị danh mục gap, extension và customization

### 8.1. Fit-gap register

Mỗi gap cần có:

| Trường | Nội dung |
|---|---|
| Gap ID | Mã duy nhất và trạng thái. |
| Requirement ID | Yêu cầu và tiêu chí chấp nhận liên quan. |
| Quy trình/phạm vi | Phân hệ, pháp nhân, đơn vị, loại giao dịch. |
| Mô tả chức năng chuẩn | ERP hiện hỗ trợ gì, phiên bản và cấu hình đã thử. |
| Mô tả gap | Phần nào chưa đáp ứng và bằng chứng. |
| Nguyên nhân | Quy trình, dữ liệu, cấu hình, giới hạn sản phẩm hay yêu cầu mới. |
| Phương án | Adopt standard, configure, integrate, extend, customize, workaround hoặc defer. |
| Tác động | Kiến trúc, dữ liệu, quyền, chi phí, lịch, test và vận hành. |
| Quyết định | Chấp thuận/từ chối/hoãn, người ký và lý do. |
| Owner | Chủ quy trình, chủ kỹ thuật và người vận hành sau go-live. |
| Điều kiện đóng | Test, tài liệu, release, nghiệm thu và ngày xem xét lại. |

### 8.2. Phân loại mức độ và ưu tiên

Có thể dùng các nhóm:

- **Mandatory:** yêu cầu bắt buộc đã xác minh; không đáp ứng thì không thể nghiệm thu phạm vi liên quan.
- **High business value:** có lợi ích rõ, tác động lớn đến vận hành hoặc khách hàng.
- **Optimization:** cải thiện trải nghiệm/năng suất nhưng có thể triển khai sau.
- **Local preference:** khác biệt theo thói quen đơn vị, cần đánh giá khả năng chuẩn hóa.
- **Deferred:** chưa đủ căn cứ, chưa có ngân sách hoặc chưa phù hợp giai đoạn.

Ưu tiên không thay thế phê duyệt. Một yêu cầu được xếp High vẫn phải qua đánh giá kiến trúc, TCO và rủi ro.

### 8.3. Quy trình phê duyệt ngoại lệ

~~~~mermaid
flowchart TD
    A[Đăng ký gap] --> B[Trình diễn và xác minh chức năng chuẩn]
    B --> C[Thử cấu hình và phương án quy trình]
    C --> D{Đã đáp ứng?}
    D -- Có --> E[Chốt standard/configuration]
    D -- Không --> F[Phân tích extension/integration/customization]
    F --> G[Đánh giá TCO, kiến trúc, bảo mật và vận hành]
    G --> H{Chủ quy trình và kiến trúc chấp thuận?}
    H -- Không --> I[Defer, đổi yêu cầu hoặc từ chối]
    H -- Có --> J[Phê duyệt ngân sách và ngoại lệ]
    J --> K[Thiết kế, build và kiểm thử]
    E --> L[Nghiệm thu và cập nhật register]
    I --> L
    K --> L
~~~~

### 8.4. Cơ chế ngăn mở rộng phạm vi

Không đưa yêu cầu phát triển vào sprint hoặc hợp đồng chỉ vì đã có ước tính. Cần phân biệt:

- Gap đã được ghi nhận nhưng chưa quyết định.
- Phương án đã được chủ quy trình chấp thuận nhưng chưa có ngân sách.
- Extension đã được phê duyệt và có baseline.
- Thay đổi sau baseline cần CR.

Mọi thay đổi phạm vi, logic, giao diện hoặc tiêu chí nghiệm thu phải liên kết với decision log và quy trình quản lý thay đổi.

## 9. Vai trò và trách nhiệm trong quyết định phát triển thêm

| Vai trò | Trách nhiệm |
|---|---|
| **Business process owner** | Xác nhận vấn đề, kết quả mong muốn, mức độ bắt buộc và tiêu chí nghiệm thu. |
| **Key user/đơn vị địa phương** | Cung cấp tình huống thực tế, thử chức năng chuẩn và xác nhận tác động. |
| **Business analyst** | Làm rõ yêu cầu, fit-gap, lựa chọn phương án và truy vết. |
| **Solution architect** | Đánh giá kiến trúc, extension point, tích hợp, khả năng mở rộng và nâng cấp. |
| **Technical lead/developer** | Ước tính, thiết kế, xây dựng, tài liệu và kiểm thử kỹ thuật. |
| **Data owner/MDM** | Xác định nguồn dữ liệu, mapping, chất lượng và trách nhiệm master data. |
| **Security/IT control** | Rà soát quyền, dữ liệu, SoD, bảo mật và audit. |
| **QA/test manager** | Xác định test strategy, regression, hiệu năng và bằng chứng nghiệm thu. |
| **IT operations/service owner** | Xác nhận monitoring, support, backup, release và khả năng vận hành. |
| **PMO/CCB/Steering Committee** | Quản lý phạm vi, ngân sách, lịch, ưu tiên và phê duyệt ngoại lệ theo thẩm quyền. |
| **Đối tác/nhà cung cấp ERP** | Cung cấp thông tin sản phẩm, giới hạn hỗ trợ, phương án và cam kết kỹ thuật. |

Đối tác có thể đề xuất giải pháp và cung cấp ước tính, nhưng doanh nghiệp sở hữu quyết định về quy trình, rủi ro, ngân sách và chấp nhận vận hành. Người phát triển không nên tự phê duyệt ngoại lệ mà mình đề xuất.

## 10. Thiết kế, kiểm thử và nghiệm thu extension

### 10.1. Yêu cầu thiết kế

Một extension được duyệt cần có:

- Mục tiêu, phạm vi và yêu cầu liên kết.
- Sơ đồ kiến trúc, luồng dữ liệu, API/event và phụ thuộc.
- Nguồn dữ liệu chuẩn và quy tắc đồng bộ.
- Mô hình định danh, xác thực, quyền và secret.
- Xử lý lỗi, timeout, retry, duplicate và đối soát.
- Phiên bản, cấu hình theo môi trường và quy trình release.
- Monitoring, log, cảnh báo, SLA và người hỗ trợ.
- Kế hoạch backup/restore, rollback và xử lý sự cố.
- Tài liệu developer, admin, user và vận hành.

### 10.2. Chiến lược kiểm thử

| Loại kiểm thử | Mục tiêu |
|---|---|
| Unit test | Kiểm tra logic riêng của extension hoặc rule. |
| Contract/API test | Xác nhận schema, xác thực, version, timeout và phản hồi. |
| SIT | Kiểm tra luồng đầu-cuối giữa ERP và hệ thống liên quan. |
| Regression | Đảm bảo chức năng chuẩn và extension hiện có không bị ảnh hưởng. |
| UAT | Người dùng xác nhận kết quả nghiệp vụ và tiêu chí chấp nhận. |
| Security test | Kiểm tra quyền, dữ liệu, lỗ hổng và truy cập chéo phạm vi. |
| Performance/load test | Đánh giá độ trễ, throughput, batch và ảnh hưởng tới ERP. |
| Failure/recovery test | Thử timeout, retry, mất kết nối, sự kiện trùng và phục hồi. |
| Upgrade compatibility test | Xác nhận extension hoạt động sau nâng cấp ERP hoặc API. |

Không chỉ kiểm thử kịch bản thành công. Phải kiểm tra dữ liệu thiếu/sai, người dùng không có quyền, dịch vụ ngoài không phản hồi, sự kiện gửi trùng, thay đổi schema và xử lý giao dịch một phần.

### 10.3. Điều kiện nghiệm thu

Extension chỉ được coi là hoàn tất khi:

- Đáp ứng tiêu chí đã được duyệt và có test evidence.
- Không còn defect nghiêm trọng chưa được xử lý hoặc chấp thuận đúng thẩm quyền.
- Bảo mật, quyền, SoD và dữ liệu đã được xác nhận.
- Có log, monitoring, retry, đối soát và hướng dẫn xử lý lỗi.
- Có tài liệu, mã nguồn/package, cấu hình và quyền sở hữu rõ.
- Đội vận hành đã nhận bàn giao và biết cách hỗ trợ.
- Kế hoạch nâng cấp và kiểm thử tương thích được đưa vào lịch bảo trì.

## 11. Quản lý vòng đời và đánh giá lại khi ERP thay đổi

Một extension có thể hợp lý ở thời điểm triển khai nhưng không còn cần thiết khi nhà cung cấp bổ sung chức năng chuẩn hoặc doanh nghiệp thay đổi mô hình vận hành. Vì vậy cần quản lý từ lúc đề xuất đến khi ngừng sử dụng.

### 11.1. Vòng đời extension

~~~~text
Proposed
  -> Assessed
  -> Approved / Rejected / Deferred
  -> Designed
  -> Built
  -> Tested
  -> Released
  -> Operated and Monitored
  -> Reviewed
  -> Retained / Refactored / Replaced / Retired
~~~~

### 11.2. Rà soát theo chu kỳ

Ít nhất tại các thời điểm lập kế hoạch nâng cấp hoặc thay đổi lớn, cần hỏi:

- Nhà cung cấp đã bổ sung chức năng chuẩn đáp ứng gap cũ chưa?
- Extension còn được sử dụng không, số lượng giao dịch và người dùng là bao nhiêu?
- Có defect, sự cố hoặc chi phí hỗ trợ lặp lại không?
- API/extension point có thay đổi hoặc sắp hết hỗ trợ không?
- Có thể thay bằng cấu hình, workflow hoặc dịch vụ chuẩn không?
- Dữ liệu và lịch sử có thể di chuyển/đối soát khi thay thế không?
- Ai phê duyệt việc giữ, refactor, thay thế hoặc retire?

### 11.3. Kế hoạch retire

Ngừng một extension không chỉ là tắt ứng dụng. Cần xác định người dùng, giao dịch đang mở, dữ liệu lịch sử, API consumer, quyền dịch vụ, báo cáo phụ thuộc, tài liệu và hợp đồng. Phải thông báo, chuyển dữ liệu nếu cần, vô hiệu hóa kết nối, thu hồi secret/quyền, xác nhận không còn giao dịch phụ thuộc và lưu hồ sơ theo chính sách.

## 12. Ví dụ đánh giá: yêu cầu bổ sung luồng phê duyệt mua hàng

### 12.1. Bối cảnh giả định

Một doanh nghiệp triển khai ERP cho ba pháp nhân. Bộ phận mua hàng đề nghị phát triển một màn hình phê duyệt riêng vì muốn:

- Đơn mua dưới **50 triệu VND** được duyệt bởi trưởng bộ phận.
- Đơn từ **50 triệu đến 200 triệu VND** cần trưởng bộ phận và kiểm soát tài chính.
- Đơn trên **200 triệu VND** cần thêm giám đốc đơn vị.
- Nhà cung cấp mới phải được xác minh trước khi phát hành đơn.
- Người dùng muốn hiển thị trạng thái và lý do trả về trên cùng một màn hình.

Các ngưỡng trên là giả định minh họa. Nhóm dự án phải xác nhận giá trị trước/sau thuế, quy tắc tiền tệ, phạm vi pháp nhân và thẩm quyền thực tế.

### 12.2. Kiểm tra chức năng chuẩn

Đối tác trình diễn workflow chuẩn của ERP và xác nhận sản phẩm hỗ trợ:

- Điều kiện duyệt theo loại chứng từ, tổ chức và giá trị.
- Tra người duyệt theo vai trò/ma trận thẩm quyền.
- Duyệt tuần tự và trạng thái task.
- Trả về, từ chối, ghi lý do và gửi lại.
- Lịch sử quyết định và thông báo.

Sau khi cấu hình thử, nhóm nghiệp vụ xác nhận các ngưỡng có thể được đáp ứng bằng decision rule. Màn hình trạng thái hiện tại chưa có một cột lý do trả về theo cách người dùng mong muốn, nhưng workflow đã lưu lý do trong lịch sử và có thể hiển thị qua chức năng chuẩn hoặc báo cáo.

### 12.3. So sánh các phương án

| Phương án | Đáp ứng | Chi phí/rủi ro | Đánh giá |
|---|---|---|---|
| A. Dùng workflow chuẩn và cấu hình ngưỡng | Đáp ứng các cấp duyệt, người duyệt, return và audit. | Thay đổi cách làm nhỏ; cần cấu hình và UAT. | **Ưu tiên** cho logic phê duyệt. |
| B. Dùng báo cáo/view chuẩn để hiển thị lý do trả về | Có thể đáp ứng nhu cầu tra cứu nếu trường dữ liệu có sẵn. | Cần xác nhận khả năng lọc, quyền và trải nghiệm người dùng. | Thử trước khi phát triển màn hình riêng. |
| C. Extension hiển thị dashboard trạng thái | Bổ sung trải nghiệm tổng hợp mà không thay logic duyệt. | Cần API, quyền đọc, đồng bộ và monitoring. | Chỉ xem xét nếu phương án chuẩn không đáp ứng nhu cầu có giá trị rõ. |
| D. Viết workflow riêng thay thế workflow ERP | Có thể tự thiết kế mọi trạng thái. | Tạo hai nguồn quy tắc, rủi ro SoD, tích hợp, nâng cấp và hỗ trợ cao. | Không ưu tiên; cần chứng minh lý do đặc biệt nếu đề xuất. |

### 12.4. Quyết định minh họa

Chủ quy trình và tài chính chấp thuận dùng workflow chuẩn với ngưỡng được cấu hình; chủ dữ liệu nhà cung cấp xác nhận điều kiện xác minh; IT kiểm tra quyền và lịch sử. Nhóm thử báo cáo/view chuẩn để hiển thị lý do trả về. Nếu kết quả đáp ứng tiêu chí người dùng, không cần viết màn hình riêng.

Nếu sau kiểm thử người dùng chứng minh cần dashboard tổng hợp nhiều pháp nhân, có thể đánh giá extension chỉ đọc qua API được hỗ trợ. Extension này không được tự quyết định phê duyệt hoặc tạo một trạng thái workflow thứ hai; ERP vẫn là nguồn sự thật của quyết định.

### 12.5. Ca kiểm thử cần có

- Đơn mua tại các biên ngưỡng: dưới, bằng và trên 50 triệu; dưới, bằng và trên 200 triệu.
- Đơn có nhà cung cấp mới và nhà cung cấp đã xác minh.
- Người duyệt không có quyền hoặc người được ủy quyền.
- Trả về, sửa, gửi lại và lưu lý do.
- Thay đổi giá trị sau khi đã duyệt và yêu cầu duyệt lại.
- Người dùng chỉ xem được dữ liệu pháp nhân thuộc phạm vi.
- Dashboard không hiển thị dữ liệu ngoài quyền và trạng thái khớp workflow chuẩn.
- API lỗi, timeout, retry và dữ liệu trạng thái đến muộn.

## 13. Những sai lầm thường gặp khi phát triển thêm

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chưa trình diễn chức năng chuẩn đã kết luận gap. | Phát triển thứ sản phẩm đã có, tăng chi phí và rủi ro. | Bắt buộc fit-to-standard theo kịch bản đầu-cuối. |
| Dùng mã để bù quy trình chưa thống nhất. | Tùy biến chứa nhiều ngoại lệ và khó quản trị. | Chốt To-Be, vai trò, dữ liệu và chính sách trước. |
| Tùy biến vì một đơn vị yêu cầu mà không đánh giá phạm vi. | Tạo nhiều phiên bản và khó nâng cấp. | Xác định nhu cầu chung/địa phương và owner. |
| Can thiệp trực tiếp vào lõi không được hỗ trợ. | Rủi ro tương thích và phụ thuộc nhà cung cấp. | Ưu tiên extension point/API được hỗ trợ. |
| Không có owner sau go-live. | Không ai chịu trách nhiệm khi lỗi hoặc nghiệp vụ đổi. | Chỉ phê duyệt khi có business owner và technical owner. |
| Chỉ tính chi phí phát triển. | TCO bị đánh giá thấp, ngân sách vận hành thiếu. | Tính test, support, nâng cấp, license và retire. |
| Không kiểm thử regression. | Extension làm hỏng chức năng chuẩn. | Có test pack và regression theo tác động. |
| Không kiểm soát dữ liệu và quyền API. | Lộ dữ liệu hoặc ghi sai giao dịch. | Data owner, IAM, least privilege, log và secret management. |
| Không quản lý phiên bản. | Không biết bản nào đã được kiểm thử/nghiệm thu. | Release package, versioning và promotion có kiểm soát. |
| Không xem xét lại extension. | Duy trì mã không còn cần thiết. | Review theo chu kỳ và có kế hoạch retire. |

## 14. Checklist và bài tập áp dụng

### 14.1. Checklist trước khi chấp thuận phát triển thêm

- [ ] Vấn đề kinh doanh, phạm vi và tiêu chí chấp nhận đã được mô tả rõ.
- [ ] Đã trình diễn chức năng chuẩn theo kịch bản đầu-cuối.
- [ ] Đã thử cấu hình, workflow, role, báo cáo và khả năng sản phẩm hỗ trợ.
- [ ] Đã phân biệt gap do quy trình, dữ liệu, cấu hình hay giới hạn sản phẩm.
- [ ] Các phương án standard/configure/integrate/extend/customize đã được so sánh.
- [ ] Có căn cứ về tuân thủ, kiểm soát, lợi ích hoặc khác biệt kinh doanh.
- [ ] Tác động kiến trúc, dữ liệu, quyền, tích hợp và báo cáo đã được đánh giá.
- [ ] TCO gồm phát triển, kiểm thử, vận hành, nâng cấp và retire đã được ước tính.
- [ ] Có business owner, technical owner và service owner sau go-live.
- [ ] Có thiết kế API/extension point, xử lý lỗi, security và monitoring nếu áp dụng.
- [ ] Có chiến lược SIT/UAT/regression/upgrade compatibility test.
- [ ] Có tài liệu, release plan, rollback và bàn giao vận hành.
- [ ] Đã được phê duyệt đúng thẩm quyền và liên kết với baseline/CR.

### 14.2. Bài tập

Một doanh nghiệp phân phối triển khai ERP cho bốn chi nhánh. Các chi nhánh yêu cầu phát triển một màn hình riêng để duyệt đơn bán. Lý do là họ muốn mỗi chi nhánh có màu sắc, cách sắp xếp trường và bộ lọc riêng; đồng thời một chi nhánh yêu cầu bổ sung bước kiểm tra tín dụng khi khách hàng vượt hạn mức. ERP đang có chức năng chuẩn về layout theo vai trò, bộ lọc cá nhân, workflow phê duyệt theo ngưỡng và kiểm tra hạn mức tín dụng.

Hãy trả lời:

1. Yêu cầu nào có thể đáp ứng bằng personalization/configuration?
2. Có lý do nào đủ để xây một màn hình workflow riêng cho cả bốn chi nhánh không?
3. Bước kiểm tra tín dụng cần được phân tích như thế nào trước khi kết luận có gap?
4. Nếu một chi nhánh thật sự có yêu cầu pháp lý bổ sung chưa được ERP hỗ trợ, cần đánh giá phương án nào và ai phải xác nhận?
5. Những chi phí vòng đời và ca kiểm thử nào cần đưa vào quyết định?

### 14.3. Gợi ý tự đối chiếu

1. Màu sắc, layout và bộ lọc cá nhân thường nên dùng personalization nếu sản phẩm hỗ trợ. Workflow theo ngưỡng và kiểm tra hạn mức nên thử cấu hình chuẩn trước.
2. Chưa có căn cứ để xây màn hình workflow riêng vì các yêu cầu được nêu phần lớn đã có chức năng chuẩn. Cần thống nhất giao diện/role và đào tạo.
3. Xác định nguồn dữ liệu hạn mức, thời điểm cập nhật, ngưỡng, loại đơn, ngoại lệ, người duyệt, hành vi khi dữ liệu cũ/thiếu và tác động đến kho/giao hàng. Sau đó thử cấu hình trên kịch bản đầu-cuối.
4. Người phụ trách pháp lý/tuân thủ xác nhận nghĩa vụ và phạm vi; chủ quy trình xác nhận tác động; kiến trúc sư đánh giá extension/API/tích hợp; bảo mật, dữ liệu và IT vận hành rà soát; cấp có thẩm quyền phê duyệt TCO và ngoại lệ.
5. Tính chi phí thiết kế, build, license, SIT/UAT, regression, bảo trì, nâng cấp và retire. Kiểm thử layout/role, ngưỡng tín dụng, dữ liệu thiếu/cũ, người duyệt sai quyền, truy cập chéo chi nhánh, tích hợp lỗi và tương thích sau nâng cấp.

**Điểm cần ghi nhớ:** Dùng chức năng chuẩn trước khi phát triển thêm là một quyết định về quy trình, kiến trúc và chi phí vòng đời. Dự án cần hiểu đúng nhu cầu, trình diễn chức năng chuẩn, thử cấu hình và chỉ giữ gap có căn cứ. Khi phải mở rộng, hãy chọn cơ chế được hỗ trợ, giữ ranh giới dữ liệu và trách nhiệm rõ, có owner, TCO, kiểm thử và kế hoạch nâng cấp. Cách làm này giúp ERP đáp ứng nhu cầu thực tế mà vẫn duy trì khả năng bảo trì, mở rộng và vận hành lâu dài.
