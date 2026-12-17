# Ma trận RACI cho quyết định quy trình, dữ liệu và hệ thống

## 1. Vì sao dự án ERP cần RACI cho các quyết định?

Triển khai ERP không chỉ là cài phần mềm. Doanh nghiệp phải lựa chọn cách vận hành mục tiêu, khảo sát chênh lệch với hệ thống hiện tại, thống nhất dữ liệu, tích hợp các ứng dụng, thiết kế phân quyền, chuyển đổi dữ liệu, kiểm thử liên phòng ban và quyết định thời điểm đưa hệ thống vào vận hành. Một thay đổi nhỏ ở một khâu có thể ảnh hưởng đồng thời đến kế toán, bán hàng, kho, mua hàng và công nghệ thông tin.

Ví dụ, bộ phận bán hàng muốn cho phép tạo đơn khi khách hàng chưa được xác thực; kế toán lo ngại rủi ro công nợ; nhóm dữ liệu phải quyết định trạng thái bản ghi khách hàng; nhóm tích hợp cần biết API sẽ chặn hay đưa đơn vào hàng đợi. Nếu chỉ ghi “các bên cùng thống nhất”, dự án dễ rơi vào tình trạng không ai có quyền chốt, người thực hiện nhận yêu cầu mâu thuẫn và quyết định được đưa ra nhưng không thể truy vết.

**Ma trận RACI cho quyết định** xác định ai chuẩn bị phương án, ai chịu trách nhiệm cuối cùng về quyết định, ai phải được tham vấn và ai cần nhận thông báo. Nó giúp biến các cuộc họp thảo luận thành quyết định có chủ sở hữu, điều kiện chấp thuận và bằng chứng rõ ràng.

Sau bài học, người học có thể:

1. Phân biệt R, A, C, I khi áp dụng cho **quyết định**, không nhầm với RACI phân công công việc.
2. Chọn đúng người có quyền chốt các quyết định về **quy trình, dữ liệu, hệ thống** trong dự án ERP.
3. Tạo ma trận RACI và nhật ký quyết định có thể sử dụng từ phân tích chênh lệch đến nghiệm thu, cutover và hỗ trợ sau go-live.
4. Xử lý xung đột trách nhiệm, trường hợp vượt thẩm quyền và các cổng phê duyệt bắt buộc.

## 2. Hiểu đúng bốn vai trò RACI

| Ký hiệu | Ý nghĩa | Trong một quyết định ERP | Câu hỏi kiểm tra |
|---|---|---|---|
| **R – Responsible** | Người thực hiện công việc để quyết định có đủ cơ sở | Thu thập yêu cầu, phân tích tác động, lập phương án, chuẩn bị dữ liệu, đề xuất và triển khai việc được giao | Ai chuẩn bị thông tin và thực hiện hành động cần thiết? |
| **A – Accountable** | Người **chịu trách nhiệm cuối cùng và có thẩm quyền chốt** quyết định trong phạm vi được giao | Phê duyệt lựa chọn, chịu trách nhiệm về kết quả và việc đáp ứng điều kiện chấp thuận | Ai được quyền nói “chọn phương án này” và chịu trách nhiệm về lựa chọn đó? |
| **C – Consulted** | Người được tham vấn **trước** khi chốt; có ý kiến chuyên môn hoặc kiểm soát tác động | Kế toán, pháp chế, kiểm soát nội bộ, bảo mật, chủ dữ liệu hoặc kiến trúc giải pháp phản biện phương án | Cần hỏi ý kiến ai trước khi chốt để không bỏ sót rủi ro? |
| **I – Informed** | Người cần được thông báo **sau** khi có kết luận hoặc khi trạng thái thay đổi | Nhóm vận hành, người dùng chủ chốt, quản lý vùng, đội hỗ trợ nhận quyết định đã thống nhất | Ai cần biết để phối hợp hoặc điều chỉnh kế hoạch? |

**Các nguyên tắc bắt buộc khi lập ma trận:**

- **Mỗi dòng quyết định có đúng một A.** Có thể có nhiều R, C và I; một cá nhân có thể kiêm A và R khi phù hợp. Nếu một quyết định cần hai chủ thể chốt hai nội dung độc lập, phải tách thành hai dòng quyết định.
- **A phải là người có quyền hạn thực tế.** Không tự giao A cho quản lý dự án hoặc nhà cung cấp chỉ vì họ điều phối hoặc hiểu kỹ thuật. Phạm vi ủy quyền, quy chế quản trị và chính sách hiện hành quyết định ai có quyền phê duyệt.
- **R có trách nhiệm đưa ra phương án đủ điều kiện lựa chọn.** R không được tự suy ra quyền quyết định từ việc trực tiếp cấu hình hệ thống hay xử lý dữ liệu.
- **C phải được hỏi kịp thời và ghi nhận ý kiến.** Mời một bộ phận họp sau khi đã chốt không biến họ thành C đúng nghĩa. Nếu một ý kiến phản đối liên quan đến điều kiện kiểm soát bắt buộc, phải xử lý theo cơ chế phê duyệt và leo thang quy định.
- **I nhận được kết quả có thể hành động.** Thông báo cần nêu phương án được chọn, hiệu lực, tác động, người thực hiện và tài liệu cần cập nhật.
- **RACI không thay thế quy chế phê duyệt.** Quy định tài chính, bảo vệ dữ liệu, phân tách nhiệm vụ (SoD), tuân thủ và quản lý thay đổi vẫn có thể yêu cầu các phê duyệt hoặc cổng kiểm soát riêng, dù ma trận chỉ có một A.

