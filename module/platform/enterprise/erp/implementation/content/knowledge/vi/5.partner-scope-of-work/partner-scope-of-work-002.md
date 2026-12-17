# Deliverable, điều kiện đầu vào và tiêu chí chấp nhận từng giai đoạn

## 1. Vì sao phải định nghĩa ba yếu tố cùng nhau?

Trong dự án **ERP_IMPLEMENTATION**, doanh nghiệp và đối tác triển khai cùng thực hiện nhiều công việc liên tiếp: lựa chọn giải pháp, khảo sát hiện trạng và phân tích chênh lệch (*fit-gap*), thiết kế quy trình và hệ thống đích, cấu hình, tích hợp, phân quyền, chuyển đổi và đối soát dữ liệu, kiểm thử liên phòng ban, chuyển đổi hệ thống (*cutover*), nghiệm thu và hỗ trợ sau go-live.

Nếu hợp đồng hoặc *Statement of Work* (SOW – bản mô tả phạm vi công việc) chỉ ghi “đối tác hoàn thành thiết kế trong tháng 2” hay “triển khai ERP thành công”, các bên có thể hiểu rất khác nhau. Đối tác có thể coi việc gửi một bản tài liệu là hoàn thành; doanh nghiệp lại chờ bản thiết kế đã được chủ quy trình, chủ dữ liệu và đội IT xác nhận. Tranh luận về chất lượng, chậm tiến độ và thanh toán thường xuất hiện khi **không thống nhất trước nội dung phải giao, điều kiện cần có để làm và cách xác nhận kết quả đạt yêu cầu**.

Ba thành phần phải được thiết kế thành một chuỗi:

> **Điều kiện đầu vào đủ** → **đối tác thực hiện và bàn giao deliverable** → **kiểm tra theo tiêu chí chấp nhận** → **phê duyệt/ghi nhận ngoại lệ** → **cho phép chuyển cổng giai đoạn theo thẩm quyền**.

Sau bài này, người học có thể:

1. Phân biệt **deliverable**, hoạt động, mốc tiến độ, điều kiện đầu vào, tiêu chí chấp nhận và điều kiện chuyển giai đoạn.
2. Viết một dòng SOW có thể kiểm chứng về kết quả, chất lượng, bằng chứng và người nghiệm thu.
3. Lập bảng deliverable và cổng chấp nhận cho các giai đoạn ERP từ fit-gap đến hypercare.
4. Xử lý đầu vào thiếu, lỗi chưa đóng, phụ thuộc chéo, thay đổi phạm vi và bất đồng khi nghiệm thu.

## 2. Các khái niệm cần phân biệt

| Khái niệm | Trả lời câu hỏi | Ví dụ đúng trong ERP | Điều dễ nhầm |
|---|---|---|---|
| **Hoạt động (activity)** | Nhóm sẽ làm việc gì? | Phỏng vấn phòng mua hàng; chạy thử chuyển đổi dữ liệu; thực hiện SIT. | “Đã họp”, “đã chạy” chưa chứng minh đầu ra đạt chất lượng. |
| **Deliverable (sản phẩm bàn giao)** | Cụ thể phải giao cái gì để doanh nghiệp có thể dùng và kiểm tra? | Quy trình to-be được quản lý phiên bản; bộ mapping dữ liệu; đặc tả API; báo cáo đối soát có bằng chứng. | Tên tài liệu chung chung không nêu phạm vi hoặc bản phải bàn giao. |
| **Điều kiện đầu vào (entry prerequisites)** | Trước khi bắt đầu hoặc cam kết hoàn thành công việc, doanh nghiệp/đối tác phải cung cấp gì? | Trích xuất dữ liệu nguồn đã được cấp quyền, danh sách SME, môi trường UAT sẵn sàng, chính sách phân quyền. | Trộn điều kiện đầu vào với kết quả mà đối tác phải tạo ra. |
| **Tiêu chí chấp nhận (acceptance criteria)** | Kết quả thế nào mới được coi là đạt? | Mapping bao phủ toàn bộ trường bắt buộc; sai lệch công nợ được xử lý theo ngưỡng đã phê duyệt; luồng UAT trọng yếu đạt. | Ghi “đạt yêu cầu” nhưng không có cách đo hoặc bằng chứng. |
| **Cổng giai đoạn (stage gate)** | Những điều kiện nào cho phép dự án chuyển sang bước tiếp theo? | Khóa blueprint sau khi chủ quy trình phê duyệt thiết kế; go-live chỉ khi các điều kiện sẵn sàng được xác nhận. | Một deliverable đã được nhận chưa có nghĩa toàn giai đoạn đủ điều kiện đóng. |
| **Mốc tiến độ/milestone** | Khi nào cần hoàn thành một sự kiện đã định? | Ngày dự kiến nộp bộ thiết kế, ngày bắt đầu UAT. | Đến ngày milestone không tự động đồng nghĩa deliverable được nghiệm thu. |
| **Biên bản hoặc hồ sơ nghiệm thu** | Ai xác nhận, dựa vào bằng chứng nào, còn ngoại lệ gì? | Bản ghi phê duyệt có mã deliverable, phiên bản, kết quả kiểm tra, chữ ký điện tử/biên bản và ngày hiệu lực. | Một email “đã nhận file” không luôn có nghĩa “chấp nhận chất lượng”. |

**Ví dụ:** “Tổ chức ba buổi khảo sát bán hàng” là một hoạt động. “Bộ quy trình bán hàng hiện trạng và to-be, danh mục gap có mã định danh, tác động đến công nợ/kho, và các quyết định được chủ quy trình xác nhận” mới là một deliverable có nội dung có thể kiểm tra. Số buổi họp có thể là chỉ tiêu phục vụ quản lý công việc, nhưng không thay thế chất lượng kết quả khảo sát.

### Hai loại chấp nhận cần tách

- **Chấp nhận deliverable:** kiểm tra một đầu ra cụ thể có đáp ứng tiêu chí hợp đồng/thiết kế đã thống nhất hay chưa. Có thể chấp nhận từng tài liệu hoặc từng gói bàn giao độc lập.
- **Chấp nhận chuyển giai đoạn:** xem xét *tổng hợp* các deliverable, rủi ro, phụ thuộc và điều kiện của giai đoạn tiếp theo. Ví dụ, bản đặc tả tích hợp đã được chấp nhận nhưng dự án chưa đủ điều kiện bắt đầu SIT do môi trường thử nghiệm chưa sẵn sàng.

Chấp nhận của đội chuyên môn cũng khác với **quyết định thanh toán**. Việc thanh toán tuân theo điều khoản hợp đồng, điều kiện hóa đơn và quy chế mua sắm/tài chính. Nếu hợp đồng gắn thanh toán với nghiệm thu, phải nêu rõ loại nghiệm thu và bằng chứng áp dụng; không tự suy diễn rằng mọi deliverable đều là một mốc thanh toán.

## 3. Thiết kế một deliverable có thể nghiệm thu

Một deliverable nên được mô tả trong SOW bằng **mã duy nhất**, phạm vi, định dạng, yêu cầu chất lượng, nguồn kiểm chứng, người phụ trách và điều kiện đóng. Cấu trúc tối thiểu:

