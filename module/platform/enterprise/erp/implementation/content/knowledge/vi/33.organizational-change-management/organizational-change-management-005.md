# Thu thập phản hồi, xử lý phản đối và nguyên nhân không chấp nhận

## 1. Mục tiêu và bối cảnh

Trong triển khai ERP, thay đổi không chỉ là đưa phần mềm mới vào sử dụng. Người dùng phải làm quen với vai trò, quy trình, dữ liệu, điểm kiểm soát và cách phối hợp mới giữa các phòng ban. Một quy trình được thiết kế đúng trên tài liệu vẫn có thể không được chấp nhận nếu nhân viên không hiểu lý do thay đổi, không có đủ quyền, thiếu dữ liệu, phải làm thêm thao tác hoặc không tin rằng hệ thống phản ánh đúng thực tế công việc.

Vì vậy, nhóm triển khai cần có cơ chế thu thập phản hồi thường xuyên, nhận diện phản đối và tìm đúng nguyên nhân khiến người dùng chưa chấp nhận thay đổi. Phản đối không mặc nhiên là thái độ tiêu cực hoặc thiếu hợp tác. Nó có thể là tín hiệu về lỗi thiết kế, rủi ro vận hành, xung đột chính sách, thiếu năng lực, quá tải công việc hoặc một tác động chưa được đánh giá trong khảo sát hiện trạng.

Bài học này hướng dẫn xây dựng vòng phản hồi trong chương trình ERP: xác định ai cần được lắng nghe, chọn kênh thu thập, ghi nhận bằng chứng, phân loại vấn đề, phân tích nguyên nhân gốc, chọn biện pháp, phản hồi lại người góp ý và theo dõi xem thay đổi có thực sự được chấp nhận hay không.

Sau bài học, người học có thể:

- Thiết kế kế hoạch thu thập phản hồi theo nhóm người dùng và giai đoạn triển khai.
- Phân biệt phản hồi, phản đối, khiếu nại, từ chối sử dụng và lỗi hệ thống.
- Nhận diện nguyên nhân không chấp nhận ở cấp quy trình, dữ liệu, quyền, công nghệ, năng lực và tổ chức.
- Đặt câu hỏi trung lập để thu thập sự kiện và tác động cụ thể.
- Ghi nhận phản hồi theo cấu trúc có thể phân loại, ưu tiên và truy vết.
- Phân tích nguyên nhân gốc thay vì chỉ xử lý biểu hiện.
- Chọn cách phản hồi: sửa lỗi, điều chỉnh quy trình, bổ sung dữ liệu/quyền, đào tạo, truyền thông hoặc quyết định chính sách.
- Đóng vòng phản hồi và thông báo kết quả cho người góp ý.
- Đo mức độ chấp nhận bằng hành vi sử dụng và kết quả công việc.
- Quản trị rủi ro, bảo mật và quyền riêng tư trong quá trình lắng nghe.

## 2. Phân biệt phản hồi, phản đối và không chấp nhận

Các khái niệm có liên quan nhưng không đồng nghĩa. Nếu gộp tất cả thành một nhãn “resistance”, nhóm dự án dễ chọn sai biện pháp.

| Khái niệm | Ý nghĩa | Ví dụ trong ERP |
| --- | --- | --- |
| Feedback – phản hồi | Thông tin về trải nghiệm, kết quả hoặc đề xuất cải thiện | Nhân viên kho cho biết màn hình xác nhận picking có quá nhiều bước |
| Objection – phản đối | Ý kiến không đồng thuận với một quyết định, quy trình hoặc tác động của thay đổi | Kế toán phản đối việc rút ngắn thời gian khóa kỳ vì ảnh hưởng đối soát |
| Complaint – khiếu nại | Phản ánh về trải nghiệm hoặc sự việc gây bất lợi cần được xem xét | Nhân viên phải nhập lại cùng dữ liệu ở ERP và hệ thống phụ |
| Non-acceptance – chưa chấp nhận | Người dùng hoặc nhóm chưa sẵn sàng/chưa đồng ý áp dụng cách làm mới | Bộ phận bán hàng tiếp tục ghi đơn trên bảng tính riêng |
| Adoption barrier – rào cản chấp nhận | Điều kiện khiến người dùng khó hoặc không thể sử dụng quy trình mới | Tài khoản thiếu quyền tạo phiếu xuất hoặc mã hàng chưa được mapping |
| System defect – lỗi hệ thống | Hành vi hệ thống không đáp ứng yêu cầu đã thống nhất | Đơn đã duyệt nhưng trạng thái không chuyển sang bước tiếp theo |
| Policy disagreement – bất đồng chính sách | Các bên không thống nhất về quy tắc nghiệp vụ hoặc mức kiểm soát | Finance và Operations không thống nhất cấp duyệt chi phí phát sinh |

Một phản đối có căn cứ có thể giúp dự án tránh đưa vào vận hành một quy trình thiếu an toàn. Ngược lại, một lời khen chung chung không chứng minh quy trình đã sẵn sàng. Cần ghi nhận cả tín hiệu tích cực, điểm bất tiện, rủi ro và đề xuất.

### 2.1. Không gán nhãn con người thay cho mô tả vấn đề

Tránh ghi nhận kiểu “nhân viên chống đối”, “không chịu thay đổi” hoặc “thiếu tinh thần hợp tác” nếu chưa có bằng chứng hành vi cụ thể. Nên mô tả sự việc có thể kiểm chứng:

- “Nhóm kho vẫn ghi số lô trên bảng tính sau khi hoàn tất phiếu nhập trên ERP.”
- “Nhân viên AP không thể đối chiếu hóa đơn vì thiếu quyền xem PO của pháp nhân VN02.”
- “Trưởng bộ phận chưa phê duyệt quy trình mới do chưa rõ ai chịu trách nhiệm khi hàng nhận thiếu.”
- “Người dùng đã tham gia đào tạo nhưng không hoàn tất được tác vụ tạo đơn trong môi trường UAT.”

Mô tả hành vi, hoàn cảnh và tác động giúp tìm nguyên nhân mà không quy kết động cơ.

## 3. Nguyên tắc thu thập phản hồi

### 3.1. Lắng nghe an toàn và tôn trọng

