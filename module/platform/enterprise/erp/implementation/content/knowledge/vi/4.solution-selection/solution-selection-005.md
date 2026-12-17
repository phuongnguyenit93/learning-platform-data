# Proof of concept cho yêu cầu khó hoặc có mức rủi ro cao trong lựa chọn giải pháp ERP

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận diện yêu cầu ERP nên được kiểm chứng bằng **proof of concept (PoC)** trước khi chốt giải pháp.
2. Biến một nghi ngờ về khả năng đáp ứng thành giả thuyết có thể kiểm chứng, kịch bản thử, dữ liệu đầu vào, kết quả mong đợi và tiêu chí đạt/không đạt.
3. Thiết kế PoC có giới hạn về thời gian, phạm vi, dữ liệu, môi trường và nguồn lực; so sánh các giải pháp trên cùng một cơ sở.
4. Kiểm soát rủi ro đối với tích hợp, phân quyền, chuyển đổi dữ liệu, hạch toán, hiệu năng và vận hành trong lúc thử.
5. Thu thập bằng chứng có thể tái hiện, ghi nhận ngoại lệ và sử dụng kết quả PoC trong quyết định lựa chọn giải pháp ERP.
6. Phân biệt kết quả PoC với cam kết triển khai, kiểm thử tích hợp (SIT), kiểm thử chấp nhận của người dùng (UAT) và quyết định go-live.

## 1. PoC đóng vai trò gì trong lựa chọn giải pháp ERP?

Trong một dự án ERP, đơn vị triển khai phải lựa chọn giải pháp có thể thực hiện quy trình của doanh nghiệp, kết nối các hệ thống liên quan, kiểm soát quyền truy cập, chuyển và đối soát dữ liệu, hỗ trợ kiểm thử liên phòng ban và vận hành sau khi đưa vào sử dụng. Không phải yêu cầu nào cũng có thể đánh giá đủ tin cậy từ tài liệu chức năng, bản chào giá hoặc buổi trình diễn của nhà cung cấp.

**Proof of concept (PoC)** là một hoạt động thử nghiệm **có mục tiêu và có giới hạn** nhằm xác minh một hoặc một nhóm giả thuyết quan trọng: *giải pháp có thể đáp ứng yêu cầu khó hoặc rủi ro cao trong những điều kiện đã mô tả hay không, với những giới hạn và chi phí kỹ thuật nào?*

Ví dụ về các câu hỏi cần chứng minh:

- Một ERP có thể xử lý quy tắc hạch toán giá vốn khác nhau theo pháp nhân mà vẫn đối soát được số liệu kho với sổ cái?
- Giao diện tích hợp có chịu được tải giao dịch giờ cao điểm, thử lại sau lỗi và tránh tạo chứng từ trùng?
- Cơ chế phân quyền có thực thi phân tách nhiệm vụ trong luồng đề nghị mua hàng, duyệt và thanh toán?
- Có thể chuyển công nợ mở từ hệ thống cũ sang ERP mới mà vẫn giữ quan hệ đối tượng, loại tiền và khả năng đối soát?
- Một quy trình liên phòng ban có thực hiện được bằng cấu hình tiêu chuẩn hay bắt buộc phải phát triển tùy biến?

PoC **không nhằm chứng minh toàn bộ ERP đã sẵn sàng vận hành**. Nó nhằm giảm bất định đối với **quyết định chọn giải pháp hoặc hướng kiến trúc**. Một PoC đạt có thể là lý do để tiếp tục khảo sát chênh lệch, thương thảo và triển khai; nó chưa thay thế thiết kế chi tiết, kiểm thử hệ thống, xác minh dữ liệu đầy đủ hoặc nghiệm thu.

### Phân biệt với các hoạt động gần giống

| Hoạt động | Câu hỏi cốt lõi | Bằng chứng thường có | Thời điểm sử dụng |
|---|---|---|---|
| Trình diễn sản phẩm (demo) | Nhà cung cấp có thể cho xem chức năng gì? | Kịch bản trình diễn, ảnh, video | Sàng lọc ban đầu |
| **PoC** | Giải pháp có giải được nghi ngờ khó/rủi ro cao trong điều kiện đã kiểm soát? | Kịch bản, dữ liệu thử, kết quả đo, log, đối soát, giới hạn | Trước khi chốt lựa chọn hoặc thiết kế quan trọng |
| Prototype | Trải nghiệm hoặc thiết kế đề xuất có hợp lý? | Mô hình giao diện/quy trình, phản hồi | Làm rõ giải pháp và quy trình |
| Pilot | Giải pháp vận hành thế nào với phạm vi người dùng/nghiệp vụ thực tế giới hạn? | Kết quả vận hành thử và phản hồi sử dụng | Gần triển khai thực tế |
| SIT | Các cấu phần và hệ thống tích hợp đúng theo thiết kế được phê duyệt chưa? | Test case tích hợp, kết quả và defect | Giai đoạn triển khai |
| UAT | Người dùng nghiệp vụ chấp nhận quy trình theo yêu cầu không? | Biên bản chạy nghiệp vụ, defect, ký xác nhận | Trước nghiệm thu hoặc go-live |
| Diễn tập migration/cutover | Có chuyển dữ liệu, vận hành luồng chuyển đổi và quay lui đúng kế hoạch không? | Nhật ký chuyển đổi, đối soát, thời lượng diễn tập | Chuẩn bị go-live |

Các hoạt động có thể sử dụng lại kịch bản và dữ liệu, nhưng **mục đích, mức độ bao phủ và thẩm quyền phê duyệt khác nhau**.

## 2. Chọn đúng yêu cầu cần làm PoC

PoC tốn thời gian của chủ nghiệp vụ, tư vấn giải pháp và kỹ thuật. Chỉ nên yêu cầu PoC khi kết quả thử **có khả năng làm thay đổi quyết định lựa chọn** hoặc giảm một rủi ro có tác động lớn.

### Dấu hiệu cần ưu tiên

1. **Tính khả thi chưa rõ:** Nhà cung cấp tuyên bố có chức năng nhưng không đưa được bằng chứng cho biến thể quy trình đặc thù.
2. **Tác động lớn nếu thất bại:** Dữ liệu tài chính sai, thất thoát hàng tồn, gián đoạn giao dịch, lộ dữ liệu hoặc không tuân thủ kiểm soát.
3. **Độ phức tạp xuyên hệ thống:** Liên kết ERP với WMS, CRM, cổng thanh toán, ngân hàng, hệ thống sản xuất hoặc nền tảng dữ liệu.
4. **Phụ thuộc vào quy mô:** Hiệu năng và thời gian xử lý biến đổi mạnh khi số dòng chứng từ, công ty, kho hoặc số lượng người dùng tăng.
5. **Nhiều biến thể dữ liệu:** Nhiều pháp nhân, tiền tệ, chính sách thuế, đơn vị tính, quy tắc kế toán hoặc nguồn dữ liệu cũ.
6. **Rủi ro phát triển riêng:** Khác biệt giữa dùng cấu hình chuẩn, tiện ích mở rộng và chỉnh sửa sâu lõi giải pháp.
7. **Chi phí đảo ngược cao:** Chọn sai sẽ phải thiết kế lại kiến trúc, mua giấy phép khác hoặc di chuyển dữ liệu lần hai.