| Trường SOW | Nội dung cần viết | Ví dụ |
|---|---|---|
| **ID và tên** | Định danh ổn định, tránh trùng và dùng để truy vết. | DES-04 – Bộ thiết kế tích hợp đơn bán hàng. |
| **Mục đích và phạm vi** | Quy trình, phân hệ, dữ liệu và hệ thống nằm trong phạm vi; điều khoản loại trừ rõ ràng. | CRM → ERP, tạo và cập nhật đơn; không bao gồm hệ thống vận chuyển chưa được duyệt. |
| **Nội dung phải bàn giao** | Danh mục tài liệu, cấu hình, mã, tập dữ liệu, hướng dẫn hoặc kết quả kiểm thử. | Đặc tả API, sơ đồ luồng, bảng mapping, quy tắc lỗi/retry, kịch bản kiểm thử. |
| **Định dạng, nơi lưu, phiên bản** | Tệp có thể đọc/sửa, cấu trúc kho mã/tài liệu, quy ước phiên bản và quyền truy cập. | Đặc tả có version; mã cấu hình/ứng dụng lưu trong kho do doanh nghiệp chấp thuận. |
| **Điều kiện đầu vào và chủ cung cấp** | Dữ liệu, quyết định, tài khoản, môi trường, người duyệt, thời hạn cần có. | IT doanh nghiệp cung cấp endpoint test; chủ quy trình phê duyệt trạng thái đơn. |
| **Tiêu chí chấp nhận** | Điều kiện quan sát/đo được, phạm vi kiểm tra, ngưỡng và mức lỗi không được phép tồn đọng. | Bao phủ toàn bộ trường bắt buộc; các kịch bản API trọng yếu chạy đạt; lỗi nghiêm trọng đã xử lý. |
| **Phương pháp và bằng chứng** | Ai thực hiện kiểm tra, dùng môi trường/bộ dữ liệu nào, lưu ở đâu. | Báo cáo SIT, log giao dịch có mã truy vết, kết quả đối chiếu đơn nguồn–đích. |
| **Người thực hiện và người chấp nhận** | Đối tác chịu trách nhiệm chuẩn bị, doanh nghiệp chỉ định người đủ thẩm quyền phê duyệt. | Đối tác tích hợp chịu trách nhiệm giao; kiến trúc IT phụ trách chấp nhận kỹ thuật. |
| **Lịch và vòng phản hồi** | Ngày gửi bản nháp/bản cuối, thời gian review, cách phản hồi lỗi và nộp lại theo hợp đồng. | Mốc nộp và thời hạn review được ghi trong kế hoạch đã phê duyệt. |
| **Phụ thuộc và điều kiện thay đổi** | Các quyết định trước đó, deliverable liên quan, cách xử lý thay đổi đã chốt. | Phụ thuộc quy trình to-be và quy tắc dữ liệu khách hàng; thay đổi sau baseline phải đi qua CR. |
| **Điều kiện đóng** | Bằng chứng chấp nhận chính thức, danh sách ngoại lệ và trách nhiệm xử lý. | Phiếu nghiệm thu có ID/phiên bản, kết quả kiểm tra, chữ ký người có quyền chấp nhận. |

Với deliverable kỹ thuật, cần làm rõ doanh nghiệp nhận **quyền sử dụng, quyền quản trị và khả năng duy trì** đến đâu: mã nguồn/cấu hình nào được bàn giao, quyền truy cập kho và tài khoản, công cụ build/deploy, tài liệu vận hành, quyền và giới hạn theo license/hợp đồng. Với tài liệu thiết kế, cần nêu tài liệu nguồn có thể chỉnh sửa, không chỉ bản trình chiếu hoặc ảnh chụp không thể bảo trì.

### Cấu trúc tiêu chí chấp nhận có thể đo

Nên viết theo mẫu:

> **Đối tượng + phạm vi áp dụng + điều kiện/giá trị đạt + phương pháp kiểm tra + bằng chứng + người có quyền kết luận.**

Ví dụ chưa tốt: “Dữ liệu khách hàng chuyển đổi chính xác, nhanh chóng.”

Ví dụ tốt hơn trong **một SOW minh họa**: “Trong lần chuyển đổi thử được chỉ định, ít nhất 99,8% bản ghi khách hàng hợp lệ thuộc phạm vi đã chốt được tải và đối sánh theo khóa định danh đã phê duyệt; 100% trường bắt buộc được ánh xạ hoặc có ngoại lệ được chủ dữ liệu chấp thuận; các bản ghi trùng đáng ngờ không được tự gộp khi chưa xử lý; đối tác cung cấp báo cáo chi tiết nguồn–đích và danh sách ngoại lệ; chủ dữ liệu khách hàng xác nhận kết quả.”

Các con số 99,8% và 100% ở ví dụ **chỉ để minh họa cách viết tiêu chí**. Mỗi doanh nghiệp phải phê duyệt ngưỡng theo tính trọng yếu và loại dữ liệu. Đối với số dư kế toán và dữ liệu pháp lý, có thể yêu cầu đối soát toàn bộ hoặc xử lý triệt để sai lệch; không áp dụng tùy tiện ngưỡng bản ghi khách hàng cho số liệu tài chính.

## 4. Xác định điều kiện đầu vào và trách nhiệm cung cấp

SOW ERP phải ghi rõ các **phụ thuộc của hai bên**. Đối tác có trách nhiệm chủ động yêu cầu và xác nhận dữ liệu/môi trường cần thiết; doanh nghiệp phải cử người có thẩm quyền, cung cấp tài liệu và quyết định đúng hạn. Nếu đầu vào chậm hoặc sai, cần có cơ chế thông báo, xử lý tác động đến lịch và chi phí thay vì mặc định quy trách nhiệm.

| Loại đầu vào | Ví dụ cần có | Chủ sở hữu thường gặp | Cách chứng minh “sẵn sàng” |
|---|---|---|---|
| **Quyền quyết định** | Sponsor, chủ quy trình, chủ dữ liệu, người duyệt kiến trúc, hội đồng thay đổi | Doanh nghiệp/PMO | Danh sách người được ủy quyền và thời hạn phản hồi. |
| **Nghiệp vụ** | Quy trình as-is, chính sách giá/chiết khấu, kiểm soát công nợ, quy định mua–bán–kho | Chủ quy trình và SME | Tài liệu được xác nhận, danh mục ngoại lệ và phiên bản chính sách. |
| **Dữ liệu nguồn** | Trích xuất danh mục, giao dịch mở, số dư, dữ liệu lịch sử, quy tắc chất lượng | Chủ dữ liệu và đội nguồn | File mẫu đúng cấu trúc, phạm vi, khóa, thời điểm chốt và quyền truy cập phù hợp. |
| **Hạ tầng và môi trường** | DEV/TEST/UAT, tài khoản, kết nối mạng, chứng chỉ, hệ thống nguồn/đích | IT và an toàn thông tin | Biên bản kiểm tra kết nối, quyền truy cập, cấu hình và thời hạn sẵn sàng. |
| **Quy định và kiểm soát** | Ma trận phân quyền, SoD, chính sách lưu trữ, bảo vệ dữ liệu, sao lưu/khôi phục | An toàn thông tin, kiểm soát, pháp chế khi liên quan | Quy định hiện hành và người phê duyệt ngoại lệ. |
| **Nguồn lực kiểm thử và đào tạo** | Key user, người chạy UAT, người xác nhận số dư, phòng học hoặc tài khoản đào tạo | Các trưởng bộ phận, PMO | Lịch tham gia, danh sách người dùng và bộ ca kiểm thử được giao. |
| **Thông tin hợp đồng/phạm vi** | Phân hệ, công ty, chi nhánh, số interface, lịch go-live, giả định khối lượng | PMO, mua sắm, đối tác | Baseline phạm vi và bảng trách nhiệm được hai bên xác nhận. |