### RACI quyết định khác RACI thực thi

Hai loại ma trận trả lời hai câu hỏi khác nhau:

| Loại | Câu hỏi chính | Ví dụ |
|---|---|---|
| **RACI quyết định** | Ai có quyền chọn phương án sử dụng mã khách hàng chuẩn? | Chủ dữ liệu khách hàng là A; nhóm dữ liệu và tích hợp là R chuẩn bị phân tích. |
| **RACI thực thi** | Ai viết quy tắc chuyển đổi, chạy tải dữ liệu và kiểm tra kết quả? | Nhóm kỹ thuật và đối tác có thể là R; người phụ trách triển khai dữ liệu là A cho tác vụ, theo cơ cấu dự án. |

Một người chốt phương án không nhất thiết là người tự chạy chuyển đổi, kiểm thử hay cấu hình. Khi cần, liên kết hai loại RACI thông qua mã quyết định và mã công việc.

## 3. Định nghĩa các vai trò trước khi điền ma trận

Trong tình huống minh họa dưới đây, dự án ERP có các **vai trò**, không phải mặc định một chức danh áp dụng cho mọi doanh nghiệp:

| Viết tắt | Vai trò trong dự án | Phạm vi thường phụ trách |
|---|---|---|
| **CQT** | Chủ quy trình nghiệp vụ (Business Process Owner) | Quy trình đích, ngoại lệ nghiệp vụ, chỉ tiêu vận hành và chấp nhận nghiệp vụ. |
| **CDL** | Chủ dữ liệu của miền liên quan (Data Owner) | Định nghĩa dữ liệu chuẩn, chất lượng, nguồn dữ liệu tin cậy, quy tắc chuyển đổi và chấp nhận dữ liệu. |
| **KIT** | Người phụ trách kiến trúc giải pháp/IT | Kiến trúc, giao diện tích hợp, hạ tầng, vận hành và tính khả thi kỹ thuật. |
| **AT** | Người phụ trách an toàn thông tin/kiểm soát truy cập | Chính sách truy cập, xung đột SoD, quản lý tài khoản, an ninh dữ liệu. |
| **PM** | Quản lý dự án ERP | Điều phối quyết định, tiến độ, phụ thuộc, rủi ro, lưu vết và cơ chế leo thang. |
| **TV** | Đối tác tư vấn/triển khai | Khảo sát, phân tích chênh lệch, đề xuất giải pháp, cấu hình, tích hợp và hỗ trợ thử nghiệm theo hợp đồng. |
| **BCĐ** | **Một cá nhân** được Ban chỉ đạo ủy quyền chốt quyết định vượt phạm vi phân quyền của các chủ sở hữu khác | Phê duyệt thay đổi lớn về phạm vi, chi phí, lịch hoặc quyết định go-live theo điều lệ dự án. |

Các vai trò trên phải được **gắn với tên người thực tế, người thay thế và phạm vi ủy quyền** trong hồ sơ dự án. Nếu quy trình xuyên nhiều phòng ban, phải chỉ định một chủ quy trình đầu cuối hoặc người có quyền phê duyệt tương ứng; không tự đặt tất cả trưởng phòng thành A. Nếu doanh nghiệp chưa có chủ dữ liệu, đó là lỗ hổng quản trị cần giải quyết trước khi chốt chuyển đổi dữ liệu.

## 4. Ma trận RACI mẫu cho quyết định ERP

Ma trận sau mang tính **minh họa** cho một cơ cấu dự án. Doanh nghiệp phải điều chỉnh theo phân quyền thực tế và quy mô thay đổi. Dấu “—” nghĩa là vai trò không cần tham gia quyết định đó; ô “A/R” là cùng một vai trò vừa chuẩn bị vừa chịu trách nhiệm cuối cùng.

