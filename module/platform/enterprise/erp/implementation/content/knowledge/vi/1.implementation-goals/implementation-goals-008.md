# Xác lập giả định, điều kiện tiên quyết và nội dung ngoài phạm vi

## 1. Vì sao phải làm rõ ba nội dung này từ đầu?

Trong một dự án triển khai ERP, câu nói “đưa hệ thống vào vận hành đúng hạn” chưa đủ để lập kế hoạch. Tiến độ có thể phụ thuộc vào việc doanh nghiệp bố trí người dùng chủ chốt, chuẩn hóa dữ liệu, chốt quy trình, cung cấp môi trường tích hợp và thống nhất những chức năng sẽ **không** được bàn giao trong đợt triển khai hiện tại.

Trong phạm vi dịch vụ **ERP_IMPLEMENTATION**, công việc trải dài từ lựa chọn giải pháp, khảo sát chênh lệch (fit-gap), thiết kế và cấu hình, tích hợp, phân quyền, di chuyển và đối soát dữ liệu đến kiểm thử liên phòng ban, chuyển đổi hệ thống, nghiệm thu và hỗ trợ vận hành. Mỗi công đoạn có những phụ thuộc khác nhau. Nếu các phụ thuộc chỉ tồn tại dưới dạng lời hứa miệng, nhóm dự án khó nhận biết lúc nào kế hoạch không còn khả thi, ai phải xử lý và thay đổi nào cần phê duyệt.

Ba công cụ quản trị giúp biến mục tiêu triển khai thành cam kết có thể kiểm chứng:

| Nội dung | Câu hỏi cốt lõi | Cách quản trị | Ví dụ |
|---|---|---|---|
| **Giả định (assumption)** | Điều gì đang được coi là đúng để lập kế hoạch nhưng chưa xác minh đầy đủ? | Ghi rõ cơ sở, thời hạn kiểm chứng, chủ sở hữu và phương án nếu sai. | Nhân sự nghiệp vụ có thể dành bốn giờ mỗi tuần để kiểm thử UAT. |
| **Điều kiện tiên quyết (prerequisite)** | Điều gì phải sẵn sàng trước khi bắt đầu hoặc thông qua một công đoạn? | Đặt tiêu chí đạt/không đạt, bằng chứng và điểm kiểm soát tiến độ. | Bảng ánh xạ tài khoản kế toán được phê duyệt trước lần chạy thử di chuyển dữ liệu. |
| **Nội dung ngoài phạm vi (out of scope)** | Đầu ra, quy trình, đơn vị, dữ liệu hoặc tích hợp nào không được cung cấp trong đợt này? | Mô tả ranh giới, trách nhiệm xử lý còn lại, ảnh hưởng và cơ chế thay đổi phạm vi. | Chưa triển khai kết nối API hai chiều với sàn thương mại điện tử; đơn hàng được nhập qua tệp theo quy trình đã chốt. |

Một **giả định** có thể trở thành **điều kiện tiên quyết** khi đến mốc cần chứng minh nó. Một **phụ thuộc** là công việc hoặc quyết định mà kết quả của công việc khác phải dựa vào; nó có thể được biểu diễn bằng giả định hoặc điều kiện tiên quyết. Một **rủi ro** mô tả sự kiện bất định cùng tác động có thể xảy ra. **Giới hạn** (constraint) là ràng buộc đã được xác nhận, chẳng hạn ngân sách tối đa, thời điểm khóa sổ hoặc yêu cầu lưu trữ theo quy định. Các khái niệm liên quan nhưng không thay thế cho nhau.

**Đầu ra cần có:** một bộ hồ sơ phạm vi được thống nhất, sổ đăng ký giả định, danh sách điều kiện tiên quyết có bằng chứng, danh mục ngoài phạm vi và quy tắc xử lý phát sinh. Các tài liệu này phải liên kết được với kế hoạch dự án, yêu cầu nghiệp vụ, thiết kế giải pháp, tiêu chí nghiệm thu và quyết định go-live.

## 2. Xác định đường cơ sở của phạm vi triển khai

Trước khi ghi nhận giả định hoặc tuyên bố một hạng mục “ngoài phạm vi”, phải xác định **đường cơ sở phạm vi (scope baseline)**. Đây là phiên bản phạm vi đã được các bên có thẩm quyền chấp thuận để dùng khi lập kế hoạch, phân bổ trách nhiệm, dự toán và nghiệm thu.

Đường cơ sở cần trả lời tối thiểu các nhóm câu hỏi sau:

1. **Mục tiêu và kết quả:** ERP sẽ cải thiện những quy trình nào, chỉ số thành công nào được theo dõi, tiêu chí nào cho phép nghiệm thu?
2. **Tổ chức áp dụng:** pháp nhân, chi nhánh, kho, nhà máy, quốc gia và nhóm người dùng nào tham gia từng đợt?
3. **Quy trình và phân hệ:** mua hàng, bán hàng, kho, tài chính, kế toán, sản xuất hoặc nhân sự gồm những bước, giao dịch và báo cáo nào?
4. **Dữ liệu:** chuyển những danh mục, số dư mở, chứng từ đang xử lý và dữ liệu lịch sử nào; chốt dữ liệu vào thời điểm nào; ai xác nhận đối soát?
5. **Tích hợp và kỹ thuật:** hệ thống nào kết nối, trao đổi dữ liệu một chiều hay hai chiều, theo lô hay thời gian thực; yêu cầu về bảo mật, phân quyền, hiệu năng, sao lưu và môi trường?
6. **Chuyển đổi và vận hành:** phạm vi kiểm thử, đào tạo, diễn tập cutover, kế hoạch quay lui, hỗ trợ sau go-live và thời điểm bàn giao cho vận hành?
7. **Ranh giới thương mại và trách nhiệm:** việc nào do doanh nghiệp, nhà cung cấp ERP, đối tác triển khai hoặc bên thứ ba thực hiện; sản phẩm bàn giao nào được bao gồm trong hợp đồng?

Ví dụ, “triển khai quản lý kho” còn mơ hồ. Mô tả có thể kiểm chứng hơn là: “Áp dụng nhận hàng, chuyển kho, kiểm kê và xuất bán tại ba kho hiện hữu; quản lý tồn theo mã hàng và đơn vị tính đã chuẩn hóa; thực hiện kiểm thử từ đơn mua đến ghi nhận kế toán; bàn giao báo cáo tồn cuối ngày và đối soát tồn mở tại ngày cutover.” Phạm vi cụ thể phải được xác nhận qua khảo sát và fit-gap, không thể suy ra chỉ từ tên phân hệ ERP.

Một câu trong biên bản họp chỉ trở thành đường cơ sở khi đã có phiên bản, người phê duyệt, ngày hiệu lực và liên kết tới yêu cầu hoặc tài liệu hợp đồng tương ứng. Khi tài liệu mâu thuẫn, nhóm dự án cần mở quyết định để các bên có thẩm quyền thống nhất, thay vì tự coi một bản ghi là đúng.

## 3. Quản lý giả định: biến điều chưa chắc chắn thành việc phải xác minh

### 3.1. Một giả định tốt phải có thể bị bác bỏ

Giả định hữu ích không phải là câu chung chung như “khách hàng sẽ hợp tác” hoặc “dữ liệu tương đối sạch”. Nó phải nêu được **điều được kỳ vọng**, **lý do đang tin vào điều đó**, **thời điểm kiểm chứng** và **tác động nếu không đúng**.

Có thể dùng cấu trúc:

> Chúng ta lập kế hoạch dựa trên giả định [điều kiện cụ thể]. Người phụ trách [vai trò] sẽ xác minh bằng [bằng chứng] trước [mốc]. Nếu kết quả không đạt, [tác động] và [phương án/đường quyết định].

Các giả định thường xuất hiện trong dự án ERP:

- **Nguồn lực:** người sở hữu quy trình và người dùng chủ chốt tham gia đúng các đợt khảo sát, UAT và đào tạo.
- **Dữ liệu:** doanh nghiệp có thể xác định chủ sở hữu và quy tắc làm sạch cho khách hàng, nhà cung cấp, mã hàng, tài khoản và số dư mở.
- **Tích hợp:** hệ thống nguồn cung cấp trường dữ liệu, phương thức kết nối và môi trường thử nghiệm theo đặc tả đã thống nhất.
- **Quy trình:** cấp quản lý có thể ra quyết định thống nhất đối với các khác biệt giữa phòng ban.
- **Chuyển đổi:** các khoảng dừng nghiệp vụ, thời điểm chốt số liệu và lịch khóa sổ cho phép diễn tập và cutover.

### 3.2. Sổ đăng ký giả định

Mỗi giả định nên có một mã định danh, tuyên bố cụ thể, căn cứ, chủ sở hữu, mốc kiểm chứng, bằng chứng dự kiến, ảnh hưởng nếu sai, phương án dự phòng và trạng thái. Trạng thái có thể dùng: **Chưa xác minh → Đã xác minh / Bị bác bỏ**; quá hạn phải được hiển thị riêng. Không đánh dấu “đã xác minh” chỉ vì nhiều người cùng đồng ý trong cuộc họp.