Người dùng cần biết họ có thể phản ánh vấn đề mà không bị trả đũa hoặc đánh giá bất lợi chỉ vì nêu khó khăn. Nhóm dự án cần giải thích mục đích thu thập, cách sử dụng dữ liệu và trường hợp phải chuyển cấp do rủi ro nghiêm trọng.

### 3.2. Hỏi về công việc thực tế

Bắt đầu từ tác vụ, tình huống và kết quả. Không chỉ hỏi “Bạn có thích hệ thống mới không?”. Hãy hỏi người dùng vừa thực hiện công việc gì, bước nào bị vướng, họ đã phải làm gì để hoàn thành và hậu quả ra sao.

### 3.3. Không mặc định mọi đề xuất đều được chấp nhận

Phản hồi được ghi nhận và xem xét, nhưng có thể có các kết quả khác nhau: sửa ngay, đưa vào backlog, cần phân tích thêm, không thay đổi vì lý do kiểm soát hoặc nằm ngoài phạm vi. Điều quan trọng là giải thích quyết định và phản hồi lại.

### 3.4. Có đại diện đầy đủ

Thu thập ý kiến từ nhiều vai trò, ca làm, địa điểm, pháp nhân, mức độ thành thạo và nhóm có ảnh hưởng khác nhau. Không chỉ hỏi quản lý hoặc key user rồi coi đó là tiếng nói của toàn bộ nhân viên.

### 3.5. Phân biệt dữ kiện và diễn giải

Ghi riêng điều người dùng đã quan sát, tác động, bằng chứng, giả thuyết nguyên nhân và kết luận của nhóm dự án. Một ý kiến đơn lẻ là tín hiệu cần kiểm tra; chưa tự động là kết luận về toàn bộ hệ thống.

### 3.6. Khép kín vòng phản hồi

Mỗi phản hồi có trạng thái, người chịu trách nhiệm, thời hạn dự kiến và kết quả trả lời. Không để người dùng gửi ý kiến nhiều lần mà không biết ai tiếp nhận hoặc điều gì đã xảy ra.

## 4. Xác định nhóm cần lắng nghe

Kế hoạch thu thập cần dựa trên tác động thay đổi tới vai trò và quy trình, không chỉ dựa vào sơ đồ tổ chức.

| Nhóm | Nội dung cần lắng nghe |
| --- | --- |
| Sponsor và lãnh đạo | Mục tiêu thay đổi, lợi ích, rủi ro và quyết định còn vướng |
| Process Owner | Tính phù hợp của quy trình, quyền quyết định và ngoại lệ |
| Department Manager | Năng lực đội ngũ, tải công việc, chỉ tiêu và phối hợp |
| Key User/Super User | Khả năng thực hiện tác vụ, lỗi thường gặp và nhu cầu hỗ trợ |
| End User | Trải nghiệm hàng ngày, bước khó, thao tác thừa và hướng dẫn |
| Nhân viên theo ca | Khả năng tiếp cận đào tạo, hỗ trợ và thiết bị theo ca |
| IT/Application Support | Lỗi, quyền, hiệu năng, tích hợp và khả năng vận hành |
| Data Owner | Chất lượng master data, mapping, trách nhiệm sửa dữ liệu |
| Internal Control/Audit | SoD, dấu vết kiểm toán, phân quyền và kiểm soát |
| Đối tác/nhà cung cấp liên quan | Thay đổi định dạng, lịch gửi nhận và đầu mối phối hợp |

### 4.1. Lập bản đồ tác động

Với mỗi nhóm, ghi nhận:

- Quy trình và tác vụ thay đổi.
- Vai trò hiện tại và vai trò mục tiêu.
- Hệ thống/công cụ bị thay thế hoặc tích hợp.
- Quyền và trách nhiệm mới.
- Kỹ năng cần có.
- Mức độ ảnh hưởng tới khối lượng, thời gian và chỉ tiêu.
- Thời điểm nhóm bắt đầu bị ảnh hưởng.
- Mức sẵn sàng và kênh hỗ trợ phù hợp.

Nhóm có tác động cao, mức sẵn sàng thấp hoặc ít tiếng nói trong chương trình cần được tiếp cận chủ động hơn.

## 5. Chọn kênh thu thập phù hợp

Không có một kênh nào đủ cho mọi loại phản hồi. Kết hợp kênh định tính, định lượng và quan sát hành vi.

| Kênh | Khi phù hợp | Điểm cần lưu ý |
| --- | --- | --- |
| Phỏng vấn cá nhân | Vấn đề nhạy cảm, vai trò cụ thể, cần hiểu sâu | Bảo đảm riêng tư, hỏi trung lập |
| Workshop nhóm nhỏ | Xung đột giữa các bước/phòng ban | Người có quyền lực không lấn át ý kiến |
| Khảo sát ngắn | Đo xu hướng trên nhóm lớn | Câu hỏi rõ, tránh dẫn dắt, có lựa chọn “không áp dụng” |
| Quan sát công việc | Tìm khác biệt giữa quy trình tài liệu và thực tế | Xin phép, không làm gián đoạn vận hành |
| Pilot/UAT | Thu phản hồi từ tác vụ thực tế | Ghi môi trường, dữ liệu và phiên bản |
| Super User network | Thu thập liên tục ở đơn vị | Có lịch phản hồi và cơ chế chuyển cấp |
| Helpdesk/ticket | Vấn đề sau đào tạo/go-live | Liên kết ticket với quy trình và nguyên nhân |
| Floor-walking | Hỗ trợ tại nơi làm việc | Ghi vấn đề lặp lại, không chỉ xử lý tức thời |
| Analytics sử dụng | Quan sát tác vụ hoàn tất, lỗi và điểm bỏ dở | Không suy đoán động cơ cá nhân từ log |
| Họp retrospective | Tổng kết sau pilot, cutover hoặc đợt hỗ trợ | Ghi quyết định và owner sau họp |

### 5.1. Chọn kênh theo giai đoạn

