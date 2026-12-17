# Phạm vi cấu hình, tùy chỉnh, báo cáo và tích hợp được cam kết trong dự án ERP

## 1. Vì sao phải chốt phạm vi đối tác ở mức đầu ra kiểm chứng được?

Trong triển khai **ERP_IMPLEMENTATION**, doanh nghiệp và đối tác triển khai thường thống nhất mục tiêu tổng quát như “đưa ERP vào sử dụng cho mua hàng, kho, bán hàng và kế toán”. Tuy nhiên, mô tả đó chưa nói rõ **đối tác phải bàn giao những gì**, mức đáp ứng nào được coi là đạt, phần nào nằm trong chi phí đã thỏa thuận và phần nào phát sinh khi thay đổi yêu cầu.

Phạm vi đối tác (Partner Scope of Work, thường viết là **SOW**) phải được làm rõ từ lựa chọn giải pháp, khảo sát chênh lệch (fit-gap), thiết kế và cấu hình đến tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, nghiệm thu, cutover/go-live và hỗ trợ vận hành. Nếu mô tả chỉ dừng ở tên module hoặc số lượng màn hình, những tranh chấp sau đây rất dễ xảy ra:

- Doanh nghiệp nghĩ “đã mua module kế toán” đồng nghĩa mọi quy tắc phân bổ, đối soát và mẫu báo cáo quản trị đều được triển khai.
- Đối tác nói một yêu cầu phải phát triển phần mềm riêng, trong khi báo giá ban đầu ghi “hệ thống đáp ứng”.
- Tài liệu ghi “tích hợp với hệ thống bán hàng” nhưng không xác định chiều đồng bộ, tập dữ liệu, cách xử lý lỗi hoặc bên chịu trách nhiệm sửa API.
- Hai bên đều tin rằng người kia sẽ chuẩn bị dữ liệu nguồn, tài khoản dịch vụ, môi trường kiểm thử hoặc kịch bản kiểm thử.
- Dự án hoàn thành cấu hình trên màn hình nhưng chưa chứng minh được giao dịch chạy xuyên suốt từ nghiệp vụ đến báo cáo, sổ kế toán và đối soát.

**Nguyên tắc:** Cam kết có giá trị quản lý khi được chuyển thành **hạng mục có mã định danh, phạm vi bao gồm/không bao gồm, đầu ra, điều kiện phụ thuộc, chủ sở hữu, mốc bàn giao, tiêu chí nghiệm thu và cơ chế xử lý thay đổi**.

## 2. Phân biệt bốn nhóm công việc và ranh giới cam kết

| Nhóm | Bản chất công việc | Ví dụ trong ERP | Câu hỏi cần chốt trong SOW |
| --- | --- | --- | --- |
| **Cấu hình (Configuration)** | Thiết lập cách hệ thống chuẩn vận hành bằng tham số, danh mục, quy tắc và quyền sẵn có | Công ty, kho, sơ đồ tài khoản, loại chứng từ, luồng phê duyệt, vai trò | Những quy tắc, tổ chức, môi trường và ngoại lệ nào phải thiết lập, kiểm tra và bàn giao? |
| **Tùy chỉnh/phần mở rộng (Customization/Extension)** | Thay đổi hoặc thêm hành vi mà sản phẩm chuẩn chưa đáp ứng đầy đủ | Quy tắc tính chiết khấu đặc thù, giao diện nghiệp vụ riêng, logic phê duyệt bổ sung | Chức năng nào được xây mới, mức độ can thiệp, cách kiểm thử và ai bảo trì sau nâng cấp? |
| **Báo cáo (Reporting/Analytics)** | Trích xuất, tổng hợp và trình bày dữ liệu phục vụ vận hành, kiểm soát, quản trị | Báo cáo tuổi nợ, tồn kho, doanh số, đối soát bút toán, dashboard | Có bao nhiêu báo cáo; nguồn/công thức/dimension, định dạng, phân quyền và ngưỡng kiểm chứng là gì? |
| **Tích hợp (Integration)** | Trao đổi dữ liệu hoặc sự kiện giữa ERP và hệ thống khác | Đồng bộ đơn hàng, trạng thái kho, ngân hàng, hóa đơn điện tử, HR | Hệ thống nào, chiều nào, dữ liệu gì, tần suất, xác thực, xử lý lỗi, đối soát và trách nhiệm hai đầu? |

Một yêu cầu có thể liên quan nhiều nhóm. Ví dụ “phân quyền phê duyệt đơn mua theo hạn mức và gửi thông báo cho ứng dụng khác” có thể gồm **cấu hình** vai trò, **tùy chỉnh** quy tắc ngoại lệ và **tích hợp** thông báo. Không đếm toàn bộ yêu cầu là một dòng “đã cấu hình” rồi bỏ qua phần còn lại.

Đồng thời, không phải mọi tính năng được nhắc tới trong RFP, hồ sơ chào thầu hoặc bản demo đều tự động thuộc **cam kết triển khai**. Cần phân biệt:

1. **Khả năng sản phẩm có thể hỗ trợ:** Điều nhà cung cấp trình diễn hoặc công bố.
2. **Phạm vi triển khai được hai bên phê duyệt:** Điều đối tác có nghĩa vụ thực hiện trong giai đoạn và hợp đồng/SOW cụ thể.
3. **Điều kiện nghiệm thu:** Điều phải được chứng minh đạt trong phạm vi đã phê duyệt.
4. **Backlog hoặc tùy chọn bổ sung:** Điều mới ở mức đề xuất, chưa có cam kết triển khai hoặc chưa được duyệt ngân sách.

## 3. Nền tảng lập SOW: phạm vi, tiêu chuẩn và tài liệu có hiệu lực

Một SOW hữu ích nên có những thành phần sau:

| Thành phần | Điều cần xác định |
| --- | --- |
| Mục tiêu và ranh giới dự án | Công ty/pháp nhân, địa điểm, đơn vị nghiệp vụ, quy trình, module, nhóm người dùng, mốc go-live |
| Đầu vào được chấp thuận | Danh mục yêu cầu có mã, kịch bản fit-gap, thiết kế giải pháp, giả định và loại trừ |
| Danh mục bàn giao | Cấu hình, phần mở rộng, báo cáo, interface, tài liệu, hướng dẫn, mã nguồn hoặc cấu phần triển khai theo thỏa thuận |
| Vai trò và phụ thuộc | Đối tác cung cấp gì; doanh nghiệp và bên thứ ba phải bàn giao gì, khi nào |
| Tiêu chí nghiệm thu | Kết quả nghiệp vụ và kỹ thuật cần đạt, bằng chứng, người xác nhận, điều kiện xử lý khi không đạt |
| Kế hoạch, chi phí và điều kiện thương mại | Mốc, đơn vị khối lượng, phương pháp tính phí, giả định ước lượng, hạng mục ngoài phạm vi |
| Quản trị thay đổi | Cách đánh giá tác động và phê duyệt change request trước khi thực hiện |
| Hỗ trợ và bàn giao | Hướng dẫn vận hành, quyền truy cập, giám sát, đào tạo, xử lý lỗi, thời hạn bảo hành/hypercare |