### Ma trận sàng lọc minh họa

Có thể cho điểm từ 1 (thấp) đến 5 (cao) trên các chiều sau, với quy tắc đánh giá do dự án xác nhận:

| Chiều rủi ro | Câu hỏi để đánh giá |
|---|---|
| Mức tác động | Nếu không đáp ứng, ảnh hưởng tới kế toán, vận hành, khách hàng hoặc tuân thủ đến đâu? |
| Mức bất định | Bằng chứng hiện có có đáng tin và sát với nghiệp vụ thực tế không? |
| Khó khắc phục | Nếu phát hiện sau khi ký hợp đồng hoặc triển khai, chi phí sửa có lớn không? |
| Mức phụ thuộc | Có bao nhiêu quy trình, dữ liệu, hệ thống và nhóm chịu tác động? |
| Tính khẩn cấp | Có cần xác minh trước một mốc quyết định không thể lùi? |

**Không có ngưỡng điểm cố định cho mọi doanh nghiệp.** Có thể ưu tiên các yêu cầu có tác động cao *và* bằng chứng yếu, hoặc bất kỳ yêu cầu nào vi phạm kiểm soát bắt buộc có khả năng ngăn go-live. Tránh mở PoC cho một chức năng đơn giản đã được chứng minh trên cùng phiên bản, quy trình và điều kiện tương đương.

Đối với mỗi đề xuất PoC, ghi rõ: *Nếu thử thất bại, quyết định nào sẽ thay đổi?* Nếu không trả lời được câu hỏi này, nên xem lại phạm vi thử.

## 3. Khởi tạo từ quyết định cần đưa ra, không bắt đầu từ tính năng

Một PoC hữu ích bắt đầu bằng **câu hỏi quyết định** và **giả thuyết**, sau đó mới lập danh sách bài thử.

Ví dụ:

> **Câu hỏi quyết định:** Trong hai giải pháp ERP được xem xét, giải pháp nào có thể nhận giao dịch xuất kho từ WMS, cập nhật tồn và hạch toán giá vốn đúng pháp nhân, đồng thời phát hiện và xử lý sự kiện trùng, gián đoạn kết nối và tải cao?

Từ đó phát biểu giả thuyết kiểm chứng được:

- **H1 – Nghiệp vụ:** Với dữ liệu mẫu đã xác nhận, từng sự kiện xuất kho hợp lệ được phản ánh thành đúng một nghiệp vụ kho và giá vốn thuộc pháp nhân tương ứng.
- **H2 – Tích hợp:** Khi sự kiện được gửi lặp hoặc truyền lại sau lỗi, ERP không tạo bút toán hay chứng từ nghiệp vụ trùng.
- **H3 – Hiệu năng:** Trong cấu hình và tải thử xác định trước, thời gian xử lý nằm trong giới hạn mà nghiệp vụ chấp nhận.
- **H4 – Kiểm soát:** Người dùng chỉ xem hoặc thao tác chứng từ thuộc phạm vi được cấp quyền; hành động nhạy cảm có dấu vết.
- **H5 – Khả năng vận hành:** Nhóm vận hành phát hiện được giao dịch lỗi, xác định nguyên nhân, thử lại có kiểm soát và đối soát sau khi khôi phục.

Một giả thuyết tốt phải nêu được **đầu vào**, **điều kiện chạy**, **đầu ra mong đợi**, **cách đo** và **quy tắc kết luận**. Câu “giải pháp hỗ trợ tích hợp tốt” không đủ làm tiêu chí nghiệm thu PoC.

## 4. PoC charter: thỏa thuận phạm vi trước khi thử

PoC charter là bản xác nhận ngắn gọn giữa nghiệp vụ, CNTT, bộ phận kiểm soát và các bên cung cấp giải pháp. Nó bảo đảm mọi người đánh giá đúng cùng một bài toán.

| Thành phần | Nội dung cần thống nhất |
|---|---|
| Mã và câu hỏi quyết định | Mã PoC, yêu cầu/fit-gap/risk gốc, phương án cần chọn |
| Nhà tài trợ và chủ sở hữu | Sponsor, business owner, kiến trúc sư, người điều phối |
| Các giải pháp tham gia | Tên/phiên bản/build, module, phạm vi giấy phép, mô hình triển khai |
| Giả thuyết | H1, H2…; điều kiện và phương án thay thế |
| **In scope** | Quy trình, phân hệ, dữ liệu, hệ thống, lỗi và mức tải sẽ thử |
| **Out of scope** | Phần sẽ chỉ đánh giá sau bằng SIT, UAT, migration rehearsal hoặc pilot |
| Điều kiện bắt buộc | Ràng buộc pháp lý, bảo mật, phân quyền, đối soát và SLA |
| Tiêu chí ưu tiên | Trọng số, quy tắc chấm và cách xử lý thiếu bằng chứng |
| Bộ kịch bản | ID, đầu vào, bước thử, kết quả mong đợi, cách thu bằng chứng |
| Môi trường | Kiến trúc thử, thông số cấu hình, tích hợp giả lập/thật, quyền truy cập |
| Dữ liệu và an toàn | Dữ liệu tổng hợp/ẩn danh, cách bảo vệ, thời hạn lưu và xóa |
| Thời gian và nguồn lực | Ngày bắt đầu/kết thúc, thời gian dựng môi trường, hạn nộp bằng chứng |
| Vai trò và thẩm quyền | Ai chạy thử, ai xác minh, ai xử lý defect, ai kết luận |
| Kết quả đầu ra | Báo cáo PoC, log chạy, bảng kết quả, rủi ro tồn đọng, khuyến nghị |
| Quy tắc dừng/thử lại | Khi nào kết luận không đạt, khi nào sửa lỗi được chạy lại |

**Nguyên tắc quan trọng:** Chốt các điều kiện loại trừ và cách chấm điểm **trước khi** xem kết quả. Nếu cho phép điều chỉnh sau khi đã thử, phải ghi lý do, người phê duyệt và chạy lại các phương án chịu ảnh hưởng theo cùng tiêu chuẩn.

### Phạm vi thử đủ nhỏ nhưng sát rủi ro

Một PoC thường có thời hạn xác định (*timebox*), tập trung vài luồng có nguy cơ thất bại cao. Thử cả hệ thống từ đầu đến cuối mà không chọn điểm rủi ro sẽ tiêu tốn thời gian nhưng tạo ít kết luận có giá trị.

Tuy nhiên, quá nhỏ cũng gây ngộ nhận: thử một chứng từ đơn với một người dùng không chứng minh được xử lý đồng thời, quyền theo pháp nhân, dữ liệu sai, tích hợp mất mạng hoặc độ phức tạp đối soát. **Giới hạn phạm vi phải gắn với câu hỏi quyết định**, không chỉ gắn với số ngày.

## 5. Thiết kế kịch bản thử có tiêu chí đạt/không đạt

Mỗi kịch bản nên được mô tả theo định dạng:

~~~text
Test ID:
Yêu cầu / giả thuyết liên quan:
Mục đích và rủi ro muốn bác bỏ:
Điều kiện đầu vào:
Dữ liệu thử và bản phiên môi trường:
Các bước thực hiện:
Kết quả nghiệp vụ mong đợi:
Điều kiện đạt/không đạt (đơn vị, ngưỡng):
Cách đo và bằng chứng cần lưu:
Người thực hiện / người xác minh:
Kết quả thực tế / thời điểm chạy:
Lỗi, khác biệt hoặc giới hạn:
~~~

### Các lớp thử quan trọng trong ERP

| Lớp | Tình huống cần xem xét | Dạng bằng chứng |
|---|---|---|
| Quy trình nghiệp vụ | Luồng chuẩn, ngoại lệ, hủy/đảo, chứng từ liên phòng ban | Chứng từ và trạng thái trước/sau; kiểm tra chủ nghiệp vụ |
| Tích hợp | Dữ liệu sai, thiếu trường, gọi lặp, mất kết nối, sai thứ tự | Request/response đã lọc thông tin nhạy cảm, queue log, đối soát |
| Dữ liệu | Mapping, chuẩn hóa mã, bản ghi trùng, thiếu khóa, dữ liệu nhiều công ty | Báo cáo mapping, ngoại lệ, tổng kiểm soát |
| Hạch toán | Định khoản, bút toán đảo, đa tiền tệ, kỳ kế toán, số dư | Nhật ký hạch toán, sổ phụ, đối chiếu với oracle được phê duyệt |
| Phân quyền | Vai trò, hạn chế theo pháp nhân/kho, xung đột nhiệm vụ | Ma trận quyền, thử cho phép và thử từ chối, audit trail |
| Hiệu năng | Tải trung bình, tải đỉnh, tăng kích thước dữ liệu, backlog | Tốc độ, p95/p99, số lỗi, tài nguyên, số lượng giao dịch |
| Khả năng phục hồi | Restart, lỗi tạm, retry, replay, rollback | Timeline sự cố, thời gian phục hồi, số giao dịch còn thiếu/trùng |
| Khả năng vận hành | Tìm giao dịch lỗi, cảnh báo, phân công xử lý | Dashboard, log, runbook mẫu, thời gian phát hiện/khắc phục |

Không có bộ test mặc định áp dụng cho mọi ERP. Ví dụ, PoC về phân quyền nên nhấn mạnh ràng buộc vai trò và phân tách nhiệm vụ; PoC về số dư đầu kỳ cần thử quy tắc mapping, chênh lệch và khả năng đối soát; PoC về báo cáo có thể phải đánh giá chất lượng số liệu, phân quyền và thời gian làm mới.

### Kết quả mong đợi phải có nguồn xác minh độc lập

Với nghiệp vụ tài chính, không dùng “giá trị trên màn hình ERP khớp với giá trị cũng do ERP tự tạo” làm bằng chứng duy nhất. Cần **oracle** độc lập: phép tính nghiệp vụ được chủ dữ liệu/kế toán xác nhận, dữ liệu nguồn có kiểm soát, hoặc bảng tính đối soát đã phê duyệt. Với phân quyền, phải có phép thử **không được phép** chứ không chỉ kiểm thử người có quyền. Với hiệu năng, phải đo từ mốc thời gian nghiệp vụ có nghĩa, như lúc WMS gửi sự kiện đến lúc chứng từ được ghi nhận hoàn tất.

## 6. Thiết lập điều kiện đánh giá công bằng giữa các giải pháp

Khi PoC phục vụ lựa chọn nhà cung cấp, yêu cầu hai bên chạy cùng **bộ câu hỏi, dữ liệu, kịch bản, tiêu chí, giới hạn thời gian và mức hỗ trợ**. Ghi rõ những sai khác không thể triệt tiêu, chẳng hạn khác kiến trúc cloud/on-premises, hình thức cấp giấy phép hoặc môi trường tiêu chuẩn của nhà cung cấp.

Một cách đánh giá minh bạch gồm **hai tầng**:

1. **Cổng điều kiện bắt buộc (pass/fail):** Các yêu cầu về kiểm soát, luật, tính đúng đắn, đối soát, giới hạn hiệu năng hoặc bảo mật đã được phân loại không thể đánh đổi.
2. **Xếp hạng trong nhóm đủ điều kiện:** Chấm điểm có trọng số về mức độ phù hợp, độ phức tạp, khả năng vận hành, tổng chi phí sở hữu và rủi ro triển khai.

Ví dụ, một giải pháp đạt điểm cao về giao diện và giá nhưng không chặn được người dùng pháp nhân A xem chứng từ mật của pháp nhân B thì không được dùng điểm tổng để che đi lỗi phân quyền bắt buộc. Nhà cung cấp có thể có phương án khắc phục; **cần kiểm chứng và quyết định lại trạng thái đạt**, không chỉ ghi lời hứa.

### Tránh thiên lệch khi thực hiện

- Dùng dữ liệu được bên nghiệp vụ lựa chọn hoặc xác nhận; không chỉ dữ liệu “đẹp” do nhà cung cấp chuẩn bị.
- Chuẩn hóa đầu ra: cùng quy tắc hạch toán, cùng cấu trúc dữ liệu và cùng thời điểm cắt dữ liệu.
- Giới hạn số lần sửa và chạy lại, hoặc cho các bên cơ hội sửa theo quy tắc giống nhau.
- Ghi rõ những chức năng chỉ chạy được nhờ lập trình riêng, dịch vụ bổ sung hoặc thành phần có phí ngoài gói chào.
- Có người đánh giá độc lập với nhóm bán hàng hoặc triển khai của nhà cung cấp, và có chủ nghiệp vụ xác nhận kết quả.
- Đảm bảo bằng chứng đã đo trên bản phiên được ghi nhận. Không suy rộng từ demo của sản phẩm hay phiên bản khác.

Kết quả PoC có giá trị khi nó **có thể được tái hiện và phản biện**. Điểm số chỉ là công cụ tổng hợp bằng chứng.

## 7. Môi trường và dữ liệu: đủ thực tế để thử, đủ an toàn để kiểm soát

Một PoC nhiều rủi ro không nên truy cập trực tiếp môi trường sản xuất nếu không có thiết kế và phê duyệt kiểm soát đặc biệt. Ưu tiên môi trường thử cô lập, tài khoản thử, dữ liệu giả lập hoặc đã được xử lý theo chính sách bảo vệ dữ liệu.

### Cấu hình cần ghi nhận

- Sản phẩm ERP, phiên bản, các module, plugin, tùy biến và loại giấy phép.
- Mô hình triển khai, tài nguyên máy chủ, cấu hình cơ sở dữ liệu, mạng, kết nối bên ngoài, tính năng cache hoặc queue.
- Giả lập hay kết nối với bản thử của hệ thống ngoài; độ trễ và giới hạn gọi của các dịch vụ này.
- Phiên bản cấu hình, mapping, script nhập dữ liệu, tham số hạch toán và bộ quyền.
- Tập dữ liệu, số bản ghi, số pháp nhân/kho/người dùng, các trường hợp ngoại lệ được thêm vào.
- Đồng hồ hệ thống, múi giờ, mốc đo và phương pháp thu log.