| ID | Giả định minh họa | Phương pháp kiểm chứng và hạn | Nếu sai thì làm gì? |
|---|---|---|---|
| A-01 | Mỗi bộ phận cung cấp một key user đủ thời lượng cho hai vòng UAT. | PM phía doanh nghiệp xác nhận tên, lịch tham gia và người thay thế trước khi chốt lịch UAT. | Bổ sung nguồn lực hoặc thay đổi lịch; báo ảnh hưởng tới mốc nghiệm thu. |
| A-02 | Hệ thống bán hàng hiện tại có thể xuất đơn hàng theo các trường đã thống nhất. | Nhóm tích hợp nhận tệp mẫu, đối chiếu đặc tả và chạy nhập thử trước khi khóa thiết kế. | Sửa ánh xạ, bổ sung phương án nhập liệu hoặc đề xuất thay đổi tích hợp. |
| A-03 | Chủ sở hữu dữ liệu có thể làm sạch danh mục hàng trước lần di chuyển thử thứ nhất. | Data lead kiểm tra số lượng bản ghi, trường bắt buộc, trùng lặp và biên bản chấp nhận bộ dữ liệu. | Tách đợt xử lý dữ liệu, tăng nguồn lực hoặc điều chỉnh kế hoạch migration. |

Người phụ trách giả định không nhất thiết là người thực hiện toàn bộ giải pháp. Họ chịu trách nhiệm lấy được bằng chứng và đưa vấn đề đến đúng người quyết định. Với giả định có ảnh hưởng lớn đến chi phí, tiến độ hoặc tuân thủ, PM phải liên kết mã giả định với **risk log** và mốc kiểm soát tương ứng.

### 3.3. Xử lý khi giả định không đúng

Khi một giả định bị bác bỏ, không chỉ cập nhật trạng thái. Nhóm dự án cần:

1. Ghi bằng chứng và xác định công việc, chi phí, dữ liệu, quy trình hoặc mốc bị ảnh hưởng.
2. Đánh giá phương án khắc phục: bổ sung nguồn lực, thay đổi thứ tự thực hiện, chọn giải pháp thay thế hoặc điều chỉnh phạm vi.
3. Xác định ai có quyền quyết định và có cần yêu cầu thay đổi (change request) hay không.
4. Cập nhật kế hoạch, rủi ro, tài liệu thiết kế, phụ thuộc và thông báo tới các nhóm liên quan.
5. Xác minh lại điều kiện đầu vào trước khi mở công đoạn phụ thuộc.

Ví dụ, giả định “có dữ liệu tồn kho đáng tin cậy trước cutover” bị bác bỏ khi kiểm kê cho thấy chênh lệch chưa được giải trình. Không nên tự động lấy số tồn ERP cũ làm số dư mở. Kế toán và quản lý kho phải thống nhất số liệu đối soát, hướng xử lý chênh lệch và người phê duyệt trước khi nạp số dư sản xuất.

## 4. Thiết lập điều kiện tiên quyết theo từng cổng kiểm soát

**Điều kiện tiên quyết** là điều kiện phải đạt trước một hoạt động hoặc một quyết định cụ thể. Nó cần có kết quả đo được, bằng chứng, người xác nhận và quy tắc xử lý khi chưa đạt. Một việc “đang làm” không tương đương với “đã sẵn sàng”.

| Cổng kiểm soát | Ví dụ điều kiện tiên quyết | Bằng chứng phù hợp |
|---|---|---|
| Khởi động và khảo sát | Có sponsor, PM hai phía, chủ sở hữu quy trình, quyền tiếp cận người dùng và lịch khảo sát. | Danh sách vai trò, phân công và lịch đã xác nhận. |
| Chốt yêu cầu/fit-gap | Các quyết định về quy trình mục tiêu và khác biệt quan trọng đã được giải quyết hoặc ghi nhận xử lý có chủ. | Danh mục yêu cầu có trạng thái, fit-gap log và biên bản duyệt thiết kế. |
| Cấu hình và tích hợp | Có môi trường, tài khoản kỹ thuật đúng quyền, quy tắc giao tiếp dữ liệu và đặc tả ánh xạ. | Kết quả kiểm tra kết nối, đặc tả giao diện và phê duyệt quyền truy cập. |
| Di chuyển dữ liệu thử | Danh mục dữ liệu, quy tắc làm sạch/ánh xạ và tổng kiểm soát đã được xác nhận. | Tệp nguồn chuẩn, mapping đã duyệt, báo cáo chất lượng dữ liệu và kế hoạch đối soát. |
| Kiểm thử liên phòng ban/UAT | Tình huống đầu-cuối, dữ liệu kiểm thử, quyền người dùng và tiêu chí đạt được chuẩn bị. | Test scripts, phân vai, biên bản sẵn sàng và danh sách lỗi tồn. |
| Quyết định go-live | Các lỗi chặn đã xử lý hoặc có ngoại lệ được duyệt; dữ liệu và số dư đã đối soát; người dùng được đào tạo; cutover, quay lui và hỗ trợ đã sẵn sàng. | Báo cáo kiểm thử, đối soát có chữ ký, checklist cutover, kế hoạch rollback, xác nhận hỗ trợ và quyết định go/no-go. |
| Bàn giao vận hành | Đã định nghĩa cách xử lý sự cố, phân quyền vận hành, sao lưu/khôi phục, giám sát và các tồn đọng được nhận bàn giao. | Runbook, hồ sơ cấu hình, danh sách tồn đọng, biên bản bàn giao và đầu mối hỗ trợ. |