| Quyết định cần chốt | CQT | CDL | KIT | AT | PM | TV | BCĐ |
|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| 1. Chọn quy trình bán hàng đích và ngoại lệ nằm trong phạm vi đã duyệt | **A** | C | C | I | I | R | I |
| 2. Chấp nhận thay đổi quy trình liên phòng ban **vượt ngưỡng ủy quyền** | R | C | C | C | R | C | **A** |
| 3. Xác định nguồn chuẩn cho dữ liệu khách hàng | C | **A** | R | C | I | R | I |
| 4. Chọn quy tắc làm sạch, hợp nhất mã khách hàng trùng | R | **A** | C | I | I | R | I |
| 5. Chấp nhận quy tắc mapping dữ liệu và tiêu chí đối soát chuyển đổi | C | **A** | R | C | I | R | I |
| 6. Chọn thiết kế giao diện/API, cơ chế retry và xử lý lỗi tích hợp | C | C | **A** | C | I | R | I |
| 7. Chọn cấu hình ERP chuẩn hay tùy biến **trong phạm vi được giao** | **A** | C | R | C | C | R | I |
| 8. Phê duyệt thiết kế vai trò truy cập và kiểm soát xung đột SoD | R | C | R | **A** | I | C | I |
| 9. Chốt bộ tình huống UAT liên phòng ban và tiêu chí chấp nhận nghiệp vụ | **A** | C | C | C | R | R | I |
| 10. Chấp nhận kết quả đối soát dữ liệu sau lần chạy thử chuyển đổi | C | **A** | R | C | C | R | I |
| 11. Quyết định cho phép go-live theo điều kiện trong điều lệ dự án | R | R | R | C | R | C | **A** |

Đọc dòng 3: nhóm IT và đối tác chuẩn bị so sánh nguồn CRM, hệ thống ERP cũ và các kho dữ liệu; chủ quy trình phản biện tác động đến việc bán hàng; AT xem xét rủi ro bảo vệ dữ liệu; **chủ dữ liệu khách hàng là người chốt nguồn chuẩn**. PM và BCĐ nhận kết luận để lập kế hoạch, không tự chọn nguồn thay cho CDL.

Đọc dòng 6: người phụ trách IT là A cho thiết kế kỹ thuật của tích hợp trong tiêu chuẩn đã được duyệt. Tuy nhiên, nếu phương án thay đổi chính sách giữ dữ liệu hoặc thay đổi đáng kể quy trình bán hàng, các quyết định nghiệp vụ và dữ liệu phải được chốt riêng bởi CQT và CDL trước khi khóa thiết kế kỹ thuật.

Đọc dòng 11: quyền cho phép go-live của BCĐ **không miễn trừ** bằng chứng UAT, đối soát dữ liệu, kiểm tra bảo mật, phương án rollback hoặc các cổng ký duyệt bắt buộc. Nếu rủi ro chưa đạt điều kiện, người chốt phải xử lý qua cơ chế ngoại lệ/leo thang được định nghĩa sẵn; không đổi một ô C thành I để bỏ qua kiểm soát.

### Tại sao không dùng một A cho toàn bộ dự án?

Quy trình, dữ liệu và hệ thống chịu các loại trách nhiệm khác nhau. Chủ quy trình có thể chốt luồng xử lý đơn hàng nhưng không nhất thiết có thẩm quyền thay đổi cấu trúc tích hợp. Kiến trúc sư có thể chốt cơ chế kết nối nhưng không tự thay đổi quy định ghi nhận doanh thu. Chủ dữ liệu có thể chọn khóa định danh chuẩn nhưng không tự chốt việc bỏ bước kiểm soát tín dụng. Dùng chung một A cho mọi quyết định tạo nút thắt và khiến A chịu trách nhiệm về lĩnh vực mà họ không có thẩm quyền.

## 5. Cách xây dựng ma trận từ danh mục quyết định

### Bước 1. Liệt kê **quyết định cụ thể**, không liệt kê tên công việc

Trong khảo sát hiện trạng và phân tích chênh lệch (fit-gap), ghi một dòng cho mỗi câu hỏi buộc dự án phải chọn một phương án. Cách viết tốt là “Chọn hệ thống nguồn cho trạng thái khách hàng” hoặc “Chấp nhận ngoại lệ phê duyệt đơn hàng trên hạn mức”, thay vì “Làm dữ liệu”, “Họp kế toán” hoặc “Cấu hình tích hợp”.

Nhóm quyết định theo miền:

- **Quy trình:** quy trình đích, chuẩn hóa hay ngoại lệ, nguyên tắc kiểm soát nghiệp vụ, trách nhiệm liên phòng ban, mức chấp nhận UAT.
- **Dữ liệu:** định nghĩa dữ liệu chuẩn, nguồn tin cậy, quyền sở hữu trường dữ liệu, làm sạch, mapping, chất lượng, đối soát và tiêu chí chấp nhận chuyển đổi.
- **Hệ thống:** lựa chọn cấu hình/tùy biến, kiến trúc tích hợp, phân quyền, môi trường, xử lý lỗi, vận hành, giám sát và phục hồi.
- **Quyết định liên miền:** thay đổi phạm vi, lịch cutover, chấp nhận rủi ro tồn dư, cho phép go-live hoặc kéo dài hypercare.