**Phân biệt hai trạng thái của đầu vào:**

1. **Đã được cung cấp:** đã chuyển file, mở quyền hoặc phân công người.
2. **Đủ dùng:** nội dung đúng phiên bản, cấu trúc và thời điểm; có quyền truy cập; có người giải thích và đủ chất lượng cho công việc kế tiếp.

Ví dụ, doanh nghiệp đã chuyển danh sách khách hàng nhưng file thiếu khóa định danh và trạng thái hoạt động. Đầu vào “có file” chưa đủ để đối tác cam kết kết quả mapping chuẩn. Đối tác cần ghi vấn đề, đề xuất cách xử lý và báo mức ảnh hưởng đến tiến độ, không tự thay thế quy tắc dữ liệu bằng suy đoán.

### “Ai chịu trách nhiệm” phải thể hiện trong hợp đồng

- **Đối tác:** xây dựng deliverable thuộc phạm vi cam kết, chỉ ra đầu vào thiếu một cách kịp thời, kiểm tra tính khả dụng, cung cấp bằng chứng test và xử lý lỗi thuộc trách nhiệm.
- **Doanh nghiệp:** cung cấp quyết định và dữ liệu nguồn đúng quyền hạn, tổ chức người dùng tham gia review/UAT, xác nhận tiêu chí nghiệp vụ và thực hiện các phê duyệt bắt buộc.
- **PM hai bên:** ghi phụ thuộc, nhắc hạn, điều phối giải quyết và đánh giá tác động. Vai trò điều phối không tự làm PM trở thành người nghiệm thu nội dung chuyên môn.

Việc một bên cung cấp đầu vào không tự động miễn trừ toàn bộ trách nhiệm của bên còn lại. Cách phân bổ rủi ro, nghĩa vụ kiểm tra và điều chỉnh tiến độ phải căn cứ **điều khoản hợp đồng cụ thể**, sự kiện và bằng chứng phát sinh.

## 5. Bản đồ deliverable và cổng chấp nhận theo giai đoạn ERP

Bảng sau là **mẫu khởi tạo SOW**, không thay thế danh mục deliverable đã thương lượng. Tên giai đoạn có thể thay đổi theo phương pháp triển khai (*waterfall*, theo đợt hoặc kết hợp); các đầu ra và điều kiện kiểm tra vẫn phải được truy vết.

| Giai đoạn | Điều kiện đầu vào quan trọng | Deliverable phải giao | Tiêu chí chấp nhận và bằng chứng điển hình |
|---|---|---|---|
| **0. Khởi động và lập kế hoạch** | Hợp đồng/SOW và phạm vi ban đầu; sponsor; PM hai bên; nguồn lực chủ chốt được chỉ định | Kế hoạch tổng thể, phân kỳ/milestone, RACI, cơ chế quản trị thay đổi, register rủi ro/vấn đề, kế hoạch chất lượng | Các hạng mục và phụ thuộc chính có chủ sở hữu; mốc review và cổng duyệt rõ; kế hoạch được người có thẩm quyền hai bên xác nhận. |
| **1. Lựa chọn/xác nhận giải pháp** | Yêu cầu kinh doanh ưu tiên, tiêu chí lựa chọn, quy mô sử dụng, ràng buộc chi phí và tích hợp | Báo cáo đánh giá giải pháp, bảng đáp ứng yêu cầu, giả định license/hạ tầng/TCO, danh mục điều kiện hoặc ngoại lệ lựa chọn | Phương án được đánh giá theo cùng tiêu chí; hạn chế và khoảng trống được ghi; doanh nghiệp có quyết định lựa chọn hợp lệ. Nếu giải pháp đã chọn trước khi ký SOW, giai đoạn này là xác nhận baseline thay vì chọn lại. |
| **2. Khảo sát và fit-gap** | SME có lịch làm việc, quy trình/policy hiện hành, mẫu dữ liệu, phạm vi phân hệ và đơn vị áp dụng | Sơ đồ as-is/to-be, danh mục yêu cầu có mã, fit-gap log, danh mục ngoại lệ và các quyết định nghiệp vụ | Yêu cầu và gap có chủ sở hữu, mức ưu tiên, phương án xử lý và tác động; những điểm mở quan trọng được nêu cùng hạn chốt; chủ quy trình chấp thuận phạm vi to-be. |
| **3. Thiết kế tổng thể/chi tiết** | Baseline fit-gap và quyết định quy trình; danh sách hệ thống nguồn/đích; quy tắc dữ liệu/bảo mật | Blueprint, đặc tả cấu hình và tùy biến, data dictionary/mapping, danh mục interface và thiết kế API, ma trận vai trò/SoD, thiết kế vận hành | Yêu cầu truy vết đến thiết kế; trường bắt buộc và ngoại lệ có quy tắc; interface có luồng lỗi; chính sách quyền/kiểm soát được đánh giá; các chủ sở hữu chuyên môn ký duyệt theo thẩm quyền. |
| **4. Cấu hình, phát triển và tích hợp** | Thiết kế đã duyệt; quyền môi trường và hệ thống nguồn; dữ liệu kiểm thử phù hợp | Cấu hình và mã trong kho được chấp thuận, gói triển khai, hướng dẫn triển khai, kết quả unit test và SIT, log lỗi/khắc phục | Chức năng và giao diện trong phạm vi đã test; luồng bình thường và lỗi có bằng chứng; cấu hình/mã truy vết theo phiên bản; không còn lỗi chặn theo ngưỡng đã duyệt. |
| **5. Chuyển đổi và đối soát dữ liệu** | Mapping được duyệt, nguồn dữ liệu được khóa theo quy ước, môi trường và quyền truy cập, chủ dữ liệu xác định | Công cụ/scripts chuyển đổi, nhật ký tải, báo cáo kiểm tra số lượng và giá trị, ngoại lệ, biên bản chạy thử chuyển đổi | Chất lượng trường trọng yếu, mức khớp, số dư/tổng giao dịch và xử lý ngoại lệ đạt **ngưỡng riêng từng loại dữ liệu**; chủ dữ liệu/kế toán thích hợp xác nhận bằng chứng. |
| **6. UAT liên phòng ban và sẵn sàng người dùng** | Môi trường UAT ổn định, dữ liệu phù hợp, thiết kế cơ sở đã đủ, key user và lịch tham gia | Bộ ca UAT đầu cuối, kết quả thực hiện và bằng chứng, defect log, hướng dẫn người dùng, tài liệu đào tạo | Ca trọng yếu và quyền người dùng được kiểm tra; không còn lỗi chặn theo tiêu chí UAT đã duyệt; chủ quy trình xác nhận nghiệm thu nghiệp vụ; hoàn thành các tiêu chí đào tạo nếu có. |
| **7. Cutover và quyết định go/no-go** | Kết quả UAT, đối soát dữ liệu, hạ tầng/tích hợp/ATTT, lịch dừng hệ thống, nhân sự trực và rollback | Kịch bản cutover chi tiết, kết quả diễn tập, checklist sẵn sàng, phương án rollback, kế hoạch truyền thông, biên bản go/no-go, chứng cứ chạy thật | Các kiểm tra trọng yếu đều có kết quả và chủ xác nhận; bước rollback đã được đánh giá/diễn tập trong phạm vi phù hợp; người đủ thẩm quyền chốt go/no-go theo điều lệ dự án. |
| **8. Hypercare, bàn giao và đóng dự án** | Go-live đã hoàn tất; kênh xử lý ticket, đội vận hành và điều khoản hỗ trợ sẵn sàng | Danh mục cấu hình/mã/tài sản, runbook, tài liệu quản trị quyền và dữ liệu, báo cáo lỗi tồn, KT handover, SLA và danh sách liên hệ hỗ trợ, biên bản bàn giao | Tài liệu và quyền truy cập đủ để vận hành, đội nhận bàn giao xác nhận thực hiện được tác vụ theo tiêu chí; ticket nghiêm trọng đã xử lý hoặc có cơ chế ngoại lệ hợp lệ; điều kiện thoát hypercare đạt. |