Những điều kiện trên là khung tham khảo. Ngưỡng chấp nhận cụ thể (chẳng hạn mức sai lệch dữ liệu, số lỗi nghiêm trọng được phép còn mở, hiệu năng giờ cao điểm) phải được thống nhất theo đặc thù nghiệp vụ và rủi ro của từng dự án. Không thể mặc định một tỷ lệ đạt UAT hay đối soát duy nhất cho mọi doanh nghiệp.

Mỗi điều kiện nên có một bản ghi:

| Trường | Ý nghĩa |
|---|---|
| ID và cổng | Điều kiện này chặn bước nào? |
| Tiêu chí hoàn thành | Quan sát hoặc phép kiểm nào chứng minh đã đạt? |
| Chủ thực hiện và người chấp nhận | Ai cung cấp đầu ra, ai có quyền xác nhận đạt? |
| Hạn và phụ thuộc | Cần hoàn thành trước khi nào, phụ thuộc đội hoặc hệ thống nào? |
| Bằng chứng | Liên kết tệp, báo cáo, biên bản hoặc kết quả kiểm thử nào? |
| Trạng thái và ngoại lệ | Chưa sẵn sàng/Đạt/Không đạt; ai phê duyệt ngoại lệ và điều kiện đi kèm? |

**Nguyên tắc ra quyết định:** nếu điều kiện tiên quyết là điều kiện chặn và chưa đạt, cổng tương ứng ở trạng thái **no-go**. Chỉ người có thẩm quyền mới được phê duyệt ngoại lệ theo cơ chế dự án, với đánh giá rủi ro, biện pháp giảm thiểu và người chịu trách nhiệm. Những yêu cầu pháp lý hoặc kiểm soát bắt buộc không thể được bỏ qua bằng một ngoại lệ quản trị thông thường.

## 5. Ghi nhận nội dung ngoài phạm vi theo ranh giới có thể kiểm chứng

“Ngoài phạm vi” xác định phần việc **không nằm trong cam kết bàn giao của đợt triển khai đang xét**. Đây không phải là lý do để bỏ qua một phụ thuộc quan trọng đối với hệ thống đang vận hành hoặc để mặc định nghĩa vụ tuân thủ đã biến mất.

### 5.1. Những chiều phạm vi cần xét

| Chiều | Ví dụ nêu ranh giới rõ ràng |
|---|---|
| Đơn vị triển khai | Chỉ triển khai pháp nhân A và ba kho tại Việt Nam trong đợt 1; pháp nhân B được đánh giá cho đợt sau. |
| Quy trình/phân hệ | Gồm mua hàng, tồn kho và công nợ; chưa cấu hình phân hệ bảo trì thiết bị. |
| Tính năng/tùy biến | Dùng quy trình phê duyệt mua hàng chuẩn đã duyệt; chưa phát triển ứng dụng phê duyệt riêng trên điện thoại. |
| Dữ liệu | Chuyển danh mục, số dư đầu kỳ và giao dịch còn mở; không nạp toàn bộ chứng từ lịch sử vào ERP mới. |
| Tích hợp | Nhập đơn từ tệp theo lô; chưa xây kết nối API hai chiều thời gian thực. |
| Báo cáo | Bàn giao bộ báo cáo vận hành đã liệt kê; kho dữ liệu BI tổng hợp nhiều nguồn là dự án khác. |
| Vận hành/hỗ trợ | Hỗ trợ tăng cường trong thời hạn đã thống nhất; dịch vụ vận hành dài hạn cần thỏa thuận riêng. |

Mỗi mục ngoài phạm vi cần trả lời đủ **năm câu hỏi**:

1. **Không làm chính xác việc gì?** Ghi theo nghiệp vụ, hệ thống, đối tượng và đợt triển khai; tránh những câu như “các chức năng nâng cao”.
2. **Vì sao loại trừ?** Chẳng hạn chưa có giá trị ưu tiên, chưa sẵn sàng về dữ liệu, hoặc đã có hệ thống khác chịu trách nhiệm.
3. **Ai xử lý nhu cầu còn lại?** Chỉ rõ chủ sở hữu nghiệp vụ, hệ thống cũ hoặc đơn vị vận hành; không để phát sinh khoảng trống trách nhiệm.
4. **Giải pháp chuyển tiếp có được kiểm soát không?** Nếu phải nhập tệp thủ công, cần kiểm soát định dạng, phân quyền, tần suất, đối soát và phương án sửa lỗi.
5. **Điều kiện nào khiến mục này được xem xét lại?** Xác định đợt sau hoặc cơ chế thay đổi phạm vi, không hứa ngầm sẽ được thực hiện miễn phí.

Một bảng ngoài phạm vi nên gồm mã ID, mô tả loại trừ, điểm giao với phần trong phạm vi, cách vận hành trong giai đoạn chuyển tiếp, chủ sở hữu, tác động/rủi ro, tài liệu phê duyệt và trạng thái đề xuất cho giai đoạn sau.

### 5.2. Phân biệt “ngoài phạm vi”, “hoãn” và “chưa rõ”

- **Ngoài phạm vi đã duyệt:** các bên xác nhận không có sản phẩm bàn giao tương ứng trong đường cơ sở hiện hành.
- **Hoãn sang đợt sau:** ngoài phạm vi của đợt này nhưng có ứng viên cho roadmap; chỉ trở thành cam kết khi phạm vi, ngân sách và nguồn lực của đợt sau được phê duyệt.
- **Chưa rõ phạm vi:** chưa có quyết định; cần ghi câu hỏi mở, người quyết định và hạn chốt. Không tự gắn nhãn “ngoài phạm vi” để kết thúc tranh luận.
- **Phát sinh thay đổi:** yêu cầu mới hoặc thay đổi tiêu chí đã duyệt; cần đánh giá tác động và phê duyệt trước khi thực hiện.

Đặc biệt cần rà soát giao diện giữa trong và ngoài phạm vi. Chẳng hạn hệ thống hóa đơn điện tử không được đối tác triển khai ERP xây dựng thêm, nhưng luồng xuất hóa đơn vẫn phải có giải pháp đáp ứng quy định và điều kiện vận hành; phải nêu rõ hệ thống nào làm, dữ liệu được chuyển thế nào, ai kiểm thử, ai đối soát và ai chịu trách nhiệm tuân thủ.

## 6. Quy trình xác lập và duy trì ba danh sách

**Bước 1 — Thu thập nguồn quyết định.** Làm việc với sponsor, PM, chủ quy trình, bộ phận tài chính, IT, dữ liệu, an ninh và đối tác triển khai. Đối chiếu mục tiêu, hợp đồng, yêu cầu nghiệp vụ, phạm vi tích hợp, kế hoạch migration và các yêu cầu bắt buộc. Ghi nguồn, phiên bản và điểm còn mâu thuẫn.

**Bước 2 — Chuyển phát biểu mơ hồ thành điều kiểm chứng được.** Với mỗi câu “dữ liệu sẽ sẵn sàng”, hỏi dữ liệu nào, theo định dạng gì, ai xác nhận, trước mốc nào và chứng minh bằng gì. Với câu “không làm báo cáo tùy chỉnh”, hỏi những báo cáo nào nằm trong bộ bàn giao và báo cáo nào bị loại trừ.

**Bước 3 — Phân loại và liên kết.** Đánh dấu **A** (assumption), **P** (prerequisite), **O** (out of scope); thêm tham chiếu tới yêu cầu (REQ), quyết định (DEC), rủi ro (RISK), phụ thuộc và mốc dự án. Một vấn đề có thể cần hai bản ghi khác loại: giả định về tệp nguồn và điều kiện tiên quyết phải có tệp mẫu đạt chuẩn trước kiểm thử.

**Bước 4 — Gán trách nhiệm và bằng chứng.** Mỗi mục có một người sở hữu rõ ràng. Người được giao xử lý có thể khác người phê duyệt. Những công việc liên phòng ban cần thống nhất đầu mối để tránh “mọi người đều chịu trách nhiệm” nhưng không ai có quyền chốt.