- **Khảo sát hiện trạng:** phỏng vấn, quan sát, workshop và rà soát ticket hiện có.
- **Thiết kế quy trình:** workshop theo vai trò, walkthrough và prototype.
- **SIT/UAT:** defect log, test debrief, khảo sát sau tác vụ và quan sát người dùng.
- **Đào tạo:** kiểm tra mức hiểu, bài thực hành và câu hỏi còn vướng.
- **Cutover/go-live:** floor-walking, helpdesk, daily huddle và dashboard issue.
- **Ổn định sau go-live:** ticket trend, adoption analytics, phỏng vấn và retrospective.

## 6. Thiết kế câu hỏi trung lập

Câu hỏi tốt giúp người dùng kể lại sự việc thay vì đoán câu trả lời mà nhóm dự án muốn nghe.

### 6.1. Cấu trúc phỏng vấn ngắn

1. Anh/chị đang thực hiện tác vụ nào và trong tình huống nào?
2. Trước đây công việc được thực hiện ra sao?
3. Sau khi chuyển sang ERP, bước nào thay đổi nhiều nhất?
4. Hãy mô tả lần gần nhất anh/chị gặp khó khăn.
5. Điều gì đã xảy ra trước, trong và sau thao tác đó?
6. Anh/chị đã phải dùng cách làm thay thế nào?
7. Vấn đề ảnh hưởng tới thời gian, chất lượng, khách hàng hoặc kiểm soát ra sao?
8. Có bằng chứng, mã giao dịch hoặc ví dụ nào có thể kiểm tra?
9. Nếu được thay đổi một điều, điều gì sẽ giúp công việc an toàn và hiệu quả hơn?
10. Nhóm dự án cần phản hồi hoặc hỗ trợ điều gì tiếp theo?

### 6.2. Tránh câu hỏi dẫn dắt

| Câu hỏi không nên dùng | Cách hỏi tốt hơn |
| --- | --- |
| “Anh/chị thấy hệ thống mới tốt hơn chứ?” | “Tác vụ nào thuận tiện hơn hoặc khó hơn so với trước?” |
| “Anh/chị có chống lại quy trình mới không?” | “Điều gì khiến anh/chị chưa thể áp dụng quy trình mới trong công việc?” |
| “Do chưa được đào tạo nên anh/chị làm sai phải không?” | “Anh/chị đã được hướng dẫn phần nào và bước nào vẫn chưa thực hiện được?” |
| “Mọi người đều đồng ý rồi, anh/chị còn ý kiến gì?” | “Có rủi ro hoặc tình huống nào chưa được nhóm xem xét?” |
| “Chỉ cần thêm một bước thôi, có vấn đề gì?” | “Bước bổ sung ảnh hưởng thế nào tới thời gian, trách nhiệm và kiểm soát?” |

Không ép người dùng chọn giữa “đồng ý” và “không đồng ý” khi họ chưa có đủ thông tin. Có thể thêm lựa chọn “chưa đủ thông tin”, “không thuộc phạm vi công việc” hoặc câu trả lời mở.

## 7. Ghi nhận phản hồi theo cấu trúc

Một phản hồi cần đủ thông tin để người khác tiếp tục xử lý mà không phải hỏi lại từ đầu.

### 7.1. Trường dữ liệu đề xuất

| Trường | Nội dung |
| --- | --- |
| Feedback ID | Mã duy nhất để truy vết |
| Ngày/giờ | Thời điểm tiếp nhận |
| Kênh | Interview, workshop, survey, UAT, ticket, floor-walking |
| Người/nhóm phản hồi | Vai trò, đơn vị; chỉ lưu danh tính khi cần |
| Pháp nhân/địa điểm/ca | Phạm vi bị ảnh hưởng |
| Quy trình/tác vụ | P2P, O2C, inventory, finance close... |
| Mô tả nguyên văn | Ý kiến hoặc sự kiện theo cách người góp ý diễn đạt |
| Tình huống cụ thể | Điều kiện, bước, dữ liệu và kết quả |
| Tác động | Thời gian, chất lượng, khách hàng, chi phí, kiểm soát |
| Bằng chứng | Ticket ID, test ID, transaction reference, ảnh đã che dữ liệu |
| Loại phản hồi | Defect, policy, data, access, training, workload... |
| Mức ưu tiên | Theo tác động và độ khẩn cấp |
| Giả thuyết/nguyên nhân | Ghi rõ là chưa xác minh hay đã có bằng chứng |
| Owner | Nhóm/cá nhân chịu trách nhiệm |
| Hành động và hạn | Việc tiếp theo, deadline |
| Trạng thái | New, triaged, investigating, actioned, closed... |
| Quyết định | Sửa, đào tạo, backlog, từ chối đề xuất có giải thích |
| Phản hồi lại | Ngày và kênh đã thông báo cho người góp ý |

Không lưu mật khẩu, token, thông tin ngân hàng hoặc dữ liệu cá nhân không cần thiết trong feedback register.

### 7.2. Ghi nguyên văn và chuẩn hóa riêng

Giữ mô tả gốc để không làm sai ý người phản hồi. Trường phân loại và kết luận được bổ sung riêng bởi người triage. Nếu tóm tắt lại, cần tránh thay đổi mức độ nghiêm trọng hoặc biến câu hỏi thành khẳng định.

### 7.3. Liên kết bằng chứng

Một phản hồi có thể liên quan tới nhiều ticket, test case hoặc giao dịch. Dùng ID tham chiếu thay vì sao chép toàn bộ payload hay ảnh chứa dữ liệu nhạy cảm. Bằng chứng phải có quyền truy cập phù hợp và thời hạn lưu theo chính sách.

## 8. Phân loại nguyên nhân không chấp nhận

Nguyên nhân thường kết hợp nhiều yếu tố. Dùng taxonomy chung để phân loại, nhưng vẫn cho phép ghi nhận nguyên nhân mới khi dữ liệu cho thấy nhóm hiện tại chưa đủ.