### Những liên kết phụ thuộc cần được ghi công khai

- **Fit-gap → thiết kế:** nếu chưa chốt quy trình phê duyệt đơn hàng và quyền sở hữu dữ liệu khách hàng, không nên khóa đặc tả API cho đơn hàng như thể yêu cầu đã ổn định.
- **Thiết kế → build/test:** phát triển dựa trên bản thiết kế chưa duyệt có thể gây phát sinh làm lại; mọi thay đổi sau baseline phải được truy vết bằng yêu cầu thay đổi hoặc quyết định hợp lệ.
- **Mapping → tải dữ liệu thử → đối soát → UAT:** tải thành công về kỹ thuật chưa có nghĩa số dư, dữ liệu chủ hoặc lịch sử giao dịch đúng về nghiệp vụ.
- **UAT + dữ liệu + tích hợp + bảo mật + hỗ trợ → go-live:** quyết định go/no-go tổng hợp bằng chứng từ các chủ sở hữu; không dựa riêng vào “đối tác đã hoàn thành cấu hình”.
- **Go-live → hypercare → BAU:** chuyển giao chỉ thực chất khi đội nhận bàn giao có quyền, tài liệu, năng lực và nguồn lực xử lý vận hành thường kỳ.

## 6. Viết tiêu chí chấp nhận phù hợp từng loại deliverable

Một tiêu chí tốt không chỉ đếm số tệp hoặc số test case. Nó phải chứng minh **đầu ra đáp ứng mục tiêu nghiệp vụ và có thể chuyển giao**.

### 6.1. Tài liệu fit-gap và quy trình to-be

**Đầu ra cần có:** các luồng đầu cuối trong phạm vi (ví dụ mua hàng–thanh toán, bán hàng–thu tiền, quản lý tồn kho), quy tắc nghiệp vụ, điểm phân quyền/kiểm soát, các chênh lệch so với ERP chuẩn, mức ưu tiên, lựa chọn xử lý và quyết định còn mở.

**Tiêu chí phù hợp:**

1. Yêu cầu có ID, nguồn yêu cầu và chủ quy trình; gap có mức ưu tiên và phương án xử lý.
2. Luồng liên phòng ban thể hiện điểm bàn giao, dữ liệu đầu vào/đầu ra, ngoại lệ và quyền phê duyệt.
3. Không còn quyết định thiết kế trọng yếu chưa được giao người chốt hoặc chưa có thời hạn xử lý.
4. Chủ quy trình có thẩm quyền xác nhận quy trình to-be và các ngoại lệ cần chấp nhận.

**Không đủ:** tài liệu gồm nhiều trang và các cuộc họp đã hoàn tất nhưng chưa có quyết định giải quyết gap.

### 6.2. Blueprint, đặc tả hệ thống và phân quyền

**Đầu ra:** bản thiết kế tổng thể, cấu hình/tùy biến, sơ đồ trao đổi dữ liệu, đặc tả interface/API, trường mapping, chính sách xử lý lỗi, ma trận quyền và xung đột phân tách nhiệm vụ (*Segregation of Duties – SoD*).

**Tiêu chí phù hợp:** có liên kết yêu cầu ↔ thiết kế ↔ trường dữ liệu/API/quyền; luồng lỗi và retry có quy tắc; giả định và giới hạn được ghi rõ; các chủ sở hữu nghiệp vụ, dữ liệu, kiến trúc và bảo mật xem xét đúng phần thẩm quyền. Có cơ chế quản lý phiên bản và thay đổi sau khi khóa.

**Không đủ:** đặc tả chức năng được người viết tự đánh dấu “Done” mà chưa có xác nhận của chủ sở hữu liên quan.

### 6.3. Cấu hình, tích hợp và kiểm thử hệ thống

**Đầu ra:** hệ thống cấu hình được, mã/cấu hình có phiên bản, hướng dẫn triển khai, danh mục kết nối, kết quả unit test, system integration test (*SIT*), danh sách lỗi và lần sửa.

**Tiêu chí phù hợp:**

- Các kịch bản trong phạm vi được thực hiện trên môi trường và phiên bản xác định.
- Kết quả có bằng chứng đầu vào, đầu ra, mã giao dịch, thời điểm và người chạy; dữ liệu cá nhân trong log được xử lý theo chính sách.
- Luồng thành công, thất bại, timeout, gửi trùng, retry và đối soát nguồn–đích được kiểm tra theo rủi ro.
- Không còn lỗi có mức nghiêm trọng chặn nghiệm thu; các lỗi còn lại có chủ xử lý, hạn và quyết định chấp nhận theo quy chế.
- Tài liệu cấu hình và hướng dẫn triển khai phản ánh **đúng phiên bản** đã thử nghiệm.

Tiêu chí hiệu năng, thời gian đáp ứng hoặc tỷ lệ thành công phải xác định tải, điều kiện đo, thời lượng, công cụ và ngưỡng trong SOW. Không viết một con số độc lập mà không chỉ rõ môi trường và cách đo.

### 6.4. Di chuyển và đối soát dữ liệu

Các lớp kiểm tra tối thiểu nên tách:

| Lớp kiểm tra | Cần đối chiếu | Minh chứng |
|---|---|---|
| **Bao phủ** | Số bản ghi hợp lệ trong phạm vi nguồn và số bản ghi tải thành công; số bản ghi bị loại hợp lệ | Báo cáo đếm theo loại dữ liệu, batch, ngày chốt, ngoại lệ có mã. |
| **Định danh/chất lượng** | Khóa chính, trùng, trường bắt buộc, chuẩn giá trị, liên kết khách hàng–đơn hàng | Báo cáo DQ, kết quả kiểm tra khóa/tham chiếu và danh sách ngoại lệ. |
| **Nghiệp vụ/kế toán** | Giá trị, số dư, trạng thái đơn, số lượng tồn, công nợ và công thức tính | Báo cáo nguồn–đích, đối chiếu mẫu/giao dịch, xác nhận của chủ dữ liệu/kế toán. |
| **Lặp lại và truy vết** | Khả năng chạy lại, phạm vi delta, log và rollback, dữ liệu nhạy cảm | Runbook, log thực thi, kết quả xử lý rerun và chứng cứ phân quyền. |

**Tỷ lệ bản ghi khớp** có thể tính:

\[
\text{Tỷ lệ khớp}=\frac{\text{Số bản ghi thuộc phạm vi và khớp theo quy tắc}}
{\text{Tổng bản ghi hợp lệ thuộc phạm vi}}\times100\%.
\]

Không dùng tỷ lệ bản ghi để thay thế đối soát **giá trị tiền**, và không lấy số bản ghi đã tải chia cho mọi bản ghi nguồn khi trong nguồn có các bản ghi được loại hợp lệ theo quy tắc phạm vi. Ngưỡng được phê duyệt phải ghi rõ **mẫu số, ngày chốt, loại ngoại lệ và dữ liệu trọng yếu**.

### 6.5. UAT và đào tạo

**Đầu ra:** bộ ca kiểm thử nghiệp vụ đầu cuối, dữ liệu test, bằng chứng pass/fail, defect log, biên bản chủ quy trình chấp nhận, tài liệu đào tạo và danh sách người tham gia theo phạm vi.

**Tiêu chí phù hợp:** các luồng trọng yếu được chạy đủ; yêu cầu quyền và kiểm soát đúng; lỗi chặn UAT không còn; chủ quy trình xác nhận hành vi nghiệp vụ. Nếu chỉ tiêu “tỷ lệ pass” được sử dụng, phải định nghĩa cách tính với ca **chưa chạy, bị chặn, chạy lại**; không lấy các ca bị bỏ qua ra khỏi mẫu số để làm đẹp kết quả.

Đối với đào tạo, “đã tổ chức một buổi” có thể là deliverable về hoạt động nhưng thường chưa chứng minh **mức sẵn sàng của người dùng**. Có thể kiểm tra người dùng hoàn tất bài thực hành thao tác trọng yếu, nắm quy trình xử lý lỗi và biết kênh hỗ trợ; ngưỡng hoàn thành phải được thống nhất trước.

### 6.6. Cutover, go-live và bàn giao vận hành

**Đầu ra:** runbook có thứ tự thao tác/đầu mối/điểm kiểm tra, lịch dừng–mở hệ thống, phương án quay lui, rehearsal log, checklist sẵn sàng, biên bản go/no-go, kế hoạch support và runbook vận hành.

**Tiêu chí phù hợp:** các bước có người phụ trách và dự kiến thời lượng, các điểm ra quyết định/rollback rõ ràng, diễn tập đủ các đường đi trọng yếu, kết quả kiểm tra nghiệp vụ–dữ liệu–kỹ thuật–bảo mật đã được người có quyền xác nhận, và kênh hỗ trợ sẵn sàng.

**Hậu go-live:** điều kiện thoát hypercare có thể dựa trên mức ổn định quy trình và giao diện, tình trạng lỗi tồn, khả năng vận hành của đội nhận, tài liệu và quyền truy cập. Phải phân định rõ lỗi thuộc bảo hành với yêu cầu cải tiến mới, thời hạn cam kết hỗ trợ và cơ chế bàn giao ticket.

## 7. Ma trận trách nhiệm với deliverable và phê duyệt

Một deliverable có thể do đối tác tạo ra nhưng doanh nghiệp phải **tự chịu trách nhiệm với quyết định nghiệp vụ và chấp nhận sử dụng**. SOW cần ghép rõ người tạo, người đánh giá, người nghiệm thu và người quyết định cổng giai đoạn.

| Loại deliverable | Đối tác chủ trì thực hiện | Người xác nhận chất lượng chuyên môn phía doanh nghiệp | Người quyết định giai đoạn |
|---|---|---|---|
| Fit-gap, quy trình to-be | Tư vấn nghiệp vụ ERP | Chủ quy trình nghiệp vụ; các bộ phận liên quan được tham vấn | Sponsor/PMO hoặc cấp được ủy quyền theo điều lệ và mức tác động. |
| Blueprint, cấu hình nghiệp vụ | Tư vấn giải pháp | Chủ quy trình, IT/kiến trúc; chủ dữ liệu và kiểm soát khi liên quan | Cấp duyệt thiết kế được chỉ định. |
| API, tích hợp và môi trường | Đội kỹ thuật đối tác | Kiến trúc IT, chủ hệ thống nguồn/đích; bảo mật theo phạm vi | Cấp duyệt thiết kế/kỹ thuật có thẩm quyền. |
| Mapping và báo cáo đối soát | Đội chuyển đổi dữ liệu | Chủ dữ liệu; tài chính/kế toán xác nhận số dư và số liệu thuộc trách nhiệm | Cấp duyệt dữ liệu và readiness theo điều lệ. |
| UAT, tài liệu đào tạo | Tư vấn ERP cùng key user | Chủ quy trình và key user được giao; người phụ trách đào tạo | Người được giao phê duyệt UAT/readiness. |
| Cutover/runbook và go-live readiness | Đối tác cùng nhóm cutover doanh nghiệp | IT vận hành, chủ quy trình, chủ dữ liệu, an toàn thông tin | Người có **thẩm quyền go/no-go**, thường theo cơ chế Ban chỉ đạo. |
| Bàn giao support/hypercare | Đối tác hỗ trợ và bàn giao | Trưởng vận hành ứng dụng, đội support, chủ quy trình liên quan | Người được ủy quyền nghiệm thu cuối/đóng dự án. |

Đây là **phân vai minh họa**; tên người ký và phạm vi ủy quyền phải lấy từ điều lệ dự án và hợp đồng. Một ma trận RACI riêng có thể chỉ định một **A** cho từng quyết định. Không để đối tác tự ký chấp nhận deliverable do chính mình tạo khi hợp đồng yêu cầu doanh nghiệp nghiệm thu. PM điều phối không đồng nghĩa PM có quyền chấp nhận số dư hoặc bỏ qua kiểm soát bảo mật.

## 8. Quy trình gửi, kiểm tra và nghiệm thu deliverable

~~~text
Kiểm tra đầu vào và xác nhận phạm vi/phiên bản
                       |
                       v
Đối tác soạn, tự kiểm tra, gửi deliverable + chứng cứ
                       |
                       v
PM ghi nhận bản nộp, ID, ngày và người review
                       |
                       v
Chủ chuyên môn kiểm tra theo tiêu chí đã duyệt
                 /             \
                v               v
             Đạt?             Chưa đạt?
                |               |
                v               v
Phê duyệt có thẩm quyền     Ghi lỗi/chênh lệch, mức độ,
và lập hồ sơ nghiệm thu     người sửa, hạn nộp lại
                |               |
                |               +----> Sửa, test lại,
                |                      gửi lại cùng ID
                v
Cập nhật danh mục bàn giao + phụ thuộc
                |
                v
Xét cổng giai đoạn riêng (readiness, rủi ro, nguồn lực)
                |
                v
Chuyển bước theo quyết định có bằng chứng
~~~

### Các trạng thái nên được quản lý rõ