**Thứ tự ưu tiên tài liệu khi có mâu thuẫn** cần được quy định rõ trong bộ hợp đồng/thỏa thuận dự án. Ví dụ biên bản fit-gap ký sau báo giá có thay đổi phạm vi hay không phải được làm rõ theo cơ chế kiểm soát thay đổi; không thể tự suy ra chỉ vì tài liệu mới có ngày muộn hơn.

**Mốc đóng băng phạm vi (scope baseline)** là phiên bản yêu cầu và danh mục bàn giao được phê duyệt, có mã phiên bản, ngày hiệu lực và danh sách người ký. Baseline dùng để so sánh mọi đề xuất thêm, bớt, thay đổi thiết kế hoặc trì hoãn. Khi phát sinh thông tin mới trong khảo sát, đối tác và doanh nghiệp phải ghi nhận khoảng trống hoặc thay đổi thay vì âm thầm sửa mô tả công việc ban đầu.

## 4. Cấu hình: chốt phạm vi đến quy tắc và tổ chức

### 4.1. Những mục nên ghi rõ

Không chỉ viết “cấu hình module mua hàng và tài chính”. SOW nên xác định:

- **Cơ cấu tổ chức:** Các pháp nhân, đơn vị kinh doanh, địa điểm, kho, kênh, trung tâm chi phí và phạm vi dữ liệu mà hệ thống phải hỗ trợ trong giai đoạn này.
- **Dữ liệu nền và danh mục:** Nhóm hàng, đơn vị tính, mã thuế, mã khách hàng/nhà cung cấp, nhóm tài khoản, loại chứng từ, bộ mã và trách nhiệm quản trị.
- **Quy trình giao dịch:** Các bước bắt buộc, điểm phê duyệt, quy tắc kiểm tra dữ liệu, trạng thái chứng từ và ngoại lệ.
- **Hạch toán và kiểm soát:** Cách xác định tài khoản, kỳ kế toán, điều kiện khóa/mở kỳ, đối chiếu và cơ chế kiểm soát theo chính sách đã duyệt.
- **Phân quyền:** Nhóm vai trò, tổ hợp quyền, nguyên tắc phân tách nhiệm vụ, trường hợp truy cập ngoại lệ và cách kiểm thử quyền.
- **Môi trường:** Tham số nào cấu hình ở phát triển, SIT, UAT, sản xuất; cơ chế chuyển cấu hình và chứng cứ phiên bản.
- **Tài liệu bàn giao:** Configuration workbook, danh sách tham số và giá trị đã phê duyệt, hướng dẫn thay đổi, bản ghi quyết định thiết kế.

Một ví dụ yêu cầu kiểm chứng:

> **CFG-07 — Luồng duyệt yêu cầu mua hàng:** Với đơn vị A và B, đề nghị mua hàng vượt ngưỡng được phê duyệt trong ma trận ủy quyền phải chuyển đến đúng cấp duyệt. Người lập không thể tự duyệt trong trường hợp chính sách yêu cầu phân tách nhiệm vụ. Đầu ra gồm tài liệu cấu hình, ma trận quyền, kết quả thử các ngưỡng và trường hợp ngoại lệ, xác nhận của chủ quy trình.

Cách ghi “cấu hình quy trình mua hàng theo yêu cầu khách hàng” quá rộng: không nói rõ ngưỡng nào, quy tắc nào, quy trình nào, bao nhiêu pháp nhân và kết quả cần thử.

### 4.2. Đâu là cấu hình; khi nào phải xử lý fit-gap?

Cấu hình nghĩa là sử dụng cơ chế được sản phẩm hỗ trợ. Nếu phát hiện quy tắc nghiệp vụ **vượt giới hạn khả năng cấu hình**, nhóm dự án phải lập fit-gap:

1. Mô tả nhu cầu nghiệp vụ và mức bắt buộc.
2. Ghi rõ chức năng chuẩn/cấu hình đáp ứng được phần nào.
3. Đánh giá phương án thay đổi quy trình, cấu hình thay thế, phần mở rộng hoặc tích hợp.
4. Phân tích chi phí, thời gian, rủi ro, tác động nâng cấp.
5. Quyết định có điều chỉnh phạm vi và ngân sách hay không theo thẩm quyền.

Không nên chấp nhận cách diễn giải “cấu hình không giới hạn” hoặc “đã mua module thì mọi quy tắc đều có”. Nếu nhu cầu nằm trong cam kết đã duyệt, phương án thực hiện phải tiếp tục được làm rõ và xử lý theo thỏa thuận; nếu là nhu cầu mới, cần quy trình thay đổi.

## 5. Tùy chỉnh/phần mở rộng: xác định đủ đặc tả và trách nhiệm vòng đời

### 5.1. Nội dung cam kết của từng hạng mục

Mỗi tùy chỉnh nên có một mã và hồ sơ tối thiểu:

| Trường | Nội dung yêu cầu |
| --- | --- |
| Mục đích nghiệp vụ | Vấn đề nào không giải quyết được bằng cấu hình/chuẩn; ai sử dụng và khi nào |
| Luồng sử dụng | Điểm bắt đầu, đầu vào, xử lý, đầu ra, trường hợp lỗi và ngoại lệ |
| Quy tắc tính toán/xử lý | Công thức, độ chính xác, điều kiện, các ưu tiên hoặc cách làm tròn được phê duyệt |
| Giới hạn kỹ thuật | Công nghệ, phiên bản ERP, cách mở rộng hỗ trợ nâng cấp, tương thích bảo mật và phân quyền |
| Đầu ra phải giao | Mã triển khai, thiết kế, tài liệu, unit test, bộ cấu hình đi kèm, hướng dẫn cài đặt và vận hành theo thỏa thuận |
| Tiêu chí kiểm thử | Trường hợp điển hình, biên, thiếu dữ liệu, phân quyền sai, tải nghiệp vụ và hồi quy |
| Trách nhiệm sau bàn giao | Khắc phục lỗi, cập nhật khi nâng cấp, phạm vi bảo hành/hỗ trợ, trách nhiệm với mã hoặc thành phần bên thứ ba |

Ví dụ:

> **CUS-02 — Quy tắc chiết khấu theo thỏa thuận đại lý:** Khi ghi đơn bán hàng thuộc các chương trình đã duyệt, ERP phải tính chiết khấu theo thứ tự ưu tiên chương trình, ngày hiệu lực, nhóm khách hàng và sản phẩm; không áp dụng đồng thời hai ưu đãi bị cấm cộng dồn. Bộ kiểm thử gồm giao dịch bình thường, chồng lấn chương trình, đổi thời gian và giao dịch hoàn trả; Kinh doanh và Kế toán cùng ký kết quả.

“Tạo chức năng chiết khấu linh hoạt” chưa đủ để báo giá hoặc nghiệm thu. Cần thống nhất **định nghĩa dữ liệu, công thức và các ca kiểm thử**, kể cả cách xử lý khi thông tin không hợp lệ.

### 5.2. Những câu hỏi vòng đời không được bỏ qua

- Có tác động đến **nâng cấp ERP** hoặc giao diện chuẩn không? Ai chịu việc tương thích khi thay phiên bản?
- Mã nguồn/bộ cài/tài liệu thuộc phạm vi bàn giao nào, quyền sử dụng và quyền sửa đổi được quy định ra sao theo thỏa thuận?
- Có phụ thuộc dịch vụ bên thứ ba, plugin, thư viện hoặc gói bản quyền ngoài báo giá không?
- Ai triển khai lên môi trường sản xuất, ai có quyền thay đổi và cách rollback nếu bản phát hành lỗi?
- Ai chịu trách nhiệm theo dõi lỗi phát sinh trong hypercare và bàn giao xử lý cho đội vận hành?

Không phải mọi tùy chỉnh đều xấu; rủi ro nằm ở **mô tả mơ hồ, thiết kế thiếu kiểm chứng và chi phí vận hành/nâng cấp chưa được tính**. Một phần mở rộng nhỏ nhưng chạm dữ liệu tài chính trọng yếu có thể cần kiểm thử và kiểm soát chặt hơn một giao diện lớn mang tính trình bày.

## 6. Báo cáo: xác định đầu ra, logic và nguồn dữ liệu

### 6.1. Cam kết theo từng báo cáo, không theo số lượng chung

SOW viết “cung cấp 20 báo cáo” có thể dẫn tới tranh cãi nếu chưa biết đó là 20 báo cáo chuẩn có sẵn, 20 mẫu chỉnh sửa, hay 20 bản phát triển mới với logic phức tạp.

Mỗi báo cáo cần xác định:

| Thành phần | Câu hỏi kiểm tra |
| --- | --- |
| Mã, tên, người sử dụng | Ai sử dụng và ra quyết định gì từ báo cáo? |
| Nguồn dữ liệu | Đọc dữ liệu từ ERP, kho dữ liệu hay hệ thống ngoài? Nguồn nào là chuẩn đối soát? |
| Chỉ tiêu và công thức | Các chỉ tiêu được tính, nguyên tắc kỳ, tỷ giá, quy đổi, phân bổ, tổng và chi tiết |
| Bộ lọc và chiều phân tích | Pháp nhân, đơn vị, kho, khách hàng, nhóm hàng, kỳ, trạng thái giao dịch |
| Định dạng và cách phát hành | Màn hình, bảng, biểu đồ, xuất Excel/PDF/CSV, lịch gửi, quyền truy cập |
| Độ trễ dữ liệu | Dữ liệu tức thời hay cập nhật theo đợt? Tại thời điểm nào số liệu được coi là đã chốt? |
| Điều kiện nghiệm thu | Dữ liệu mẫu, công thức và nguồn đối chiếu; ngưỡng sai lệch, tốc độ xử lý khi tải được mô tả |

Ví dụ:

> **RPT-05 — Tuổi nợ phải thu:** Phân nhóm khoản phải thu theo ngày đến hạn so với ngày chốt báo cáo; lọc theo pháp nhân và khách hàng; tổng công nợ phải đối chiếu được với dữ liệu công nợ đã phê duyệt tại cùng thời điểm. Phải ghi rõ cách xử lý bút toán điều chỉnh, trả trước, ghi có và các đồng tiền; đầu ra gồm định nghĩa chỉ tiêu, báo cáo, dữ liệu kiểm thử và biên bản đối chiếu của Kế toán.

Điều kiện “báo cáo phải đúng” quá chủ quan. Một báo cáo đạt khi số liệu được xác minh theo **quy tắc tính đã thống nhất**, phạm vi dữ liệu và thời điểm đối soát phù hợp.

### 6.2. Phân loại báo cáo để tránh ước lượng sai

Nên phân nhóm:

- **Báo cáo chuẩn sử dụng nguyên trạng:** Chỉ cần thiết lập quyền và hướng dẫn sử dụng, trừ khi SOW quy định khác.
- **Báo cáo chuẩn cần cấu hình/đổi mẫu:** Cần nêu các cột, bộ lọc, bố cục và cách thay đổi.
- **Báo cáo phát triển mới:** Cần thiết kế dữ liệu, công thức, giao diện, kiểm thử và bàn giao.
- **Dashboard/analytics nâng cao:** Có thể cần mô hình dữ liệu, cấp quyền, tần suất đồng bộ và công cụ phân tích ngoài ERP.

Đặc biệt, **báo cáo phục vụ nghiệm thu và đối soát dữ liệu** nên được coi là đầu ra điều kiện go-live nếu kế hoạch phụ thuộc vào nó. Không tự xếp báo cáo đối soát vào backlog “sau này” chỉ vì báo cáo này không phải giao diện thường xuyên sử dụng.

## 7. Tích hợp: mô tả đủ hai đầu và điều kiện vận hành

### 7.1. Thẻ cam kết cho một interface

Mỗi kết nối nên có **mã interface riêng** và ít nhất các trường sau:

| Trường | Ý nghĩa |
| --- | --- |
| Hệ thống nguồn/đích | Nêu rõ sản phẩm, môi trường, owner kỹ thuật và owner dữ liệu |
| Chiều dữ liệu | Một chiều hay hai chiều; ai là nguồn dữ liệu chính cho từng đối tượng |
| Đối tượng và mapping | Đơn hàng, khách hàng, mã hàng, tồn kho, hóa đơn; trường bắt buộc, mã định danh, cách biến đổi |
| Cơ chế truyền | API, sự kiện, file batch hoặc cách khác; giao thức, format và phiên bản hợp đồng dữ liệu |
| Nhịp và khối lượng | Đồng bộ thời gian thực hay theo đợt; lịch chạy, số bản ghi, trường hợp tăng tải |
| Bảo mật | Xác thực, phân quyền tài khoản dịch vụ, quản lý khóa/bí mật, mã hóa và log phù hợp |
| Xử lý lỗi | Timeout, retry, chống tạo bản ghi trùng, hàng đợi lỗi, thông báo, cách phát lại và kiểm soát mất dữ liệu |
| Đối soát | Số bản ghi gửi/nhận/thành công/thất bại, quy tắc đối chiếu, người nhận cảnh báo |
| Điều kiện bàn giao | Bộ ca SIT/UAT, tài liệu mapping, API specification, runbook, giám sát và phương án phục hồi |