Tách một quyết định liên miền thành các phần có A khác nhau khi đầu ra có thể chốt độc lập. Ví dụ: “Có cho phép bán hàng với hồ sơ khách hàng chưa hoàn tất?” là quyết định quy trình; “Trường nào xác định khách đã được xác minh?” là quyết định dữ liệu; “API trả mã lỗi hay đưa bản ghi vào hàng đợi?” là quyết định thiết kế hệ thống.

### Bước 2. Chọn A dựa trên **quyền quyết định**, rồi mới điền R, C, I

Kiểm tra A có đủ ba yếu tố: **quyền hạn được giao**, **trách nhiệm với tác động** và **khả năng đưa ra kết luận**. Nếu cả ba chưa rõ, PM cần đưa vấn đề ra cơ chế quản trị dự án để chỉ định A; không tạm đặt hai chữ A hoặc coi sự im lặng là đồng ý.

Sau đó điền:

1. **R:** người chuẩn bị các lựa chọn, bằng chứng, phân tích chi phí/lợi ích, rủi ro và đề xuất.
2. **C:** người có ý kiến cần thiết về nghiệp vụ, dữ liệu, kiến trúc, bảo mật, tuân thủ hoặc vận hành.
3. **I:** những người phải tiếp nhận kết luận để cập nhật cấu hình, kiểm thử, kế hoạch triển khai hoặc truyền thông thay đổi.

Không thêm mọi phòng ban vào C chỉ để “an toàn”. Danh sách C dài khiến quyết định bị kéo dài; mỗi C phải có lý do tham vấn rõ ràng.

### Bước 3. Đặt ngưỡng ủy quyền và điều kiện leo thang

Một quyết định có thể thuộc thẩm quyền CQT khi nằm trong thiết kế và ngân sách đã duyệt, nhưng chuyển sang BCĐ nếu làm tăng chi phí, ảnh hưởng mốc triển khai, tạo ngoại lệ kiểm soát trọng yếu hoặc thay đổi phạm vi được cam kết. **Ngưỡng cụ thể lấy từ điều lệ dự án, quy chế phê duyệt và hợp đồng**, không tự đặt theo cảm tính.

Khi vượt ngưỡng, tạo quyết định cấp cao tương ứng với A được ủy quyền và liên kết đến quyết định chuyên môn ban đầu. Giữ nguyên ý kiến kỹ thuật, nghiệp vụ và dữ liệu trong hồ sơ để người chốt cấp cao hiểu hệ quả.

### Bước 4. Gắn mỗi dòng RACI với đầu ra có thể kiểm chứng

Mỗi quyết định nên chỉ rõ tài liệu hoặc điều kiện cần có trước khi chốt: sơ đồ to-be, biên bản fit-gap, data dictionary, thiết kế interface, ma trận quyền, báo cáo đối soát, biên bản UAT, kế hoạch cutover hoặc kết quả kiểm tra an toàn. Nếu chưa có bằng chứng tối thiểu, trạng thái phải là **chờ bổ sung**, không đánh dấu đã duyệt.

### Bước 5. Rà soát tại các mốc dự án

Ít nhất nên rà soát ma trận khi kết thúc khảo sát, khóa thiết kế, chuẩn bị UAT, chạy thử chuyển đổi, chuẩn bị go-live và chuyển sang hỗ trợ vận hành. Vai trò, người đảm nhiệm và ngưỡng ủy quyền có thể thay đổi; phải quản lý phiên bản, thông báo thay đổi và cập nhật các quyết định chưa đóng.

## 6. Vận hành RACI cùng nhật ký quyết định

RACI chỉ nói **ai** tham gia. Dự án cần thêm nhật ký quyết định (*decision log*) để biết **đã chốt gì, dựa vào đâu, khi nào và còn điều kiện nào**.

Một chu trình làm việc hiệu quả:

~~~text
Phát sinh yêu cầu / phát hiện chênh lệch
            |
            v
PM ghi mã quyết định, phạm vi, mức khẩn và người A
            |
            v
R chuẩn bị phương án + tác động + bằng chứng
            |
            v
C xem xét, phản biện và ghi ý kiến/điều kiện
            |
            v
A chốt trong phạm vi được ủy quyền
      |                    |
      | đủ điều kiện        | vượt thẩm quyền / thiếu kiểm soát
      v                    v
Ghi kết luận, phiên bản    Leo thang, bổ sung hoặc tách quyết định
và căn cứ trong log        rồi quay về bước chốt phù hợp
            |
            v