| Trạng thái | Ý nghĩa và cách xử lý |
|---|---|
| **Chưa đủ đầu vào** | Chưa sẵn sàng bắt đầu/hoàn thành đúng phạm vi; chủ đầu vào và người cần xử lý được ghi rõ. |
| **Đang thực hiện** | Đối tác đang tạo kết quả, chưa gửi phiên bản để nghiệm thu. |
| **Đã nộp chờ kiểm tra** | Đã nhận file/sản phẩm và gói bằng chứng; chưa có kết luận chất lượng. |
| **Yêu cầu sửa** | Có danh sách lỗi hoặc điểm không đạt theo tiêu chí, mức độ và hạn nộp lại. |
| **Đã chấp nhận** | Người đủ quyền xác nhận đúng phiên bản và phạm vi, có hồ sơ chứng minh. |
| **Chấp nhận có điều kiện** | **Chỉ khi SOW/quy chế cho phép** và lỗi còn lại không thuộc nhóm chặn, có danh sách tồn, người chịu trách nhiệm, hạn và biện pháp kiểm soát. |
| **Bị thay thế** | Một phiên bản mới được phê duyệt; hồ sơ cũ lưu để truy vết, không coi hai bản đồng thời có hiệu lực. |

**Chấp nhận có điều kiện** là ngoại lệ phải kiểm soát: cần nêu **điều kiện nào còn thiếu, ai chịu trách nhiệm, thời hạn xử lý, mức tác động và việc có được chuyển cổng/thanh toán hay không** theo hợp đồng. Không sử dụng trạng thái này để bỏ qua lỗi bảo mật nghiêm trọng, đối soát tài chính chưa đạt hoặc các cổng bắt buộc.

### Ghi nhận phản hồi sao cho có thể xử lý

Một nhận xét kiểu “tài liệu chưa tốt” không giúp đối tác sửa. Cần ghi:

| Thuộc tính phản hồi | Ví dụ |
|---|---|
| **Mã deliverable và phiên bản** | DES-04 v1.2 |
| **Mã tiêu chí không đạt** | AC-04-03: xử lý gửi trùng đơn qua API |
| **Bằng chứng** | Ca SIT-API-018 nhận hai giao dịch ERP cho một request được gửi lại |
| **Mức độ** | Chặn kiểm thử tích hợp theo ngưỡng dự án |
| **Hành động mong đợi** | Bổ sung xử lý idempotency, chạy lại ca SIT-API-018 và các trường hợp hồi quy liên quan |
| **Chủ sửa và hạn** | Đội tích hợp đối tác, hạn trong kế hoạch defect đã thống nhất |
| **Người kiểm tra lại** | IT tích hợp phía doanh nghiệp |

Phản hồi gắn **mã tiêu chí và bằng chứng** giúp tránh tranh luận về cảm nhận, đặc biệt khi nhiều bên cùng tham gia phê duyệt.

## 9. Kiểm soát phụ thuộc, chậm đầu vào và thay đổi phạm vi

### Tình huống 1: doanh nghiệp cung cấp đầu vào muộn

Ví dụ, chủ dữ liệu chưa duyệt quy tắc hợp nhất mã khách hàng và chưa chốt file nguồn. Đối tác phải thông báo chính xác:

1. Deliverable nào phụ thuộc vào quyết định hoặc file đó.
2. Những phần nào vẫn có thể hoàn thành và phần nào phải dừng.
3. Ảnh hưởng dự kiến đến lịch, nguồn lực và chi phí; phương án giảm tác động.
4. Người có quyền cung cấp/phê duyệt đầu vào và thời hạn cần quyết định.

Không tự đồng nhất “đầu vào chậm” với **quyền được kéo dài lịch hoặc tăng phí**: việc điều chỉnh phải dựa trên điều khoản SOW/hợp đồng và quy trình change control, bao gồm chứng cứ, thông báo đúng hạn và xác nhận của các bên.

### Tình huống 2: doanh nghiệp yêu cầu bổ sung ngoài baseline

Ví dụ, sau khi duyệt blueprint, phòng kinh doanh yêu cầu thêm ứng dụng bán hàng thứ ba vào phạm vi tích hợp. Cần đánh giá:

- Đặc tả yêu cầu và luồng dữ liệu mới là gì?
- Có thay đổi license, API, môi trường, phân quyền, dữ liệu, SIT, UAT và cutover không?
- Deliverable nào phải bổ sung hoặc làm lại; ngày nghiệm thu nào thay đổi?
- Có tác động đến ngân sách dự án và chi phí vận hành/sửa đổi lâu dài không?
- Ai có thẩm quyền phê duyệt thay đổi và sửa phụ lục SOW nếu cần?

Chỉ cập nhật baseline sau khi yêu cầu thay đổi (*change request – CR*) được xét duyệt theo cơ chế hợp đồng; không để email không có thẩm quyền âm thầm biến thành nghĩa vụ giao thêm.

### Tình huống 3: tiêu chí nghiệm thu diễn đạt mơ hồ

Nếu SOW ghi “ERP hoạt động ổn định”, hai bên phải làm rõ **từ khi nào, trong phạm vi luồng nào, môi trường và tải nào, tỷ lệ lỗi nào, loại sự cố nào, thời gian đo và bên xác nhận**. Việc thống nhất lại cần được ghi thành tài liệu kiểm soát phiên bản/điều chỉnh hợp đồng phù hợp; không đặt tiêu chí hồi tố làm thay đổi bất lợi nghĩa vụ của một bên mà không có thỏa thuận.

### Tình huống 4: lỗi dự án và yêu cầu cải tiến bị trộn

Phân loại vấn đề theo **tiêu chí đã cam kết**:

- **Defect:** thực hiện khác với yêu cầu/thiết kế/tiêu chí đã được duyệt; xử lý theo phạm vi sửa lỗi, bảo hành hoặc hỗ trợ trong hợp đồng.
- **Change request:** thay đổi yêu cầu, logic, giao diện hoặc điều kiện nghiệm thu so với baseline đã chốt; cần đánh giá phạm vi, chi phí và lịch.
- **Vấn đề đầu vào:** tài liệu, dữ liệu hoặc quyền chưa có/chưa đủ; ghi rõ trách nhiệm giải quyết và ảnh hưởng.

Không gọi một lỗi chưa đạt tiêu chí là “yêu cầu mới” chỉ để chuyển chi phí cho doanh nghiệp. Ngược lại, yêu cầu chức năng mới không mặc nhiên là lỗi mà đối tác phải sửa miễn phí. Quyết định phân loại dựa trên điều khoản hợp đồng, baseline và bằng chứng.

## 10. Ví dụ xuyên suốt: nghiệm thu chuyển đổi dữ liệu và UAT

Giả sử một dự án triển khai ERP cho quy trình bán hàng, công nợ và kho. Doanh nghiệp chuẩn bị hoàn tất đợt **chạy thử chuyển đổi** và chuyển sang UAT liên phòng ban. Hai bên đã thống nhất bằng văn bản các tiêu chí **minh họa** sau:

| Mã tiêu chí | Nội dung giả định đã được phê duyệt | Người xác nhận |
|---|---|---|
| **DATA-01** | Tỷ lệ bản ghi khách hàng hợp lệ trong phạm vi được tải và đối sánh đúng **ít nhất 99,8%**; mọi bản ghi không khớp có danh sách ngoại lệ. | Chủ dữ liệu khách hàng |
| **DATA-02** | Tổng số dư công nợ mở của các chứng từ trong phạm vi khớp đúng với nguồn tại thời điểm chốt; sai lệch phải được xử lý hoặc có quy trình ngoại lệ được cấp có thẩm quyền phê duyệt. | Chủ dữ liệu công nợ và kế toán có thẩm quyền |
| **UAT-01** | Tất cả ca UAT được xác định là trọng yếu phải chạy và đạt; không còn lỗi mức chặn (Sev1/Sev2 theo quy ước của dự án). | Chủ quy trình nghiệp vụ |
| **GATE-01** | Chỉ mở cổng triển khai tiếp theo khi các tiêu chí liên quan đã đạt và các phụ thuộc kỹ thuật/bảo mật được xác nhận. | Người chốt cổng giai đoạn được ủy quyền |