Ví dụ:

> **INT-03 — Đơn hàng từ kênh bán hàng sang ERP:** Kênh bán hàng gửi đơn mới, cập nhật hoặc hủy theo các trạng thái được duyệt. ERP sử dụng mã giao dịch duy nhất để chống tạo trùng khi nhận lại sau timeout; phải ghi và thông báo bản ghi thất bại để có thể xử lý lại. Hai bên thống nhất trường dữ liệu, ngưỡng đồng bộ, trường hợp hủy một phần và bảng đối soát theo ca vận hành.

Các mệnh đề “kết nối API thành công” hoặc “ERP tích hợp được” **không đủ để chứng minh** luồng kinh doanh hoạt động chính xác, nhất là với lỗi retry, đồng bộ hai chiều hoặc giao dịch tài chính.

### 7.2. Phân chia trách nhiệm hai phía

Không thể mặc định đội triển khai ERP kiểm soát mọi hệ thống ngoài. SOW phải chỉ rõ:

- Ai cung cấp **tài liệu API, tài khoản thử, mạng/kết nối và môi trường** của hệ thống hiện hữu?
- Ai thay đổi **API phía nguồn**, ai xây bộ chuyển đổi dữ liệu (adapter/middleware), ai viết logic tiếp nhận trên ERP?
- Ai giải thích ý nghĩa trường dữ liệu và quy tắc mapping; ai ký xác nhận dữ liệu đúng?
- Ai chủ trì **SIT end-to-end**, ai điều tra lỗi ở từng đầu, ai có quyền kết luận lỗi là do hệ thống nguồn hay đích?
- Ai vận hành **giám sát và xử lý sự cố** sau go-live? Mức hỗ trợ, cách chuyển ca và đường liên lạc được xác định thế nào?
- Có **phí của bên thứ ba**, giới hạn API, giới hạn số lượng giao dịch hoặc giấy phép bổ sung cần tính không?

Nên lập một **ma trận trách nhiệm theo interface**. Nếu đầu nguồn do một nhà cung cấp thứ ba vận hành, doanh nghiệp cần chủ động bảo đảm họ tham gia lịch tích hợp; đối tác ERP không thể cam kết một việc hoàn toàn phụ thuộc đầu khác mà không có điều kiện tiên quyết rõ.

## 8. Ma trận phạm vi cam kết: nối yêu cầu với đầu ra và bằng chứng

Danh mục SOW có thể được tổ chức theo cấu trúc:

**ID yêu cầu nghiệp vụ → ID hạng mục SOW → loại công việc → mô tả đầu ra → ranh giới → người thực hiện → điều kiện đầu vào → mốc → tiêu chí nghiệm thu → bằng chứng.**

Bảng ví dụ rút gọn:

| ID SOW | Nhóm | Cam kết minh họa | Điều kiện phụ thuộc | Bằng chứng hoàn tất |
| --- | --- | --- | --- | --- |
| CFG-07 | Cấu hình | Thiết lập ma trận phê duyệt yêu cầu mua hàng cho hai đơn vị theo quy tắc được duyệt | Doanh nghiệp ký ma trận hạn mức và danh sách vai trò | Workbook cấu hình, ca kiểm thử quyền hợp lệ/không hợp lệ, ký xác nhận |
| CUS-02 | Tùy chỉnh | Tính chiết khấu đại lý theo quy tắc đã duyệt | Kinh doanh chốt quy tắc và dữ liệu mẫu | Thiết kế, chương trình, unit test, SIT/UAT về giá, biên bản nghiệm thu |
| RPT-05 | Báo cáo | Báo cáo tuổi nợ có chi tiết khách hàng, kỳ, khoản phải thu | Kế toán thống nhất định nghĩa tuổi nợ và nguồn đối chiếu | Báo cáo và bảng đối soát số liệu có chữ ký |
| INT-03 | Tích hợp | Đồng bộ đơn hàng, cập nhật trạng thái và xử lý retry | Hệ thống bán hàng cung cấp API, tài khoản và môi trường SIT | Mapping, log SIT, thử timeout/retry/chống trùng, runbook |

**SOW có thể đính kèm phụ lục đặc tả chi tiết** thay vì đưa toàn bộ trường dữ liệu và hàng trăm ca kiểm thử vào thân hợp đồng. Điều quan trọng là phụ lục có phiên bản được phê duyệt, tham chiếu chính xác, tiêu chí đánh giá và cơ chế thay đổi rõ ràng. Đừng sử dụng một file Excel chưa kiểm soát phiên bản làm căn cứ tranh luận phạm vi.

### Ranh giới bao gồm và loại trừ

Với mỗi nhóm công việc, cần ghi cả phần **bao gồm** và **ngoài phạm vi**.

Ví dụ đối với INT-03: “Đối tác ERP chịu trách nhiệm bộ nhận đơn, mapping và giám sát giao dịch trên phía ERP; hệ thống bán hàng hiện hữu do bên thứ ba chịu trách nhiệm sửa API và cấp quyền; việc xây lại toàn bộ ứng dụng bán hàng không nằm trong phạm vi.” Câu này vẫn cần bổ sung chi tiết interface, đầu ra và điều kiện phối hợp, nhưng đã giúp phân biệt trách nhiệm.

**Loại trừ không có nghĩa bỏ qua phụ thuộc.** Một hạng mục ngoài phạm vi vẫn phải có owner phía doanh nghiệp hoặc nhà cung cấp khác nếu nó là điều kiện để đối tác hoàn thành việc đã cam kết.

## 9. Vai trò, RACI và cơ chế phê duyệt

Một hạng mục có thể cần nhiều người thực hiện nhưng phải rõ **ai chịu trách nhiệm hoàn thành** và **ai chấp nhận kết quả**. RACI là cách thể hiện:

- **R – Responsible:** Người trực tiếp thực hiện.
- **A – Accountable:** Người chịu trách nhiệm cuối cùng cho kết quả/quyết định, nên rõ một đầu mối cho mỗi hoạt động.
- **C – Consulted:** Bên được tham vấn trước khi quyết định hoặc triển khai.
- **I – Informed:** Bên được thông báo.

Ví dụ ma trận **minh họa**, cần điều chỉnh theo tổ chức và hợp đồng thực tế:

| Hoạt động | Đối tác ERP | Process owner | IT nội bộ | PM/PMO |
| --- | --- | --- | --- | --- |
| Soạn và đề xuất thiết kế cấu hình | **R** | **A** (phê duyệt phù hợp nghiệp vụ) | C | I |
| Chốt tiêu chí nghiệp vụ cho báo cáo | C | **A/R** | C | I |
| Phát triển và kiểm thử đơn vị phần mở rộng trong phạm vi SOW | **A/R** | C | C | I |
| Cấp tài khoản/mạng của hệ thống nội bộ | C | I | **A/R** | I |
| Chạy SIT liên phòng ban | **R** (phía ERP) | C | **R** (hệ thống liên quan) | **A** (điều phối kế hoạch SIT) |
| Chấp nhận nghiệp vụ trong UAT | C | **A/R** | C | I |
| Phê duyệt thay đổi phạm vi/chi phí vượt ủy quyền | C | C | C | **R** trình cấp có thẩm quyền phê duyệt |

Ma trận này phân bổ **trách nhiệm hoạt động**, không tự thay thế điều khoản hợp đồng hay quyền quyết định của sponsor. Nếu cùng một dòng có nhiều đầu mối, cần chỉ rõ người chịu trách nhiệm cuối cùng và chủ thể nghiệm thu từng đầu ra.

Ngoài ma trận, thống nhất đường leo thang cho các điểm nghẽn: tài liệu đầu vào quá hạn, tranh chấp “đã bao gồm hay chưa”, lỗi nghiêm trọng, thiếu nhân lực vendor hoặc thay đổi ảnh hưởng đường găng. Mỗi quyết định quan trọng phải có biên bản, người phê duyệt và hiệu lực đối với baseline.

## 10. Từ “đã làm” đến “được nghiệm thu”: định nghĩa hoàn thành

Đầu ra có thể được kiểm tra ở nhiều tầng, tránh nhầm “có màn hình” với “nghiệp vụ chạy đúng”:

| Mốc kiểm tra | Mục tiêu và bằng chứng |
| --- | --- |
| Thiết kế được phê duyệt | Tài liệu solution design, quy tắc, dữ liệu, interface và thay đổi so với baseline được chốt |
| Xây dựng/cấu hình hoàn tất | Bản cấu hình hoặc phiên bản phát hành rõ ràng, kết quả kiểm thử đơn vị, danh sách lỗi biết trước |
| **SIT** | Hệ thống và luồng tích hợp hoạt động đúng, bao gồm lỗi và kịch bản xử lý lại |
| **UAT** | Người dùng nghiệp vụ xác nhận kịch bản và tiêu chí chấp nhận, có bằng chứng và tình trạng lỗi |
| Chuẩn bị go-live/cutover | Cấu hình, mã phát hành, báo cáo và interface ở đúng môi trường; runbook, bảo mật, rollback/khôi phục được phê duyệt |
| Bàn giao/hypercare | Tài liệu vận hành, quản lý tài khoản, danh sách lỗi còn mở, đầu mối hỗ trợ, phương án xử lý sự cố được tiếp nhận |

**Definition of Done** (DoD) cho từng loại nên bao gồm:

1. Đầu ra đã được bàn giao theo đúng phiên bản và phạm vi.
2. Các bài kiểm thử, dữ liệu thử và kết quả có thể truy vết về yêu cầu.
3. Các lỗi chặn nghiệm thu đã được khắc phục và kiểm thử lại; ngoại lệ còn mở được phê duyệt theo thẩm quyền.
4. Đầy đủ tài liệu thiết kế, cấu hình, vận hành, phân quyền và quy trình hỗ trợ cần thiết cho loại hạng mục.
5. Người có thẩm quyền chấp nhận kết quả theo tiêu chí đã thống nhất, ghi ngày và căn cứ.

Không nên dùng điều kiện “hai bên đồng ý đã hoàn tất” mà thiếu cách xác định đạt. Ngược lại, cũng không nên thêm tiêu chí mới lúc nghiệm thu mà chưa đi qua kiểm soát thay đổi.

### Tiêu chí chất lượng phi chức năng

Ngoài chức năng, mỗi hạng mục liên quan cần có các yêu cầu về an toàn và khả năng vận hành, ví dụ:

- **Phân quyền:** Tài khoản không có quyền không truy cập hoặc sửa dữ liệu bị giới hạn; log phản ánh thao tác được quy định.
- **Hiệu năng:** Thời gian đáp ứng hoặc thời gian chạy batch dưới **khối lượng và môi trường kiểm thử được định nghĩa**; tránh chỉ ghi “nhanh”.
- **Tính toàn vẹn:** Bản ghi bị retry không tạo giao dịch trùng; bản ghi lỗi được nhận diện và xử lý lại có kiểm soát.
- **Giám sát:** Có cảnh báo khi đồng bộ thất bại hoặc báo cáo dữ liệu chưa cập nhật; có owner trực nhận và quy trình điều tra.
- **Khôi phục:** Có bản hướng dẫn sao lưu/khôi phục hoặc kế hoạch phục hồi phù hợp phạm vi vận hành và đã diễn tập theo tiêu chí được duyệt.

Ngưỡng định lượng phải được **thương lượng và ghi trong baseline**, không tự xem những con số minh họa là mức chuẩn chung cho tất cả dự án.

## 11. Điều kiện đầu vào, giới hạn khối lượng và tác động thương mại

Phạm vi khó quản lý nếu không biết **đơn vị đo khối lượng**. Mỗi nhóm nên nêu rõ cách ước lượng:

| Nhóm | Đơn vị khối lượng có thể dùng | Tránh mô tả mơ hồ |
| --- | --- | --- |
| Cấu hình | Số pháp nhân/kho, nhóm quy trình, ma trận vai trò, luồng phê duyệt, biến thể đã xác nhận | “Cấu hình toàn bộ quy trình” |
| Tùy chỉnh | Danh sách chức năng có ID, độ phức tạp và bộ quy tắc được xác nhận | “Tùy chỉnh không giới hạn” |
| Báo cáo | Danh mục báo cáo theo độ phức tạp, số mẫu, chiều dữ liệu, nguồn và công thức | “Cung cấp đủ báo cáo cho quản lý” |
| Tích hợp | Số interface và hướng dữ liệu, hệ thống tham gia, mapping, sự kiện, cơ chế lỗi và lượt kiểm thử | “Tích hợp tất cả hệ thống liên quan” |

Chi phí và mốc cam kết thường phụ thuộc các giả định: dữ liệu nguồn có sẵn, process owner phản hồi đúng hạn, yêu cầu được chốt theo lịch, đối tác bên thứ ba mở API, môi trường đủ điều kiện và có người tham gia UAT. Ghi rõ **giả định nào ảnh hưởng ước lượng**, cách xác minh và phương án khi sai; một giả định không thay thế nghĩa vụ đã cam kết của bên có trách nhiệm.