Thông báo I; cập nhật thiết kế, backlog, test, dữ liệu
            |
            v
R theo dõi thực thi; A/đầu mối kiểm tra điều kiện đóng
~~~

### Các trường tối thiểu của decision log

| Trường | Nội dung cần ghi |
|---|---|
| **Decision ID** | Mã duy nhất, ví dụ DEC-024; dùng chung trên biên bản, backlog, tài liệu thiết kế và kiểm thử. |
| **Câu hỏi cần chốt** | Một lựa chọn có phạm vi rõ ràng, không gộp nhiều thẩm quyền. |
| **Miền/tác động** | Quy trình, dữ liệu, hệ thống; đơn vị bị ảnh hưởng, rủi ro, chi phí, lịch và kiểm soát. |
| **A / R / C / I** | Tên người hoặc nhóm theo vai trò; chỉ có một người A thực tế. |
| **Phương án và căn cứ** | Phương án khả thi, ưu/nhược điểm, chứng cứ fit-gap, mẫu dữ liệu, bản thiết kế. |
| **Kết luận và điều kiện** | Phương án chấp nhận/từ chối, điều kiện phải hoàn thành, ngoại lệ được phê duyệt hợp lệ nếu có. |
| **Thời hạn và trạng thái** | Ngày cần quyết định, trạng thái mở/chờ ý kiến/đã duyệt/bị bác/đóng; ngày chốt thực tế. |
| **Phụ thuộc và tài liệu liên quan** | Mã thay đổi, user story, tài liệu mapping, UAT case, lỗi, lịch cutover và phiên bản. |
| **Bằng chứng/hiệu lực** | Người phê duyệt, thời điểm, link biên bản hoặc hệ thống phê duyệt, phạm vi và ngày áp dụng. |

PM là đầu mối duy trì nhật ký, nhưng điều đó không biến PM thành A của tất cả quyết định. **Một kết luận trong chat hoặc cuộc họp chỉ được coi là đã chốt khi có căn cứ về người có thẩm quyền, nội dung và các điều kiện kèm theo**.

### Ba trạng thái cần phân biệt

- **Đã chốt quyết định:** A đã chọn phương án hợp lệ, nhưng việc thực hiện có thể chưa xong.
- **Đã thực hiện:** cấu hình, mapping, quy trình, phân quyền hoặc tích hợp đã được cập nhật theo quyết định.
- **Đã nghiệm thu/đóng:** bằng chứng kiểm thử, đối soát hoặc xác nhận nghiệp vụ cho thấy kết quả đáp ứng tiêu chí chấp nhận.

Không chuyển thẳng từ “A đồng ý” sang “hoàn tất” khi chưa có kiểm tra kết quả. Với thay đổi sau khi khóa thiết kế, phải ghi thêm yêu cầu thay đổi, đánh giá hồi quy và tác động đến mốc triển khai.

## 7. Tình huống xuyên suốt: khách hàng trùng mã và đơn hàng qua API

Giả sử doanh nghiệp chuẩn bị đưa quy trình *order-to-cash* lên ERP mới. Dữ liệu khách hàng nằm ở CRM và ERP cũ, trong đó một số hồ sơ trùng hoặc thiếu thông tin xác minh. Hệ thống bán hàng gửi đơn qua API; các phòng ban có yêu cầu khác nhau về thời điểm được phép đặt hàng.

**Vấn đề:** Nếu thiết kế trực tiếp một quy tắc API trước khi thống nhất điều kiện bán hàng và định danh khách hàng, hệ thống có thể nhận đơn sai hoặc chặn đơn hợp lệ. Vì vậy phải tách các quyết định và quản lý phụ thuộc.

| Mã | Câu hỏi quyết định | A | R | C | Kết quả cần có |
|---|---|---|---|---|---|
| **Q-021** | Đơn của khách chưa xác minh có được tiếp nhận và đặt ở trạng thái chờ xử lý không? | CQT (chủ quy trình bán hàng được phân quyền) | Nhóm nghiệp vụ và TV | Kế toán công nợ, CDL, KIT, AT | Quy tắc nghiệp vụ và tình huống chấp nhận/không chấp nhận đơn. |
| **D-022** | Khi CRM và ERP cũ có hồ sơ trùng, nguồn chuẩn và quy tắc hợp nhất là gì? | CDL khách hàng | Nhóm dữ liệu và TV | CQT, KIT, AT | Data dictionary, quy tắc đối sánh, danh sách trường hợp cần xử lý thủ công. |
| **S-023** | API xử lý khách chưa xác minh, bản ghi trùng và lỗi đồng bộ như thế nào? | KIT | Nhóm tích hợp và TV | CQT, CDL, AT | Đặc tả interface, trạng thái lỗi/hàng đợi, cơ chế retry và nhật ký truy vết. |
| **P-024** | Vai trò nào được quyền mở khóa hoặc duyệt khách hàng đang bị giữ? | AT (theo ủy quyền kiểm soát truy cập) | CQT và KIT | CDL, kiểm soát nội bộ | Ma trận quyền, ràng buộc SoD và các ca kiểm thử quyền. |