**Dữ liệu chạy thử** do đối tác nộp như sau:

| Hạng mục | Kết quả ghi nhận | Đánh giá sơ bộ |
|---|---|---|
| Khách hàng | 12.000 bản ghi hợp lệ thuộc phạm vi, 11.960 bản ghi được tải/đối sánh đúng, 40 bản ghi chưa khớp | \(11.960/12.000 \times 100 = 99,667\%\), dưới 99,8%. |
| Công nợ mở | Nguồn 8,40 tỷ VND; ERP mới 8,39 tỷ VND, chưa giải thích được chênh lệch | Lệch 0,01 tỷ VND = **10 triệu VND**; chưa đạt DATA-02. |
| UAT nghiệp vụ | 40 ca gồm 37 đạt, 1 không đạt có lỗi Sev2, 2 chưa thực hiện; giả định ca Sev2 là ca trọng yếu | Chưa đủ thực hiện ca trọng yếu, còn lỗi mức chặn; chưa đạt UAT-01. |

**Kết luận đánh giá:** không thể nghiệm thu hoàn tất gói chuyển đổi và UAT theo các tiêu chí đã duyệt. Đối tác cần nộp báo cáo nguyên nhân, danh sách 40 bản ghi chưa khớp, kết quả điều tra 10 triệu VND công nợ và kế hoạch sửa lỗi Sev2; doanh nghiệp bố trí chủ dữ liệu, kế toán và key user để xác nhận quy tắc và chạy lại. Không tự tuyên bố dự án go-live được vì “hầu hết dữ liệu đã lên hệ thống”.

Số lượng bản ghi tối thiểu đáp ứng tiêu chí DATA-01 là:

\[
12.000 \times 99,8\% = 11.976 \text{ bản ghi}.
\]

Với 11.960 bản ghi khớp, cần bổ sung **ít nhất 16 bản ghi khớp đúng** để đạt ngưỡng số lượng, nhưng vẫn phải xử lý đầy đủ ngoại lệ và bảo đảm các ràng buộc chất lượng dữ liệu trọng yếu. Việc đạt DATA-01 **không thay thế** DATA-02.

### Sau khi sửa lỗi thì nghiệm thu thế nào?

1. Đối tác gửi lại cùng ID deliverable với phiên bản mới, liệt kê thay đổi ở mapping, công cụ tải, các bảng được sửa và kết quả tải lại.
2. Chủ dữ liệu kiểm tra tỷ lệ đối sánh, ngoại lệ trùng/thiếu và số lượng bản ghi đúng phạm vi; kế toán đối soát lại số dư bằng báo cáo nguồn–đích trên cùng mốc chốt.
3. Key user chạy lại ca UAT lỗi Sev2, hai ca chưa thực hiện và các ca hồi quy bị tác động. Người có thẩm quyền xem xét kết quả UAT cuối cùng.
4. Mỗi bên ghi bằng chứng vào hồ sơ nghiệm thu; PM xác nhận tất cả phụ thuộc và tổ chức xét **cổng giai đoạn riêng**.

Nếu có trường hợp chưa xử lý được, cần phân loại rõ **có phải lỗi chặn không**. Chỉ sử dụng quy trình chấp nhận ngoại lệ khi hợp đồng, quy chế phê duyệt và các điều kiện kiểm soát bắt buộc cho phép.

## 11. Mẫu biểu sử dụng được trong SOW và danh mục bàn giao

### 11.1. Một dòng định nghĩa deliverable

~~~text
DELIVERABLE ID:
Tên và giai đoạn:
Mục tiêu nghiệp vụ:
Phân hệ/quy trình/hệ thống trong phạm vi:
Ngoài phạm vi:

Nội dung bắt buộc phải giao:
Định dạng/kho lưu trữ và nguyên tắc phiên bản:
Chủ thực hiện phía đối tác:
Đầu vào/phụ thuộc:
Người cung cấp đầu vào, hạn cung cấp, điều kiện đủ dùng:

Tiêu chí chấp nhận (mỗi tiêu chí một mã):
  AC-01: Phạm vi / mức đạt / phương pháp kiểm tra
  AC-02: Phạm vi / mức đạt / phương pháp kiểm tra
  AC-03: Các lỗi chặn và quy tắc ngoại lệ
Bằng chứng cần nộp:
Người review và người ký chấp nhận phía doanh nghiệp:
Thời điểm nộp, thời hạn phản hồi và xử lý bản bị từ chối:

Phụ thuộc deliverable/gate khác:
Quy trình thay đổi khi baseline thay đổi:
Điều kiện đóng và thông tin bàn giao:
Điều kiện thanh toán liên quan (nếu có trong hợp đồng):
~~~

### 11.2. Hồ sơ nghiệm thu deliverable

~~~text
ACCEPTANCE RECORD ID:
Deliverable ID / Tên / Version / Ngày nộp:
SOW/CR và baseline áp dụng:
Người nộp / Người kiểm tra / Người có quyền chấp nhận:

Mã AC      Kết quả (Đạt/Không đạt/Chờ)      Link bằng chứng
AC-01
AC-02
AC-03

Defect hoặc điểm chưa đáp ứng:
Phụ thuộc/ngoại lệ:
Quyết định: [Chấp nhận / Yêu cầu sửa /
             Chấp nhận có điều kiện theo thẩm quyền]
Điều kiện kèm theo, người chịu trách nhiệm, hạn đóng:
Ngày quyết định và bằng chứng phê duyệt:
Tài liệu/giai đoạn tiếp theo chịu tác động:
~~~

**Không cho phép “chấp nhận có điều kiện” thành lựa chọn mặc định** trong mẫu. Nếu hợp đồng không cho phép trạng thái đó, loại bỏ mục tương ứng; nếu có thì chỉ sử dụng theo điều kiện được quy định rõ.

### 11.3. Bảng kiểm điều kiện qua cổng giai đoạn

| Câu hỏi trước khi đóng gate | Bằng chứng cần nhìn thấy |
|---|---|
| Tất cả deliverable bắt buộc đã nộp đúng phiên bản và được chấp nhận? | Danh mục deliverable, ID, phiên bản và hồ sơ ký duyệt. |
| Đầu vào cho giai đoạn tới đã sẵn sàng, đủ dùng? | Quyết định nghiệp vụ/dữ liệu, tài khoản/môi trường, người tham gia và kế hoạch thử. |
| Vấn đề trọng yếu và lỗi chặn đã xử lý? | Defect register, báo cáo test lại, đánh giá rủi ro và xác nhận của chủ sở hữu. |
| Thay đổi phạm vi đã cập nhật chính thức? | CR được duyệt, lịch/chi phí/tài liệu mới có baseline. |
| Chứng cứ nghiệp vụ, kỹ thuật, dữ liệu và bảo mật đủ theo gate? | Biên bản UAT, đối soát, SIT, rà soát phân quyền và checklist readiness thích hợp. |
| Đội tiếp nhận có đủ khả năng vận hành bước tiếp theo? | Danh sách người phụ trách, tài liệu, quyền truy cập và xác nhận bàn giao. |
| Người chốt gate có thẩm quyền thực tế? | Điều lệ dự án, ma trận phê duyệt và quyết định có ghi ngày/điều kiện. |