Đặc biệt cần xác định:

- Công việc nào theo **giá trọn gói**, **giá theo khối lượng** hoặc **thời gian và vật tư**; ngưỡng và phê duyệt phát sinh.
- Số vòng sửa thiết kế/báo cáo đã tính trong phạm vi và tiêu chí phân biệt **sửa lỗi** với **yêu cầu mới**.
- Giấy phép phần mềm, middleware, BI, công cụ ETL, chứng thư, kết nối và các khoản của bên thứ ba do ai thanh toán.
- Các buổi đào tạo, chuyển giao, hỗ trợ go-live, hypercare và bảo hành có thời hạn, khung giờ và phạm vi nào.
- Điều kiện thanh toán theo mốc nào; bằng chứng nghiệm thu cần có trước khi xác nhận hoàn thành mốc đó.

**Sửa một chức năng không đạt tiêu chí đã ký** về bản chất khác với **yêu cầu bổ sung tiêu chí mới**. Hai bên phải dựa vào baseline và tiêu chí đã phê duyệt để phân biệt, không chỉ dựa vào tên gọi “change request” do một bên đề xuất.

## 12. Xử lý thay đổi phạm vi có kiểm soát

Trong ERP, khảo sát chênh lệch hoặc UAT có thể làm lộ thêm yêu cầu. Cần dùng quy trình thay đổi thống nhất:

1. **Ghi nhận:** Người yêu cầu tạo CR có mã, mô tả thay đổi, lý do và tham chiếu yêu cầu/SOW hiện tại.
2. **Đối chiếu baseline:** Xác định đây là thiếu sót so với cam kết, làm rõ yêu cầu mơ hồ, sửa lỗi không đạt hay là phạm vi mới thật sự.
3. **Phân tích tác động:** Đối tác và nhóm dự án đánh giá chi phí, thời gian, bản quyền, bảo mật, dữ liệu, tích hợp, báo cáo, kiểm thử hồi quy và rủi ro go-live.
4. **Quyết định có thẩm quyền:** Phê duyệt, từ chối, hoãn hoặc yêu cầu bổ sung bằng chứng; người tham gia không có thẩm quyền không tự cam kết.
5. **Cập nhật đồng bộ:** Sửa baseline, phụ lục SOW, kế hoạch, RAID, test case, danh mục deliverable và điều kiện nghiệm thu khi CR được duyệt.
6. **Theo dõi và kiểm chứng:** Triển khai, kiểm thử, nghiệm thu theo phiên bản đã cập nhật.

Ví dụ nếu RPT-05 đã cam kết tuổi nợ theo pháp nhân và khách hàng, việc báo cáo tính sai ngày đến hạn là **lỗi cần sửa** theo tiêu chí. Yêu cầu thêm phân tích đa chiều theo nhân viên bán hàng với dữ liệu lịch sử từ hệ thống ngoài có thể là **phạm vi mới**, tùy đúng nội dung baseline. Cần phân tích phần phụ thuộc dữ liệu, không mặc định là “chỉ thêm một cột”.

Quy trình nên có cơ chế xử lý tình huống khẩn cấp nhưng vẫn yêu cầu **ghi nhận quyết định và cập nhật tài liệu**, tránh thực hiện thay đổi quan trọng bằng trao đổi miệng.

## 13. Tình huống minh họa: một SOW cho doanh nghiệp phân phối

### 13.1. Bối cảnh và phạm vi ví dụ

Một doanh nghiệp phân phối dự kiến go-live ERP cho **hai đơn vị kinh doanh**, vận hành quy trình mua hàng, kho, bán hàng và kế toán. Kênh thương mại điện tử tiếp tục hoạt động trên hệ thống riêng; doanh nghiệp cần đồng bộ đơn hàng vào ERP. Các trưởng bộ phận phải phê duyệt quy tắc mua hàng, báo cáo công nợ và cách tính chiết khấu.

Giả định ví dụ:

- G là **tuần go-live dự kiến**. G-8 nghĩa là tám tuần trước G; các mốc dùng để minh họa cách phân bổ công việc.
- ERP có công cụ cấu hình vai trò/phê duyệt chuẩn, nhưng chiết khấu đại lý cần phần mở rộng.
- Dữ liệu nghiệp vụ và quyền phê duyệt do doanh nghiệp sở hữu; đối tác ERP thực hiện thiết kế và xây dựng các đầu ra thuộc SOW.
- Đối tác hệ thống bán hàng chịu trách nhiệm mở API đầu nguồn theo kế hoạch đã được thống nhất.

### 13.2. Phụ lục phạm vi rút gọn

| ID | Hạng mục cam kết | Đầu ra và tiêu chí nghiệm thu | Owner thực hiện / đầu vào | Mốc ví dụ |
| --- | --- | --- | --- | --- |
| **CFG-07** | Cấu hình phê duyệt mua hàng cho 2 đơn vị | Ma trận cấu hình; kiểm thử trường hợp trong/ngưỡng/vượt ngưỡng và người lập không tự duyệt khi bị cấm | Đối tác ERP; doanh nghiệp ký ma trận vai trò và hạn mức | Thiết kế G-8, UAT G-4 |
| **CUS-02** | Phát triển quy tắc chiết khấu đại lý | Đặc tả đã duyệt; chức năng tính đúng các trường hợp ưu tiên, chồng chương trình, hoàn trả; kiểm thử hồi quy đạt | Đối tác ERP; Kinh doanh xác nhận công thức, Kế toán kiểm tra hạch toán | Thiết kế G-8, SIT G-5, UAT G-4 |
| **RPT-05** | Báo cáo tuổi nợ phải thu theo 2 đơn vị | Định nghĩa chỉ tiêu và bộ lọc; báo cáo đối chiếu được với dữ liệu chuẩn ở cùng ngày chốt; có biên bản ký | Đối tác ERP; Kế toán xác nhận công thức, dữ liệu mẫu và ngưỡng chênh lệch | SIT G-5, UAT G-3 |
| **INT-03** | Đồng bộ đơn hàng từ kênh bán hàng sang ERP | Mapping; xác thực; xử lý đơn mới/cập nhật/hủy; thử timeout, retry, chống trùng; log và đối soát | Đối tác ERP làm đầu nhận; bên bán hàng cung cấp API; IT nội bộ phối hợp mạng và tài khoản | API sẵn G-8, SIT G-5, UAT G-3 |

Các mốc và loại hạng mục ở đây là **dữ liệu giả định để học**, không phải định mức thời gian hoặc trách nhiệm mặc định cho mọi dự án.

### 13.3. Phân biệt phạm vi cam kết và thay đổi

Ba yêu cầu phát sinh trong quá trình UAT:

**Trường hợp A — Chiết khấu sai thứ tự ưu tiên đã ký.** CUS-02 phải áp dụng ưu tiên chương trình X trước Y, nhưng kết quả ngược lại. Đây là **không đáp ứng cam kết**, cần tạo defect, sửa và kiểm thử lại theo cơ chế chất lượng.

**Trường hợp B — Kinh doanh đề nghị thêm quy tắc chiết khấu theo nhóm sản phẩm mới không có trong đặc tả.** Đây là **ứng viên CR**. Phải đánh giá thêm dữ liệu, công thức, kiểm thử, chi phí và lịch, rồi mới thay đổi phạm vi được duyệt.

**Trường hợp C — API bán hàng không được cung cấp đúng mốc G-8.** INT-03 bị chặn bởi **dependency** ngoài đội ERP. PM ghi rõ nguyên nhân và owner đầu nguồn, phân tích tác động tới SIT G-5 và UAT G-3, kích hoạt cơ chế leo thang. Kết luận trách nhiệm hợp đồng và điều chỉnh lịch dựa vào điều khoản/biên bản được ký, không tự quy toàn bộ lỗi cho đối tác ERP hoặc doanh nghiệp.

### 13.4. Minh họa tiêu chí chấp nhận định lượng

Để tránh “hệ thống chạy ổn”, các bên có thể thống nhất trước một bộ kiểm thử cho **INT-03** như sau (chỉ là con số minh họa, phải thay bằng nhu cầu thực tế):

| Trường hợp | Dữ liệu đầu vào | Kỳ vọng được kiểm tra |
| --- | --- | --- |
| Giao dịch mới | 100 đơn thử có mã duy nhất | ERP nhận đúng 100 đơn hợp lệ, đối chiếu theo mã giao dịch |
| Retry sau timeout | Gửi lại 10 đơn đã nhận với cùng mã giao dịch | Số đơn nghiệp vụ trong ERP vẫn là 100; không tạo 10 đơn trùng |
| Lỗi thiếu trường bắt buộc | 5 bản ghi lỗi độc lập với 100 đơn hợp lệ | Có 5 bản ghi lỗi có lý do rõ, không ghi sai dữ liệu nghiệp vụ |
| Phục hồi lỗi | Sửa dữ liệu 5 bản ghi và phát lại có kiểm soát | Nhận đủ 5 đơn mới, không mất hoặc nhân đôi giao dịch; tổng số đơn sau cùng là 105 |

**Lưu ý:** Bộ thử cần được thiết kế sao cho 100 đơn hợp lệ, 10 lượt retry của các đơn đó và 5 đơn lỗi mới là các nhóm phân biệt rõ. Tiêu chí sau cùng là **105 giao dịch hợp lệ, không trùng**, với log đối soát và người xác nhận theo thỏa thuận. Không đánh giá tích hợp chỉ bằng trạng thái HTTP trả về; cần kiểm tra dữ liệu đã ghi và các trường hợp thất bại.

## 14. Quản trị tiến độ, nghiệm thu và bàn giao sau go-live

Phạm vi cam kết phải gắn với kế hoạch dự án và RAID để nhìn thấy những đầu ra nào đe dọa đường găng.

~~~mermaid
flowchart TD
    A["Yêu cầu nghiệp vụ có ID"] --> B["Fit-gap và phạm vi SOW có baseline"]
    B --> C["Cấu hình / tùy chỉnh / báo cáo / tích hợp"]
    C --> D["Đầu ra, tài liệu và kiểm thử đơn vị"]
    D --> E["SIT liên phòng ban"]
    E --> F["UAT và đối soát có xác nhận"]
    F --> G{"Đạt tiêu chí go-live?"}
    G -->|Có| H["Cutover và hypercare"]
    G -->|Chưa| I["Defect, RAID, xử lý và kiểm thử lại"]
    I --> E
    B --> J["Đề xuất thay đổi"]
    J --> K["Phân tích và phê duyệt CR"]
    K --> B
~~~

Nên duy trì một bảng theo dõi **deliverable tracker** của SOW gồm: ID, phiên bản tài liệu, owner, người nghiệm thu, ngày kế hoạch, ngày thực tế, trạng thái, lỗi còn mở, dependency và liên kết chứng cứ. Nhịp rà soát có thể hằng tuần trong triển khai và tăng tần suất gần cutover.

Trước go-live, đối chiếu tối thiểu:

1. Cấu hình trên môi trường sản xuất khớp phiên bản đã nghiệm thu, các vai trò không cấp quyền rộng ngoài thiết kế.
2. Tùy chỉnh đã qua SIT/UAT và hồi quy; có phương án triển khai, giám sát và rollback phù hợp.
3. Báo cáo phục vụ chốt số liệu và đối soát đã được người sở hữu dữ liệu kiểm tra; nguồn dữ liệu và kỳ báo cáo rõ.
4. Interface bắt buộc đã kiểm thử lỗi, retry, kiểm soát trùng và đối soát; có owner hỗ trợ hai đầu sau go-live.
5. Phần mềm, cấu hình, thông tin vận hành, tài liệu kỹ thuật, mã hoặc gói phát hành thuộc phạm vi cam kết đã được bàn giao theo thỏa thuận.
6. Các tồn đọng được phân loại mức độ, có quyết định xử lý và người tiếp nhận. Các mục có thể chặn vận hành phải được giải quyết hoặc xử lý theo cơ chế go/no-go đã phê duyệt.

Trong hypercare, lỗi phát sinh cần liên kết tới deliverable liên quan và tiêu chí nghiệm thu đã được ký. Khi bàn giao sang vận hành, cần rõ ai sở hữu yêu cầu sửa lỗi, hỗ trợ cấp hai, cấu hình bổ sung và nâng cấp tương lai. **Nghiệm thu một lần không thay cho trách nhiệm hỗ trợ đã cam kết**; phạm vi, thời gian và mức hỗ trợ phải được ghi riêng.

## 15. Các tín hiệu cảnh báo khi đọc SOW