**Bước 5 — Rà soát và phê duyệt đường cơ sở.** PM tổng hợp tác động tới phạm vi, ngân sách, nguồn lực, tiến độ và chất lượng. Chủ quy trình xác nhận nghiệp vụ; IT xác nhận tích hợp, môi trường và bảo mật; tài chính xác nhận số liệu và đối soát; sponsor hoặc hội đồng điều hành phê duyệt các thay đổi có ảnh hưởng theo phân quyền dự án.

**Bước 6 — Theo dõi trong suốt vòng đời dự án.** Rà soát giả định và điều kiện theo nhịp quản trị dự án, tăng tần suất trước các cổng quan trọng. Mỗi lần thay đổi phải có lịch sử: nội dung trước/sau, lý do, người quyết định, ngày hiệu lực và các kế hoạch hoặc tài liệu cần cập nhật.

Luồng quản trị tối giản:

~~~text
Yêu cầu và mục tiêu đã thống nhất
                |
                v
       Xác định phạm vi cơ sở
                |
                v
     Ghi A / P / O và người sở hữu
                |
                v
       Kiểm chứng / lấy bằng chứng
                |
        +-------+--------+
        |                |
       Đạt           Không đạt / mới phát sinh
        |                |
        v                v
  Mở công đoạn     Phân tích tác động, quyết định
   phụ thuộc              |
        |                 v
        +----------- Cập nhật baseline,
                    kế hoạch và hồ sơ
~~~

Khi nội dung thay đổi vượt thẩm quyền của nhóm thực hiện, tạo **change request** mô tả lý do, giải pháp, tác động lên chi phí, lịch, nguồn lực, tích hợp, di chuyển dữ liệu, kiểm thử và nghiệm thu. Chỉ cập nhật đường cơ sở sau khi có phê duyệt theo cơ chế dự án; ghi rõ quyết định được chấp thuận, từ chối hay hoãn.

## 7. Tình huống xuyên suốt: triển khai ERP cho doanh nghiệp phân phối

**Bối cảnh giả định để học tập:** Công ty Phân phối An Bình có một pháp nhân, ba kho và một hệ thống bán hàng đang hoạt động. Đợt triển khai ERP đầu tiên gồm quy trình mua hàng, bán hàng, tồn kho, công nợ và sổ cái. Dữ liệu cần chuyển là danh mục khách hàng, nhà cung cấp, hàng hóa, số dư mở và chứng từ còn hiệu lực. Đơn bán hàng từ hệ thống hiện tại sẽ được nhập vào ERP qua tệp theo lô mỗi ngày. Mọi con số và ngưỡng trong ví dụ phải được xác nhận lại nếu áp dụng vào dự án thực.

### 7.1. Mẫu phạm vi và các bản ghi liên kết

| Mã | Loại | Nội dung được chốt hoặc phải xác minh | Chủ sở hữu; bằng chứng/điểm kiểm tra |
|---|---|---|---|
| S-01 | Trong phạm vi | Nhận hàng, xuất hàng, chuyển kho, kiểm kê tại ba kho; luồng chứng từ được kiểm thử đến hạch toán. | Chủ quy trình kho và kế toán; danh sách kịch bản end-to-end đã duyệt. |
| A-01 | Giả định | Chủ dữ liệu có thể chuẩn hóa mã hàng, đơn vị tính và nhóm thuế trước lần nạp thử đầu tiên. | Data lead; báo cáo chất lượng dữ liệu và mẫu đã kiểm tra. |
| A-02 | Giả định | Hệ thống bán hàng cung cấp tệp đơn hàng có định dạng nhất quán theo đặc tả. | Chủ hệ thống nguồn; tệp mẫu, mapping và kết quả nhập thử. |
| P-01 | Điều kiện tiên quyết | Trước lần nạp dữ liệu thử, mapping đã duyệt và danh sách lỗi dữ liệu chặn đã được xử lý. | Data lead và nghiệp vụ; ký duyệt mapping, báo cáo sẵn sàng. |
| P-02 | Điều kiện tiên quyết | Trước go-live, số dư mở và chứng từ đang xử lý được đối soát, các sai lệch vượt ngưỡng được xử lý hoặc quyết định. | Kế toán trưởng; báo cáo đối soát được ký xác nhận. |
| O-01 | Ngoài phạm vi đợt 1 | Chưa phát triển đồng bộ đơn hàng API hai chiều, thời gian thực. | Chủ hệ thống bán hàng vận hành xuất tệp; IT và nghiệp vụ kiểm soát nhập, lỗi, đối soát. |
| O-02 | Ngoài phạm vi đợt 1 | Không đưa toàn bộ chi tiết giao dịch lịch sử vào ERP mới. | Kế toán và IT chịu trách nhiệm lưu trữ, truy xuất dữ liệu cũ theo thời hạn/quy định áp dụng. |

