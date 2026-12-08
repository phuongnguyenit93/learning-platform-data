# Phân biệt cải thiện có giá trị với làm đẹp mã theo sở thích

> **Chương:** Ưu tiên và nợ kỹ thuật  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL` — học nhận diện code smell như Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery để phát hiện rủi ro về trách nhiệm và khả năng bảo trì; kiểm chứng bằng ngữ cảnh, test và chỉ số rồi chọn kỹ thuật refactoring phù hợp thay vì sửa máy móc.

Một đoạn code có thể chưa đẹp nhưng vẫn đang đáp ứng tốt nhu cầu hiện tại. Một đoạn khác trông gọn gàng, có tên class đẹp và ít dòng hơn nhưng lại gây lỗi khi chính sách thay đổi. Vì vậy, **không phải mọi refactoring đều có giá trị như nhau**. Cải thiện đáng làm là thay đổi giúp giảm rủi ro, giảm chi phí thay đổi, tăng khả năng kiểm chứng hoặc mở đường cho một mục tiêu sản phẩm cụ thể. Làm đẹp theo sở thích chỉ thay đổi hình thức mà không có bằng chứng cho thấy người dùng, đội phát triển hoặc hệ thống được lợi.

Code smell là tín hiệu để điều tra, không phải mệnh lệnh phải sửa. Long Method có thể khiến một quy tắc khó kiểm thử; Duplicate Code có thể làm một chính sách bị cập nhật thiếu ở một nơi; Large Class có thể tập trung nhiều lý do thay đổi. Nhưng một method dài, một đoạn trùng lặp nhỏ hoặc một class có nhiều field chưa đủ để kết luận rằng cần refactor ngay.

Một quyết định refactoring tốt bắt đầu từ **vấn đề quan sát được**: thay đổi mất nhiều thời gian vì phải sửa nhiều bản sao, lỗi lặp lại vì policy không nhất quán, test cần dựng cả database để kiểm tra một phép tính, hoặc một feature sắp tới buộc phải sửa nhiều tầng. Ta so sánh giá trị kỳ vọng với chi phí, rủi ro và độ bất định; sau đó chọn thay đổi nhỏ nhất đủ giải quyết vấn đề.

Bài học này hướng dẫn cách ưu tiên cải thiện code dựa trên bằng chứng, đánh giá nợ kỹ thuật qua “lãi” phải trả ở những lần thay đổi tiếp theo, phân biệt refactoring có mục tiêu với cleanup thuần thẩm mỹ, và kiểm tra xem cải thiện có tạo ra kết quả thật hay không.

Sau bài học, bạn có thể:

- Phân biệt code smell, nợ kỹ thuật, lỗi chức năng và sở thích phong cách.
- Nhận diện giá trị của refactoring qua change friction, defect risk, khả năng kiểm thử, vận hành và nhu cầu sản phẩm.
- Ước lượng “principal” và “interest” của nợ kỹ thuật bằng bằng chứng phù hợp.
- So sánh lợi ích, chi phí, rủi ro, độ bất định và chi phí trì hoãn.
- Chọn việc cần làm ngay, làm cùng feature, ghi nhận để xem lại hoặc chủ động không refactor.
- Ưu tiên theo tác động và khả năng thay đổi thay vì chỉ đếm smell, dòng code hoặc điểm complexity.
- Lập kế hoạch refactor nhỏ có test, phạm vi và tiêu chí hoàn tất rõ.
- Ghi nợ kỹ thuật trong backlog với owner, trigger, rủi ro và điều kiện xem xét lại.
- Đánh giá kết quả sau refactor bằng thời gian thay đổi, số lỗi, change amplification và độ tin cậy của test.
- Tránh metric gaming, cleanup lan rộng và rewrite không có bằng chứng.

## 1. Refactoring có giá trị là gì?

Refactoring là thay đổi cấu trúc bên trong code mà vẫn giữ hành vi quan sát được theo contract đã xác định. Giá trị của refactoring nằm ở **hệ quả đối với công việc và rủi ro**, không nằm ở việc code trông hiện đại hơn.

Một refactoring có giá trị thường phục vụ một hoặc nhiều mục tiêu:

- **Giảm rủi ro lỗi:** một chính sách quan trọng không còn được sao chép ở nhiều nơi.
- **Giảm chi phí thay đổi:** một yêu cầu chỉ cần sửa đúng owner thay vì tìm và cập nhật nhiều module.
- **Tăng khả năng kiểm thử:** quy tắc nghiệp vụ có thể được kiểm tra mà không khởi động database hoặc network.
- **Giảm coupling:** thay đổi ORM, API hoặc SDK không buộc domain thay đổi theo.
- **Làm rõ trách nhiệm:** caller biết nơi nào quyết định policy, nơi nào chỉ map dữ liệu.
- **Cải thiện vận hành:** ít resource leak, retry sai, timeout hoặc lỗi khó truy vết.
- **Mở đường cho feature cụ thể:** kiến trúc được chỉnh đúng mức để một yêu cầu đã xác định có thể triển khai an toàn.
- **Giảm chi phí hiểu và review:** người bảo trì tìm được quy tắc, invariant và test nhanh hơn.

### 1.1. Làm đẹp theo sở thích là gì?

Một thay đổi có thể chỉ là sở thích nếu lý do chủ yếu là:

- “Tôi thích class này ngắn hơn.”
- “Tên biến này không theo cách tôi thường đặt.”
- “Có thể đổi sang pattern mới cho hiện đại.”
- “Đoạn này có thể dùng một interface.”
- “Tool báo complexity cao hơn ngưỡng, nên phải tách ngay.”
- “Tôi muốn toàn bộ thư mục có cùng phong cách dù chưa có vấn đề cụ thể.”

Các ý kiến đó không nhất thiết sai. Naming, format và consistency có thể giảm chi phí đọc code. Nhưng cần đặt trong **quy ước chung của team và tác động thực tế**. Không nên biến sở thích cá nhân thành refactor rộng, rủi ro cao hoặc không có tiêu chí kiểm chứng.

### 1.2. Cải thiện hình thức vẫn có thể tạo giá trị

Không nên hiểu “thẩm mỹ” là vô ích. Một naming convention nhất quán có thể giảm hiểu nhầm; formatter chung có thể giảm tranh luận trong review; tách một expression phức tạp thành hàm có tên có thể làm invariant dễ thấy hơn.

Điểm phân biệt là **mối liên hệ với một lợi ích có thể giải thích**:

| Thay đổi | Chỉ là hình thức khi | Có giá trị khi |
| --- | --- | --- |
| Đổi tên method | Chỉ phản ánh gu đặt tên | Tên cũ che giấu hành vi hoặc khiến caller dùng sai |
| Format code | Tạo diff lớn không cần thiết | Tự động hóa format giúp review tập trung vào logic |
| Extract Function | Tách vài dòng chỉ để giảm số dòng | Đặt tên cho một quyết định nghiệp vụ hoặc tạo seam để test |
| Introduce Interface | Thêm abstraction cho mọi class | Tách dependency bên ngoài hoặc bảo vệ contract có owner |
| Giảm complexity | Chỉ làm chỉ số đẹp | Làm các nhánh policy rõ và giảm lỗi ở boundary |
| Xóa duplicate | Gộp mọi đoạn giống cú pháp | Hợp nhất cùng một quy tắc thường bị cập nhật lệch |
| Chuyển sang pattern mới | Vì pattern đang được ưa chuộng | Giải quyết một vấn đề biến thể hoặc lifecycle đã quan sát |

## 2. Code smell không tự động là nợ kỹ thuật

Code smell là một dấu hiệu cho thấy cấu trúc có thể gây khó khăn. Nợ kỹ thuật là **chi phí hoặc rủi ro tương lai phát sinh từ một quyết định kỹ thuật**. Hai khái niệm liên quan nhưng không đồng nghĩa.

- Một Long Method chưa chắc là nợ nếu nó ổn định, có contract rõ và không cản trở thay đổi.
- Một đoạn Duplicate Code có thể là nợ nếu cùng một policy phải cập nhật ở nhiều nơi và đã gây lỗi.
- Một dependency framework trong domain có thể chưa gây bug nhưng làm tăng chi phí đổi công nghệ hoặc test.
- Một quyết định tạm thời có thể là nợ có chủ đích nếu team hiểu trade-off, có owner và trigger trả nợ.
- Một bug đang xảy ra là vấn đề chất lượng cần xử lý; không nên chỉ ghi nó vào backlog “technical debt” để trì hoãn.

### 2.1. Phân biệt các loại công việc

| Loại | Câu hỏi chính | Ví dụ | Cách xử lý |
| --- | --- | --- | --- |
| **Bug/incident** | Hành vi có vi phạm contract hiện tại không? | Hai bản sao policy cho kết quả khác nhau | Sửa lỗi và kiểm thử; có thể refactor để ngăn tái diễn |
| **Feature work** | Cần hành vi mới nào? | Thêm phương thức thanh toán | Xây dựng theo contract và kiểm soát rủi ro |
| **Refactoring có mục tiêu** | Cấu trúc hiện tại cản trở mục tiêu nào? | Tách policy để thêm rule an toàn | Gắn với feature, defect hoặc chi phí thay đổi |
| **Nợ kỹ thuật** | Quyết định hiện tại đang làm tăng chi phí/rủi ro nào? | ORM model rò vào domain | Ghi nhận, ưu tiên và trả nợ theo trigger |
| **Cleanup thẩm mỹ** | Thay đổi có lợi ích thực tế nào? | Đổi tên nhiều biến theo sở thích | Làm theo quy ước và phạm vi nhỏ nếu lợi ích rõ |
| **Nâng cấp công nghệ** | Hỗ trợ, bảo mật hoặc tương thích có yêu cầu gì? | Runtime hết hỗ trợ | Ưu tiên theo security, vận hành và deadline |

### 2.2. “Nợ” không có nghĩa mọi code cũ đều phải thay

Một module lâu năm có thể ổn định, ít thay đổi và có test tốt. Một module mới có thể đã có coupling cao vì thiết kế sai từ đầu. Tuổi của code không phải thước đo nợ kỹ thuật.

Câu hỏi hữu ích hơn:

- Có yêu cầu nào bị chậm hoặc khó triển khai vì cấu trúc này?
- Đã từng có bug do các bản sao không đồng nhất chưa?
- Mỗi lần thay đổi phải sửa bao nhiêu nơi?
- Test có cần phụ thuộc hạ tầng không cần thiết không?
- Thay đổi nhỏ có gây regression ở khu vực không liên quan không?
- Có dependency hoặc component đã hết hỗ trợ, có rủi ro bảo mật/vận hành không?

## 3. Hiểu “principal” và “interest” của nợ kỹ thuật

Ẩn dụ nợ kỹ thuật thường có hai phần:

- **Principal (chi phí trả gốc):** công sức và rủi ro cần bỏ ra để sửa cấu trúc hiện tại.
- **Interest (chi phí lãi):** phần chi phí tăng thêm mỗi khi team tiếp tục làm việc trên cấu trúc đó.

Ví dụ, một chính sách tính phí được sao chép ở bốn module. Principal là công việc xác minh semantics, viết test, tạo policy chung và chuyển caller. Interest là thời gian mỗi lần thay đổi phải tìm bốn bản sao, review bốn diff, kiểm tra bốn luồng và xử lý nguy cơ một bản bị bỏ sót.

### 3.1. Lãi kỹ thuật có thể biểu hiện thế nào?

| Dạng “lãi” | Bằng chứng có thể quan sát |
| --- | --- |
| **Change amplification** | Một thay đổi yêu cầu sửa nhiều file/module không liên quan trực tiếp |
| **Rework** | PR phải sửa lại do hiểu nhầm cấu trúc hoặc bỏ sót caller |
| **Regression risk** | Lỗi xuất hiện ở nơi khác sau thay đổi cục bộ |
| **Testing cost** | Unit test phải khởi động DB/network để kiểm tra policy thuần |
| **Review cost** | Reviewer mất thời gian lần theo dependency và trạng thái ẩn |
| **Incident cost** | Sự cố lặp lại do cấu hình, retry hoặc policy không nhất quán |
| **Onboarding cost** | Người mới cần hỏi nhiều người để biết nơi chứa quy tắc |
| **Operational cost** | Build chậm, deploy khó, resource leak hoặc quan sát hệ thống kém |
| **Opportunity cost** | Feature quan trọng bị trì hoãn vì phải xử lý cấu trúc trước |

Không phải mọi chi phí đều đo được chính xác bằng giờ hoặc tiền. Có thể bắt đầu bằng số lần gặp, mức độ tác động và ví dụ cụ thể. Tránh tạo con số chính xác giả từ dữ liệu thiếu.

### 3.2. Khi nào trả nợ có lợi?

Trả nợ thường có giá trị khi:

- Một feature sắp tới sẽ chạm đúng khu vực có nợ.
- Một lỗi đã xảy ra nhiều lần do cấu trúc hiện tại.
- Rủi ro bảo mật, dữ liệu hoặc vận hành đã vượt ngưỡng chấp nhận.
- Chi phí mỗi lần thay đổi đang tăng và có bằng chứng từ nhiều PR.
- Test không thể bảo vệ behavior ở tốc độ cần thiết.
- Một dependency sắp hết hỗ trợ hoặc không còn tương thích.

Có thể trì hoãn khi code ít thay đổi, không có rủi ro quan trọng, chi phí sửa cao và chưa có mục tiêu nào cần chạm tới. Ghi nhận quyết định và trigger xem lại giúp tránh biến trì hoãn thành quên lãng.

## 4. Một khung đánh giá giá trị refactoring

Trước khi đưa một smell vào sprint, hãy viết một câu mô tả vấn đề theo cấu trúc:

> Khi **[thay đổi hoặc tình huống]**, **[cấu trúc hiện tại]** gây **[chi phí/rủi ro quan sát được]**, dẫn đến **[tác động]**. Refactoring dự kiến thay đổi **[điều gì]** để cải thiện **[kết quả có thể kiểm chứng]**.

Ví dụ:

> Khi thay đổi hạn hủy đơn, team phải cập nhật ba bản sao policy và đã từng bỏ sót worker. Tách policy thành một hàm miền có test sẽ giảm số nơi quyết định eligibility xuống một, đồng thời giữ cách API và worker xử lý kết quả riêng.

Câu mô tả này có thể được kiểm tra. “Class này không đẹp” thì không nói rõ vấn đề hay kết quả.

### 4.1. Sáu góc nhìn để đánh giá

| Góc nhìn | Câu hỏi |
| --- | --- |
| **Impact** | Nếu không sửa, ai hoặc phần nào bị ảnh hưởng? |
| **Likelihood** | Tình huống gây vấn đề xảy ra thường xuyên đến đâu? |
| **Change friction** | Cấu trúc làm một thay đổi cụ thể tốn thêm bao nhiêu bước? |
| **Cost to fix** | Cần bao nhiêu công sức, kiểm thử và phối hợp? |
| **Risk of refactor** | Thay đổi có thể làm hỏng contract hoặc side effect nào? |
| **Confidence** | Bằng chứng và test hiện tại đủ chắc đến đâu? |

Không nhất thiết phải chấm điểm số cho mọi tiêu chí. Có thể dùng mức thấp/trung bình/cao cùng dẫn chứng. Với thay đổi lớn, hãy tách phần chưa chắc chắn thành một spike ngắn để thu thập thông tin trước khi cam kết.

### 4.2. Tác động và khả năng xảy ra

Một smell có thể ít gặp nhưng hậu quả rất nghiêm trọng. Ví dụ, một đoạn code authorization hiếm khi chạy nhưng nếu sai có thể cho phép truy cập trái phép. Ngược lại, một helper format có thể được gọi hàng triệu lần nhưng nếu chỉ gây chậm review vài giây thì chưa chắc là ưu tiên cao.

Đánh giá rủi ro nên xét cả:

- Mức nghiêm trọng của hậu quả.
- Khả năng xảy ra trong điều kiện thật.
- Khả năng phát hiện trước khi người dùng bị ảnh hưởng.
- Phạm vi người dùng/dữ liệu/hệ thống bị tác động.
- Khả năng rollback hoặc phục hồi.

### 4.3. Chi phí trì hoãn (cost of delay)

Một refactor có thể có giá trị vì nó mở đường cho một feature hoặc giảm rủi ro trước deadline. Hãy hỏi: **nếu đợi thêm một chu kỳ, điều gì trở nên đắt hơn?**

- Một thay đổi sắp tới phải tiếp tục cập nhật nhiều bản sao.
- Một dependency hết hỗ trợ vào ngày cụ thể.
- Một migration sẽ làm thay đổi nhiều module nếu ranh giới chưa rõ.
- Một sự cố đang tái diễn.
- Một feature đang bị block vì test không thể cô lập policy.

Nếu không có sự kiện hoặc thay đổi nào sắp đến và code ổn định, chi phí trì hoãn có thể thấp. Không nên ưu tiên chỉ vì một smell tồn tại lâu.

## 5. Ví dụ quyết định: cùng một smell, giá trị khác nhau

Giả sử hai class đều dài khoảng 180 dòng và có nhiều nhánh.

### Tình huống A — Long Method trong luồng thanh toán

- Method chứa eligibility, authorization, capture, retry và ghi audit.
- Một incident gần đây xảy ra vì retry nhầm sau khi provider đã capture.
- Test phải gọi SDK sandbox để kiểm tra điều kiện thuần.
- Sắp có thêm provider mới.
- Team mất nhiều thời gian review mỗi thay đổi.

Đây là ứng viên ưu tiên cao vì có **rủi ro tiền và side effect**, có thay đổi sắp tới và có bằng chứng về chi phí. Có thể tách policy thuần, adapter provider và orchestration; không cần rewrite toàn bộ payment module.

### Tình huống B — Long Method trong báo cáo nội bộ ít thay đổi

- Method dài nhưng chỉ chạy hàng tháng.
- Logic ổn định, có integration test và không có incident.
- Không có feature mới chạm vào module.
- Refactor cần thay đổi nhiều format output và có nguy cơ ảnh hưởng báo cáo cũ.

Có thể ghi nhận nhưng chưa ưu tiên. Nếu lần sau thêm một report mới, hãy xem xét refactor đúng phần được chạm tới. **Số dòng giống nhau không có nghĩa giá trị sửa giống nhau.**

## 6. Bảng ưu tiên minh họa

Bảng dưới đây dùng để thảo luận, không phải công thức phổ quát:

| Candidate | Bằng chứng | Tác động nếu giữ nguyên | Chi phí/rủi ro sửa | Quyết định minh họa |
| --- | --- | --- | --- | --- |
| Policy hủy đơn bị sao chép ở API và worker | Một lần lệch policy, hai lần sửa trong PR gần đây, feature mới cần đổi hạn | Cao | Trung bình, có thể test boundary | Ưu tiên cùng feature |
| Domain import ORM generated model | Đổi schema làm domain và use case không compile | Trung bình đến cao, tùy nhịp schema | Trung bình/cao vì nhiều caller | Tách adapter theo từng use case |
| Helper format tên địa chỉ hơi dài | Không có bug, ít thay đổi, dễ đọc | Thấp | Thấp nhưng không mở ra mục tiêu nào | Để sau hoặc giữ nguyên |
| Dependency runtime hết hỗ trợ | Thông báo hỗ trợ kết thúc, có lỗ hổng đã công bố | Cao, deadline rõ | Cao, cần migration | Lập kế hoạch ưu tiên |
| Test fixture lặp vài dòng | Không gây khó hiểu, test độc lập | Thấp | Có thể làm test khó đọc nếu abstraction sai | Không bắt buộc refactor |

### 6.1. Ưu tiên theo nhóm quyết định

- **Làm ngay:** rủi ro nghiêm trọng, incident lặp lại, deadline bảo mật/vận hành, hoặc blocker cho feature.
- **Làm cùng feature:** cấu trúc cản trở yêu cầu đang triển khai; refactor có thể thu hẹp vào vùng thay đổi.
- **Lên backlog có trigger:** có bằng chứng nhưng chi phí trả nợ chưa hợp lý ở hiện tại.
- **Không làm:** không có lợi ích rõ, abstraction làm tăng coupling hoặc code đã đủ tốt cho nhu cầu hiện tại.

“Không làm” là một quyết định kỹ thuật hợp lệ khi có lý do và có thể xem lại nếu bối cảnh đổi.

## 7. Đánh giá một đề xuất cleanup thẩm mỹ

Trước khi chấp nhận PR cleanup rộng, hãy yêu cầu tác giả làm rõ:

1. Vấn đề nào đang được giải quyết?
2. Có ví dụ cụ thể về bug, thay đổi chậm, test khó hoặc hiểu nhầm không?
3. Những file nào cần đổi để giải quyết vấn đề?
4. Có cách nhỏ hơn với cùng lợi ích không?
5. Hành vi quan sát được nào phải giữ nguyên?
6. Test nào bảo vệ hành vi đó?
7. Sau refactor, team kỳ vọng điều gì sẽ dễ hơn?
8. Rủi ro và cách rollback là gì?

### 7.1. Ví dụ: đổi tên toàn bộ module

Một PR đổi hàng trăm tên biến từ `data` sang các tên cụ thể. Nếu tên hiện tại gây hiểu nhầm ở một vài điểm quan trọng, đổi tên có mục tiêu là hợp lý. Nhưng đổi toàn bộ chỉ vì người viết không thích tên `data` có thể:

- Tạo diff lớn làm khó review logic.
- Gây merge conflict.
- Làm blame/history khó theo dõi.
- Không thay đổi contract hoặc giảm lỗi.
- Tăng rủi ro sửa nhầm ở các call site.

Cách tốt hơn là đổi tên những symbol gây hiểu nhầm trong phạm vi đang sửa, giữ diff nhỏ và nêu lợi ích đọc hiểu cụ thể.

### 7.2. Ví dụ: chuyển mọi class sang interface

Một team muốn tạo interface cho mọi class để “dễ mock”. Kết quả là nhiều interface chỉ có một implementation, không bảo vệ boundary nào và phải cập nhật đồng thời với class.

Nếu dependency có side effect hoặc nằm ở boundary, abstraction có thể hữu ích. Nếu một hàm thuần chỉ cộng hai số, test trực tiếp thường đơn giản hơn. **Mockability không phải mục tiêu độc lập**; test nên kiểm tra contract thực với ít indirection nhất.

### 7.3. Ví dụ: giảm complexity bằng cách chia nhỏ máy móc

Tách một switch thành mười method một dòng có thể làm call graph dài hơn nhưng không làm quyết định dễ hiểu hơn. Extract nên đặt tên cho một khái niệm, một policy hoặc một bước có ý nghĩa. Nếu method mới chỉ chuyển tiếp argument, hãy xem liệu abstraction có thực sự cần thiết không.

## 8. Ví dụ refactoring có giá trị: hợp nhất policy hủy đơn bị sao chép

Giả sử hệ thống cho phép hủy đơn trong 24 giờ sau khi tạo. API và worker đều có code kiểm tra riêng. API dùng điều kiện `<=`, worker dùng `<` nên đúng tại mốc 24 giờ chúng cho kết quả khác nhau.

### 8.1. Contract minh họa

- Hạn hủy là 24 giờ kể từ `createdAtEpochMs`.
- Đơn chỉ được hủy nếu trạng thái là `PENDING`.
- Đúng tại thời điểm hết hạn, hủy không còn hợp lệ.
- Thời gian được truyền vào, không đọc trực tiếp system clock trong policy.
- API map kết quả sang HTTP response.
- Worker map kết quả sang skip/retry.
- Ví dụ không xử lý timezone vì dùng epoch milliseconds; hệ thống thực phải thống nhất precision và clock source.

### 8.2. Trước refactoring: hai bản sao có điều kiện khác nhau

```ts
type Order = Readonly<{
  id: string;
  status: "PENDING" | "PAID" | "CANCELLED";
  createdAtEpochMs: number;
}>;