| Nhóm nguyên nhân | Dấu hiệu thường gặp | Cách kiểm tra |
| --- | --- | --- |
| Quy trình không phù hợp | Thêm bước, trùng thao tác, luồng ngoại lệ không có | Walkthrough, process mapping, đo thời gian |
| Lỗi/chức năng hệ thống | Timeout, sai trạng thái, lỗi tính toán, màn hình khó dùng | Reproduce, log, defect và UAT |
| Dữ liệu/master data | Thiếu mã, mapping sai, đơn vị hoặc thông tin đối tác không đúng | Data profiling, đối chiếu nguồn và owner |
| Quyền và trách nhiệm | Không có quyền, role chồng lấn, không rõ người quyết định | Role matrix, SoD và access review |
| Năng lực/kỹ năng | Không biết thao tác, không hiểu khái niệm mới | Quan sát thực hành, assessment, phỏng vấn |
| Truyền thông/hiểu biết | Không hiểu mục tiêu, thời điểm, tác động hoặc lý do thay đổi | Kiểm tra thông điệp, phỏng vấn và Q&A |
| Khối lượng và nguồn lực | Thiếu thời gian học, thiếu thiết bị, ca làm không có hỗ trợ | Workload analysis, lịch ca, staffing |
| Chính sách/kiểm soát | Quy tắc mới xung đột quy định, phân quyền hoặc audit | Finance, Legal, Internal Control review |
| Động lực/chỉ tiêu | KPI cũ khuyến khích hành vi trái quy trình mới | So sánh KPI, thưởng/phạt và trách nhiệm |
| Niềm tin/lịch sử thay đổi | Người dùng lo dữ liệu sai, hỗ trợ chậm hoặc thay đổi trước thất bại | Phỏng vấn, lịch sử sự cố và cam kết hỗ trợ |
| Tác động vai trò | Lo mất quyền quyết định, thay đổi trách nhiệm hoặc vị thế | Role impact assessment, manager discussion |
| Phụ thuộc bên ngoài | Đối tác, ngân hàng, cơ quan hoặc hệ thống khác chưa sẵn sàng | Dependency map và xác nhận bên liên quan |

### 8.1. Phân biệt nguyên nhân gốc với triệu chứng

Ví dụ: “Người dùng tiếp tục ghi ngoài Excel” là triệu chứng. Nguyên nhân có thể là:

- ERP không hỗ trợ một trường hợp nghiệp vụ cần thiết.
- Quyền tạo hoặc sửa chứng từ chưa được cấp.
- Dữ liệu master chưa hoàn chỉnh.
- Quy trình mới cần nhập lại cùng thông tin.
- Quản lý vẫn yêu cầu báo cáo theo mẫu cũ.
- Người dùng chưa được thực hành tác vụ.

Nếu chỉ tổ chức thêm lớp đào tạo, các nguyên nhân về quyền, dữ liệu hoặc quy trình vẫn còn nguyên.

## 9. Phân tích nguyên nhân gốc

### 9.1. Dùng 5 Whys có kiểm chứng

Hỏi “vì sao” nhiều lần để đi từ biểu hiện tới điều kiện gây ra vấn đề. Không dừng ở câu trả lời đầu tiên và không dùng 5 Whys để ép một nguyên nhân duy nhất.

Ví dụ minh họa:

- Hiện tượng: nhân viên kho tiếp tục ghi nhận số lô trên bảng tính.
- Vì sao? Màn hình ERP không cho lưu phiếu nhập.
- Vì sao không lưu được? Một số item thiếu batch classification.
- Vì sao thiếu? Danh sách master data chuyển đổi chưa có owner xác nhận cho nhóm item đó.
- Vì sao chưa xác nhận? Data cleansing không đưa nhóm item này vào phạm vi đối soát trước UAT.
- Nguyên nhân hệ thống: lỗ hổng ownership và kiểm tra completeness trong chuyển đổi dữ liệu.

Biện pháp phù hợp là xử lý master data và quy trình kiểm soát completeness; đào tạo bổ sung có thể cần nhưng không phải hành động chính.

### 9.2. Fishbone/các chiều phân tích

Có thể nhóm nguyên nhân theo:

- People: năng lực, tải công việc, vai trò, động lực.
- Process: bước, chính sách, ngoại lệ, bàn giao.
- Technology: chức năng, hiệu năng, tích hợp, thiết bị.
- Data: chất lượng, mapping, ownership, thời điểm cập nhật.
- Governance: quyền quyết định, sponsor, KPI, kiểm soát.
- Environment: địa điểm, ca làm, mạng, nhà cung cấp.

### 9.3. Kiểm chứng giả thuyết

Với mỗi giả thuyết, ghi:

- Bằng chứng ủng hộ.
- Bằng chứng chưa phù hợp.
- Nhóm hoặc tình huống cần kiểm tra thêm.
- Phép thử có thể xác nhận/bác bỏ.
- Owner và thời hạn.

Ví dụ, nếu cho rằng nguyên nhân là thiếu đào tạo, hãy quan sát người dùng đã hoàn thành đào tạo thực hiện tác vụ trong môi trường gần production. Nếu họ vẫn không thể hoàn thành vì thiếu quyền hoặc dữ liệu, giả thuyết đào tạo không đủ.

## 10. Ưu tiên phản hồi và phản đối

Không phải phản hồi nào cũng cần cùng mức xử lý. Ưu tiên dựa trên tác động, độ khẩn cấp, phạm vi ảnh hưởng và rủi ro.

### 10.1. Mức ưu tiên tham khảo

| Mức | Tiêu chí | Ví dụ | Hành động |
| --- | --- | --- | --- |
| P0 – nghiêm trọng | Rủi ro an toàn, bảo mật, gian lận, sai số tài chính trọng yếu hoặc vi phạm kiểm soát | User có thể xem dữ liệu pháp nhân khác; payment có thể phát hành trùng | Báo ngay owner và cơ chế incident; cân nhắc dừng luồng bị ảnh hưởng |
| P1 – chặn vận hành | Quy trình trọng yếu không thể hoàn tất, không có workaround an toàn | Không thể ghi nhận GR hoặc post invoice | Giao owner khẩn, xác định workaround có kiểm soát |
| P2 – ảnh hưởng lớn | Nhiều người bị ảnh hưởng hoặc workaround tốn công/rủi ro | Báo cáo bắt buộc thiếu trường; nhập lặp dữ liệu | Lập kế hoạch xử lý có thời hạn và cập nhật |
| P3 – cải thiện | Bất tiện hoặc đề xuất nâng cao, có cách làm an toàn tạm thời | Sắp xếp cột, cải thiện hướng dẫn | Đưa backlog và đánh giá theo giá trị |