**Mối liên hệ quan trọng:** O-01 loại trừ cách tích hợp thời gian thực, nhưng **không** loại trừ nhu cầu đơn hàng phải vào ERP đầy đủ, đúng định dạng và được đối soát. Nếu quy trình nhập tệp không đáp ứng khối lượng hoặc thời gian xử lý mà nghiệp vụ yêu cầu, đây là vấn đề cần đánh giá lại giải pháp và phạm vi trước khi ký nghiệm thu.

### 7.2. Ba biến cố và cách ra quyết định

**Biến cố A — Giả định sai:** Đến ngày chốt UAT, bộ phận bán hàng không bố trí đủ key user. PM ghi A-03 bị bác bỏ hoặc quá hạn, xác định kịch bản và lịch kiểm thử bị ảnh hưởng, đề xuất người thay thế/điều chỉnh lịch, yêu cầu quyết định từ người có thẩm quyền. Không tự coi UAT đã đạt khi chưa có kiểm thử và bằng chứng chấp nhận.

**Biến cố B — Điều kiện tiên quyết chưa đạt:** Lần chạy thử migration phát hiện trùng mã hàng và thiếu đơn vị tính. P-01 chưa đạt, nhóm dữ liệu lập danh sách lỗi có người xử lý và hạn. Chỉ tiến hành bước phụ thuộc khi dữ liệu đạt tiêu chí đã duyệt; nếu cần chạy thử có kiểm soát trên tập dữ liệu hạn chế, phạm vi thử và giới hạn kết quả phải được ghi rõ.

**Biến cố C — Yêu cầu ngoài phạm vi được đề xuất thêm:** Chủ kinh doanh muốn bật ngay tích hợp API hai chiều. PM tham chiếu O-01 và tạo yêu cầu thay đổi, đánh giá giao diện, bảo mật, tần suất giao dịch, tình huống lỗi, công sức phát triển và kiểm thử lại. Người có thẩm quyền quyết định bổ sung vào đợt hiện tại, chuyển sang đợt sau hoặc giữ quy trình tệp đã phê duyệt.

Ví dụ này cho thấy ba danh sách có chức năng khác nhau: giả định giúp nhận biết điểm dễ sai của kế hoạch, điều kiện tiên quyết bảo vệ quyết định đi tiếp, còn ngoài phạm vi bảo vệ ranh giới cam kết và buộc các nhu cầu còn lại phải có phương án chịu trách nhiệm.

## 8. Trách nhiệm phê duyệt và truy vết

| Vai trò | Trách nhiệm điển hình |
|---|---|
| Sponsor / ban chỉ đạo | Chấp thuận phạm vi, ngân sách hoặc thay đổi lớn; ra quyết định khi có xung đột mục tiêu và ưu tiên. |
| PM doanh nghiệp và PM triển khai | Tổng hợp sổ đăng ký, theo dõi mốc, điều phối quyết định, quản lý phiên bản và chuyển vấn đề vượt thẩm quyền. |
| Chủ sở hữu quy trình (process owner) | Xác nhận yêu cầu, quy trình mục tiêu, ranh giới nghiệp vụ và tiêu chí UAT. |
| Data owner / kế toán trưởng | Chốt dữ liệu nguồn, quy tắc chuẩn hóa, số dư mở, kết quả đối soát và các ngoại lệ dữ liệu. |
| IT / chủ hệ thống tích hợp | Xác nhận khả năng kết nối, môi trường, an ninh, phân quyền, tài nguyên và phương án vận hành kỹ thuật. |
| Đối tác triển khai | Làm rõ khả năng giải pháp, fit-gap, cấu hình, tùy biến, ước tính tác động và bằng chứng bàn giao thuộc hợp đồng. |
| Đơn vị vận hành/hỗ trợ | Xác nhận cách tiếp nhận sự cố, vận hành phần còn ngoài ERP và điều kiện bàn giao sau go-live. |

Quyền phê duyệt cuối cùng phải theo điều lệ dự án và hợp đồng thực tế. Một người có thể đảm nhiệm nhiều vai trò trong dự án nhỏ, nhưng mỗi quyết định vẫn cần xác định rõ **ai đề xuất, ai thực hiện, ai kiểm chứng và ai phê duyệt**.

Để truy vết được, cần nối tối thiểu:

- **Mục tiêu → phạm vi → yêu cầu → thiết kế → kịch bản kiểm thử → bằng chứng nghiệm thu.**
- **Giả định → hạn kiểm chứng → bằng chứng → rủi ro/điều chỉnh nếu sai.**
- **Điều kiện tiên quyết → công đoạn bị chặn → kết quả kiểm tra → quyết định go/no-go.**
- **Ngoài phạm vi → phương án thay thế/chủ sở hữu → quyết định phê duyệt → yêu cầu thay đổi nếu phát sinh.**

Một ID nhất quán giúp người mới tiếp nhận dự án hiểu vì sao một tính năng chưa triển khai hoặc vì sao cổng go-live bị giữ lại, mà không phải tái dựng quyết định từ chuỗi email.

## 9. Sai lầm thường gặp và cách khắc phục

| Sai lầm | Hệ quả | Cách làm đúng |
|---|---|---|
| Viết giả định như lời hứa chắc chắn, không có ngày kiểm chứng. | Kế hoạch trễ mà không có tín hiệu cảnh báo. | Yêu cầu căn cứ, owner, hạn, bằng chứng và phương án nếu sai. |
| Lẫn điều kiện tiên quyết với công việc thông thường. | Cho phép bắt đầu công đoạn dù đầu vào chưa đạt chất lượng. | Gắn điều kiện với một cổng cụ thể, tiêu chí đạt và người chấp nhận. |
| Ghi “các tích hợp khác ngoài phạm vi”. | Không rõ hệ thống nào phải hoạt động cùng ERP. | Liệt kê từng giao diện, chiều dữ liệu, tần suất, trách nhiệm và điểm giao. |
| Loại dữ liệu lịch sử mà không định nghĩa nơi lưu/truy xuất. | Khó tra soát, kiểm toán hoặc xử lý nghiệp vụ cũ. | Có kế hoạch lưu trữ, quyền truy cập, truy xuất và đối chiếu phù hợp. |
| Ký phạm vi chỉ với nhóm công nghệ. | Người dùng không thống nhất quy trình hoặc đầu ra. | Cho chủ quy trình, tài chính, dữ liệu và vận hành tham gia xác nhận phần liên quan. |
| Chấp nhận “go-live có điều kiện” mà không phân loại lỗi và rủi ro. | Sự cố nghiêm trọng chuyển sang môi trường sản xuất. | Dùng tiêu chí go/no-go đã duyệt; ngoại lệ phải có thẩm quyền, tác động và biện pháp kiểm soát. |
| Phát triển ngay khi có yêu cầu mới. | Phạm vi, ngân sách và lịch bị thay đổi âm thầm. | Quản lý change request, cập nhật baseline sau phê duyệt. |

## 10. Checklist áp dụng trước khi chốt mục tiêu triển khai

Dùng các câu hỏi sau trong buổi rà soát với nhóm dự án:

- [ ] Mục tiêu, pháp nhân/địa điểm, quy trình, phân hệ, dữ liệu và tích hợp đã mô tả đủ cụ thể để kiểm thử và nghiệm thu.
- [ ] Các giả định quan trọng đã có ID, người sở hữu, căn cứ, hạn kiểm chứng, bằng chứng và phương án nếu bị bác bỏ.
- [ ] Các điều kiện tiên quyết đã gắn với cổng kiểm soát, tiêu chí đạt, người chấp nhận và nguyên tắc xử lý khi không đạt.
- [ ] Các hạng mục ngoài phạm vi được nêu đích danh; giao diện với phần trong phạm vi và phương án vận hành thay thế đã có chủ sở hữu.
- [ ] Yêu cầu về kiểm soát dữ liệu, phân quyền, tuân thủ, kiểm thử liên phòng ban, cutover và hỗ trợ vận hành không bị bỏ sót giữa các bên.
- [ ] Các bất đồng và quyết định còn mở có người quyết định, thời hạn và cơ chế nâng cấp vấn đề.
- [ ] Đường cơ sở và phiên bản đã được phê duyệt; thay đổi phát sinh sẽ được đánh giá tác động và kiểm soát.
- [ ] Tiêu chí nghiệm thu, bằng chứng và người ký chấp nhận phù hợp với chính phạm vi đã duyệt.

**Điểm cần ghi nhớ:** trong triển khai ERP, giả định là điều cần chứng minh, điều kiện tiên quyết là cổng phải qua, còn ngoài phạm vi là ranh giới cam kết phải được hiểu giống nhau giữa doanh nghiệp và bên triển khai. Quản lý cả ba bằng bằng chứng, người chịu trách nhiệm và lịch sử quyết định giúp các bước khảo sát, tích hợp, di chuyển dữ liệu, kiểm thử, go-live và bàn giao vận hành bám sát mục tiêu đã được phê duyệt.