| Cụm từ hoặc tình huống | Vì sao chưa đủ rõ | Cách yêu cầu làm rõ |
| --- | --- | --- |
| “Đáp ứng đầy đủ nghiệp vụ khách hàng” | Không có danh mục nghiệp vụ, biến thể hay tiêu chí đạt | Liên kết từng yêu cầu có ID với cách đáp ứng và test case |
| “Cấu hình theo best practice” | Không biết best practice nào, có phù hợp kiểm soát và luật áp dụng không | Ghi luồng thiết kế được chủ quy trình duyệt và ngoại lệ |
| “Tùy chỉnh theo yêu cầu phát sinh” | Không xác định khối lượng và cơ chế chi phí | Đưa vào danh sách phạm vi/CR với đặc tả, ước lượng và phê duyệt |
| “Cung cấp các báo cáo quản trị” | Không rõ số lượng, công thức, nguồn và mức chi tiết | Lập catalog báo cáo và tiêu chí đối soát |
| “Tích hợp API chuẩn” | Có API chưa chắc đã triển khai được quy trình thực | Xác định hệ thống hai đầu, mapping, retry, security, giám sát và test |
| “Khách hàng chịu trách nhiệm dữ liệu” | Chưa phân biệt làm sạch nguồn, mapping, tải lên, kiểm tra và ký xác nhận | RACI riêng cho từng bước migration/đối soát |
| “Bàn giao khi hệ thống chạy được” | Không rõ chức năng, chất lượng, bằng chứng và quyền chấp thuận | Thiết lập DoD, SIT/UAT, kiểm soát lỗi và sign-off |
| “Làm tiếp ở giai đoạn sau” | Có thể là lời hứa không ngân sách hoặc trái điều kiện go-live | Xác định là backlog đề xuất hay cam kết hợp đồng với mốc rõ |

## 16. Bài tập tự thực hành

**Tình huống:** Doanh nghiệp sản xuất đặt mục tiêu đưa ERP vào vận hành cho mua hàng, kho, kế toán. Đối tác gửi đề xuất ghi “cấu hình đầy đủ mua hàng, phát triển các báo cáo cần thiết và tích hợp dữ liệu kho”. Doanh nghiệp có quy tắc phê duyệt theo hạn mức, ba báo cáo bắt buộc, một hệ thống quét mã vạch giữ lại và một quy tắc phân bổ chi phí không có trong chức năng chuẩn.

**Nhiệm vụ học viên:**

1. Tách đề xuất thành tối thiểu **bốn hạng mục** được phân loại cấu hình, tùy chỉnh, báo cáo, tích hợp.
2. Với mỗi hạng mục, viết **một đầu ra và hai tiêu chí nghiệm thu** có thể kiểm chứng.
3. Nêu **hai phụ thuộc** phía doanh nghiệp/hệ thống bên thứ ba.
4. Phân biệt một yêu cầu sửa lỗi so với một yêu cầu mới phát sinh và nêu quy trình xử lý.
5. Lập điều kiện ký nghiệm thu cho báo cáo đối soát và tích hợp trong SIT/UAT.

### Gợi ý tự đối chiếu

| Nhóm | Đầu ra đề xuất | Tiêu chí nghiệm thu có thể kiểm chứng |
| --- | --- | --- |
| Cấu hình | CFG-01: Ma trận phê duyệt mua hàng theo hạn mức và đơn vị | Kiểm thử đúng cấp duyệt theo ngưỡng; tài khoản không đủ quyền không tự duyệt được |
| Tùy chỉnh | CUS-01: Quy tắc phân bổ chi phí theo đặc tả đã ký | Kết quả tính khớp bộ dữ liệu mẫu; tình huống giá trị thiếu/điều chỉnh được xử lý theo quy tắc |
| Báo cáo | RPT-01..03: Ba báo cáo có tên, chỉ tiêu, nguồn và thời điểm chốt | Từng chỉ tiêu đối soát đúng theo nguồn đã duyệt; quyền xem/xuất đúng vai trò |
| Tích hợp | INT-01: Trao đổi dữ liệu giao dịch với hệ thống quét mã vạch | Mapping đủ trường và đúng chiều; kiểm thử mất kết nối, retry và không nhân đôi giao dịch |

**Phụ thuộc ví dụ:** Doanh nghiệp phê duyệt quy tắc phân bổ trước thiết kế chi tiết; nhà cung cấp hệ thống mã vạch cấp tài liệu API và môi trường kiểm thử trước khi SIT. Nếu phân bổ sai công thức đã ký, cần sửa lỗi. Nếu yêu cầu thêm loại phân bổ mới chưa có trong đặc tả, cần đánh giá CR theo baseline.

Đáp án thực tế có thể khác nếu doanh nghiệp thay đổi phạm vi hoặc thiết kế được duyệt. Điều học viên cần thể hiện là **có mã hạng mục, ranh giới, owner, điều kiện và bằng chứng xác nhận**, tránh mô tả “đối tác sẽ làm đầy đủ”.

## 17. Checklist kiểm tra phụ lục phạm vi đối tác

- [ ] Danh mục công ty, đơn vị, module, quy trình và phiên bản sản phẩm trong phạm vi đã được xác nhận.
- [ ] Mỗi yêu cầu nghiệp vụ có liên kết đến ít nhất một phương án đáp ứng hoặc quyết định fit-gap rõ ràng.
- [ ] Cấu hình có danh sách quy tắc, biến thể, vai trò, tham số và đầu ra bàn giao.
- [ ] Tùy chỉnh có đặc tả được duyệt, giao diện/logic, trường hợp lỗi, kế hoạch kiểm thử và trách nhiệm vòng đời.
- [ ] Báo cáo có catalog, công thức, nguồn, bộ lọc, phân quyền, kỳ chốt và tiêu chí đối soát.
- [ ] Tích hợp có danh mục interface, mapping, chiều truyền, tần suất, xử lý lỗi, bảo mật, giám sát và owner hai đầu.
- [ ] Hạng mục nằm ngoài phạm vi đã được chỉ ra rõ; các phụ thuộc ngoài phạm vi vẫn có người chịu trách nhiệm.
- [ ] Mỗi hạng mục có mốc bàn giao, điều kiện đầu vào, tiêu chí nghiệm thu và người ký chấp thuận.
- [ ] Các yêu cầu chất lượng/hiệu năng/kiểm soát được nêu bằng điều kiện đo và môi trường kiểm chứng.
- [ ] Giấy phép, chi phí bên thứ ba, số vòng sửa, hỗ trợ, hypercare, nâng cấp và cách tính phát sinh đã được làm rõ.
- [ ] Baseline có phiên bản, quyền phê duyệt và quy trình xử lý change request.
- [ ] Hợp đồng/SOW và phụ lục có cơ chế xử lý mâu thuẫn tài liệu, lỗi chưa hoàn tất và bàn giao sau go-live.

**Kết quả mong đợi:** Một phạm vi đối tác tốt cho phép doanh nghiệp trả lời ngay **đối tác cam kết làm gì, đến mức nào, dựa trên đầu vào nào, ai chịu trách nhiệm và bằng chứng gì đủ để nghiệm thu**. Khi những câu hỏi này được làm rõ cho cấu hình, tùy chỉnh, báo cáo và tích hợp, kế hoạch triển khai ERP, kiểm thử, đối soát dữ liệu và quyết định chuyển hệ thống có nền tảng kiểm soát rõ ràng.