## 12. Những sai lầm thường gặp và cách tránh

**1. SOW chỉ liệt kê tên công việc.** Ghi “khảo sát, thiết kế, cấu hình, UAT” khiến hai bên khó xác định kết quả phải giao. Cần tách deliverable theo phạm vi, phiên bản và tiêu chí quan sát.

**2. Dùng “đã gửi file” làm tiêu chí chấp nhận.** Phải kiểm tra nội dung và bằng chứng so với yêu cầu, nhất là mapping, phân quyền, tích hợp và nghiệp vụ liên phòng ban.

**3. Dùng một tỷ lệ phần trăm cho mọi loại dữ liệu.** Tỷ lệ tải khách hàng có thể không phù hợp với số dư tài chính hoặc trường bắt buộc. Xây tiêu chí riêng theo mức độ trọng yếu và quy tắc đối soát.

**4. Để đối tác tự chấp nhận toàn bộ kết quả.** Bên cung cấp có thể tự kiểm tra nội bộ, nhưng quyết định nghiệm thu sử dụng phải thuộc người có thẩm quyền đã chỉ định trong hợp đồng/cơ chế quản trị.

**5. Không nhận diện đầu vào của doanh nghiệp.** Nếu thiếu chủ dữ liệu, môi trường, người UAT hoặc quyết định quy trình, lịch bị chậm nhưng không có căn cứ đánh giá nguyên nhân. Tạo dependency register ngay từ đầu và rà soát theo mốc.

**6. Gộp nghiệm thu tài liệu với quyết định go-live.** Một blueprint được ký không chứng minh hệ thống đủ an toàn để chuyển đổi. Mỗi gate cần tổng hợp bằng chứng riêng và người quyết định đúng thẩm quyền.

**7. Không quy định lỗi tồn và điều kiện nộp lại.** Khi phát sinh vấn đề, hai bên tranh luận liệu phải sửa hay trả thêm phí. Gắn từng lỗi với AC, yêu cầu gốc, mức nghiêm trọng và phạm vi sửa của hợp đồng.

**8. Không cập nhật deliverable khi thay đổi phạm vi.** CR làm thay đổi API hoặc quy trình phải cập nhật mapping, thiết kế, kịch bản test, tài liệu vận hành và lịch nghiệm thu liên quan; không chỉ sửa mã.

**9. Không thiết kế nghiệm thu bàn giao vận hành.** Nếu đối tác kết thúc hypercare mà IT nội bộ chưa có quyền, runbook, mã nguồn/cấu hình theo hợp đồng hoặc kênh hỗ trợ, chi phí và rủi ro hậu triển khai sẽ chuyển sang doanh nghiệp.

## 13. Bài tập áp dụng

**Tình huống:** Dự án ERP chuẩn bị nghiệm thu giai đoạn thiết kế và mở đầu UAT. Đối tác thông báo đã hoàn tất 100% tài liệu blueprint. Khi kiểm tra, chủ quy trình phát hiện 3 luồng trả hàng chưa có phương án chốt; chủ dữ liệu chưa xác nhận mapping trạng thái đơn; bản thiết kế tích hợp thiếu quy tắc xử lý đơn gửi trùng. Hợp đồng hiện ghi mơ hồ: “Bàn giao tài liệu thiết kế và được các bên thống nhất”, không có mã tiêu chí chi tiết.

Hãy tự lập đề xuất cho PM và Ban chỉ đạo:

1. Phân loại ba thiếu sót trên thành vấn đề thiết kế, điều kiện đầu vào hay thay đổi phạm vi; thông tin nào còn phải xác minh trước khi kết luận?
2. Đề xuất ít nhất **năm tiêu chí chấp nhận cụ thể** để thay thế câu “được các bên thống nhất”, gồm bằng chứng và người review.
3. Xác định liệu có thể ký nghiệm thu **gói blueprint** và mở **UAT** ngay hay chưa. Cần xem lại điều khoản nào của SOW?
4. Dự thảo ngắn cách ghi phản hồi cho một điểm chưa đạt, và quy trình sửa/nộp lại.
5. Nêu tác động đến lịch, chi phí và các deliverable theo sau nếu đối tác phải bổ sung luồng trả hàng.

### Gợi ý tự đối chiếu

- Trước tiên kiểm tra **baseline phạm vi**: ba luồng trả hàng có thuộc quy trình đã cam kết không; mapping trạng thái đơn đã được giao cho chủ dữ liệu phê duyệt và đã quá hạn chưa; xử lý gửi trùng có được yêu cầu theo tiêu chí tích hợp không. Chưa có cơ sở để mặc định tất cả là lỗi của đối tác hoặc tất cả là CR.
- Ví dụ tiêu chí đo được: (1) mọi luồng nghiệp vụ thuộc phạm vi có sơ đồ to-be và ngoại lệ; (2) các gap trọng yếu có quyết định của chủ quy trình; (3) 100% trường mapping bắt buộc có quy tắc hoặc ngoại lệ được chủ dữ liệu phê duyệt; (4) luồng tạo đơn có đặc tả xử lý timeout/retry/gửi trùng được kiến trúc IT review; (5) ma trận quyền và kiểm soát liên quan có chủ sở hữu an toàn/kiểm soát xác nhận; (6) mỗi yêu cầu thuộc baseline truy vết đến một phần thiết kế và kịch bản kiểm thử.
- Gói blueprint chỉ có thể được chấp nhận theo **điều kiện và thẩm quyền thực tế**, khi các điểm chặn đã được xử lý theo cơ chế cho phép. Việc mở UAT còn phụ thuộc hệ thống build, môi trường, dữ liệu, ca kiểm thử và readiness; **không suy từ việc “đã gửi tài liệu”**.
- Mẫu phản hồi: “DES-BP-07 v1.1 chưa đạt AC-TOBE-03: thiếu ba luồng trả hàng trong phạm vi đã duyệt; đề nghị bổ sung sơ đồ/ngoại lệ và ý kiến chủ quy trình; đối tác nộp v1.2 cùng bảng thay đổi, PM điều phối lịch review lại.”
- Nếu đây là yêu cầu mới ngoài baseline, phải đánh giá CR với tác động đến blueprint, cấu hình, phân quyền, đối soát dữ liệu, test, đào tạo và cutover; chi phí và tiến độ thay đổi theo phê duyệt hợp lệ.

## Kết luận

Trong SOW triển khai ERP, mỗi cam kết phải trả lời **đối tác giao cái gì**, **để làm được cần đầu vào nào** và **bằng chứng nào chứng minh kết quả được chấp nhận**. Gắn ba yếu tố đó với người có quyền nghiệm thu, cơ chế xử lý lỗi/thay đổi và cổng quyết định từng giai đoạn giúp doanh nghiệp kiểm soát chất lượng từ lựa chọn giải pháp, fit-gap, thiết kế, tích hợp, phân quyền, chuyển đổi và đối soát dữ liệu, UAT đến cutover, go-live và bàn giao hỗ trợ vận hành. SOW có thể kiểm chứng là cơ sở để hai bên phối hợp rõ trách nhiệm, quản trị tiến độ và xử lý bất đồng dựa trên bằng chứng.