Nếu cần dùng dữ liệu thực đã biến đổi, phải bảo toàn những đặc tính **cần cho giả thuyết** (ví dụ cấu trúc phân bổ, quan hệ khóa, phân bố dữ liệu lỗi) đồng thời xử lý thông tin nhạy cảm theo quy định. Không cho rằng dữ liệu đã xóa tên thì tự động an toàn.

### Kiểm soát trong lúc thử

| Rủi ro PoC | Kiểm soát đề xuất |
|---|---|
| Gửi nhầm email, chứng từ hoặc giao dịch tới đối tác thật | Dùng endpoint sandbox, cơ chế chặn outbound và danh sách đích cho phép |
| Lộ dữ liệu khách hàng, nhân sự, giá mua | Dữ liệu tổng hợp/ẩn danh phù hợp; phân quyền và chính sách lưu trữ |
| Thay đổi gây ảnh hưởng hệ thống nguồn | Kết nối thử hoặc bản sao chỉ đọc khi phù hợp; phê duyệt phạm vi gọi |
| Định khoản sai được chuyển qua hệ thống thật | Cách ly sổ thử, môi trường và khóa kết nối sản xuất |
| Script thử gây tải vượt mức | Giới hạn tải, giám sát, điều kiện dừng và người trực xử lý |
| Mất khả năng tái hiện kết quả | Cố định phiên bản, bộ dữ liệu, cấu hình và thời gian chạy |

Một PoC chỉ chứng minh được trong **điều kiện thử đã công bố**. Nếu PoC chạy trên phần cứng mạnh hơn đáng kể so với cấu hình dự kiến hoặc bỏ qua lớp tích hợp thực tế, kết luận về hiệu năng cần ghi giới hạn và kế hoạch kiểm chứng bổ sung.

## 8. Vai trò, trách nhiệm và điểm phê duyệt

| Vai trò | Việc cần thực hiện |
|---|---|
| Sponsor / Ban chỉ đạo dự án | Phê duyệt mục tiêu và tài nguyên PoC theo phân quyền; tiếp nhận quyết định lựa chọn nếu ở cấp mình |
| Business owner / Process owner | Xác nhận nghiệp vụ, dữ liệu mẫu, quy tắc tính và điều kiện chấp nhận |
| Kiến trúc sư giải pháp / Technical lead | Thiết kế thử, chuẩn hóa điều kiện kỹ thuật, đánh giá khả năng duy trì |
| Integration lead / Data owner | Xác nhận giao diện, mapping, dữ liệu nguồn và kết quả đối soát |
| Kế toán / Kiểm soát nội bộ / An toàn thông tin | Đánh giá định khoản, kiểm soát bắt buộc, phân quyền và ngoại lệ |
| QA / Test lead | Quản lý test case, phiên bản, bằng chứng, defect và chạy lại |
| Nhà cung cấp / Đối tác triển khai | Dựng giải pháp, giải thích giới hạn, cung cấp log và cơ chế kiểm chứng |
| PM / PMO / Chủ sổ quyết định | Theo dõi tiến độ, phụ thuộc, chi phí, tổng hợp kết quả và hồ sơ lựa chọn |

**Người thực hiện PoC không mặc nhiên có thẩm quyền lựa chọn ERP.** Quyết định cuối cùng phải tuân thủ ma trận phê duyệt, quy trình mua sắm và kiểm soát thay đổi của doanh nghiệp.

Cần chỉ rõ thời điểm:

- **Duyệt PoC charter:** Xác nhận bài toán và tiêu chí **trước** khi thử.
- **Duyệt kết quả chuyên môn:** Chủ yêu cầu, kiến trúc, dữ liệu, kế toán hoặc an toàn thông tin xác nhận những điều kiện thuộc phạm vi của mình.
- **Quyết định lựa chọn:** Cấp có thẩm quyền xem xét kết quả cùng các yếu tố ngoài PoC (hợp đồng, ngân sách, hỗ trợ, tuân thủ, lộ trình).
- **Phê duyệt thay đổi:** Nếu phương án chọn làm đổi đường cơ sở dự án, xử lý theo quy trình change control riêng.

## 9. Quy trình thực hiện PoC từ đầu đến quyết định

~~~mermaid
flowchart TD
    A["Yêu cầu khó / rủi ro cao"] --> B["Câu hỏi quyết định & giả thuyết"]
    B --> C["PoC charter, kịch bản, ngưỡng đo"]
    C --> D{"Các bên xác nhận đầu vào?"}
    D -- "Chưa" --> C
    D -- "Đã" --> E["Chuẩn bị môi trường, dữ liệu, quyền"]
    E --> F["Chạy kịch bản, lưu bằng chứng"]
    F --> G{"Bằng chứng có hợp lệ?"}
    G -- "Thiếu / sai điều kiện" --> H["Ghi ngoại lệ, xử lý và thử lại có kiểm soát"]
    H --> F
    G -- "Có" --> I["Đối chiếu điều kiện bắt buộc"]
    I --> J{"Phương án đạt cổng?"}
    J -- "Không" --> K["Báo không đạt / xác minh phương án khắc phục"]
    J -- "Có" --> L["Đánh giá ưu tiên, TCO & rủi ro còn lại"]
    K --> M["Báo cáo PoC và hồ sơ lựa chọn"]
    L --> M
    M --> N["Người có thẩm quyền ra quyết định"]
    N --> O["Chuyển bằng chứng, giới hạn sang thiết kế & SIT/UAT"]
~~~

### Các bước thực hiện

**Bước 1 – Chọn rủi ro có thể thay đổi quyết định.** Kết nối yêu cầu với fit-gap, issue, risk register, tiêu chí lựa chọn và thẩm quyền chốt. Nếu chưa có yêu cầu nghiệp vụ rõ, phải làm rõ trước khi thử.

**Bước 2 – Chốt charter và điều kiện đo.** Nhất quán định nghĩa “thành công”, công thức đo, ngưỡng, dữ liệu đầu vào, trường hợp lỗi, điều kiện loại trừ, thời hạn, nguồn lực và quyền sử dụng kết quả.

**Bước 3 – Dựng môi trường và chuẩn hóa dữ liệu.** Ghi baseline về cấu hình, phiên bản, số liệu kiểm soát và tính khả dụng của các thành phần. Chuẩn bị khả năng làm sạch/reset giữa các lần chạy.

**Bước 4 – Thực hiện có nhân chứng và lưu log.** Người vận hành chạy theo kịch bản, người xác minh nghiệp vụ kiểm tra đầu ra. Đánh dấu chính xác test ID, thời gian, môi trường và kết quả đo.

**Bước 5 – Ghi lỗi và quản lý chạy lại.** Mỗi thất bại có mức nghiêm trọng, cách tái hiện, tác động và nguyên nhân sơ bộ. Nếu nhà cung cấp sửa giải pháp, nêu số phiên bản và chạy lại các test hồi quy liên quan.