function canCancelFromApi(
  order: Order,
  nowEpochMs: number
): boolean {
  const ageMs = nowEpochMs - order.createdAtEpochMs;
  return order.status === "PENDING"
    && ageMs <= 24 * 60 * 60 * 1000;
}

function canCancelFromWorker(
  order: Order,
  nowEpochMs: number
): boolean {
  const ageMs = nowEpochMs - order.createdAtEpochMs;
  return order.status === "PENDING"
    && ageMs < 24 * 60 * 60 * 1000;
}
```

Hai đoạn rất giống nhau nhưng có khác biệt tại boundary. Nếu chỉ nhìn code style, người review có thể coi đây là hai cách viết tương đương. Test ở đúng mốc 24 giờ cho thấy policy không nhất quán.

### 8.3. Test phát hiện lỗi trước khi refactor

```ts
import { describe, expect, it } from "vitest";

const createdAt = 1_000_000;
const deadline = 24 * 60 * 60 * 1000;

const pendingOrder: Order = {
  id: "ORD-1",
  status: "PENDING",
  createdAtEpochMs: createdAt
};

describe("cancellation policy before refactor", () => {
  it("reveals inconsistent decision at exact deadline", () => {
    const now = createdAt + deadline;

    expect(canCancelFromApi(pendingOrder, now)).toBe(true);
    expect(canCancelFromWorker(pendingOrder, now)).toBe(false);
  });
});
```

Test này mô tả sự không nhất quán, không phải behavior mong muốn cuối cùng. Product/domain owner phải xác nhận contract đúng. Trong ví dụ, contract đã nêu là **đúng tại deadline thì hết hạn**, nên API đang sai.

### 8.4. Sau refactoring: một policy thuần có kết quả giải thích được

```ts
type CancellationDecision =
  | { allowed: true }
  | {
      allowed: false;
      reason: "ORDER_NOT_PENDING" | "CANCELLATION_WINDOW_EXPIRED";
    };

