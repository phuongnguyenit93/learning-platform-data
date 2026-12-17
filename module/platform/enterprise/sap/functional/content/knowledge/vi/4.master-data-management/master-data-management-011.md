# Phân biệt thay đổi dữ liệu chủ trực tiếp với yêu cầu thay đổi qua SAP Master Data Governance

## Mục tiêu học tập

Khi một nhà cung cấp thiếu dữ liệu kế toán hoặc vật tư thiếu thông tin tại plant cần dùng, functional có thể nhìn thấy nút sửa ngay trong ERP. Tuy nhiên, có quyền mở màn hình chưa đủ để kết luận nên sửa tại đó. Doanh nghiệp có thể đã quy định dữ liệu này được quản lý ở SAP Master Data Governance, viết tắt SAP MDG, rồi phân phối tới hệ thống vận hành.

Ngược lại, không phải mọi trường trong doanh nghiệp có MDG đều bắt buộc đi qua cùng một yêu cầu thay đổi. Một phần dữ liệu có thể được quản lý tập trung, phần khác do đơn vị vận hành duy trì theo mô hình đã thống nhất. Điều quan trọng là xác định nguồn có thẩm quyền, quy trình thay đổi và bằng chứng hoàn tất cho đúng đối tượng, thuộc tính và phạm vi.

Sau bài học, bạn có thể:

- Phân biệt thao tác duy trì trực tiếp với change request trong MDG central governance.
- Phân biệt dữ liệu đang đề nghị, dữ liệu active và dữ liệu đã tới hệ thống đích.
- Xác định trách nhiệm kiểm tra, phê duyệt, activation và phân phối.
- Chọn đường thay đổi theo mô hình quản trị thực tế, không dựa riêng vào tên ứng dụng.
- Kiểm chứng thay đổi bằng dữ liệu đọc lại và quy trình FI, CO, MM, SD, PP hoặc logistics có liên quan.

Bài tập trung vào mô hình **central governance** với yêu cầu thay đổi. SAP MDG có nhiều khả năng, cách triển khai và chế độ vận hành; luồng chi tiết, trạng thái, giao diện và cơ chế lưu trữ có thể khác theo sản phẩm, release, domain và cấu hình. Không coi các bước minh họa là workflow cố định cho mọi hệ thống.

## 1. Hai đường thay đổi khác nhau ở cơ chế kiểm soát

### 1.1. Duy trì dữ liệu chủ trực tiếp

Người dùng có thẩm quyền sử dụng ứng dụng, giao dịch hoặc giao diện được cung cấp để tạo hoặc sửa dữ liệu chủ trong hệ thống chịu trách nhiệm lưu dữ liệu vận hành. Sau khi các kiểm tra áp dụng thành công và thay đổi được ghi nhận, dữ liệu có thể phục vụ nghiệp vụ theo trạng thái và điều kiện liên quan.

Ví dụ có thể là duy trì vật tư, BP, tài khoản hoặc cost center bằng công cụ của hệ thống đích. Tên giao dịch hoặc việc mở từ Fiori không tự quyết định đó có phải luồng trực tiếp hay không; cần xem đối tượng và quy trình thật sự được gọi.

“Trực tiếp” không có nghĩa không được kiểm tra hoặc không có lịch sử. Hệ thống vẫn có thể có kiểm tra trường, quyền, change document, xác nhận thay đổi nhạy cảm hoặc cơ chế khác tùy cấu hình. Điểm khác là thay đổi không được thực hiện qua change request MDG central governance trong phạm vi đang xét.

### 1.2. Change request qua MDG central governance

Người đề nghị tạo một yêu cầu thay đổi chứa đối tượng, dữ liệu dự kiến và ngữ cảnh. Dữ liệu đi qua các bước xác minh, bổ sung, phê duyệt và activation theo workflow trước khi trở thành dữ liệu active; khi cần, dữ liệu tiếp tục được phân phối tới các hệ thống sử dụng.