**Bước 6 – Áp cổng điều kiện bắt buộc.** Phương án không đạt phải được đánh dấu rõ, kể cả khi các chỉ số ưu tiên khác tốt. Với điểm còn chưa được kiểm chứng, đánh dấu “không đủ bằng chứng”, tránh tự coi là pass.

**Bước 7 – Đánh giá phương án đủ điều kiện.** Cân nhắc điểm có trọng số, chi phí triển khai/vận hành, tùy biến, năng lực đội ngũ, phụ thuộc nhà cung cấp và khả năng mở rộng.

**Bước 8 – Trình kết luận và bàn giao.** Báo cáo nêu đạt, không đạt, chưa biết, điều kiện phải chứng minh tiếp; cập nhật hồ sơ lựa chọn giải pháp và bàn giao test case, defect, giới hạn cho đội thiết kế, SIT, UAT, migration và vận hành.

## 10. Tình huống thực hành xuyên suốt: tích hợp kho và hạch toán giá vốn

*Tất cả công ty, mã hàng, đơn giá, ngưỡng, dữ liệu, thời lượng và kết quả dưới đây là giả định minh họa để học phương pháp thiết kế và đánh giá PoC. Chúng không phải thông số mặc định của bất kỳ sản phẩm ERP hay cam kết của nhà cung cấp nào.*

### 10.1. Bối cảnh và câu hỏi

Một doanh nghiệp triển khai ERP có hai pháp nhân **Alpha** và **Beta**, sử dụng hệ thống quản lý kho (WMS) để xác nhận hàng đã xuất. Dữ liệu WMS phải được đồng bộ vào ERP sao cho:

1. Chứng từ kho và hạch toán giá vốn được tạo **đúng pháp nhân, đúng hàng, đúng số lượng và giá trị**.
2. Truyền lặp một sự kiện không tạo bút toán hoặc chứng từ nghiệp vụ trùng.
3. Sau gián đoạn kết nối, dữ liệu được xử lý bù và đối soát được.
4. Người dùng thuộc pháp nhân Alpha không thể xem hoặc thao tác dữ liệu giới hạn của Beta khi không được cấp quyền.
5. Hệ thống đáp ứng tải đỉnh được giả định để đánh giá.

Giả định dự án đang cân nhắc **Giải pháp A** và **Giải pháp B**, cả hai đều được quảng bá hỗ trợ tích hợp WMS và kế toán đa pháp nhân. PoC cần phân biệt **khả năng thực hiện thực tế** với mô tả tính năng.

### 10.2. Dữ liệu kiểm soát do nghiệp vụ xác nhận

Dùng **giá chuẩn (standard cost) cố định** trong dữ liệu thử để phép tính dự kiến có thể đối chiếu độc lập. Trong thực tế, phương pháp tính giá tồn kho phải theo chính sách kế toán được doanh nghiệp phê duyệt.

| Mã sự kiện WMS | Pháp nhân | Hàng | Số lượng xuất | Giá chuẩn/đơn vị | Giá vốn mong đợi |
|---|---|---|---:|---:|---:|
| OUT-001 | Alpha | SP-A | 10 | 100.000 VND | 1.000.000 VND |
| OUT-002 | Alpha | SP-B | 4 | 200.000 VND | 800.000 VND |
| OUT-003 | Beta | SP-C | 12 | 50.000 VND | 600.000 VND |
| **Đối soát** | **Alpha** |  |  |  | **1.800.000 VND** |
| **Đối soát** | **Beta** |  |  |  | **600.000 VND** |
| **Tổng** |  |  |  |  | **2.400.000 VND** |

Kiểm tra đầu ra phải nhìn **cả chiều kho và chiều kế toán**: đúng ba nghiệp vụ hợp lệ, giá trị tồn kho giảm phù hợp và bút toán giá vốn tương ứng theo đúng pháp nhân. Không gộp số liệu Alpha và Beta rồi kết luận đúng khi từng pháp nhân bị sai.

Bộ dữ liệu nhỏ ở bảng này chỉ phục vụ xác minh nghiệp vụ và tính đúng đắn. Để đo hiệu năng, cần tạo thêm dữ liệu tải có phân bố và số lượng đã chốt riêng. Không lấy ba sự kiện làm bằng chứng cho năng lực xử lý hàng trăm sự kiện/phút.

### 10.3. Điều kiện bắt buộc và ngưỡng minh họa

Trước khi chạy, business owner, kế toán, CNTT và an toàn thông tin giả định cùng xác nhận:

| Mã | Điều kiện bắt buộc | Cách xác minh |
|---|---|---|
| G1 | Không có chứng từ/hạch toán thiếu, trùng hoặc sai pháp nhân trong bộ thử đã xác nhận | Đối chiếu từng event ID, từng pháp nhân và từng bút toán |
| G2 | Không có chênh lệch giá vốn và giá trị tồn kho trong dữ liệu kiểm soát đã chốt | So sánh tổng độc lập Alpha 1,8 triệu; Beta 0,6 triệu VND |
| G3 | Với tải giả định 300 sự kiện/phút trong 20 phút, p95 độ trễ xử lý không vượt 120 giây; không sự kiện hợp lệ nào vượt 600 giây | Log mốc WMS gửi đến lúc ERP ghi nhận thành công, phân tích 6.000 sự kiện |
| G4 | Sau 20 phút ngắt kết nối giả lập, hoàn tất xử lý backlog trong tối đa 10 phút kể từ khi khôi phục, không thất thoát/trùng lặp | Đếm số sự kiện nguồn, hàng đợi và chứng từ đích sau đối soát |
| G5 | Người dùng Alpha không được truy cập chứng từ bảo vệ của Beta khi không được cấp quyền | Kiểm thử từ chối với tài khoản và vai trò thử, kiểm tra audit log |

Ngưỡng G3–G4 chỉ hợp lệ cho tình huống giả định này. Trong dự án thật, xác lập từ SLA, số liệu tải, khối lượng dữ liệu và mức chấp nhận nghiệp vụ. Với thước đo p95, quy ước rõ cách tính phần trăm vị và có bao gồm giao dịch lỗi, giao dịch bị loại hay không; báo cáo riêng số lỗi để không làm đẹp chỉ số bằng cách bỏ qua thất bại.

### 10.4. Danh sách kịch bản chạy thử