const CANCELLATION_WINDOW_MS = 24 * 60 * 60 * 1000;

function evaluateCancellation(
  order: Order,
  nowEpochMs: number
): CancellationDecision {
  if (order.status !== "PENDING") {
    return { allowed: false, reason: "ORDER_NOT_PENDING" };
  }

  if (!Number.isSafeInteger(nowEpochMs)
      || !Number.isSafeInteger(order.createdAtEpochMs)
      || nowEpochMs < order.createdAtEpochMs) {
    throw new Error("Invalid cancellation time");
  }

  const deadline = order.createdAtEpochMs + CANCELLATION_WINDOW_MS;
  if (!Number.isSafeInteger(deadline)) {
    throw new Error("Invalid cancellation time");
  }

  if (nowEpochMs >= deadline) {
    return {
      allowed: false,
      reason: "CANCELLATION_WINDOW_EXPIRED"
    };
  }

  return { allowed: true };
}
```

Policy nhận thời gian tường minh, không gọi clock và không thực hiện I/O. Nó trả reason để caller quyết định cách phản hồi theo contract riêng. Việc trả reason cũng giúp test và log giải thích được quyết định.

### 8.5. Caller giữ trách nhiệm giao tiếp riêng

```ts
function toHttpCancellationResponse(
  decision: CancellationDecision
): { status: number; body: unknown } {
  if (decision.allowed) {
    return { status: 200, body: { cancelled: true } };
  }

  if (decision.reason === "ORDER_NOT_PENDING") {
    return { status: 409, body: { code: "ORDER_NOT_CANCELLABLE" } };
  }

  return { status: 409, body: { code: "CANCELLATION_WINDOW_EXPIRED" } };
}