SAP mô tả central governance với workflow, staging, approval, activation và distribution; MDG có thể triển khai như hub riêng hoặc cùng hệ thống S/4HANA theo mô hình được hỗ trợ. Vì vậy, dùng MDG không bắt buộc phải có một máy chủ nghiệp vụ tách biệt cho mọi tình huống. [SAP Learning — Introducing SAP Master Data Governance](https://learning.sap.com/courses/sap-master-data-governance-on-sap-s-4hana/introducing-sap-master-data-governance).

### 1.3. So sánh theo công việc thực tế

| Tiêu chí | Duy trì trực tiếp | Change request qua central governance |
|---|---|---|
| Điểm khởi đầu | Tác vụ thay đổi trên dữ liệu chủ theo công cụ được phép | Đề nghị thay đổi có định danh và ngữ cảnh quy trình |
| Dữ liệu đang xử lý | Tùy công cụ, có thể là thay đổi để ghi vào dữ liệu vận hành | Có phần dữ liệu đề nghị, thường được tách với dữ liệu active theo mô hình |
| Kiểm tra/phê duyệt | Theo quyền, kiểm tra và quy trình đã thiết kế cho đường trực tiếp | Theo loại yêu cầu, bước, người xử lý và workflow được cấu hình |
| Mốc sử dụng | Sau khi ghi nhận và đáp ứng trạng thái/điều kiện liên quan | Sau activation thành công và đáp ứng điều kiện tại nơi sử dụng |
| Phân phối sang hệ thống khác | Cần thiết kế riêng nếu có | Có thể là phần của luồng MDG nhưng vẫn cần cấu hình, giám sát và xác nhận đích |
| Truy vết | Lịch sử công cụ, đối tượng và quy trình liên quan | Change request, bước xử lý, quyết định và các bằng chứng liên quan |
| Cách biết đã hoàn tất | Đọc lại dữ liệu và kiểm tra phạm vi sử dụng cần thiết | Kiểm tra kết quả yêu cầu, activation, phân phối và dữ liệu đích theo phạm vi |

Không chọn MDG chỉ vì thay đổi có nhiều trường, cũng không chọn trực tiếp chỉ vì chỉ sửa một trường. Một trường định giá hoặc tài khoản có thể ảnh hưởng rộng; quyết định phụ thuộc mô hình quản trị và trách nhiệm của doanh nghiệp.

## 2. Ba điều không nên đánh đồng

### 2.1. Change request không phải dữ liệu chủ đã active

Trong mô hình central governance có staging, change request giữ dữ liệu đang đề nghị. Lưu hoặc gửi yêu cầu chưa đủ để kết luận giá trị mới đã có hiệu lực trong dữ liệu vận hành.

Với đối tượng đã tồn tại, dữ liệu active cũ thường vẫn là cơ sở vận hành cho tới khi giá trị mới được xử lý theo luồng và điều kiện tương ứng. Không nói “đối tượng không dùng được vì đang có yêu cầu” nếu chưa kiểm tra trạng thái thực tế; cần phân biệt hạn chế thay đổi với khả năng sử dụng dữ liệu active.

### 2.2. Phê duyệt không luôn đồng nghĩa activation thành công

Phê duyệt là một quyết định trong quy trình. Activation là bước đưa dữ liệu đã được chấp thuận vào nơi lưu active theo mô hình. Bước này còn có thể kiểm tra hợp lệ và gặp lỗi.

SAP mô tả luồng vật tư trong đó dữ liệu change request ở staging, người phụ trách phê duyệt, hệ thống kiểm tra và chỉ ghi vào active area nếu không còn lỗi chặn activation. [SAP Help — Change Request Processing](https://help.sap.com/docs/PRODUCT_ID/db97296fe85d45f9b846e8cd2a580fbd/bba8f36b13d540bd9a0bee75fa126d35.html).

Một workflow có thể gộp hành động phê duyệt cuối với xử lý activation, nhưng khi kiểm chứng vẫn cần nhìn kết quả, không chỉ tên nút đã nhấn.

### 2.3. Active tại nguồn không luôn đồng nghĩa đã sẵn sàng ở mọi đích

Trong mô hình hub, dữ liệu đã active tại MDG có thể còn chờ gửi, gặp lỗi giao tiếp hoặc bị từ chối ở hệ thống nhận do thiếu cấu hình, ánh xạ hoặc dữ liệu phụ thuộc.

Ngay cả khi cùng triển khai với ERP, vẫn cần xác nhận dữ liệu và cấp tổ chức mà quy trình sử dụng. “Change request hoàn tất” theo tên trạng thái cục bộ chưa tự chứng minh mọi kênh phân phối hoặc mọi hệ thống đích đã được kiểm tra.

## 3. Chốt phạm vi quản trị trước khi chọn đường thay đổi

### 3.1. Nguồn có thẩm quyền cần được xác định theo nhóm dữ liệu

Một đối tượng có thể chứa dữ liệu tập trung và dữ liệu địa phương. Cần có ma trận như sau; các dòng chỉ minh họa lựa chọn của doanh nghiệp, không phải mặc định sản phẩm:

| Nhóm dữ liệu | Nơi có thẩm quyền trong ví dụ | Ai kiểm tra | Đích sử dụng |
|---|---|---|---|
| Danh tính và tên chung của BP | MDG | Chủ dữ liệu đối tác | ERP-A, ERP-B |
| Dữ liệu supplier cho tổ chức mua trong phạm vi quản trị | MDG | Mua hàng | ERP vận hành liên quan |
| Dữ liệu company code của supplier được đưa vào phạm vi tập trung | MDG | Kế toán phải trả | Company code tương ứng ở ERP |
| Một số tham số hoạch định plant được giao địa phương | ERP theo quy trình địa phương | Chủ dữ liệu sản xuất/hoạch định | Plant chịu trách nhiệm |
| Các thuộc tính khác chưa thống nhất | Chưa xác định | Người ra quyết định cần được giao | Chưa được tự chọn đường sửa |

Có MDG không làm mọi dòng tự chuyển thành “MDG”. Cũng không được tự ghi “địa phương” cho một trường chỉ vì nhóm vận hành muốn sửa nhanh hơn.

### 3.2. Xác định cả chiều thay đổi

Với mỗi đối tượng, phân biệt tạo mới, sửa chung, thêm role, mở rộng company code/plant/sales area, chặn hoặc thay đổi trạng thái. Các loại yêu cầu có thể có workflow, dữ liệu bắt buộc và trách nhiệm khác nhau.

Ví dụ, sửa tên chung của BP và mở dữ liệu kế toán cho một company code mới cùng liên quan một BP nhưng cần các chuyên gia xác nhận khác. Không dùng một loại yêu cầu bất kỳ chỉ vì nó cho nhập đúng trường.

### 3.3. Không suy quyết định từ quyền màn hình

Người dùng có thể còn quyền mở BP hoặc MM02 vì các tác vụ hợp lệ khác. Điều đó không thay thế quy tắc nguồn có thẩm quyền cho trường đang xét.

Ngược lại, quyền xem dữ liệu MDG không tự cho phép phê duyệt hoặc activation. Cần phân biệt người đề nghị, người bổ sung dữ liệu, người quyết định và người quản trị luồng.

## 4. Vòng đời yêu cầu thay đổi trong central governance

Luồng khái niệm thường dùng để phân tích:

```mermaid
flowchart TD
    A[Tìm đối tượng và xác định thay đổi] --> B[Tạo yêu cầu, nhập dữ liệu đề nghị]
    B --> C[Kiểm tra và bổ sung dữ liệu]
    C --> D{Quyết định theo workflow}
    D -->|Trả lại| B
    D -->|Không chấp thuận| E[Kết thúc theo quy tắc xử lý yêu cầu]
    D -->|Chấp thuận| F[Kiểm tra và activation]
    F -->|Lỗi| C
    F -->|Thành công| G[Dữ liệu active tại nguồn]
    G --> H[Phân phối tới đích nếu áp dụng]
    H --> I[Đọc lại và kiểm chứng tại nơi sử dụng]
```

Tên trạng thái, số bước và người xử lý là cấu hình cụ thể. Sơ đồ không yêu cầu mọi lỗi activation quay về cùng một bước hoặc mọi domain có cùng cơ chế kỹ thuật.

### 4.1. Tìm kiếm trước khi tạo

Tìm đối tượng theo mã và thuộc tính định danh đáng tin. Kiểm tra yêu cầu đang mở hoặc thay đổi liên quan theo khả năng hệ thống.

Mục tiêu là xác định đúng bản ghi cần sửa hoặc mở rộng. Nếu đã có đối tượng nhưng thiếu phạm vi, tạo bản ghi mới có thể gây trùng dữ liệu, chia cắt lịch sử và ánh xạ sai.

Kiểm tra trùng của hệ thống là công cụ hỗ trợ, không tự thay quyết định nghiệp vụ rằng hai bản ghi có thật sự là một thực thể hay không.

### 4.2. Ghi dữ liệu và ngữ cảnh đủ để người khác quyết định

Một yêu cầu nên nêu:

- Đối tượng và định danh theo đúng loại mã.
- Giá trị hiện tại, giá trị đề nghị và phạm vi tổ chức.
- Lý do, sự kiện hoặc quy trình cần thay đổi.
- Nguồn bằng chứng và người chịu trách nhiệm dữ liệu.
- Hệ thống đích cần nhận cùng thời điểm nghiệp vụ cần sử dụng.
- Tác động dự kiến tới chứng từ đang mở và các bước sau.

“Nhờ sửa theo file” nhưng không có nguồn, phạm vi hoặc ý nghĩa cột sẽ khó kiểm tra, dù file đã đính kèm trong yêu cầu.

### 4.3. Xác minh và bổ sung theo chuyên môn

Những phép kiểm có thể gồm trường bắt buộc, giá trị được phép, quan hệ tổ chức, dữ liệu phụ thuộc, hiệu lực, tính nhất quán và đối tượng có khả năng trùng theo cấu hình.

Tuy nhiên, quy tắc hệ thống chỉ kiểm được nội dung đã được thiết kế. Valuation class nằm trong danh sách được phép vẫn có thể không đúng mục đích hạch toán. Một tài khoản đối chiếu hợp lệ về loại chưa chứng minh nó đúng nhóm công nợ cần dùng. Chuyên gia chức năng vẫn cần đánh giá ngữ nghĩa.

### 4.4. Phê duyệt, trả lại hoặc bác bỏ

Người phê duyệt cần thấy được nội dung thay đổi và bằng chứng liên quan. Nếu thiếu dữ kiện, trả về bổ sung theo luồng. Nếu không chấp thuận, kết thúc hoặc xử lý theo quy tắc đã thiết kế; không coi một yêu cầu bị bác bỏ là thay đổi đã được áp dụng.

Nếu yêu cầu đã đi tới active trước khi phát hiện sai, cách xử lý không còn chỉ là “bác bỏ bản nháp”. Cần thay đổi tiếp theo hoặc cơ chế điều chỉnh được hỗ trợ, giữ được quan hệ với dữ liệu và chứng từ đã dùng.

### 4.5. Activation và phân phối

Theo mô hình staging điển hình, activation chuyển dữ liệu từ staging vào primary persistence/active data sau chấp thuận. Đây là một mốc riêng trong việc xác nhận thay đổi. [SAP Help — Activation in Master Data Governance](https://help.sap.com/saphelp_scm700_ehp02/helpdata/en/4b/050aee2f424e77e10000000a421945/content.htm?no_cache=true).

Nếu có phân phối, cần xác định hệ thống nhận, điều kiện chọn, ánh xạ khóa và dữ liệu tổ chức, log và cơ chế xử lý lại. Công nghệ cụ thể có thể khác theo domain và kiến trúc; không mặc định mọi thay đổi đều đi bằng cùng một loại IDoc, API hoặc DRF configuration.

## 5. Quy trình thay đổi trực tiếp vẫn cần thiết kế đầy đủ

Duy trì trực tiếp có thể phù hợp khi doanh nghiệp chưa triển khai MDG cho phạm vi đó hoặc đã giao dữ liệu địa phương cho hệ thống vận hành. Cần thực hiện theo công cụ được phép và trách nhiệm đã chốt.

Một quy trình có thể gồm:

1. Xác minh đối tượng, phạm vi và lý do.
2. Kiểm tra người thực hiện có quyền và nhiệm vụ phù hợp.
3. Đánh giá dữ liệu phụ thuộc, chứng từ đang mở và giới hạn thay đổi.
4. Thực hiện thay đổi trong đúng ứng dụng/phạm vi.
5. Đọc lại dữ liệu, trạng thái và lịch sử có liên quan.
6. Kiểm tra phân phối nếu hệ thống còn cung cấp dữ liệu cho nơi khác.
7. Chạy nghiệp vụ hoặc phép đối chiếu phù hợp mức tác động.

Một thay đổi trực tiếp có lịch sử không tự chứng minh đã được người đúng trách nhiệm chấp thuận. Một phê duyệt ngoài hệ thống cũng không tự chứng minh dữ liệu active đã đúng. Cần giữ quan hệ giữa quyết định, thao tác và kết quả.

Không mặc định rằng dữ liệu chủ được chuyển môi trường bằng transport giống mọi cấu hình. Cách chuyển hoặc nạp phụ thuộc đối tượng và kiến trúc; phải mô tả đường dữ liệu chủ riêng khi cần.

## 6. So tác động theo nhóm dữ liệu functional

| Thay đổi | Các nhóm cần phối hợp | Điều phải kiểm chứng sau thay đổi |
|---|---|---|
| Tên/địa chỉ hoặc định danh BP | Chủ dữ liệu, mua/bán và nhóm đầu ra liên quan | Đúng thực thể, dữ liệu đích và cách chứng từ sử dụng giá trị mới/cũ |
| Thêm dữ liệu supplier theo company code | FI, chủ BP/supplier, mua khi liên quan | Tài khoản đối chiếu, điều kiện kế toán và ghi công nợ đúng |
| Thêm dữ liệu customer theo sales area | SD, FI và chủ dữ liệu | Đơn bán, partner function, billing và phải thu đúng |
| Đổi đơn vị hoặc tỷ lệ vật tư | MM, kho, PP/SD và FI theo tác động | Lượng, giá trị, chứng từ đang mở và các quy đổi đúng |
| Đổi valuation class hoặc dữ liệu định giá | MM, FI, CO và các quy trình sử dụng | Tài khoản/giá trị đúng; tuân thủ giới hạn thay đổi và xử lý số dư liên quan |
| Đổi profit center/cost center liên quan | CO, FI, PP hoặc chủ nguồn | Hiệu lực, dẫn xuất và báo cáo trước/sau đúng thiết kế |
| Đổi BOM/công đoạn/nguồn lực | PP, MM và CO | Thành phần, hoạt động, hiệu lực và chi phí kỳ vọng |

Dù đi trực tiếp hay qua MDG, nội dung nghiệp vụ cần kiểm chứng không tự biến mất. MDG bổ sung cơ chế quản trị và phối hợp; nó không tự hiểu mọi hậu quả kinh tế nếu quy tắc và dữ liệu chưa được thiết kế đầy đủ.

## 7. Ví dụ: mở rộng supplier cho một company code mới

### 7.1. Dữ kiện và mô hình quản trị

Doanh nghiệp dùng S/4HANA với BP dẫn đầu cho customer/supplier và một hệ thống MDG central governance quản lý dữ liệu đối tác. Theo quyết định của ca:

- Danh tính BP, dữ liệu mua của supplier và phần kế toán supplier thuộc phạm vi quản trị tập trung.
- ERP là hệ thống nhận và sử dụng dữ liệu cho giao dịch.
- BP **BP1001** liên kết supplier **SUP2001**; hai mã cố ý khác nhau.
- Supplier có dữ liệu mua cho **PCTR**, dữ liệu kế toán cho **VN01**, chưa có dữ liệu kế toán cho **VN02**.
- Plant **SG01** thuộc VN02 và nằm trong phạm vi mua hợp lệ của PCTR.
- Cần mở supplier tại VN02 với tài khoản đối chiếu **AP-LOCAL** và các thuộc tính kế toán được chủ dữ liệu xác nhận.

Các mã là giả lập. Cấu hình tổ chức, tài khoản và dữ liệu phụ thuộc tại ERP đích được kiểm tra làm điều kiện đầu vào; ca không thực hiện thay đổi bản chất pháp nhân hoặc hợp nhất đối tác.

### 7.2. Vì sao không sửa thẳng tại ERP trong ca này?

Người dùng ERP có thể nhìn được màn hình BP, nhưng phần dữ liệu cần thay đổi thuộc nguồn quản trị MDG đã chốt. Sửa riêng ERP có thể làm nguồn và đích khác nhau, khiến lần phân phối sau ghi đè hoặc báo xung đột tùy mô hình. Nó cũng có thể làm thiếu quyết định và truy vết mà doanh nghiệp yêu cầu.

Đường thay đổi của ca là yêu cầu mở rộng dữ liệu hiện có, không tạo một BP mới tên “SUP2001-VN02”. Dữ liệu chung đã có cần được dùng lại sau khi xác nhận đúng thực thể.

### 7.3. Luồng xử lý minh họa

| Bước | Người hoặc nhóm dẫn dắt | Kết quả cần có |
|---|---|---|
| Tìm BP1001/SUP2001 và kiểm tra phần VN02 | Người đề nghị/chủ dữ liệu | Xác nhận đúng bản ghi, chưa có dữ liệu cần mở; kiểm tra yêu cầu đang xử lý liên quan |
| Tạo change request mở rộng | Người đề nghị được phép | Đối tượng, VN02, lý do và dữ kiện đề nghị rõ |
| Bổ sung/kiểm tra dữ liệu | Chuyên gia dữ liệu và FI | AP-LOCAL và các thuộc tính phù hợp, quan hệ tổ chức và khóa đúng |
| Quyết định theo workflow | Người có trách nhiệm được xác định | Chấp thuận, trả lại hoặc bác bỏ có nội dung rõ |
| Activation | Cơ chế hệ thống và người theo dõi | Có kết quả active thành công; không chỉ trạng thái đã gửi duyệt |
| Phân phối đến ERP | Cơ chế tích hợp và người vận hành | Đích nhận đúng supplier và dữ liệu VN02 |
| Đọc lại và thử nghiệp vụ | MM, kho và FI theo ca | Chứng từ và công nợ dùng đúng đối tượng/phạm vi |

Không áp tên trạng thái trong bảng như mã workflow chuẩn. Cần đối chiếu trạng thái và hành động thật trong triển khai.

### 7.4. Ca nghiệp vụ kiểm chứng

Sau khi đã xác nhận dữ liệu đích sẵn sàng, mua tồn kho 12 cái vật tư R × 250.000 VND/cái tại SG01 thuộc VN02, supplier SUP2001, PCTR. Nhận đủ rồi ghi đủ hóa đơn, chưa thanh toán.

Giả định không có tồn đầu, thuế, phụ phí, chênh lệch giá, tỷ giá, xuất dùng hoặc đảo trong tập kiểm tra. Giá trị tồn kỳ vọng bằng giá trị mua của ca, cùng đơn vị tính và tiền tệ VND.

Kết quả:

- Nhận tăng **12 cái**, giá trị **3.000.000 VND** tại đúng phạm vi tồn.
- Bút toán khái niệm nhận: Nợ tồn 3.000.000, Có GR/IR 3.000.000.
- Hóa đơn ghi: Nợ GR/IR 3.000.000, Có SUP2001/AP-LOCAL 3.000.000 tại VN02.
- GR/IR của ca cân; khoản phải trả vẫn **3.000.000 VND** vì chưa thanh toán.

Bằng chứng cần nối từ change request tới dữ liệu đích và từ dữ liệu đích tới chứng từ. Cần đọc đúng supplier và company code; chỉ thấy BP1001 tồn tại hoặc tổng phải trả 3 triệu chưa đủ.

Nếu activation thành công nhưng ERP chưa có dữ liệu VN02, ca bị chặn ở phụ thuộc phân phối hoặc xử lý đích. Không đánh dấu đạt chỉ vì change request có kết quả tốt ở nguồn.

## 8. Bốn nhánh ngoại lệ cần phân biệt

### 8.1. Yêu cầu còn ở bản nháp hoặc đang bổ sung

Giá trị đề nghị chưa được dùng như dữ liệu active mới theo mô hình này. Người làm nghiệp vụ phải biết đang nhìn bản nháp hay bản ghi active. Nếu có giao dịch chạy được bằng dữ liệu cũ, không dùng kết quả đó để nghiệm thu giá trị mới.

### 8.2. Phê duyệt xong nhưng activation lỗi

Đọc thông báo và trường bị lỗi. Có thể cần hoàn thiện dữ liệu, quan hệ hoặc cấu hình phụ thuộc rồi xử lý theo luồng. Không tạo một yêu cầu mới hoặc một đối tượng trùng chỉ để tránh trạng thái lỗi chưa hiểu.

### 8.3. Nguồn active nhưng một đích nhận lỗi

Kiểm tra đúng đích, loại mã, ánh xạ tổ chức, thuộc tính chưa được hỗ trợ và dữ liệu phụ thuộc. Xác định trách nhiệm sửa ở nguồn hay đích theo nguyên nhân, sau đó gửi/xử lý lại bằng cơ chế được phép.

Không mặc định lỗi chỉ ở middleware. Một thông điệp tới nơi vẫn có thể bị ứng dụng đích từ chối hoặc cập nhật không đủ phần nghiệp vụ.

### 8.4. Người dùng đã sửa trực tiếp cùng dữ liệu ở đích

Đây là xung đột cần so giá trị, thời điểm, nguồn có thẩm quyền và chứng từ đã dùng. Tùy thiết kế, lần phân phối tiếp có thể ghi đè, từ chối hoặc cần xử lý riêng.

Không chọn “giá trị mới nhất” như quy tắc giải quyết chung. Một giá trị cập nhật sau nhưng sai nguồn hoặc sai nghiệp vụ không tự có thẩm quyền hơn. Cần quyết định rõ và lưu được cách đồng bộ lại.

## 9. Thiết kế trách nhiệm và bằng chứng hoàn tất

| Vai trò | Trách nhiệm cần làm rõ | Bằng chứng |
|---|---|---|
| Người đề nghị | Xác định mục tiêu, đối tượng, phạm vi và nguồn dữ kiện | Nội dung yêu cầu và tài liệu hỗ trợ |
| Data steward/chuyên gia dữ liệu | Kiểm tra danh tính, chất lượng, trùng và quan hệ | Kết quả kiểm tra, bổ sung hoặc lý do trả lại |
| Chuyên gia chức năng | Xác nhận thuộc tính mua/bán/FI/CO/PP/logistics trong phạm vi | Quy tắc, dữ liệu và tiêu chí nghiệp vụ |
| Người phê duyệt | Quyết định theo trách nhiệm được giao | Hành động và nội dung quyết định trên phiên bản dữ liệu liên quan |
| Người vận hành MDG/tích hợp | Theo dõi activation, phân phối và lỗi xử lý | Log, định danh lần xử lý và kết quả đích |
| Người kiểm chứng nghiệp vụ | Đọc lại và kiểm tra đầu ra quy trình | Dữ liệu đích, chứng từ và đối chiếu |
| Chủ dữ liệu/chủ quy trình | Chịu trách nhiệm ngữ nghĩa và quy tắc thay đổi lâu dài | Ma trận sở hữu, quyết định phạm vi và xử lý ngoại lệ |

Một người có thể đảm nhận nhiều vai trò nếu mô hình cho phép, nhưng vẫn cần rõ trách nhiệm và kiểm soát. Không mặc định mọi domain đều dùng cùng số cấp duyệt hoặc luôn phải tách cùng một cách.

Thời hạn xử lý cũng phải gắn với từng mốc. “Cần dùng trước ngày X” khác “người duyệt phản hồi trước ngày X”; nếu còn activation và phân phối, cần dự trù và theo dõi những phần đó.

## 10. Bộ kiểm chứng cho hai đường thay đổi

### 10.1. Với central governance

| Tình huống | Kết quả cần chứng minh |
|---|---|
| Lưu yêu cầu chưa gửi | Dữ liệu đề nghị và active được phân biệt, truy được đúng đối tượng |
| Thiếu dữ kiện bắt buộc | Luồng phát hiện theo thiết kế; người cần bổ sung nhận được thông tin phù hợp |
| Nghi ngờ trùng | Có cách kiểm tra và quyết định đúng; không gộp/xóa chỉ theo tên giống |
| Trả lại và gửi lại | Nội dung sửa, người xử lý và lịch sử quyết định có thể truy lại |
| Bác bỏ trước activation | Thay đổi đề nghị không bị coi là đã áp dụng; dữ liệu active đọc lại đúng |
| Chấp thuận nhưng activation lỗi | Lỗi được nhìn thấy và yêu cầu chưa bị coi hoàn tất nghiệp vụ |
| Activation thành công | Đúng dữ liệu mới trong phạm vi active của mô hình |
| Phân phối nhiều đích | Trạng thái từng đích rõ, ánh xạ đúng và dữ liệu đã nhận đủ phạm vi cần dùng |
| Xử lý lại sau lỗi | Không tạo đối tượng trùng hoặc tác động ngoài ý định |
| Giao dịch sử dụng dữ liệu | Đúng chứng từ, lượng, giá trị, công nợ và chiều quản trị theo tiêu chí |

### 10.2. Với thay đổi trực tiếp

Cần xác minh đường trực tiếp được giao quản lý đúng trường/phạm vi, người thực hiện có trách nhiệm và quyền, các kiểm tra và ghi nhận lịch sử hoạt động như thiết kế. Sau thay đổi, đọc lại và chạy phép kiểm nghiệp vụ phù hợp.

Nếu có xác nhận thay đổi nhạy cảm, phân phối sang hệ thống khác hoặc cơ chế quản trị địa phương, phải đưa các mốc đó vào tiêu chí. Không đánh giá luồng trực tiếp chỉ bằng tốc độ thao tác.

### 10.3. Kiểm tra giới hạn tự động cập nhật chứng từ

Cả hai đường đều cần xác định ảnh hưởng tới:

- Chứng từ tạo mới sau thay đổi.
- Chứng từ đang mở đã giữ giá trị cũ.
- Bút toán đã ghi nhận.
- Báo cáo sử dụng thuộc tính hiện tại hoặc lịch sử theo ngày.

Đổi điều kiện thanh toán trong master không đồng nghĩa mọi hóa đơn cũ được tính lại ngày đến hạn. Đổi valuation class không tự chuyển lịch sử mọi bút toán sang tài khoản mới. Việc nào cập nhật được cần được xác minh theo đối tượng, trạng thái và chức năng cụ thể.

## 11. Khi nào chọn đường nào?

| Hoàn cảnh đã xác nhận | Hướng xử lý |
|---|---|
| Thuộc tính nằm trong phạm vi MDG central governance | Tạo hoặc xử lý change request đúng đối tượng, loại thay đổi và workflow |
| Thuộc tính được giao duy trì địa phương tại ERP | Dùng đường trực tiếp được phép và quy trình kiểm soát tương ứng |
| Doanh nghiệp có MDG nhưng chưa rõ trường thuộc phạm vi nào | Xác minh ma trận sở hữu và người quyết định trước thay đổi; có thể tiếp tục đọc và phân tích tác động |
| Lỗi phân phối sau activation | Xử lý nguyên nhân và đồng bộ qua cơ chế được hỗ trợ, không mặc định sửa tay đích |
| Chưa triển khai MDG cho domain liên quan | Đánh giá đường quản trị hiện có, không yêu cầu một change request MDG không tồn tại |
| Nhu cầu khẩn cấp | Theo cơ chế ngoại lệ đã được doanh nghiệp xác định, gồm trách nhiệm, truy vết và đồng bộ lại; không tự suy rằng khẩn cấp cho phép bỏ quy trình |

MDG central governance khác MDG consolidation và data quality management. Một capability tìm trùng hoặc đánh giá chất lượng không tự chứng minh thay đổi đã đi qua workflow central governance. SAP mô tả các khả năng này có thể sử dụng và kết hợp theo nhiều mô hình. [SAP Help — Master Data Governance, Classic Mode](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/6d52de87aa0d4fb6a90924720a5b0549/56a57357f2b1aa6be10000000a4450e5.html).

Cần xác định đúng capability đang dùng, thay vì nói “đã có MDG” cho mọi nhu cầu dữ liệu.

## 12. Mẫu mô tả một yêu cầu thay đổi có thể kiểm tra

```text
Mã yêu cầu và loại thay đổi:
Đối tượng, loại mã và hệ thống nguồn:
Phạm vi tổ chức và hệ thống đích:
Nguồn có thẩm quyền của từng nhóm thuộc tính:
Giá trị hiện tại và giá trị đề nghị:
Lý do và nguồn chứng minh:
Người đề nghị, người bổ sung, người kiểm tra/phê duyệt:
Dữ liệu/cấu hình phụ thuộc:
Ảnh hưởng tới chứng từ mới, đang mở và lịch sử:
Tiêu chí activation và phân phối hoàn tất:
Cách đọc lại dữ liệu đích:
Kịch bản nghiệp vụ và kết quả mong đợi:
Vấn đề, ngoại lệ và trách nhiệm xử lý:
```

Change request về dữ liệu chủ không đồng nghĩa purchase requisition mua hàng, change request quản lý phát triển hoặc transport request. Khi trao đổi, ghi đủ ngữ cảnh và định danh công cụ để tránh chuyển yêu cầu nhầm nhóm.

## 13. Bài tập tự đối chiếu

### Đề bài

Một doanh nghiệp dùng MDG cho dữ liệu vật tư chung và dữ liệu định giá; một số thông tin hoạch định plant được giao ERP địa phương. Người dùng đề nghị đổi valuation class của vật tư R vì nhận hàng đang vào tài khoản không mong đợi.

Họ đã tạo yêu cầu MDG, người duyệt nhấn chấp thuận nhưng activation báo lỗi. Người dùng vẫn nhìn thấy valuation class cũ trong ERP và muốn sửa thẳng bằng ứng dụng vật tư. Cùng lúc, một tham số hoạch định thuộc phần địa phương cần điều chỉnh theo trách nhiệm đã chốt.

Hãy trả lời:

1. Đã có đủ bằng chứng đổi valuation class thành công chưa?
2. Có nên sửa thẳng valuation class tại ERP chỉ vì nhìn thấy giá trị cũ không?
3. Tham số hoạch định địa phương có bắt buộc đi cùng yêu cầu MDG không?
4. Cần xác minh gì trước khi kết luận valuation class là nguyên nhân tài khoản sai?

### Tự đối chiếu

1. **Chưa.** Chấp thuận và activation lỗi là hai kết quả khác nhau. Cần xử lý lỗi theo luồng, xác nhận dữ liệu active và phân phối nếu có, rồi đọc lại ERP.
2. **Không theo mô hình đã cho.** Valuation class thuộc nguồn có thẩm quyền MDG. Giá trị cũ ở ERP có thể phù hợp với việc activation chưa thành công; phải xử lý nguồn và phụ thuộc, không tạo một nhánh sửa riêng chưa được quản trị.
3. **Không tự động bắt buộc.** Nếu đúng thuộc tính và phạm vi đã được giao quản lý trực tiếp tại ERP, dùng quy trình địa phương được phép. Vẫn phải kiểm tra phụ thuộc giữa hai thay đổi, nhưng không suy rằng cùng vật tư thì mọi trường đều có cùng đường quản trị.
4. Cần xác minh đúng plant/valuation area, loại nghiệp vụ, chart, transaction key, modifier, valuation class và cấu hình liên quan, cùng bút toán thực tế. Một tài khoản không mong đợi có thể do nhiều nguồn; chưa đủ cơ sở đổi class chỉ từ kết quả cuối.

Phân biệt thay đổi trực tiếp với change request MDG giúp functional chọn đúng đường và hiểu đúng các mốc hoàn tất. Điều cần chứng minh là thay đổi đúng thẩm quyền, đúng dữ liệu active, tới đúng nơi sử dụng và tạo ra kết quả nghiệp vụ nhất quán trên các phân hệ.