| Test ID | Đầu vào và thao tác | Đầu ra mong đợi | Bằng chứng |
|---|---|---|---|
| POC-01 | Gửi OUT-001, OUT-002, OUT-003 một lần | Ba nghiệp vụ đúng, Alpha 1,8 triệu và Beta 0,6 triệu VND | Event log, chứng từ kho, sổ cái, báo cáo đối soát |
| POC-02 | Gửi lại OUT-002 nhiều lần cùng khóa định danh nghiệp vụ | Chỉ một nghiệp vụ OUT-002 có hiệu lực; lần lặp được nhận diện | Event ID, cơ chế idempotency, truy vết chứng từ |
| POC-03 | Gửi sự kiện thiếu mã pháp nhân | Bị từ chối/đưa vào hàng chờ lỗi; không phát sinh hạch toán lạc pháp nhân | Log lỗi kiểm tra dữ liệu, báo cáo ngoại lệ |
| POC-04 | Tạo lỗi kết nối rồi thử gửi và thử lại | Không thất thoát giao dịch hợp lệ, không ghi trùng | Hàng đợi, retry log, đối soát nguồn/đích |
| POC-05 | Gián đoạn 20 phút và khôi phục | Xử lý hết backlog trong tối đa 10 phút | Mốc thời gian, số sự kiện chờ, số thành công |
| POC-06 | Tạo tải 300 sự kiện/phút trong 20 phút trên bộ dữ liệu tải riêng | p95 ≤ 120 giây, tất cả giao dịch hợp lệ ≤ 600 giây, không thiếu/trùng | Kết quả công cụ sinh tải, số lượng, latency, lỗi |
| POC-07 | Tài khoản Alpha truy cập chứng từ nhạy cảm của Beta | Bị từ chối theo ma trận quyền | Tài khoản thử, màn hình/API phản hồi, audit trail |
| POC-08 | Nhân viên vận hành tìm giao dịch lỗi và xử lý lại theo quyền hạn | Tìm được nguyên nhân và thử lại có kiểm soát, có log | Nhật ký vận hành, dấu vết thao tác |

Kiểm thử tính đúng đắn và hiệu năng có thể dùng **hai bộ dữ liệu khác nhau**, nhưng phải quản lý tách bạch để tránh lẫn các tổng giá vốn kiểm soát. Khi reset môi trường, ghi rõ lần thử và bảo đảm không lấy bút toán cũ làm kết quả mới.

### 10.5. Kết quả PoC giả định

Giả định cả hai giải pháp được chạy trên điều kiện tương đương, và nhóm đánh giá đã thu đủ bằng chứng cho các bài thử. Kết quả đo minh họa:

| Tiêu chí quan sát | Giải pháp A | Giải pháp B |
|---|---:|---:|
| Đối soát dữ liệu kiểm soát, số chứng từ sai/trùng | 0 | 0 |
| Tổng giá vốn Alpha | 1.800.000 VND | 1.800.000 VND |
| Tổng giá vốn Beta | 600.000 VND | 600.000 VND |
| p95 trong bài tải 300 sự kiện/phút | 75 giây | 90 giây |
| Độ trễ lớn nhất của sự kiện hợp lệ | 360 giây | 480 giây |
| Thời gian hoàn tất backlog sau hồi phục | 7 phút | 8 phút |
| Phép thử quyền khác pháp nhân | Đạt | Đạt |
| Tình trạng cổng điều kiện bắt buộc G1–G5 | **Đạt trong điều kiện PoC** | **Đạt trong điều kiện PoC** |

Các giá trị này được **giả định** cho bài học. Trong hồ sơ thực, mỗi số phải có dữ liệu gốc, đường dẫn log, phiên bản và xác nhận. Nếu G2 bị sai dù chỉ trong một pháp nhân, hoặc G5 cho phép truy cập trái quyền, phải đánh dấu cổng tương ứng **không đạt**, dù các số liệu thời gian tốt.

Sau khi cả hai vượt cổng bắt buộc, nhóm đưa ra điểm ưu tiên (thang 1–5, cao hơn là tốt hơn) với tiêu chí đã chốt trước:

| Tiêu chí ưu tiên | Trọng số | A | B |
|---|---:|---:|---:|
| Mức phù hợp nghiệp vụ và tính rõ ràng của đối soát | 30% | 5 | 4 |
| Đơn giản và ổn định của tích hợp | 25% | 4 | 4 |
| Cơ chế phục hồi và kiểm soát lỗi | 20% | 4 | 4 |
| Giám sát, bảo trì và khả năng bàn giao vận hành | 15% | 4 | 3 |
| Công sức và chi phí mở rộng ước tính | 10% | 2 | 4 |
| **Tổng điểm trọng số** | **100%** | **4,10** | **3,85** |

Cách tính:

- A = 5 × 0,30 + 4 × 0,25 + 4 × 0,20 + 4 × 0,15 + 2 × 0,10 = **4,10**.
- B = 4 × 0,30 + 4 × 0,25 + 4 × 0,20 + 3 × 0,15 + 4 × 0,10 = **3,85**.

**Diễn giải đúng:** A có điểm PoC nhỉnh hơn, chủ yếu nhờ khả năng truy vết và đối soát nhưng ước tính tốn công sức/chi phí hơn B. Điều này tạo cơ sở để **khuyến nghị A có điều kiện**, chưa tự động biến thành quyết định ký hợp đồng. Cần xác nhận tổng chi phí sở hữu, điều khoản hỗ trợ, rủi ro tùy biến và yêu cầu thiết kế chi tiết. Nếu chênh lệch điểm nằm trong sai số chủ quan, nên phân tích độ nhạy khi thay đổi trọng số và ước tính chi phí.

### 10.6. Nếu PoC thất bại ở điểm rủi ro cao

Giả sử trong lần chạy lại, Giải pháp B tạo **hai bút toán cho OUT-002** khi WMS gửi trùng. Khi đó:

1. Ghi **POC-02 FAIL**, giữ log, thông tin phiên bản, số chứng từ và điều kiện tái hiện.
2. Đánh giá mức nghiêm trọng với kế toán và kiểm soát nội bộ; đây có thể là lỗi không thể chấp nhận.
3. Cho phép nhà cung cấp giải trình nguyên nhân và đề xuất phương án chống trùng (khóa nghiệp vụ, xử lý idempotent, transaction control), nếu charter cho phép.
4. Thống nhất bản sửa và chạy lại POC-02 cùng các kịch bản liên quan, đặc biệt POC-04, POC-05 và đối soát.
5. Chỉ cập nhật G1 sang “đạt” khi kiểm chứng lại có đủ bằng chứng; nếu chưa chứng minh được, B bị loại theo điều kiện bắt buộc hoặc quyết định lựa chọn được tạm hoãn.

Không được dùng lời hứa “sẽ sửa trong triển khai” để đổi **FAIL** thành **PASS** khi chưa có chứng cứ và chưa được cấp có thẩm quyền chấp thuận cách xử lý rủi ro.

## 11. Ghi nhận bằng chứng PoC để có thể kiểm toán và tái hiện

Một bảng kết quả chỉ có màu xanh/đỏ không đủ cho quyết định ERP ảnh hưởng lớn. Mỗi lần chạy nên có tối thiểu:

| Trường | Ví dụ |
|---|---|
| Run ID | RUN-POC-2026-01 (mã minh họa) |
| Test ID | POC-02 |
| Giả thuyết/điều kiện | H2 / G1 |
| Ngày, giờ và múi giờ | Thời điểm bắt đầu/kết thúc rõ ràng |
| Sản phẩm và phiên bản | Giải pháp A, bản phiên thử đã ghi nhận |
| Dữ liệu đầu vào | Bộ dữ liệu kiểm soát v1; mã event và dấu kiểm dữ liệu |
| Cấu hình | Bản cấu hình, mapping, queue và phân quyền |
| Kết quả mong đợi / thực tế | Một bút toán / một bút toán; số chứng từ đối chiếu |
| Bằng chứng | Log có mã tương quan, báo cáo đối soát, ảnh chụp, bản xuất |
| Người chạy / người xác nhận | Người thử kỹ thuật và chủ sở hữu nghiệp vụ |
| Kết luận | PASS, FAIL, BLOCKED hoặc NOT RUN; lý do cụ thể |
| Ngoại lệ | Defect ID, phương án xử lý và lịch chạy lại |