function shouldWorkerCancel(
  decision: CancellationDecision
): boolean {
  return decision.allowed;
}
```

API và worker vẫn có thể xử lý kết quả khác nhau. Điều được chia sẻ là **quyết định nghiệp vụ**, không phải HTTP status hoặc workflow của worker.

### 8.6. Test contract sau refactoring

```ts
describe("evaluateCancellation", () => {
  it("allows cancellation before the 24-hour deadline", () => {
    expect(evaluateCancellation(
      pendingOrder,
      createdAt + deadline - 1
    )).toEqual({ allowed: true });
  });

  it("rejects cancellation at the exact deadline", () => {
    expect(evaluateCancellation(
      pendingOrder,
      createdAt + deadline
    )).toEqual({
      allowed: false,
      reason: "CANCELLATION_WINDOW_EXPIRED"
    });
  });

  it("rejects cancellation after the deadline", () => {
    expect(evaluateCancellation(
      pendingOrder,
      createdAt + deadline + 1
    )).toEqual({
      allowed: false,
      reason: "CANCELLATION_WINDOW_EXPIRED"
    });
  });

  it("rejects an order that is no longer pending", () => {
    expect(evaluateCancellation(
      { ...pendingOrder, status: "PAID" },
      createdAt + 1000
    )).toEqual({
      allowed: false,
      reason: "ORDER_NOT_PENDING"
    });
  });

  it("rejects invalid or backwards time", () => {
    expect(() => evaluateCancellation(
      pendingOrder,
      Number.NaN
    )).toThrow("Invalid cancellation time");

    expect(() => evaluateCancellation(
      pendingOrder,
      createdAt - 1
    )).toThrow("Invalid cancellation time");
  });
});
```

### 8.7. Vì sao refactoring này có giá trị?

- Có bằng chứng về policy bị sao chép và một khác biệt gây lỗi tại boundary.
- Có một contract nghiệp vụ rõ và owner xác nhận.
- Hai caller cần cùng một quyết định nhưng có output/giao tiếp riêng.
- Test policy thuần chạy nhanh, không cần API hoặc worker runtime.
- Feature thay đổi cancellation window chỉ cần đổi một policy và test tương ứng.
- Blast radius có thể kiểm soát bằng cách chuyển từng caller.

Đây là refactor có giá trị vì giảm rủi ro và change amplification, không phải chỉ vì giảm số dòng.

## 9. Kiểm chứng lợi ích trước khi và sau khi làm

Một đề xuất nên xác định **baseline** trước refactor và cách đo kết quả sau đó.

### 9.1. Chọn baseline phù hợp

| Mục tiêu | Baseline có thể dùng |
| --- | --- |
| Giảm số nơi chứa policy | Số implementation đang quyết định cùng một rule |
| Giảm change amplification | Số file/module phải sửa cho một thay đổi cùng loại |
| Giảm lỗi do lệch bản sao | Bug/incident liên quan trong giai đoạn trước |
| Tăng khả năng kiểm thử | Dependency cần khởi động, thời gian chạy test, độ ổn định |
| Giảm thời gian review | Thời gian và số vòng review cho thay đổi tương tự |
| Giảm rủi ro vận hành | Số lỗi retry, timeout, resource leak hoặc rollback |
| Làm rõ owner | Số nơi chứa quyết định và contract được công bố |

Định nghĩa khoảng thời gian và mẫu so sánh. Nếu một module chỉ có một thay đổi trong quý, không thể kết luận thời gian review đã giảm ổn định chỉ từ một PR.

### 9.2. Sau refactor, đo điều gì?

- Số nơi quyết định policy đã giảm đúng như dự kiến chưa?
- Các caller có còn tự tính lại cùng rule không?
- Test mới có bảo vệ boundary và error cases không?
- Thay đổi tiếp theo có ít file/caller hơn không?
- Có abstraction mới khiến dependency graph phức tạp hơn không?
- Có lỗi mới do mapping hoặc transaction boundary không?
- Người review có hiểu owner và contract nhanh hơn không?

Nếu mục tiêu ban đầu là giảm change amplification nhưng số module phải sửa không đổi, cần xem lại abstraction hoặc cách đo. **Không tuyên bố thành công chỉ vì PR đã merge.**

### 9.3. Không đặt target metric thiếu bối cảnh

Các mục tiêu như “giảm complexity 20%”, “đưa duplication xuống 0%” hoặc “mọi class dưới 100 dòng” có thể khiến team tối ưu con số thay vì chất lượng. Một ngưỡng cảnh báo hữu ích để tìm candidate; nó không thay thế review.

## 10. Ước lượng effort, risk và độ bất định

Ước lượng refactor không chỉ là số file cần sửa. Hãy tính cả việc hiểu contract, tạo test, chuyển caller, rollout và xử lý compatibility.

### 10.1. Thành phần chi phí

- **Discovery:** tìm owner, caller, side effects, lịch sử và behavior hiện tại.
- **Safety net:** viết characterization/contract tests và chuẩn bị fixture.
- **Implementation:** thay đổi cấu trúc, tạo abstraction, map dữ liệu.
- **Migration:** chuyển caller, schema hoặc persisted state.
- **Validation:** integration, end-to-end, performance và security checks.
- **Rollout:** feature flag, compatibility, canary, monitoring hoặc rollback.
- **Coordination:** phối hợp module owner, API consumer hoặc operations.

Một refactor nhỏ về số dòng có thể tốn nhiều effort nếu chạm API công khai hoặc dữ liệu đã persist.

### 10.2. Đánh giá rủi ro refactor

| Rủi ro | Câu hỏi kiểm tra |
| --- | --- |
| Behavior drift | Có thay đổi output, rounding, error hoặc ordering không? |
| Compatibility | Caller cũ có còn hoạt động không? |
| Data migration | Dữ liệu persisted có cần đổi format không? |
| Concurrency | State/transaction/lock có thay đổi không? |
| Security | Authorization, tenant isolation hoặc secret handling có bị ảnh hưởng không? |
| Performance | Có thêm allocation, query hoặc network call không? |
| Observability | Log/metric/trace có mất hoặc đổi semantics không? |
| Rollback | Có thể quay lại phiên bản cũ mà không mất dữ liệu không? |

### 10.3. Giảm bất định trước khi cam kết

Nếu chưa rõ một dependency được dùng ở đâu, hãy làm discovery/spike ngắn:

- Tìm import và caller.
- Đọc history và contract.
- Chạy test hiện tại.
- Đo một luồng representative.
- Xác nhận owner.
- Thử một vertical slice nhỏ.

Spike cần có câu hỏi và output cụ thể. Đừng để “research” kéo dài không có tiêu chí dừng.

## 11. Cách sử dụng ma trận ưu tiên và điểm số

Một số team dùng scoring để sắp xếp backlog. Cách này hữu ích khi **các tiêu chí được định nghĩa và hiệu chỉnh cùng nhau**, nhưng điểm số không phải chân lý.

### 11.1. Thang đánh giá định tính

| Mức | Tác động | Bằng chứng | Chi phí/rủi ro |
| --- | --- | --- | --- |
| Thấp | Bất tiện nhỏ, ít người bị ảnh hưởng | Một ví dụ đơn lẻ, không có defect | Phạm vi nhỏ nhưng lợi ích không rõ |
| Trung bình | Làm chậm một nhóm hoặc một luồng | Nhiều PR/test/incident có liên quan | Có vài caller, cần regression tests |
| Cao | Ảnh hưởng dữ liệu, bảo mật, tiền, availability hoặc feature quan trọng | Incident, defect lặp, deadline hoặc policy rõ | Blast radius lớn, migration hoặc rollback khó |

Mức cao ở impact không đồng nghĩa tự động phải refactor toàn bộ. Có thể cần mitigation ngay rồi chia refactor thành các bước an toàn.

### 11.2. Dùng điểm số khi cần so sánh tương đối

Có thể lập bảng gồm:

- Value/impact.
- Likelihood.
- Change frequency.
- Cost of delay.
- Effort.
- Refactor risk.
- Confidence.

Nếu team muốn tính điểm, hãy thống nhất trọng số và ghi rõ giả định. Ví dụ, một security risk có thể được ưu tiên vượt lên dù effort lớn. **Không dùng một công thức chung cho mọi domain** và không giả định các con số định tính là xác suất khoa học.

### 11.3. RICE/WSJF và giới hạn khi áp dụng cho technical debt

Các phương pháp ưu tiên sản phẩm như RICE hoặc WSJF có thể gợi ý cách cân nhắc reach, impact, confidence, effort hoặc cost of delay. Nhưng nợ kỹ thuật thường khó đo reach và benefit như feature người dùng. Một rủi ro hiếm nhưng có hậu quả lớn không nên bị đánh tụt chỉ vì xác suất thấp hoặc chưa có incident.

Nếu áp dụng, cần:
- Bảo đảm rủi ro bảo mật/dữ liệu có tiêu chí riêng.
- Ghi confidence và nguồn bằng chứng.
- Không đếm cùng một lợi ích ở nhiều tiêu chí.
- Review kết quả với owner, không chỉ sort theo điểm.
- Cho phép override có lý do và ghi lại quyết định.

## 12. Nợ kỹ thuật nên được quản lý như thế nào?

Một backlog nợ kỹ thuật hữu ích không phải danh sách “code xấu”. Mỗi mục nên mô tả **chi phí hiện tại, lãi tương lai, trigger và điều kiện trả nợ**.

### 12.1. Mẫu ghi nhận nợ kỹ thuật

| Trường | Nội dung cần ghi |
| --- | --- |
| Title | Vấn đề cụ thể, không chỉ tên smell |
| Location/owner | Module, package, team chịu trách nhiệm |
| Evidence | PR, incident, test, metric hoặc caller |
| Impact | Hậu quả nếu giữ nguyên |
| Interest | Chi phí phát sinh mỗi lần thay đổi |
| Principal/effort | Effort ước lượng để xử lý |
| Risk | Behavior, compatibility, migration, security |
| Trigger | Feature, deadline, incident hoặc dependency change |
| Option | Sửa ngay, làm cùng feature, mitigation, giữ nguyên |
| Acceptance | Điều kiện chứng minh đã giảm vấn đề |
| Review date | Khi nào xem lại nếu chưa làm |

### 12.2. Ví dụ một debt item tốt

**Tiêu đề:** Hợp nhất policy hủy đơn đang được API và worker triển khai riêng.

- **Evidence:** Hai implementation có điều kiện boundary khác nhau; test tái hiện lệch tại mốc 24 giờ.
- **Impact:** API và worker có thể đưa ra quyết định khác nhau cho cùng một đơn.
- **Interest:** Mỗi thay đổi cancellation window phải sửa và kiểm tra hai nơi.
- **Owner:** Nhóm Order Domain.
- **Trigger:** Thay đổi chính sách hủy trong roadmap hiện tại.
- **Effort:** Tách policy thuần, test boundary, chuyển hai caller.
- **Risk:** Khác biệt behavior ở đúng deadline; cần owner xác nhận contract.
- **Acceptance:** Một policy duy nhất quyết định eligibility; API và worker map cùng result; boundary tests pass.

### 12.3. Ví dụ một debt item yếu

> “Refactor OrderService vì class quá lớn và code chưa sạch.”

Mục này thiếu bằng chứng, owner, tác động, trigger và tiêu chí hoàn tất. Nó có thể tồn tại vô hạn trong backlog vì không ai biết khi nào cần làm.

## 13. Các cách trả nợ an toàn

### 13.1. Refactor cùng feature

Nếu feature mới phải sửa module có smell, đây thường là thời điểm hợp lý để xử lý phần cấu trúc liên quan. Giữ phạm vi ở **đường đi mà feature cần**, thêm test trước và tránh mở rộng sang toàn bộ module.

### 13.2. Refactor theo lát cắt dọc

Thay vì chuyển toàn bộ hệ thống một lần, chọn một caller/use case, đưa qua abstraction mới, kiểm thử và triển khai. Sau đó chuyển caller tiếp theo.

### 13.3. Dùng strangler hoặc adapter khi cần compatibility

Nếu API hoặc module cũ có nhiều consumer, thêm boundary mới và chuyển từng consumer. Giữ adapter tương thích trong thời gian chuyển đổi, theo dõi usage và xóa đường cũ khi không còn caller.

### 13.4. Tách bugfix khỏi refactor khi behavior đang sai

Nếu phát hiện một bản sao có bug, hãy xác định behavior mong muốn trước. Có thể:
- Viết test tái hiện bug.
- Sửa behavior.
- Refactor cấu trúc riêng với test bảo vệ.
- Hoặc kết hợp nếu phạm vi nhỏ và review được.

Đừng âm thầm đổi behavior trong PR mang nhãn “refactor” mà không nói rõ.

### 13.5. Giữ nguyên khi chi phí trả nợ lớn hơn lãi kỳ vọng

Có những bản sao nhỏ, ổn định, thuộc hai module có owner khác nhau. Gộp chúng có thể tạo dependency chung và làm release khó hơn. Ghi lý do giữ riêng nếu cần; không trả nợ chỉ để giảm metric.

## 14. Dấu hiệu ưu tiên sai và metric gaming

### 14.1. Ưu tiên vì con số dễ đo

Nếu team chỉ chọn các smell có số dòng hoặc complexity cao, có thể bỏ qua rủi ro bảo mật, policy trùng nhỏ hoặc dependency hết hỗ trợ. Metric dễ đo không đồng nghĩa với tác động lớn.

### 14.2. Refactor để tăng coverage

Tăng coverage bằng test trivial hoặc mock quá nhiều có thể không bảo vệ behavior. Đo **contract, boundary và error paths**, không chỉ số dòng được chạy.

### 14.3. Chia class để đạt giới hạn dòng

Một class 300 dòng chia thành ba class 100 dòng không tự động có thiết kế tốt hơn. Nếu cả ba vẫn có cùng lý do thay đổi và phụ thuộc chặt, chỉ số class size đẹp lên mà coupling không giảm.

### 14.4. Loại clone khỏi scanner

Thêm exclusions không có lý do để giảm duplication dashboard là metric gaming. Exclusion hợp lệ cần owner, phạm vi, lý do và cơ chế kiểm soát nguồn sinh mã.

### 14.5. Rewrite để xóa debt

Rewrite có thể tạo thêm rủi ro vì behavior lịch sử, edge cases và contract chưa được ghi lại. Chỉ chọn khi có lý do chiến lược, migration plan, compatibility và nguồn lực rõ. Thường refactor từng lát cắt ít rủi ro hơn.

### 14.6. Không đo lại sau refactor

Nếu mục tiêu là giảm thời gian thay đổi nhưng không đo PR tiếp theo, team không biết lợi ích có xảy ra. Ghi lại baseline và quay lại đánh giá sau một vài thay đổi cùng loại.

## 15. Workflow quyết định có nên refactor

```mermaid
flowchart TD
    A["Nhận diện code smell hoặc đề xuất cleanup"] --> B["Nêu tình huống gây chi phí/rủi ro"]
    B --> C["Thu thập bằng chứng: PR, bug, tests, metrics, caller"]
    C --> D{"Có vấn đề thực tế hoặc mục tiêu sắp tới?"}
    D -- "Không" --> E["Giữ nguyên hoặc ghi trigger xem lại"]
    D -- "Có" --> F["Ước lượng impact, likelihood và cost of delay"]
    F --> G["Ước lượng effort, blast radius và refactor risk"]
    G --> H{"Lợi ích kỳ vọng có đáng với chi phí/rủi ro?"}
    H -- "Chưa rõ" --> I["Spike nhỏ để giảm bất định"]
    I --> F
    H -- "Chưa" --> E
    H -- "Có" --> J["Viết contract tests và chọn phạm vi nhỏ"]
    J --> K["Refactor theo lát cắt"]
    K --> L["Chạy test, review diff và kiểm tra side effects"]
    L --> M{"Tiêu chí cải thiện đạt?"}
    M -- "Không" --> N["Điều chỉnh hoặc rollback"]
    N --> G
    M -- "Có" --> O["Đo lại và cập nhật debt register"]