**Trình tự hợp lý:** chốt Q-021 và D-022 trước khi khóa S-023; sau đó kiểm tra S-023 có tuân thủ P-024. Nếu Q-021 thay đổi, đánh giá lại S-023, kịch bản UAT, hướng dẫn vận hành và kế hoạch chuyển đổi. Một thay đổi về quy trình không được ngầm biến thành quyết định kỹ thuật mới.

### Ví dụ ghi một quyết định

| Thuộc tính | Giá trị minh họa |
|---|---|
| **ID** | D-022 |
| **Vấn đề** | CRM và ERP cũ có hồ sơ khách hàng nghi trùng; cần quy tắc xác định bản ghi chuẩn khi tải ERP mới. |
| **A** | Chủ dữ liệu khách hàng được chỉ định |
| **R** | Nhóm quản trị dữ liệu, đối tác triển khai |
| **C** | Chủ quy trình bán hàng, kế toán công nợ, kiến trúc IT, AT |
| **Các lựa chọn** | (1) Tự gộp theo tên; (2) đối sánh theo định danh đã xác minh và chuyển trường hợp chưa rõ cho chủ dữ liệu xử lý; (3) giữ nguyên mọi bản ghi. |
| **Quyết định minh họa** | Chọn phương án 2 sau khi xem mẫu dữ liệu và đánh giá rủi ro gộp nhầm. |
| **Điều kiện hoàn tất** | Có quy tắc đối sánh được phê duyệt, danh sách ngoại lệ có chủ xử lý, kết quả tải thử đối soát theo tiêu chí do CDL chấp thuận và các ca UAT liên quan đạt yêu cầu. |
| **Phụ thuộc** | Q-021 (quy tắc đơn hàng), S-023 (API), kịch bản chuyển đổi và đối soát dữ liệu. |
| **Bằng chứng** | Biên bản quyết định, phiên bản quy tắc mapping và báo cáo tải thử lưu trong kho tài liệu dự án. |

Quyết định ở ví dụ là **giả định học tập**, không phải chính sách dữ liệu mặc định. Trong dự án thật, doanh nghiệp cần kiểm tra cách định danh khách hàng, nghĩa vụ pháp lý, quy tắc kế toán và mức rủi ro chấp nhận được. Không gộp hồ sơ chỉ dựa trên tên nếu không đủ cơ sở, vì có thể làm sai lịch sử giao dịch, công nợ hoặc quyền truy cập.

### Kiểm tra hiệu lực bằng tình huống UAT

Một bộ ca UAT tối thiểu nên bao gồm: khách hàng đã xác minh gửi đơn hợp lệ; khách chưa xác minh gửi đơn; hai bản ghi nghi trùng; lỗi mạng dẫn đến retry; người không đủ quyền cố duyệt ngoại lệ; và đối soát trạng thái đơn giữa ứng dụng nguồn với ERP. **CQT** chịu trách nhiệm chấp nhận hành vi nghiệp vụ, **CDL** chấp nhận chất lượng/mapping dữ liệu, **KIT** xác nhận xử lý tích hợp theo thiết kế và **AT** xác nhận kiểm soát truy cập theo phạm vi được giao. Nếu một ca thất bại, ghi lỗi và liên kết đến ID quyết định bị ảnh hưởng.

## 8. Xử lý xung đột và trường hợp ngoại lệ

### Hai bộ phận cùng nhận là A

Đầu tiên xác định đây là một quyết định hay hai quyết định. Với trường hợp “bán hàng muốn mở ngoại lệ hạn mức, kế toán không đồng ý”, cần phân biệt người có thẩm quyền chốt **chính sách bán hàng/công nợ** với người sở hữu **kiểm soát tài chính**. Điều lệ dự án và quy chế doanh nghiệp phải chỉ rõ A cho quyết định ở phạm vi tương ứng; các phê duyệt kiểm soát bắt buộc vẫn phải được thực hiện. Nếu không phân định được, PM leo thang để chỉ định A hoặc tách vấn đề, chứ không ghi hai A trên cùng dòng.

### C phản đối quyết định của A

Yêu cầu C nêu cụ thể tác động, bằng chứng và điều kiện. Nếu đây là quan điểm tư vấn trong phạm vi A được ủy quyền, A có thể chốt và phải lưu lý do không chọn đề xuất của C. Nếu ý kiến liên quan đến **rào cản bắt buộc** như chính sách bảo mật, SoD, kiểm soát tài chính hoặc yêu cầu pháp lý, quyết định chưa đủ điều kiện có hiệu lực cho đến khi xử lý đúng cơ chế phê duyệt/ngoại lệ.