### Chuỗi truy vết nên có

~~~text
REQ-WMS-011  Yêu cầu tích hợp và hạch toán giá vốn đa pháp nhân
      |
      v
RISK-INT-006 Rủi ro sai/trùng chứng từ khi đồng bộ WMS
      |
      v
POC-ERP-005  Charter, giả thuyết H1–H5, cổng G1–G5
      |
      +--> POC-02 / RUN-002 / Evidence: log chống trùng
      +--> POC-06 / RUN-006 / Evidence: báo cáo tải
      +--> POC-07 / RUN-007 / Evidence: thử quyền
      |
      v
DEC-ERP-0XX  Hồ sơ lựa chọn giải pháp và lý do
      |
      v
DES-INT-0XX  Thiết kế tích hợp, mapping, xử lý lỗi
      |
      +--> SIT-INT-0XX  Kiểm thử tích hợp toàn diện
      +--> UAT-WMS-0XX  Chấp nhận nghiệp vụ kho và kế toán
      +--> CUT-DATA-0XX Diễn tập chuyển đổi / đối soát
      +--> OPS-INT-0XX  Giám sát và runbook vận hành
~~~

Đây là các **mã ví dụ**, không phải mã bắt buộc của doanh nghiệp. Quy tắc liên kết thực tế phải cho phép truy ngược từ một lựa chọn thiết kế hoặc defect đến yêu cầu và bằng chứng PoC. Các tài liệu downstream cần được quản lý phiên bản để không chỉ có link tới bản cũ.

### Báo cáo cuối PoC cần trả lời gì?

1. Rủi ro/yêu cầu nào được thử, yêu cầu nào còn ngoài phạm vi?
2. Điều kiện thử có đại diện đủ cho giả thuyết không?
3. Điều kiện bắt buộc nào **đạt**, **không đạt**, **chưa có bằng chứng**?
4. Các phương án khác nhau ở kết quả đo, chi phí, khả năng vận hành và phụ thuộc nào?
5. Lỗi nào còn mở; có biện pháp khắc phục, kiểm chứng lại và người chịu trách nhiệm chưa?
6. Mức tin cậy của kết luận là gì; điều gì vẫn có thể thay đổi khi triển khai thực tế?
7. Khuyến nghị chọn, loại, mở rộng thử hay tạm hoãn là gì? Ai có thẩm quyền quyết định?

Nên phân biệt **quan sát đã đo**, **đánh giá chuyên gia**, **giả định** và **cam kết của nhà cung cấp** bằng nhãn rõ ràng. Không trình bày lời giới thiệu tính năng như một kết quả PoC đã được xác minh.

## 12. Đưa kết quả PoC vào quyết định lựa chọn giải pháp

PoC là một nguồn đầu vào của bài toán lựa chọn ERP. Cấp có thẩm quyền còn phải xét:

- Mức phù hợp tổng thể với quy trình hiện tại và quy trình mục tiêu, bao gồm các gap chưa thử.
- Tổng chi phí sở hữu, giấy phép, phát triển mở rộng, tích hợp, hạ tầng và nguồn lực vận hành.
- Năng lực đối tác triển khai, hỗ trợ kỹ thuật, lộ trình sản phẩm, điều khoản bảo trì và khả năng rút khỏi nhà cung cấp.
- Khả năng thực hiện quản trị dữ liệu, phân quyền, chuyển đổi, đối soát, đào tạo và bàn giao.
- Điều kiện hợp đồng và chính sách mua sắm, kiểm soát, an toàn thông tin áp dụng.

Một ví dụ câu kết luận có căn cứ:

> Trong phạm vi PoC đã xác nhận, A và B đều vượt các cổng G1–G5. A có điểm ưu tiên 4,10/5 so với 3,85/5 của B; rủi ro tồn đọng của A là công sức triển khai và vận hành cao hơn. Đề xuất tiếp tục thẩm định thương mại và giải pháp với A, đồng thời giữ B làm phương án so sánh. Quyết định ký kết cần xác nhận chi phí, phạm vi cam kết, yêu cầu triển khai và kết quả thẩm định còn lại.

Khi chốt phương án, lưu **cả phương án bị loại và lý do**, cùng với điều kiện áp dụng, phiên bản thử, rủi ro chấp nhận và người phê duyệt. Nếu một giả định quan trọng thay đổi, chẳng hạn khối lượng sự kiện thực tế tăng gấp nhiều lần, phải xem có cần thử lại hoặc thay đổi quyết định hay không.

## 13. Chuyển giao từ PoC sang triển khai đầy đủ

PoC có thể dùng thành quả ban đầu để giảm công sức triển khai, nhưng cần **đánh giá lại độ hoàn chỉnh và độ an toàn** của sản phẩm thử.

| Thành phần PoC | Cần làm tiếp trong triển khai |
|---|---|
| Thiết kế khả thi | Chuẩn hóa kiến trúc, kiểm soát phiên bản, phân rã thành cấu phần triển khai |
| Mapping dữ liệu mẫu | Hoàn thiện mapping toàn bộ trường hợp, dữ liệu gốc, ngoại lệ và đối soát |
| Tích hợp thử | Thiết kế bảo mật, giám sát, retry, idempotency, rollback, xử lý sự cố |
| Cấu hình demo | Kiểm soát thay đổi, phân quyền chuẩn, hardening, backup và quy trình release |
| Bộ test nhỏ | Mở rộng SIT theo luồng liên phòng ban, âm tính, hồi quy và tải đủ đại diện |
| Nghiệp vụ đã xác nhận trong PoC | Tổ chức UAT cho vai trò, biến thể quy trình và tình huống thực |
| Giả định hiệu năng | Thử tải trên cấu hình và khối lượng tương ứng với dự kiến vận hành |
| Kết quả dữ liệu thử | Diễn tập migration, đối soát chứng từ/số dư, xử lý lỗi và chốt cutover |
| Hướng dẫn xử lý lỗi sơ bộ | Runbook, phân công vận hành, cảnh báo, hỗ trợ hypercare và bàn giao |

Nếu nhà cung cấp đã dùng script tạm, quyền quản trị rộng, dữ liệu cấy tay hoặc thao tác thủ công trong PoC, các cách làm đó phải được liệt kê và xử lý trước khi thiết kế sản xuất. Việc PoC đạt khi có kỹ sư nhà cung cấp đứng cạnh **không chứng minh** đội vận hành của doanh nghiệp tự xử lý được sự cố.

Đặc biệt với dữ liệu tài chính, kết quả đối soát trong PoC chỉ có hiệu lực cho **tập dữ liệu và quy tắc đã chạy**. Không suy diễn rằng tất cả công nợ mở, số dư đầu kỳ, đơn vị tiền tệ, kỳ kế toán hoặc pháp nhân đều sẽ chuyển đúng khi go-live.