```

### Bước 1 — Mô tả vấn đề thay vì chỉ ghi tên smell

Không bắt đầu từ “Large Class”. Hãy mô tả thay đổi nào đang khó, lỗi nào đã xảy ra hoặc feature nào bị block.

### Bước 2 — Thu thập bằng chứng

Đọc caller, test, PR history, defect, metric và vận hành. Ghi cả bằng chứng ngược: code ổn định, ít thay đổi hoặc có lý do giữ chung.

### Bước 3 — Xác định owner và contract

Ai sở hữu policy? Input/output/error/side effects nào phải giữ? Có consumer hoặc persisted data nào bị ảnh hưởng?

### Bước 4 — Xem xét lựa chọn thay thế

Có thể sửa trực tiếp bug, thêm test, thêm adapter, thay một call site, ghi nhận debt hoặc không làm. Refactor không phải lựa chọn duy nhất.

### Bước 5 — So sánh value, effort, risk và uncertainty

Ước lượng bằng mức định tính và dẫn chứng. Nếu chưa đủ thông tin, thực hiện spike có câu hỏi cụ thể.

### Bước 6 — Chọn phạm vi nhỏ nhất đủ tạo giá trị

Ưu tiên một policy, một caller hoặc một boundary. Không mở rộng sang cleanup toàn module nếu không phục vụ mục tiêu.

### Bước 7 — Khóa behavior bằng test

Test output, boundary, lỗi, authorization, transaction, ordering và side effects theo contract. Dùng characterization test khi behavior hiện tại cần được hiểu trước.

### Bước 8 — Refactor và review theo từng bước

Giữ diff dễ review, chạy test phù hợp, xem import graph và blast radius. Tách bugfix khỏi structural change nếu giúp reviewer đánh giá rõ hơn.

### Bước 9 — Đo kết quả

Đối chiếu baseline: số bản sao, số nơi quyết định policy, thời gian thay đổi, test dependencies, defect hoặc vận hành. Ghi giới hạn của phép đo.

### Bước 10 — Cập nhật quyết định nợ kỹ thuật

Đánh dấu đã trả, đã giảm một phần, được chấp nhận có chủ đích hoặc vẫn chờ trigger. Ghi owner và ngày xem lại.

## 16. Bài tập vận dụng

### Bài tập A — Method dài nhưng ổn định

Một method 220 dòng có complexity cao nhưng không đổi trong 18 tháng, có test đầy đủ và không có bug. Có nên refactor ngay?

*Gợi ý:* Chưa có bằng chứng đủ mạnh. Kiểm tra readability, testability và kế hoạch thay đổi. Có thể giữ nguyên và xem lại khi feature chạm vào.

### Bài tập B — Duplicate policy gây incident

Một policy 8 dòng được sao chép ở ba worker. Một incident xảy ra do một worker chưa được cập nhật. Ưu tiên thế nào?

*Gợi ý:* Tác động và bằng chứng cao dù số dòng nhỏ. Xác nhận contract, tạo policy có owner, test boundary và chuyển từng caller.

### Bài tập C — Đổi tên hàng trăm biến

PR đổi tên toàn repo vì tác giả thích tên khác. Có thể giảm rủi ro review bằng cách nào?

*Gợi ý:* Xác định tên thực sự gây hiểu nhầm, giới hạn scope, theo convention chung và tránh diff cơ học rộng. Nếu chỉ là preference, không bắt buộc.

### Bài tập D — Nợ kỹ thuật chưa có trigger

Một module dùng ORM trực tiếp trong domain nhưng chưa có kế hoạch đổi database. Có nên tách ngay?

*Gợi ý:* Xem testability, schema churn, security và feature roadmap. Ghi debt item với trigger cụ thể nếu lợi ích hiện tại chưa đủ; đừng giả định đổi ORM là mục tiêu chắc chắn.

### Bài tập E — Dependency hết hỗ trợ

Một thư viện có thông báo kết thúc hỗ trợ và một lỗ hổng ảnh hưởng phiên bản đang dùng. Có nên xếp cùng nhóm cleanup thẩm mỹ?

*Gợi ý:* Không. Đây là rủi ro bảo mật/vận hành có deadline và tác động riêng. Ưu tiên mitigation/nâng cấp theo advisory, compatibility và test.

### Bài tập F — Complexity giảm nhưng code khó hiểu hơn

Sau refactor, complexity của method giảm nhưng có 12 helper một dòng và nhiều forwarding. Thành công chưa?

*Gợi ý:* Không chỉ dựa vào complexity. Xem tên có diễn đạt khái niệm không, call graph, cohesion, testability và khả năng review.

### Bài tập G — Cleanup trong feature

Feature mới cần sửa một đoạn Duplicate Code đang có churn cao. Có nên gộp cùng PR?

*Gợi ý:* Có thể nếu refactor trực tiếp hỗ trợ feature, phạm vi nhỏ, test bảo vệ và diff review được. Nêu rõ behavior change nếu có.

### Bài tập H — Một clone thuộc hai bounded contexts

Hai module có code giống nhau nhưng owner và release cadence khác nhau. Có nên tạo shared package?

*Gợi ý:* Không tự động. So semantics, contract và cost of dependency. Có thể giữ riêng, chia sẻ specification/test vectors hoặc chỉ chia sẻ phần thực sự ổn định.

### Bài tập I — Backlog có 80 mục “technical debt”

Không mục nào có owner hoặc bằng chứng. Team nên bắt đầu từ đâu?

*Gợi ý:* Triage theo incident, change friction, security, dependency deadline và feature roadmap. Viết lại các mục ưu tiên với impact, interest, trigger và acceptance; đóng hoặc gộp mục không có giá trị.

### Bài tập J — Điểm ưu tiên cho security risk thấp xác suất

Một lỗ hổng có xác suất khai thác thấp nhưng hậu quả nghiêm trọng. Công thức score chung xếp nó cuối. Có nên làm theo score?

*Gợi ý:* Không máy móc. Security/data risks cần policy ưu tiên riêng, threat model và advisory. Ghi override và lý do.

### Bài tập K — Refactor không có test

Một team muốn tách payment service nhưng không có test contract và không rõ provider retry semantics. Làm gì trước?

*Gợi ý:* Discovery và characterization tests, kiểm tra idempotency, timeout, partial success và reconciliation. Có thể làm spike trước khi cam kết refactor rộng.

### Bài tập L — Không refactor là quyết định

Một đoạn format lặp hai nơi, mỗi nơi có locale/contract riêng, không có bug và hiếm thay đổi. Có cần tạo helper chung?

*Gợi ý:* Không nếu abstraction tạo dependency hoặc làm mất ngữ nghĩa. Ghi nhận lý do giữ riêng nếu có nguy cơ ai đó gộp máy móc sau này.

### Phiếu quyết định refactoring/nợ kỹ thuật

```text
Đề xuất:                    Tên vấn đề và module
Trigger:                    Feature, incident, deadline hoặc thay đổi dự kiến
Bằng chứng:                  PR, defect, test, metric, caller, owner
Hành vi cần giữ:             Input, output, error, side effects, boundary
Impact:                      Người dùng, dữ liệu, bảo mật, vận hành, delivery
Likelihood:                  Tần suất và điều kiện xảy ra
Interest:                    Chi phí phát sinh mỗi lần thay đổi
Principal/effort:            Discovery, tests, implementation, migration
Refactor risk:               Compatibility, concurrency, performance, rollback
Confidence:                  Cao/trung bình/thấp và nguồn bằng chứng
Lựa chọn:                    Now / with feature / backlog trigger / keep
Phạm vi nhỏ nhất:             Policy, caller, adapter hoặc module
Test/guardrails:              Contract, boundary, integration, architecture
Acceptance:                   Kết quả quan sát được sau thay đổi
Review trigger:               Ngày, feature hoặc incident để xem lại
Owner:                        Người/nhóm chịu trách nhiệm quyết định
```

## Ghi nhớ

**Ưu tiên refactoring theo vấn đề và giá trị quan sát được, không theo số lượng code smell hoặc sở thích cá nhân.** Một đoạn code chỉ trở thành ưu tiên khi cấu trúc của nó làm tăng rủi ro, chi phí thay đổi, chi phí kiểm thử/vận hành hoặc cản trở một mục tiêu cụ thể. Đánh giá **tác động, khả năng xảy ra, lãi kỹ thuật, chi phí trả gốc, blast radius, độ bất định và chi phí trì hoãn**; dùng số liệu như bằng chứng hỗ trợ chứ không biến chúng thành mục tiêu. Khi lợi ích chưa rõ, có thể giữ nguyên, ghi debt item với owner và trigger, hoặc làm discovery nhỏ. Khi refactor, khóa behavior bằng test, chọn phạm vi nhỏ, chuyển caller từng bước và đo lại kết quả. Cải thiện có giá trị khi **một thay đổi tương lai trở nên an toàn, dễ hiểu hoặc ít tốn kém hơn**, chứ không chỉ khi code trông đẹp hơn.