### Đối tác tư vấn đề xuất vượt phạm vi

TV có thể là R chuẩn bị phân tích giải pháp và tác động nhưng không tự phê duyệt chi phí phát sinh, bỏ bước kiểm soát hoặc thay đổi lịch go-live thay doanh nghiệp. Yêu cầu thay đổi cần đi qua chủ sở hữu nghiệp vụ, IT, dữ liệu và cấp duyệt theo ngưỡng; sau khi chốt, cập nhật phạm vi hợp đồng và backlog nếu liên quan.

### Quyết định đã duyệt cần thay đổi

Không sửa âm thầm nội dung bản ghi cũ. Tạo phiên bản hoặc một quyết định thay thế, ghi lý do, người chốt, tác động đến thiết kế, dữ liệu, tài liệu đào tạo, kiểm thử hồi quy và kế hoạch cutover. Trạng thái quyết định cũ phải thể hiện đã bị thay thế; liên kết hai bản ghi để truy vết khi nghiệm thu hoặc kiểm toán.

### A vắng mặt đúng hạn

Ma trận phải có người thay thế được ủy quyền trước, thời hạn xử lý và tuyến leo thang. Không mặc nhiên coi người tham dự cuộc họp, PM hay TV có quyền chốt thay. Với quyết định cản trở đường găng, PM ghi rõ tác động đến mốc tiến độ và đưa ra cấp có thẩm quyền.

## 9. Gắn RACI với các mốc triển khai và tiêu chí hoàn thành

| Giai đoạn | Quyết định thường phải khóa | Bằng chứng gắn với quyết định |
|---|---|---|
| **Khảo sát và fit-gap** | Phạm vi quy trình, mức chuẩn hóa và ngoại lệ | Sơ đồ hiện trạng/to-be, danh sách gap, phân tích tác động. |
| **Thiết kế giải pháp** | Quy tắc dữ liệu, lựa chọn cấu hình/tùy biến, kiến trúc tích hợp, quyền truy cập | Thiết kế được duyệt, mapping, danh mục interface, ma trận quyền. |
| **Xây dựng và kiểm thử tích hợp** | Cách xử lý lỗi, ngoại lệ dữ liệu và điều chỉnh thiết kế | Nhật ký lỗi, kết quả kiểm thử, quyết định thay đổi có liên kết. |
| **Di chuyển và đối soát dữ liệu** | Quy tắc làm sạch, chênh lệch cho phép, xử lý trường hợp không khớp | Báo cáo tải thử, đối soát số lượng/giá trị, danh sách ngoại lệ và người chấp nhận. |
| **UAT liên phòng ban** | Tiêu chí chấp nhận luồng đầu cuối và lỗi còn tồn | Bộ ca UAT, kết quả thực hiện, lỗi tồn đọng, xác nhận của chủ quy trình. |
| **Cutover và go-live** | Điều kiện sẵn sàng, quyết định go/no-go và phương án quay lui | Checklist cutover, xác nhận dữ liệu/IT/bảo mật/nghiệp vụ, kịch bản rollback, biên bản chốt. |
| **Hypercare và bàn giao vận hành** | Quyết định ưu tiên xử lý sự cố, chấp nhận vấn đề tồn dư, kết thúc hỗ trợ tăng cường | Nhật ký sự cố, quyết định chuyển giao, chủ sở hữu vận hành và tiêu chí đóng. |

Đặc biệt, **go/no-go là một quyết định tổng hợp**, không phải một dòng “đã test xong”. Người A cho go-live xem xét đầu vào từ nhiều chủ sở hữu: nghiệp vụ đã nghiệm thu UAT theo tiêu chí, dữ liệu đã đối soát, tích hợp và hạ tầng sẵn sàng, an toàn và phân quyền đạt cổng kiểm soát, hỗ trợ người dùng và rollback có người chịu trách nhiệm. Mỗi bằng chứng vẫn có chủ sở hữu chấp nhận chuyên môn tương ứng.

## 10. Mẫu áp dụng nhanh cho dự án

Có thể sao chép khung sau vào bảng quản trị quyết định của dự án. Trước khi dùng, bổ sung tên người thực tế, mức ủy quyền và quy định phê duyệt có hiệu lực tại doanh nghiệp.

~~~text
DECISION ID:
Ngày cần chốt:
Câu hỏi phải quyết định:
Miền: [Quy trình / Dữ liệu / Hệ thống / Liên miền]
Phạm vi và hệ thống/phòng ban chịu tác động:

A (một người có thẩm quyền):
R (người chuẩn bị):
C (người cần tham vấn trước):
I (người nhận kết quả):
Người thay thế A (nếu được ủy quyền):
Ngưỡng thẩm quyền / tuyến leo thang:

Phương án 1:
Phương án 2:
Chi phí, lịch, rủi ro, kiểm soát và phụ thuộc:
Tài liệu/bằng chứng đầu vào:
Ý kiến C và các điều kiện bắt buộc:

Phương án A chọn:
Lý do chốt / lý do bác bỏ phương án khác:
Ngày và bằng chứng phê duyệt:
Điều kiện có hiệu lực / việc phải làm:
Người thực hiện và hạn thực hiện:
Tài liệu, cấu hình, mapping, test cần cập nhật:
Kết quả xác minh / bằng chứng nghiệm thu:
Trạng thái: [Mở / Chờ ý kiến / Chờ leo thang /
             Đã chốt / Đã thực hiện / Đã đóng / Bị thay thế]
~~~

### Kiểm tra chất lượng ma trận

Trước mỗi mốc khóa quyết định, PM cùng các chủ sở hữu kiểm tra:

- Mọi dòng có **chính xác một A**, có tên người thực tế và thẩm quyền rõ ràng; các quyết định vượt ngưỡng đã được leo thang đúng cấp.
- Mọi quyết định trọng yếu về quy trình, dữ liệu và hệ thống đều có R chuẩn bị bằng chứng và C được tham vấn trước khi chốt.
- Không có quyết định đang “đã duyệt” nhưng thiếu điều kiện bảo mật, SoD, tài chính hoặc quy định khác cần hoàn tất.
- Những quyết định ảnh hưởng lẫn nhau có mã phụ thuộc, đặc biệt giữa định nghĩa dữ liệu, thiết kế tích hợp, UAT và cutover.
- Quyết định đã chốt được truyền tới I và có dấu vết cập nhật tài liệu, cấu hình, dữ liệu, kiểm thử hoặc kế hoạch vận hành.
- Các quyết định quá hạn, bị mở lại hoặc chờ leo thang được tổng hợp như rủi ro tiến độ; tỷ lệ quyết định có một A và có bằng chứng chốt là chỉ số kiểm soát hữu ích.

## 11. Bài tập vận dụng

**Tình huống:** trong đợt chạy thử chuyển đổi, kế toán phát hiện số dư công nợ khách hàng ở ERP mới không khớp nguồn. Nhóm tích hợp đề nghị bỏ qua một số bản ghi lỗi để giữ mốc go-live; chủ quy trình bán hàng muốn tiếp tục nhận đơn; đối tác tư vấn cho biết có thể thay đổi mapping trong ngày. Dự án chưa xác nhận nguyên nhân hoặc mức chênh lệch có thể chấp nhận.

Hãy tự trả lời ba câu hỏi trước khi xem gợi ý:

1. Cần tách thành những quyết định nào để tránh một cá nhân phê duyệt tất cả?
2. Ai là A cho việc chốt quy tắc/mức chấp nhận đối soát dữ liệu, ai là A cho thay đổi thiết kế tích hợp, và ai có thể chốt ảnh hưởng đến go-live?
3. Cần có những bằng chứng nào trước khi thay đổi mapping hoặc xin chấp nhận chênh lệch?

**Gợi ý tự đối chiếu:** tách ít nhất (a) xử lý và chấp nhận dữ liệu công nợ, với **chủ dữ liệu công nợ và cấp phê duyệt tài chính phù hợp quy chế**; (b) thay đổi mapping/tích hợp, với **người phụ trách kiến trúc IT** trong phạm vi được giao, tham vấn chủ dữ liệu và quy trình; (c) quyết định chậm hay tiếp tục go-live, với **người được ủy quyền từ Ban chỉ đạo** và các cổng nghiệm thu bắt buộc. Cần báo cáo chênh lệch theo nguồn, nguyên nhân gốc, phạm vi bản ghi bị ảnh hưởng, tác động kế toán, phương án sửa, kết quả chạy thử lại, bằng chứng đối soát và kịch bản rollback. Không được lấy sự đồng ý của TV hoặc mong muốn giữ lịch làm căn cứ bỏ qua kiểm soát dữ liệu.

## Kết luận

Một ma trận RACI hữu ích cho ERP phải gắn với **các câu hỏi quyết định cụ thể**, có **một người A đủ thẩm quyền** cho từng câu hỏi, chỉ rõ người chuẩn bị và tham vấn, đồng thời nối được quyết định với bằng chứng thiết kế, chuyển đổi dữ liệu, kiểm thử và vận hành. Khi đi kèm nhật ký quyết định, ngưỡng leo thang và cơ chế quản lý thay đổi, RACI giúp các nhóm thống nhất trách nhiệm từ lựa chọn giải pháp, fit-gap, tích hợp và phân quyền đến nghiệm thu, cutover và hỗ trợ sau go-live.