## 14. Những lỗi thường gặp khi làm PoC

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| PoC biến thành buổi demo của nhà cung cấp | Chỉ thấy đường đi thuận lợi, khó phát hiện gap | Chủ nghiệp vụ xác nhận test case, dữ liệu và đầu ra |
| Không có giả thuyết hoặc quyết định cần hỗ trợ | Kéo dài thử mà không biết khi nào xong | Viết câu hỏi quyết định và cổng đạt trước khi thử |
| Dùng tiêu chí “cảm thấy mượt” | Không thể so sánh hoặc phản biện | Định nghĩa đơn vị, ngưỡng, phương pháp đo |
| Thay đổi ngưỡng sau khi thấy kết quả | Thiên lệch, mất tính công bằng | Baseline và phê duyệt thay đổi tiêu chí; chạy lại công bằng |
| Chỉ thử dữ liệu sạch và luồng thành công | Lỗi thực tế phát hiện muộn | Bổ sung dữ liệu thiếu/sai, retry, trùng, âm tính, phân quyền |
| Chấm tổng điểm trước khi kiểm tra điều kiện bắt buộc | Phương án vi phạm kiểm soát vẫn được chọn | Áp cổng loại trừ, rồi mới so sánh ưu tiên |
| Không ghi phiên bản, cấu hình và log | Không tái hiện được kết quả | Lưu run ID, dữ liệu, baseline, người xác nhận |
| Đánh đồng pass PoC với pass UAT hoặc go-live | Thiếu kiểm thử diện rộng, vận hành và đối soát | Lập kế hoạch SIT/UAT/migration/cutover tiếp theo |
| Che giấu script thủ công hoặc tùy biến riêng | Ước tính sai chi phí và khả năng bảo trì | Công khai mọi workaround và thành phần ngoài chuẩn |
| Từ chối phương án chỉ vì lỗi có thể sửa, không ghi điều kiện thử lại | Mất cơ hội đánh giá công bằng | Ghi defect, mức nghiêm trọng, giới hạn và quy tắc retest |
| Dùng dữ liệu thật không được bảo vệ | Rủi ro bảo mật và vận hành | Dữ liệu thử phù hợp, môi trường cô lập và quyền truy cập |

## 15. Bộ mẫu ngắn để bắt đầu PoC

~~~text
PoC ID:
Yêu cầu / fit-gap / risk ID:
Vấn đề và quyết định cần hỗ trợ:
Những giải pháp/phiên bản tham gia:
Nhà tài trợ, chủ nghiệp vụ, chủ kỹ thuật, bên kiểm chứng:
Giả thuyết H1...Hn:
Phạm vi trong/ngoài:
Điều kiện bắt buộc G1...Gn:
Tiêu chí xếp hạng, trọng số và cách chấm:
Test ID / dữ liệu / các bước / kết quả mong đợi:
Môi trường, cấu hình, giới hạn tải:
Biện pháp an toàn dữ liệu và kết nối:
Nguồn lực, thời hạn, mốc kiểm tra:
Nguyên tắc đánh dấu PASS / FAIL / BLOCKED / NOT RUN:
Quy tắc xử lý defect và thử lại:
Bằng chứng cần thu và người xác nhận:
Điểm chưa biết hoặc nằm ngoài PoC:
Báo cáo cuối và thẩm quyền quyết định:
Liên kết tới hồ sơ lựa chọn, thiết kế và kiểm thử tiếp theo:
~~~

### Danh sách tự kiểm trước khi kết luận

- Có ít nhất một quyết định thực sự cần bằng chứng từ PoC.
- Điều kiện bắt buộc và mục tiêu đo được duyệt trước khi chạy.
- Các giải pháp được thử trong điều kiện công bằng hoặc sai khác được công bố.
- Dữ liệu thử phản ánh điểm khó, bao gồm trường hợp sai và tình huống ngoại lệ.
- Kết quả đúng có oracle độc lập và người nghiệp vụ xác nhận.
- Mọi phép đo có phiên bản, dữ liệu, mốc thời gian và log có thể tái hiện.
- Trạng thái “chưa thử/không đủ bằng chứng” không bị tính là “đạt”.
- Có danh sách defect, giới hạn PoC và trách nhiệm khắc phục.
- Hồ sơ ra quyết định ghi rõ hệ quả chi phí, bảo mật, dữ liệu và vận hành.
- Có kế hoạch kế thừa bằng chứng sang SIT, UAT, migration, cutover và hypercare.

## 16. Bài tập vận dụng

**Đề bài:** Một doanh nghiệp dự kiến chọn ERP có thể phê duyệt đơn mua hàng theo hạn mức và kiểm soát phân tách nhiệm vụ. Bộ phận mua hàng yêu cầu giảm thời gian phê duyệt; kiểm soát nội bộ yêu cầu người tạo đơn không được tự phê duyệt đơn của mình và các ngoại lệ phải có dấu vết.

Giải pháp X và Y đều có chức năng workflow; X sử dụng cấu hình tiêu chuẩn, Y đề xuất một module tùy biến để đáp ứng quy tắc riêng. Nhóm dự án chưa có bằng chứng cho các trường hợp ủy quyền, phê duyệt thay thế và người dùng có nhiều vai trò.

Hãy viết một PoC charter ngắn gồm:

1. Câu hỏi quyết định, ba giả thuyết và phạm vi thử.
2. Tối thiểu năm test case, trong đó có hai trường hợp **phải bị từ chối**.
3. Điều kiện bắt buộc về quyền và dấu vết; tiêu chí ưu tiên về thời gian, công sức cấu hình và khả năng bảo trì.
4. Cách so sánh X/Y công bằng, dữ liệu/tài khoản thử, người xác nhận và bằng chứng phải lưu.
5. Điều kiện khiến một giải pháp bị loại hoặc phải thử lại; hạng mục cần bàn giao sang SIT/UAT.

**Gợi ý tự đối chiếu:** Một đáp án tốt nên bao gồm tạo đơn rồi tự duyệt (phải chặn), truy cập đơn ngoài pháp nhân hoặc hạn mức (phải chặn khi không đủ quyền), ủy quyền có thời hạn được cấp đúng quy trình, xử lý người có nhiều vai trò, ghi audit trail cho phê duyệt và từ chối. Hãy định nghĩa rõ đầu vào, kết quả mong đợi và thẩm quyền chấp thuận ngoại lệ. Không thể xem hệ thống “đạt phân tách nhiệm vụ” chỉ vì đã cấu hình hai bước duyệt trên giao diện.

## 17. Ghi nhớ

Một PoC tốt trong lựa chọn ERP là **phép thử một giả thuyết có rủi ro cao với tiêu chí đo được và bằng chứng tái hiện được**. Kết quả PoC giúp đưa ra lựa chọn có căn cứ, đồng thời phơi bày những điều kiện còn phải kiểm chứng trong triển khai thật. Giá trị của nó nằm ở việc làm rõ phương án nào khả thi, giới hạn nào còn tồn tại, ai chấp thuận rủi ro và bài kiểm tra nào phải được tiếp nối trong thiết kế, tích hợp, phân quyền, chuyển đổi dữ liệu, SIT, UAT và vận hành.