Mức ưu tiên không phải điểm đánh giá người phản hồi. Một ý kiến của một người vẫn có thể là P0 nếu phát hiện lỗ hổng bảo mật.

### 10.2. Tiêu chí phân loại

- Tác động tới khách hàng, tiền, tồn kho, báo cáo hoặc tuân thủ.
- Số người/pháp nhân/quy trình bị ảnh hưởng.
- Có workaround an toàn hay không.
- Khả năng gây lỗi dây chuyền hoặc mất dữ liệu.
- Mức độ khẩn cấp và deadline nghiệp vụ.
- Khả năng tái hiện và độ tin cậy của bằng chứng.

## 11. Chọn biện pháp xử lý theo nguyên nhân

Không có một giải pháp chung cho mọi phản đối. Chọn hành động dựa trên nguyên nhân đã kiểm chứng.

| Nguyên nhân xác nhận | Biện pháp chính | Owner thường gặp |
| --- | --- | --- |
| Defect phần mềm/cấu hình | Reproduce, sửa, regression test và release | ERP/Application |
| Quy trình không phù hợp | Workshop thiết kế lại, đánh giá kiểm soát và phê duyệt | Process Owner |
| Thiếu/sai master data | Làm sạch, mapping, xác nhận owner và tải lại có kiểm soát | Data Owner |
| Thiếu quyền hoặc sai role | Sửa role/scope theo approval, kiểm thử SoD | IAM/Security |
| Thiếu kỹ năng | Đào tạo theo tác vụ, hướng dẫn tại chỗ và kiểm tra năng lực | Training Lead |
| Thiếu thông tin | Giải thích mục tiêu, tác động, lịch và cách nhận hỗ trợ | Change/Comms |
| Quá tải công việc | Điều chỉnh lịch, phân bổ nhân lực, giảm việc song song | Line Manager |
| Xung đột KPI | Điều chỉnh chỉ tiêu và trách nhiệm theo quy trình mục tiêu | HR/Business Owner |
| Bất đồng chính sách | Đưa ra decision paper, phân tích rủi ro và xin quyết định | Sponsor/Steering Committee |
| Phụ thuộc đối tác | Thống nhất hợp đồng, format, lịch và đầu mối | Vendor/Integration Lead |

### 11.1. Khi cần sửa thiết kế

Nếu phản hồi cho thấy quy trình tạo ra rủi ro hoặc không phản ánh thực tế, không nên chỉ thuyết phục người dùng làm theo. Cần đánh giá lại:

- Yêu cầu ban đầu và giả định thiết kế.
- Tác động tới các phân hệ liên quan.
- Kiểm soát, audit và phân tách nhiệm vụ.
- Dữ liệu, tích hợp và quyền.
- Phạm vi, chi phí, timeline và lợi ích.
- Kịch bản kiểm thử và phê duyệt thay đổi.

Mọi điều chỉnh phải đi qua change control; không sửa trực tiếp production theo đề nghị miệng.

### 11.2. Khi không thay đổi đề xuất

Có trường hợp đề xuất không thể chấp nhận vì trái quy định, tạo rủi ro hoặc vượt phạm vi. Khi đó:

1. Ghi rõ đề xuất và lý do.
2. Nêu tiêu chí hoặc chính sách được áp dụng.
3. Giải thích rủi ro nếu làm theo đề xuất.
4. Đề xuất phương án thay thế nếu có.
5. Ghi người có thẩm quyền quyết định.
6. Thông báo lại cho người góp ý và lưu quyết định.

Không im lặng đóng ticket chỉ vì nhóm dự án không đồng ý với đề xuất.

## 12. Quy trình xử lý một phản hồi từ lúc nhận đến khi đóng

~~~~mermaid
flowchart TD
    A["Tiếp nhận phản hồi"] --> B["Ghi Feedback ID và bằng chứng"]
    B --> C["Triage: phạm vi, tác động, ưu tiên"]
    C --> D{"Rủi ro P0/P1?"}
    D -->|Có| E["Chuyển incident/owner khẩn"]
    D -->|Không| F["Phân loại nguyên nhân"]
    E --> G["Điều tra và chọn hành động"]
    F --> G
    G --> H{"Cần thay đổi thiết kế/hệ thống?"}
    H -->|Có| I["Change control, owner và kiểm thử"]
    H -->|Không| J["Đào tạo, truyền thông hoặc giải thích"]
    I --> K["Xác minh kết quả với người dùng"]
    J --> K
    K --> L{"Vấn đề đã được xử lý?"}
    L -->|Chưa| G
    L -->|Rồi| M["Phản hồi lại và đóng case"]
~~~~

### 12.1. Các trạng thái case tham khảo

- NEW: vừa tiếp nhận.
- ACKNOWLEDGED: đã xác nhận với người góp ý.
- TRIAGED: đã phân loại và ưu tiên.
- INVESTIGATING: đang xác minh nguyên nhân.
- ACTION_PLANNED: đã có owner và hành động.
- IN_PROGRESS: đang thực hiện.
- WAITING_USER/DEPENDENCY: chờ thông tin hoặc bên phụ thuộc.
- VALIDATING: đang xác minh giải pháp.
- RESOLVED: đã có kết quả xử lý.
- CLOSED: đã phản hồi và hoàn tất thủ tục.
- DEFERRED: chuyển backlog có lý do và thời điểm xem xét.

RESOLVED và CLOSED nên được phân biệt. Một lỗi có thể đã sửa trong môi trường test nhưng chưa được người dùng xác nhận hoặc chưa phát hành; khi đó chưa nên coi là đóng hoàn toàn.

## 13. Đóng vòng phản hồi với người góp ý

Người dùng cần biết phản hồi đã được tiếp nhận, ai đang xử lý và quyết định cuối cùng là gì.

Một phản hồi hoàn chỉnh nên có:

1. Xác nhận đã nhận và mã tham chiếu.
2. Tóm tắt vấn đề theo cách nhóm hiểu để người góp ý kiểm tra.
3. Mức ưu tiên và owner.
4. Thời gian cập nhật tiếp theo.
5. Kết quả điều tra và bằng chứng.
6. Hành động đã thực hiện hoặc lý do chưa thực hiện.
7. Cách kiểm tra sau sửa/đào tạo.
8. Xác nhận của người dùng hoặc Process Owner khi phù hợp.

### 13.1. Mẫu phản hồi kết quả

~~~~text
Mã phản hồi: FB-ERP-0001
Vấn đề: Người dùng không thể hoàn tất phiếu nhập do thiếu quyền xác nhận lô.
Kết quả xác minh: Role của nhóm kho chưa có quyền xác nhận cho plant được phân công.
Hành động: IAM cập nhật role theo approval đã được duyệt; ERP team kiểm thử lại quyền và audit.
Phạm vi: Kho WH01, nhóm Receiving.
Trạng thái: Đã sửa ở môi trường kiểm thử; chờ xác nhận UAT.
Bước tiếp theo: Key User thực hiện lại test case và phản hồi kết quả.
Owner: IAM Lead / Warehouse Key User.
~~~~

Mẫu trên là minh họa cấu trúc, không phải dữ liệu thực tế của dự án. Khi dùng, thay ID, nội dung và owner bằng thông tin đã được xác nhận.

### 13.2. Khi người dùng vẫn không đồng ý

Không đóng phản hồi chỉ vì đã gửi câu trả lời. Hỏi xem giải thích có trả lời đúng mối quan tâm chưa, còn rủi ro nào chưa xử lý và cần ai tham gia quyết định. Nếu bất đồng liên quan chính sách hoặc quyền quyết định, chuyển tới Process Owner/Sponsor thay vì yêu cầu người dùng tự chấp nhận.

## 14. Truyền thông và hỗ trợ theo nhóm

Thông điệp thay đổi cần giải thích điều gì thay đổi, vì sao, khi nào, ai bị ảnh hưởng và người dùng cần làm gì. Một thông báo chung không đủ cho các vai trò có công việc khác nhau.

### 14.1. Cấu trúc thông điệp

- **Why:** lý do và kết quả mong muốn.
- **What:** quy trình, màn hình, vai trò hoặc dữ liệu thay đổi.
- **Who:** nhóm bị ảnh hưởng và người chịu trách nhiệm.
- **When:** mốc đào tạo, UAT, cutover và go-live.
- **How:** hướng dẫn, hỗ trợ và kênh phản hồi.
- **Impact:** thao tác nào tăng/giảm, kiểm soát nào thay đổi.
- **Known issues:** vấn đề đã biết, workaround và thời điểm cập nhật.

Không hứa một ngày sửa lỗi hoặc một tính năng nếu chưa có owner và kế hoạch được xác nhận.

### 14.2. Vai trò của quản lý trực tiếp

Line Manager giúp chuyển thông điệp thành kế hoạch công việc: sắp xếp thời gian đào tạo, bảo đảm người dùng tham gia UAT, theo dõi vướng mắc và phản hồi tác động tới năng suất. Quản lý không nên lọc bỏ ý kiến tiêu cực trước khi gửi cho dự án.

### 14.3. Mạng lưới Super User

Super User là điểm hỗ trợ và thu nhận tín hiệu tại đơn vị. Cần xác định:

- Phạm vi nghiệp vụ và nhóm người dùng họ hỗ trợ.
- Quyền truy cập và giới hạn trách nhiệm.
- Cách chuyển ticket tới chuyên gia.
- Lịch office hour/floor-walking.
- Nội dung hướng dẫn đã được phê duyệt.
- Cách tổng hợp vấn đề lặp lại mà không tiết lộ danh tính không cần thiết.

## 15. Đo lường mức độ chấp nhận thay đổi

Không dùng một chỉ số duy nhất như số lượt đăng nhập hoặc điểm hài lòng để kết luận adoption. Cần kết hợp nhận thức, năng lực, hành vi sử dụng và kết quả quy trình.

### 15.1. Chỉ số định lượng

| Nhóm | Chỉ số gợi ý | Cách diễn giải |
| --- | --- | --- |
| Reach | Tỷ lệ nhóm mục tiêu đã được tiếp cận thông tin | Đo độ phủ truyền thông |
| Readiness | Tỷ lệ hoàn tất đào tạo/assessment | Đo chuẩn bị, không tự chứng minh năng lực thực tế |
| Task proficiency | Tỷ lệ hoàn tất tác vụ đúng ngay lần đầu | Đo khả năng thực hiện |
| Adoption | Tỷ lệ giao dịch đủ điều kiện được xử lý trên ERP | So với tổng giao dịch trong phạm vi |
| Workaround | Tỷ lệ tiếp tục dùng bảng tính/email ngoài quy trình | Phát hiện hành vi song song |
| Support | Ticket theo người dùng/tác vụ và tỷ lệ lặp lại | Tìm điểm vướng và chất lượng hỗ trợ |
| Process outcome | Cycle time, lỗi nhập liệu, rework, backlog | Đo tác động công việc |
| Feedback closure | Tỷ lệ case có owner, cập nhật và đóng đúng hạn | Đo năng lực phản hồi |
| Trust/confidence | Khảo sát mức hiểu và tin cậy theo nhóm | Kết hợp phỏng vấn định tính |

### 15.2. Đo theo phân khúc

Phân tích theo vai trò, pháp nhân, địa điểm, ca làm, quy trình và mức độ tác động. Một chỉ số toàn công ty có thể che giấu một kho hoặc nhóm ca đêm đang gặp khó khăn nghiêm trọng.

### 15.3. Tránh diễn giải sai

- Nhiều lượt đăng nhập không có nghĩa tác vụ được hoàn tất đúng.
- Ít ticket có thể do người dùng không biết kênh hỗ trợ hoặc ngại phản ánh.
- Điểm khảo sát tích cực không thay thế quan sát tác vụ.
- Tỷ lệ sử dụng thấp có thể do ít giao dịch phát sinh, không phải từ chối.
- Tỷ lệ workaround cao cần phân tích lý do, không mặc định là vi phạm cá nhân.
- Một phản hồi tiêu cực không đại diện toàn bộ nhóm; nhưng rủi ro nghiêm trọng vẫn phải được xử lý ngay.

## 16. Quản trị dữ liệu phản hồi và quyền riêng tư

Phản hồi có thể chứa thông tin nhân sự, dữ liệu khách hàng, giao dịch hoặc nhận xét nhạy cảm. Cần quy định:

- Thu thập đúng mục đích và chỉ những trường cần thiết.
- Giải thích ai có thể xem dữ liệu và dùng vào việc gì.
- Hạn chế quyền truy cập theo vai trò.
- Có lựa chọn ẩn danh khi phù hợp, đồng thời giải thích giới hạn khi cần điều tra.
- Không dùng phản hồi để đánh giá hiệu suất cá nhân nếu mục đích ban đầu là cải thiện hệ thống, trừ khi có cơ sở/chính sách riêng được thông báo.
- Che thông tin nhạy cảm trong ảnh, log và file đính kèm.
- Quy định thời hạn lưu, lưu trữ và xóa theo chính sách.
- Theo dõi truy cập và chia sẻ dữ liệu phản hồi.
- Chuyển sự cố bảo mật hoặc hành vi sai phạm qua kênh incident phù hợp.

Ẩn danh không đồng nghĩa dữ liệu không thể nhận diện. Nội dung về ca làm, vị trí hoặc sự kiện cụ thể vẫn có thể tiết lộ người phản hồi; cần cân nhắc trước khi chia sẻ rộng.

## 17. Ví dụ xử lý phản đối trong triển khai ERP

Các ví dụ dưới đây minh họa cách đi từ ý kiến tới nguyên nhân và hành động. Không nên sao chép biện pháp khi chưa xác minh bối cảnh thực tế.

### 17.1. Nhân viên kho không muốn xác nhận GR trên ERP

- **Phản hồi:** thao tác mới mất nhiều thời gian hơn bảng tính.
- **Cần kiểm tra:** số bước, thiết bị tại điểm nhận, quyền, mã lô, mạng và quy tắc kiểm tra.
- **Nguyên nhân có thể:** màn hình cần tối ưu, thiếu barcode, dữ liệu item chưa hoàn chỉnh hoặc người dùng chưa được thực hành.
- **Hành động:** quan sát tác vụ, đo cycle time, kiểm tra master data và quyền; chỉ điều chỉnh giao diện/quy trình sau khi đánh giá kiểm soát tồn kho.
- **Xác minh:** người dùng hoàn tất GR trên ERP, dữ liệu lô và số lượng khớp, không cần ghi song song ngoài hệ thống.

### 17.2. Kế toán phản đối thời hạn khóa sổ mới

- **Phản hồi:** thời gian đối soát không đủ khi chứng từ từ kho và mua hàng đến muộn.
- **Cần kiểm tra:** thời điểm cut-off, interface backlog, owner xử lý ngoại lệ và lịch posting.
- **Nguyên nhân có thể:** dependency chưa được thiết kế, SLA đối tác không phù hợp hoặc vai trò xử lý chưa rõ.
- **Hành động:** lập bản đồ dependency, đo thời gian đến dữ liệu, thống nhất cut-off và cơ chế late posting.
- **Xác minh:** diễn tập close với dữ liệu đại diện, kiểm tra reconciliation và sign-off của Finance.

### 17.3. Nhân viên bán hàng tiếp tục dùng bảng tính riêng

- **Phản hồi:** cần theo dõi nhiều chỉ tiêu mà màn hình ERP chưa hiển thị.
- **Cần kiểm tra:** chỉ tiêu nào, tần suất, nguồn dữ liệu, người nhận và quyết định sử dụng.
- **Nguyên nhân có thể:** báo cáo chưa đáp ứng nhu cầu, quyền thiếu hoặc định nghĩa KPI không thống nhất.
- **Hành động:** xác minh business definition, bổ sung báo cáo/role phù hợp hoặc giải thích chỉ tiêu đã có.
- **Xác minh:** tác vụ được thực hiện trên nguồn dữ liệu đã thống nhất; không còn nhập song song làm lệch số liệu.

### 17.4. AP không chấp nhận quy trình ba bên

- **Phản hồi:** đối chiếu PO–GR–Invoice làm tăng số hóa đơn bị giữ.
- **Cần kiểm tra:** sai lệch số lượng/giá, tolerance, hàng nhận thiếu, dịch vụ và quy trình exception.
- **Nguyên nhân có thể:** tolerance chưa phù hợp, GR đến trễ hoặc hướng dẫn xử lý ngoại lệ chưa rõ.
- **Hành động:** phân tích mẫu mismatch, xác nhận tolerance với Finance/Procurement và thiết kế queue xử lý.
- **Xác minh:** hóa đơn hợp lệ được xử lý đúng; hóa đơn sai vẫn bị giữ; audit và kiểm soát thanh toán không suy yếu.

## 18. Tổ chức họp phản hồi và review định kỳ

Một buổi review hiệu quả không chỉ đọc danh sách khiếu nại. Cần đưa ra quyết định, owner và mốc cập nhật.

### 18.1. Agenda tham khảo

1. Xem xu hướng phản hồi mới và vấn đề tồn.
2. Xác nhận P0/P1 và rủi ro chưa được kiểm soát.
3. Xem các vấn đề lặp lại theo quy trình/nhóm.
4. Kiểm tra nguyên nhân đã được xác minh hay mới là giả thuyết.
5. Quyết định sửa lỗi, thay đổi thiết kế, đào tạo hoặc truyền thông.
6. Xác định owner, deadline và phụ thuộc.
7. Xem kết quả của hành động đã triển khai.
8. Chọn nội dung cần phản hồi lại cho người dùng.
9. Cập nhật change log, risk register và readiness assessment.

### 18.2. Người tham gia

Tùy chủ đề, gồm Change Lead, Process Owner, Key User, đại diện phòng ban, ERP/Application, Data Owner, IAM/Security, Training Lead, PMO và Sponsor. Không cần mời tất cả vào mọi buổi; người quyết định và người hiểu vấn đề phải có mặt.

### 18.3. Decision log

Mỗi quyết định cần ghi vấn đề, lựa chọn, lý do, tác động, người phê duyệt, ngày hiệu lực và tài liệu liên quan. Nếu quyết định thay đổi phạm vi hoặc thiết kế, cập nhật change control tương ứng.

## 19. Tiêu chí nghiệm thu hoạt động quản trị phản hồi

Có thể nghiệm thu khi:

- Nhóm stakeholder và kênh thu thập đã được xác định.
- Người dùng biết cách gửi phản hồi và nhận hỗ trợ.
- Feedback register có owner, trạng thái, mức ưu tiên và bằng chứng.
- Phân loại phân biệt defect, policy, data, access, training và workload.
- Có quy trình xử lý P0/P1 và chuyển cấp rõ.
- Nguyên nhân gốc được kiểm chứng trước khi chọn biện pháp.
- Thay đổi thiết kế/cấu hình đi qua change control và regression test.
- Người góp ý nhận được xác nhận và kết quả xử lý.
- Có chỉ số theo dõi adoption, workaround, task proficiency và process outcome.
- Dữ liệu phản hồi được bảo vệ theo chính sách.
- Các vấn đề trọng yếu có quyết định và owner.
- Có biên bản review và sign-off của Process Owner/Change Lead.

### 19.1. Điều kiện chưa đạt

- Chỉ thu thập ý kiến nhưng không có người xử lý.
- Gắn nhãn người dùng mà không có mô tả sự kiện.
- Tất cả phản đối đều được xử lý bằng đào tạo.
- Lỗi hệ thống hoặc rủi ro kiểm soát bị coi là vấn đề thái độ.
- Ticket được đóng trước khi xác minh kết quả.
- Người dùng không được phản hồi quyết định.
- Dữ liệu phản hồi bị chia sẻ vượt mục đích.
- Mức adoption được báo cáo chỉ dựa trên số lượt đăng nhập.

## 20. Bài tập thực hành

### Đề bài

Một doanh nghiệp đang triển khai ERP cho Procurement, Warehouse, Finance và Sales. Sau UAT, nhóm dự án nhận được các ý kiến:

- Nhân viên kho cho rằng xác nhận GR trên ERP chậm hơn cách làm cũ.
- AP phản ánh nhiều hóa đơn bị giữ do thiếu GR hoặc sai số lượng.
- Sales tiếp tục lập bảng tính riêng để theo dõi một số chỉ tiêu.
- Finance không đồng ý thời hạn khóa sổ do dữ liệu tích hợp về muộn.
- Một số người dùng cho biết không thể thực hiện tác vụ vì thiếu quyền.
- Quản lý đơn vị cho rằng nhân viên đã được đào tạo nhưng vẫn cần hỗ trợ tại chỗ.

**Yêu cầu:**

1. Phân biệt từng ý kiến là feedback, objection, complaint, adoption barrier hay system defect cần điều tra.
2. Xác định nhóm người dùng và kênh phù hợp để thu thập thêm bằng chứng.
3. Viết các câu hỏi trung lập cho ít nhất ba ý kiến.
4. Phân loại nguyên nhân có thể theo process, people, technology, data, governance và environment.
5. Chọn mức ưu tiên và owner cho từng vấn đề.
6. Đề xuất hành động xử lý, cách xác minh và nội dung phản hồi lại người góp ý.
7. Xác định chỉ số theo dõi adoption sau khi hành động được triển khai.
8. Nêu trường hợp cần chuyển cấp ngay và trường hợp có thể đưa vào backlog.
9. Đề xuất cách bảo vệ danh tính và dữ liệu nhạy cảm trong feedback register.
10. Xây dựng agenda cho buổi review phản hồi với các Process Owner.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- Không kết luận “kháng cự” chỉ từ việc người dùng tiếp tục dùng bảng tính hoặc phàn nàn về thời gian.
- Với GR chậm, quan sát tác vụ và đo thời gian; kiểm tra thiết bị, quyền, mạng, master data và số bước.
- Với AP invoice bị giữ, kiểm tra quan hệ PO–GR–Invoice, tolerance, dữ liệu và thời điểm interface.
- Với Sales dùng bảng tính, xác định KPI, báo cáo, quyền và nguồn dữ liệu cần thiết.
- Với Finance, kiểm tra cut-off, lịch tích hợp, watermark và dependency trong close.
- Thiếu quyền cần chuyển IAM/Security; nếu có khả năng vượt quyền hoặc lộ dữ liệu thì ưu tiên xử lý khẩn.
- Chỉ đóng case sau khi có kết quả kiểm chứng và phản hồi lại người góp ý.
- Đo task completion, tỷ lệ giao dịch trên ERP, workaround, ticket lặp và cycle time; không chỉ đếm login.
- Dùng role/đơn vị khi đủ để phân tích; hạn chế danh tính cá nhân và che dữ liệu nhạy cảm.

</details>

## 21. Checklist triển khai

- [ ] Có stakeholder map và change impact assessment.
- [ ] Có kế hoạch thu thập phản hồi theo giai đoạn.
- [ ] Kênh phỏng vấn, workshop, survey, UAT và support được công bố.
- [ ] Câu hỏi trung lập, tập trung vào tác vụ và bằng chứng.
- [ ] Feedback register có ID, owner, priority, status và next action.
- [ ] Có taxonomy cho defect, process, data, access, skills, policy và workload.
- [ ] Phân tích nguyên nhân gốc có bằng chứng.
- [ ] P0/P1 có cơ chế escalation và người chịu trách nhiệm.
- [ ] Biện pháp xử lý phù hợp với nguyên nhân.
- [ ] Thay đổi hệ thống/quy trình có change control và regression test.
- [ ] Có cơ chế phản hồi kết quả cho người góp ý.
- [ ] Super User và Line Manager có trách nhiệm rõ.
- [ ] Adoption được đo theo tác vụ và kết quả, có phân khúc.
- [ ] Dữ liệu phản hồi có kiểm soát truy cập, mục đích và thời hạn lưu.
- [ ] Review định kỳ có decision log, owner và deadline.
- [ ] Các vấn đề trọng yếu có bằng chứng xác minh và sign-off.

**Điểm cần ghi nhớ:** thu thập phản hồi chỉ tạo giá trị khi nhóm dự án hiểu đúng vấn đề, tìm được nguyên nhân, chọn hành động phù hợp và quay lại xác nhận kết quả với người góp ý. Phản đối có thể chỉ ra rủi ro hoặc khoảng trống của thiết kế ERP. Hãy xử lý bằng bằng chứng, tôn trọng người dùng và đo mức chấp nhận qua khả năng hoàn thành công việc thực tế.

