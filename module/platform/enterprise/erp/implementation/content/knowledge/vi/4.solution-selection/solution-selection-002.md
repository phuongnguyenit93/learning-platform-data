# Phân biệt yêu cầu bắt buộc với khả năng bổ sung sau khi lựa chọn giải pháp ERP

## 1. Vì sao phải phân biệt ngay từ giai đoạn lựa chọn giải pháp?

Trong dự án **ERP_IMPLEMENTATION**, lựa chọn giải pháp không dừng ở việc so sánh danh mục chức năng của các nhà cung cấp. Quyết định lựa chọn sẽ chi phối khảo sát chênh lệch (fit-gap), thiết kế và cấu hình, tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, nghiệm thu, chuyển đổi hệ thống (cutover/go-live) và hỗ trợ vận hành sau triển khai (hypercare).

Một sai lầm phổ biến là đưa mọi mong muốn của các phòng ban vào danh sách **“bắt buộc”**. Khi đó, hệ thống được đánh giá theo số lượng tính năng, thời gian triển khai bị kéo dài, chi phí tăng và khó xác định điều kiện nghiệm thu. Sai lầm ngược lại là coi một năng lực thiết yếu như tính toàn vẹn dữ liệu, kiểm soát phân quyền hay khả năng vận hành quy trình lõi chỉ là “sẽ bổ sung sau”. Điều này có thể khiến giải pháp được chọn không thể go-live an toàn.

Bài học này giúp trả lời ba câu hỏi:

1. **Những điều kiện nào phải đáp ứng trước go-live để doanh nghiệp vận hành được?**
2. **Những chức năng nào tạo thêm giá trị nhưng có thể đưa sang giai đoạn tiếp theo?**
3. **Dựa vào bằng chứng nào để quyết định một giải pháp đáp ứng yêu cầu, và quyết định đó ảnh hưởng đến chi phí, tiến độ, rủi ro ra sao?**

Trong chương **Lựa chọn giải pháp**, câu trả lời phải dựa trên quy trình nghiệp vụ và tiêu chí nghiệm thu cụ thể, không dựa vào việc nhà cung cấp đánh dấu “Yes” trong bảng chào tính năng.

## 2. Hai nhóm yêu cầu cốt lõi

### 2.1. Yêu cầu bắt buộc (must-have)

**Yêu cầu bắt buộc** là điều kiện mà dự án không được bỏ qua trong phạm vi và mốc đã cam kết. Nếu không đáp ứng, doanh nghiệp không thể hoàn thành một quy trình trọng yếu, đáp ứng nghĩa vụ bắt buộc, duy trì kiểm soát cần thiết hoặc vận hành trong mức rủi ro đã được phê duyệt.

Ví dụ trong một doanh nghiệp phân phối:

- Tạo đơn bán hàng, kiểm tra tồn, xuất kho, ghi nhận hóa đơn/công nợ và kết chuyển đúng sang kế toán theo quy trình đã thống nhất.
- Phân quyền để người không có thẩm quyền không thể tự phê duyệt giao dịch của chính mình trong trường hợp doanh nghiệp yêu cầu phân tách nhiệm vụ.
- Chuyển đổi dữ liệu khách hàng và số dư đầu kỳ, đối soát theo tiêu chí được bộ phận sở hữu dữ liệu ký duyệt.
- Tích hợp kênh bán hàng hoặc hệ thống kho đang được sử dụng nếu không có quy trình thay thế khả thi tại go-live.
- Cung cấp dấu vết kiểm toán đối với các giao dịch trọng yếu khi đây là yêu cầu kiểm soát nội bộ hay nghĩa vụ áp dụng.

**Bắt buộc tại go-live không đồng nghĩa phần mềm phải có sẵn tất cả các chức năng ở thời điểm trình diễn.** Một yêu cầu có thể được đáp ứng bằng tính năng chuẩn, cấu hình, tích hợp hoặc phần mở rộng triển khai **trước** mốc nghiệm thu. Tuy nhiên, năng lực thực hiện, chi phí, thời gian, trách nhiệm và bằng chứng kiểm thử phải đủ chắc chắn; chỉ hứa “sẽ tùy chỉnh được” là chưa đủ.

### 2.2. Khả năng bổ sung sau (future enhancement)

**Khả năng bổ sung sau** là chức năng tạo thêm lợi ích nhưng việc chưa có ở giai đoạn đầu **không làm mất khả năng vận hành an toàn và đạt tiêu chí nghiệm thu của phạm vi go-live**. Chức năng này có thể đưa vào backlog của giai đoạn hai hoặc một bản phát hành tiếp theo.

Ví dụ tùy theo bối cảnh:

- Dashboard phân tích nâng cao, tự thiết kế cho từng cấp quản lý khi các báo cáo bắt buộc vẫn đáp ứng được.
- Dự báo nhu cầu bằng mô hình nâng cao khi doanh nghiệp đã có cách lập kế hoạch tồn kho khả thi cho giai đoạn đầu.
- Cổng tự phục vụ cho nhà cung cấp khi nghiệp vụ mua hàng vẫn xử lý qua quy trình hiện tại được kiểm soát.
- Giao diện di động nâng cao cho quản lý phê duyệt nếu phê duyệt trên web đáp ứng yêu cầu về thời gian.
- Tự động hóa thêm các tác vụ ít phát sinh hoặc có cách làm tạm thời được chấp thuận, đủ an toàn.

**Không có danh sách chức năng “luôn bắt buộc” hoặc “luôn tùy chọn” cho mọi ERP.** Chẳng hạn, quét mã vạch là tiện ích bổ sung cho kho nhỏ có thể kiểm đếm thủ công; nhưng có thể là điều kiện bắt buộc với kho xử lý hàng chục nghìn dòng giao dịch mỗi ngày. Việc phân loại phải xuất phát từ quy mô, nghĩa vụ, độ phức tạp, năng lực nhân sự và tiêu chí vận hành cụ thể.

### 2.3. Đừng nhầm “sẽ làm sau” với “chưa được chứng minh”

Cần phân biệt ba tình huống:

| Tình huống | Ý nghĩa | Cách xử lý |
| --- | --- | --- |
| **Chức năng chưa có nhưng không cần cho go-live** | Có thể đưa sang giai đoạn sau nếu nghiệp vụ vận hành được | Ghi vào backlog, mô tả giá trị, phụ thuộc và điều kiện ưu tiên |
| **Yêu cầu bắt buộc chưa có ở bản chuẩn nhưng có thể triển khai trước go-live** | Có thể chấp nhận trong phương án giải pháp nếu chứng minh được khả năng thực hiện | Đánh giá fit-gap, thiết kế, ước lượng, ràng buộc hợp đồng, mốc kiểm chứng và tiêu chí nghiệm thu |
| **Yêu cầu bắt buộc chưa có phương án đáp ứng đáng tin cậy** | Là khoảng trống có thể chặn quyết định lựa chọn | Đánh dấu không đạt/chưa chứng minh; không tự chuyển sang “sau go-live” để nâng điểm giải pháp |

Một tính năng được mô tả là “có trên roadmap” cũng **chưa đồng nghĩa đã đáp ứng yêu cầu**. Roadmap có thể thay đổi, phụ thuộc phiên bản, giấy phép và năng lực của đối tác.

## 3. Bộ câu hỏi phân loại: điều gì thực sự bắt buộc?

Mỗi yêu cầu nên được thảo luận theo các tiêu chí nhất quán dưới đây.

| Tiêu chí | Câu hỏi cần đặt | Dấu hiệu nghiêng về bắt buộc |
| --- | --- | --- |
| Nghĩa vụ và kiểm soát | Có nghĩa vụ pháp lý, hợp đồng hoặc chính sách kiểm soát nội bộ áp dụng không? | Không đáp ứng gây vi phạm hoặc khiến kiểm soát thiết yếu mất hiệu lực |
| Vận hành quy trình lõi | Nếu thiếu, nghiệp vụ tại go-live có xử lý được từ đầu đến cuối không? | Chặn bán hàng, mua hàng, kho, tài chính hoặc khâu bàn giao bắt buộc |
| Độ chính xác và an toàn dữ liệu | Nếu thiếu, có nguy cơ sai số dư, mất giao dịch, lộ dữ liệu hoặc phân quyền sai không? | Không đạt tiêu chí đối soát và kiểm thử đã chốt |
| Phụ thuộc kỹ thuật | Có phải điều kiện tiên quyết để triển khai/tích hợp những phần bắt buộc khác không? | Không có sẽ khiến các luồng trọng yếu không thể hoàn thành |
| Phương án thay thế | Có giải pháp tạm thời thực sự khả thi, có owner, giới hạn và kiểm soát không? | Không có phương án thay thế chấp nhận được trong thời gian vận hành thực tế |
| Tác động chậm triển khai | Dời sang giai đoạn sau có ảnh hưởng thời gian xử lý, chi phí, rủi ro, nghiệm thu và người dùng không? | Tác động vượt ngưỡng doanh nghiệp phê duyệt |

Thực hiện một **phép thử bỏ tính năng**: “Nếu không có tính năng này trong ba tháng đầu vận hành, giao dịch nào sẽ không thể thực hiện, ai chịu tác động, có cách thay thế nào, mất bao nhiêu công/ngày, rủi ro nào tăng và ai có quyền chấp nhận?”. Câu trả lời phải có dữ kiện, tránh những nhận định chung như “người dùng rất cần”, “hệ thống hiện đại nào cũng có” hoặc “đối thủ đã dùng”.

Khi một phòng ban đề xuất yêu cầu “Must”, nên yêu cầu mô tả **hậu quả có thể kiểm chứng nếu thiếu**, thay vì chỉ hỏi họ có thích tính năng đó hay không.

## 4. Phân loại thực hành bằng MoSCoW và điều kiện go-live

MoSCoW là một cách ưu tiên phạm vi:

| Nhóm | Diễn giải trong triển khai ERP | Cách quyết định |
| --- | --- | --- |
| **Must have** | Không thể go-live trong phạm vi đã phê duyệt nếu chưa đáp ứng hoặc chưa có ngoại lệ được cấp có thẩm quyền chấp nhận | Đưa vào điều kiện bắt buộc và tiêu chí nghiệm thu |
| **Should have** | Giá trị cao, thiếu sẽ bất tiện hoặc tốn chi phí, nhưng vẫn có cách vận hành khả thi trong ngắn hạn | Ưu tiên trong giai đoạn đầu nếu còn nguồn lực; nếu dời phải ghi rõ tác động |
| **Could have** | Tăng trải nghiệm/hiệu suất, không ảnh hưởng nghiêm trọng nếu chưa có | Đưa vào backlog cải tiến theo lợi ích/chi phí |
| **Won't have (this phase)** | Nằm ngoài phạm vi giai đoạn hiện tại | Ghi rõ không cam kết triển khai ở giai đoạn này; chỉ xem xét lại qua quy trình thay đổi phạm vi |

Với chủ đề này, có thể gọi **Must** là “yêu cầu bắt buộc” và ba nhóm còn lại là **ứng viên để bổ sung sau**, nhưng không tự động dời mọi **Should**. Ban chỉ đạo dự án cần quyết định phạm vi theo nguồn lực, mục tiêu và mức rủi ro có thể chấp nhận.

Điểm quan trọng: **Phân loại mức độ cần thiết** và **đánh giá mức đáp ứng của giải pháp** là hai trục khác nhau.

| Yêu cầu | Mức cần thiết của doanh nghiệp | Khả năng đáp ứng của giải pháp |
| --- | --- | --- |
| Quản lý phân quyền theo vai trò | Must | Đáp ứng chuẩn / cấu hình / tùy chỉnh / chưa chứng minh / không hỗ trợ |
| Dashboard phân tích nâng cao | Could | Có sẵn hoặc chưa có |

Không hạ một yêu cầu từ Must xuống Could chỉ vì sản phẩm ưa thích không hỗ trợ. Nếu doanh nghiệp chủ động thay đổi phạm vi, phải có **đánh giá tác động và quyết định thay đổi được phê duyệt**.

## 5. Chuyển mong muốn thành yêu cầu có thể đánh giá

Yêu cầu kiểu “phải quản lý kho tốt”, “cần hệ thống linh hoạt”, “phân quyền mạnh”, “báo cáo đầy đủ” chưa đủ rõ để so sánh nhà cung cấp. Mỗi yêu cầu cần một mô tả kiểm chứng được.

### 5.1. Cấu trúc khuyến nghị

**[ID] — [Quy trình/đối tượng] — [Điều kiện kích hoạt] — [Hành vi cần có] — [Tiêu chí kiểm chứng] — [Mức ưu tiên] — [Người sở hữu].**

Ví dụ:

> **M-03 — Kiểm soát phê duyệt giao dịch:** Với các đề nghị thanh toán vượt hạn mức của vai trò người lập, hệ thống phải không cho chính người lập tự phê duyệt theo ma trận quyền đã duyệt. Người kiểm thử có thể chứng minh bằng bộ tài khoản theo từng vai trò, log thao tác và trường hợp thử hợp lệ/không hợp lệ. Mức **Must**, owner: Kế toán trưởng phối hợp Kiểm soát nội bộ.

Một ví dụ khác:

> **E-02 — Dashboard tồn kho:** Trưởng kho có thể tự cấu hình biểu đồ tồn theo nhóm hàng, kho và khoảng thời gian mà không cần can thiệp của lập trình viên. Có thể kiểm thử bằng việc tạo ba bộ lọc và lưu chế độ xem riêng. Mức **Could**, owner: Trưởng kho.

Trong trường hợp tính năng dựa trên khả năng tích hợp, cần mô tả **đầu vào, đầu ra, tần suất, hành vi khi lỗi, bảo mật, giám sát và đối soát**. “Có API” tự nó không chứng minh giải pháp hỗ trợ được quy trình cần thiết.

### 5.2. Trường thông tin nên có trong danh mục yêu cầu

| Trường | Mục đích |
| --- | --- |
| ID, tên, mô tả và quy trình | Tránh trùng lặp; truy vết tới nghiệp vụ cụ thể |
| Phòng ban, owner và bên phê duyệt | Biết ai quyết định và ai xác nhận kết quả |
| Lý do và hậu quả khi thiếu | Cơ sở phân loại Must/Should/Could/Won't |
| Giai đoạn cần có | Trước SIT, UAT, go-live hoặc sau go-live |
| Tiêu chí chấp nhận | Bằng chứng kiểm thử được, dữ liệu và trường hợp ngoại lệ |
| Ưu tiên và phạm vi | Must/Should/Could/Won't; đơn vị, công ty, địa điểm áp dụng |
| Fit-gap và cách đáp ứng | Chuẩn, cấu hình, tùy chỉnh, tích hợp, quy trình thay thế hoặc không đáp ứng |
| Ước lượng và phụ thuộc | Chi phí, thời gian, nguồn lực, giấy phép, dữ liệu và hệ thống liên quan |
| Trạng thái, quyết định, chứng cứ | Ai duyệt, ngày nào, điều kiện gì; link demo/POC, biên bản, test case |

Danh mục này là cơ sở liên kết giữa tài liệu yêu cầu, bảng đánh giá giải pháp, thiết kế fit-gap, kế hoạch kiểm thử và tiêu chí nghiệm thu.

## 6. Các ví dụ thường gặp trong lựa chọn ERP

Bảng dưới đây **chỉ minh họa** cho doanh nghiệp phân phối có hệ thống bán hàng, kho và kế toán; không phải tiêu chuẩn bắt buộc cho mọi tổ chức.

| Nhu cầu | Phân loại tham khảo | Vì sao / điều kiện khiến phân loại thay đổi |
| --- | --- | --- |
| Ghi nhận đơn bán hàng, xuất kho, hóa đơn và công nợ đúng quy trình | **Must** | Là luồng kinh doanh cốt lõi được đưa vào phạm vi go-live |
| Truy vết thao tác sửa, hủy chứng từ trọng yếu | **Must** nếu là kiểm soát đã phê duyệt | Thiếu sẽ mất khả năng kiểm soát và xử lý sai lệch; phạm vi audit phải được định nghĩa cụ thể |
| Phân quyền theo pháp nhân, chức danh, trách nhiệm phê duyệt | **Must** trong phạm vi áp dụng | Liên quan kiểm soát giao dịch và hạn chế truy cập dữ liệu |
| Di chuyển và đối soát số dư đầu kỳ | **Must** | Không được vận hành với số dư không đạt tiêu chí đối soát đã được ký duyệt |
| Tích hợp với kho hiện hữu | **Must** nếu kho tiếp tục vận hành trên hệ thống riêng tại go-live | Nếu kho chuyển hoàn toàn sang ERP, nhu cầu tích hợp có thể thay đổi |
| Quét mã vạch trên thiết bị cầm tay | **Should/Could** ở kho nhỏ, có thể là **Must** ở kho lớn | Phụ thuộc khối lượng giao dịch, giới hạn nhân sự, độ chính xác và yêu cầu tốc độ |
| Dashboard phân tích đa chiều theo thời gian thực | **Could** nếu báo cáo vận hành cơ bản đủ dùng | Thành Must nếu doanh nghiệp có yêu cầu điều hành tức thời mang tính sống còn |
| Dự báo nhu cầu bằng thuật toán nâng cao | Thường là **Could** | Có thể nâng ưu tiên nếu là điều kiện vận hành của mô hình phân phối |
| Cổng nhà cung cấp tự phục vụ | **Should/Could** | Tùy tần suất phối hợp, cam kết dịch vụ và mức độ thay thế bằng quy trình hiện có |
| Hỗ trợ nhiều công ty và hợp nhất báo cáo | **Must** nếu nhiều pháp nhân go-live cùng phạm vi | Có thể để sau nếu giai đoạn đầu chỉ triển khai một pháp nhân và được phê duyệt |

Một yêu cầu nghiệp vụ là **kết quả cần đạt**, không nhất thiết là một giao diện hoặc công nghệ duy nhất. Ví dụ, “mỗi giao dịch quan trọng có thể truy vết người sửa và thời điểm sửa” là yêu cầu; bảng audit của sản phẩm, log ứng dụng có kiểm soát hoặc thiết kế bổ sung được kiểm chứng là các cách đáp ứng cần đánh giá. Không được thay thế kiểm soát bắt buộc bằng log thiếu tính đầy đủ, không bảo vệ được khỏi sửa/xóa hoặc không tra cứu được khi cần.

## 7. Quy trình phân loại và chốt phạm vi từng bước

### Bước 1 — Khai thác nhu cầu theo luồng end-to-end

Thay vì thu thập danh sách tính năng độc lập, tổ chức phiên làm việc với người sở hữu quy trình theo các luồng như **mua hàng → nhập kho → công nợ phải trả → thanh toán** và **đơn bán hàng → xuất kho → hóa đơn → công nợ phải thu → thu tiền**.

Với mỗi điểm trong luồng, hỏi:

- Đầu vào, đầu ra, hệ thống liên quan và người thực hiện là ai?
- Điểm kiểm soát nào phải giữ nguyên hoặc tăng cường?
- Khối lượng, thời điểm cao điểm và các tình huống ngoại lệ?
- Nếu không có chức năng này ngay khi go-live, doanh nghiệp xử lý thế nào?

Thu cả nhu cầu phi chức năng: hiệu năng trong tải nghiệp vụ cụ thể, quyền truy cập, ghi log, khôi phục dữ liệu, tính sẵn sàng, tích hợp, lưu trữ và yêu cầu vận hành. Các nội dung này có thể là điều kiện bắt buộc dù không xuất hiện trong màn hình demo.

### Bước 2 — Đề xuất ưu tiên, phản biện và ghi lý do

Process owner phân loại sơ bộ. PM/BA điều phối phản biện với nhóm dữ liệu, tích hợp, tài chính, kiểm soát nội bộ, bảo mật và vận hành. Một mục được gắn **Must** phải kèm lý do cụ thể và tiêu chí chứng minh; mục **Should/Could** cần mô tả công việc vẫn vận hành được khi hoãn.

Nếu hai nhóm đánh giá khác nhau, ghi nhận tác động và trình người có thẩm quyền quyết định, tránh lấy ý kiến trung bình làm kết luận.

### Bước 3 — Kiểm tra phụ thuộc giữa các yêu cầu

Một tính năng nhìn bên ngoài có vẻ “để sau” nhưng lại là điều kiện tiên quyết cho thứ bắt buộc. Ví dụ, dashboard nâng cao có thể để sau, nhưng **thiết kế mã hàng thống nhất** cần có ngay nếu quyết định này quyết định khả năng nhập dữ liệu chuẩn, kiểm thử xuyên suốt và xây dựng dashboard sau này.

Phân biệt:

- **Năng lực kiến trúc nền tảng phải có từ đầu:** model dữ liệu, cách mở rộng, API cần cho luồng lõi, quyền truy cập, khả năng xuất dữ liệu.
- **Trải nghiệm/nghiệp vụ bổ sung có thể thực hiện sau:** màn hình, báo cáo nâng cao, tự động hóa ít ưu tiên.

Không có nghĩa phải xây toàn bộ giai đoạn hai ngay trong giai đoạn một; chỉ xác định những quyết định kiến trúc khó sửa sau để đánh giá sớm.

### Bước 4 — Xác nhận với các bên và thiết lập baseline

Lập danh sách yêu cầu có mã, nhóm ưu tiên, lý do, giai đoạn và người phê duyệt. Tổ chức xác nhận với process owner và sponsor/ban chỉ đạo theo thẩm quyền. Từ đây, thay đổi mức ưu tiên hoặc chuyển Must ra khỏi phạm vi phải đi qua **đánh giá tác động và kiểm soát thay đổi**.

Baseline được dùng cho RFI/RFP, bản trình diễn theo kịch bản, fit-gap và hợp đồng. Khi phát hiện yêu cầu chưa rõ trong quá trình đánh giá, cập nhật công khai tiêu chí trước khi so sánh kết quả để giữ công bằng giữa các phương án.

## 8. Đánh giá nhà cung cấp: bằng chứng thay cho lời hứa

### 8.1. Ma trận đáp ứng fit-gap

Mỗi yêu cầu được đánh giá theo một trong các cách đáp ứng:

| Loại đáp ứng | Cần kiểm tra | Rủi ro điển hình |
| --- | --- | --- |
| **Standard** — Chức năng chuẩn | Bản sản phẩm, giấy phép, quy trình, minh chứng thao tác | Có nhưng không hỗ trợ ngoại lệ hoặc không nằm trong gói đã báo giá |
| **Configuration** — Cấu hình | Phạm vi tham số, giới hạn, người thực hiện và khả năng bảo trì | Cấu hình không đáp ứng đủ điều kiện nghiệp vụ |
| **Extension/customization** — Phần mở rộng | Thiết kế, ước lượng, tương thích nâng cấp, owner hỗ trợ | Vượt ngân sách, trễ hoặc tăng chi phí bảo trì |
| **Integration** — Tích hợp | Hợp đồng API, trường dữ liệu, thời điểm đồng bộ, lỗi và retry, bảo mật | Phụ thuộc bên thứ ba và khó đối soát giao dịch |
| **Workaround** — Quy trình thay thế | Khối lượng giao dịch, kiểm soát thủ công, nhân lực và thời hạn dùng | Phát sinh lỗi, chậm xử lý hoặc không đạt yêu cầu kiểm soát |
| **Gap/unproven** — Không có hoặc chưa chứng minh | Thiếu gì, cách kiểm chứng thêm, hạn và chủ thể chịu trách nhiệm | Phân loại sai yêu cầu bắt buộc thành đã đáp ứng |

Một giải pháp **có thể đạt Must bằng cấu hình, tùy chỉnh hoặc tích hợp**, nhưng chỉ khi phương án đáp ứng và tiêu chí nghiệm thu có đủ bằng chứng và nằm trong phạm vi thời gian/chi phí được chấp thuận. “Unproven” là **chưa thể kết luận đạt**, khác với “Fail” đã chứng minh không đáp ứng; cả hai không được tự đánh dấu Pass.

### 8.2. Kịch bản demo và Proof of Concept (POC)

Đưa cùng một kịch bản với dữ liệu mẫu và trường hợp ngoại lệ cho các nhà cung cấp. Ví dụ, với yêu cầu đối soát công nợ:

1. Nạp bộ dữ liệu mẫu gồm khách hàng, số dư, một giao dịch hợp lệ và một giao dịch sai định danh.
2. Chạy quy trình tạo/ghi nhận giao dịch, phân quyền phê duyệt và ghi sổ theo sơ đồ đã thống nhất.
3. Xuất báo cáo công nợ theo khách hàng và tổng hợp, đối chiếu với sổ cái.
4. Kiểm tra cách phát hiện và xử lý bản ghi lỗi, dấu vết chỉnh sửa và khả năng chạy lại khi chuyển đổi thất bại.
5. Lưu **kết quả quan sát**, điều kiện môi trường, giới hạn của demo và các điểm chưa thử.

POC kiểm tra năng lực trong điều kiện thử nghiệm, **không thay thế toàn bộ SIT/UAT sau triển khai**. Tuy nhiên, nó giúp bác bỏ lời hứa thiếu cơ sở trước khi ký hợp đồng. Các khả năng bắt buộc chưa thể trình diễn cần mốc kiểm chứng cụ thể, quyết định chấp nhận rủi ro có thẩm quyền và điều kiện hợp đồng thích hợp.

### 8.3. Ràng buộc trong RFP và hợp đồng

Với từng Must quan trọng, cần yêu cầu nhà cung cấp mô tả:

- Sử dụng phiên bản/sản phẩm/gói bản quyền nào, có phụ phí gì?
- Đáp ứng bằng chuẩn, cấu hình, phần mở rộng hay tích hợp?
- Dữ liệu, hạ tầng, nhân lực và bên thứ ba nào là điều kiện tiên quyết?
- Ai chịu trách nhiệm triển khai, kiểm thử, khắc phục lỗi và bảo hành?
- Mốc bàn giao, tiêu chí nghiệm thu và xử lý khi không đạt là gì?
- Thay đổi phiên bản/nâng cấp ảnh hưởng phần tùy chỉnh như thế nào?

Chuyển những cam kết quan trọng thành **đầu ra và điều kiện nghiệm thu có thể kiểm tra**. Một danh mục chức năng quảng cáo hoặc slide roadmap không đủ để thay thế cho phạm vi công việc được cam kết.

## 9. Cơ chế chấm chọn: xét điều kiện bắt buộc trước, chấm tính năng bổ sung sau

### 9.1. Hai tầng quyết định

**Tầng 1 — Điều kiện loại/gate cho Must:** Mỗi yêu cầu bắt buộc được đánh giá **Đạt**, **Đạt có điều kiện**, **Chưa chứng minh** hoặc **Không đạt**. Hội đồng quy định trước loại bằng chứng và điều kiện được chấp nhận. Hạng mục chưa chứng minh hoặc chưa có biện pháp bảo đảm được phê duyệt **không được mặc nhiên coi là đạt**.

**Tầng 2 — Đánh giá so sánh:** Chỉ các phương án đủ điều kiện qua gate mới được so sánh theo các tiêu chí đã công bố: mức đáp ứng Should/Could, tổng chi phí sở hữu (TCO), năng lực triển khai, kiến trúc, khả năng mở rộng, hỗ trợ và rủi ro. Điểm cộng cho tính năng nâng cao **không bù được** lỗi ở điều kiện loại đã xác định.

Nếu dự án cần xem xét ngoại lệ với Must, người có thẩm quyền phải đánh giá ảnh hưởng, phê duyệt thay đổi/ngoại lệ và cập nhật baseline theo quy trình quản trị; không thể chỉ tự hạ trọng số khi chấm.

### 9.2. Tình huống minh họa có số liệu

**Bối cảnh:** Doanh nghiệp phân phối triển khai ERP cho bán hàng, kho và tài chính; trong đợt go-live đầu tiên cần vận hành xuyên suốt đơn hàng, xuất kho, công nợ và phân quyền giao dịch.

Nhóm dự án xác định bốn yêu cầu bắt buộc:

| Mã | Must cần có tại go-live | Tiêu chí xác nhận |
| --- | --- | --- |
| M-01 | Đơn bán hàng → xuất kho → hóa đơn/công nợ | Luồng thử và các trường hợp ngoại lệ đã chốt chạy thành công |
| M-02 | Chuyển đổi, đối soát số dư công nợ đầu kỳ | Tổng đối soát khớp theo quy tắc đã phê duyệt, ngoại lệ có người chấp thuận |
| M-03 | Phân quyền và dấu vết kiểm toán giao dịch trọng yếu | Kiểm tra vai trò không được tự phê duyệt; thao tác sửa/hủy có log đủ trường theo ma trận kiểm soát |
| M-04 | Đồng bộ đơn hàng với hệ thống bán hàng hiện tại | Kiểm thử thành công bản ghi bình thường, timeout, retry và chống trùng theo tiêu chí đã thống nhất |

Kết quả đánh giá hai phương án **giả định**:

| Must | Giải pháp A | Giải pháp B |
| --- | --- | --- |
| M-01 | **Đạt** bằng chức năng chuẩn và cấu hình | **Đạt** bằng chức năng chuẩn |
| M-02 | **Đạt** qua POC chuyển đổi và đối soát | **Đạt** qua POC |
| M-03 | **Đạt** qua kiểm thử ma trận quyền và log | **Không đạt:** log không truy vết được thao tác hủy trong phạm vi bắt buộc; chưa có cách khắc phục được cam kết |
| M-04 | **Đạt** qua bộ tích hợp có kiểm chứng | **Đạt** qua cấu hình tích hợp |
| **Kết luận gate** | **Đạt điều kiện lựa chọn** | **Không đạt gate M-03** |

Với các khả năng bổ sung, hội đồng thống nhất trọng số trong phạm vi **nhóm tiêu chí tính năng bổ sung**: cổng nhà cung cấp **40%**, dashboard tùy chỉnh **35%**, dự báo nhu cầu nâng cao **25%**. Mỗi tiêu chí được chấm từ **0 (chưa đáp ứng)** đến **5 (đáp ứng xuất sắc theo thang mô tả trước)**.

| Khả năng bổ sung | Trọng số | A (0–5) | B (0–5) |
| --- | ---: | ---: | ---: |
| Cổng nhà cung cấp | 40% | 3 | 5 |
| Dashboard tùy chỉnh | 35% | 4 | 4 |
| Dự báo nhu cầu nâng cao | 25% | 2 | 5 |

Công thức cho **điểm tính năng bổ sung trên thang 100**:

**Điểm = Σ (điểm từng tiêu chí / 5 × trọng số phần trăm).**

- Giải pháp A: (3/5 × 40) + (4/5 × 35) + (2/5 × 25) = **62/100**.
- Giải pháp B: (5/5 × 40) + (4/5 × 35) + (5/5 × 25) = **93/100**.

**Kết luận:** B có nhiều tính năng bổ sung hơn nhưng **chưa đủ điều kiện lựa chọn** vì không đạt M-03. A vượt qua gate và có thể được đưa vào vòng đánh giá tổng thể tiếp theo, bao gồm TCO, năng lực đối tác, hợp đồng, khả năng nâng cấp và rủi ro triển khai. **Không thể kết luận A là phương án thắng cuối cùng chỉ từ bảng tính năng này** nếu các tiêu chí quyết định khác chưa được đánh giá.

Nếu B đề xuất bổ sung khả năng audit trước go-live, nhóm dự án có thể mở bước xác minh lại có thời hạn. Cần có phương án kỹ thuật, bằng chứng POC, ước lượng, lịch bàn giao, cam kết hợp đồng và người chịu trách nhiệm; trạng thái sẽ chỉ được đổi khi đủ tiêu chí. Không đơn giản chuyển M-03 thành “giai đoạn hai” để giữ B trong danh sách.

## 10. Lập backlog cho khả năng bổ sung sau

Quyết định “làm sau” phải tạo ra một hạng mục có thể quản lý, thay vì một lời hứa chung chung. Với mỗi hạng mục, ghi:

| Trường | Nội dung cần quản lý |
| --- | --- |
| Giá trị kỳ vọng | Tăng năng suất, giảm sai sót, tiết kiệm chi phí, cải thiện trải nghiệm ở đâu |
| Phạm vi và mức ưu tiên | Đơn vị áp dụng, Should/Could, nguồn yêu cầu và người quyết định |
| Điều kiện kích hoạt | Khi nào cần khởi động: ổn định sau hypercare, đạt khối lượng giao dịch, đủ dữ liệu, được duyệt ngân sách |
| Phụ thuộc | Kiến trúc, dữ liệu, quyền truy cập, API, hợp đồng và đội vận hành |
| Ước lượng và TCO | Phí bản quyền, triển khai, tích hợp, vận hành, nâng cấp, đào tạo và hỗ trợ |
| Tiêu chí nghiệm thu | Kết quả nghiệp vụ, test case, đo lường lợi ích, owner xác nhận |
| Trạng thái cam kết | **Đã phê duyệt thực hiện** hay chỉ **đề xuất để xem xét** |

Ví dụ: “E-02 — Dashboard tồn kho nâng cao, đề xuất ở giai đoạn hai sau khi hoàn tất hypercare; owner: Trưởng kho; điều kiện: mã hàng và danh mục kho đã ổn định, dữ liệu lịch sử đủ cho báo cáo; cần xét ngân sách và mức ưu tiên trong kỳ kế hoạch tiếp theo”. Nếu chưa có quyết định đầu tư, trạng thái phải là **Backlog đề xuất**, không ghi “Vendor sẽ bàn giao tháng 6” khi hợp đồng chưa cam kết.

Những khả năng bổ sung sau vẫn có thể ảnh hưởng quyết định lựa chọn giải pháp ngay hôm nay. Chẳng hạn, nền tảng cần **có thể xuất dữ liệu, tích hợp, mở rộng và bảo trì** để đáp ứng lộ trình tương lai, dù giao diện cụ thể chưa phát triển trong giai đoạn đầu. Cần đánh giá bằng chứng kiến trúc thay vì tin vào câu “mở rộng không giới hạn”.

## 11. Xem xét chi phí, tiến độ và rủi ro thay vì đếm tính năng

Việc đưa một hạng mục vào Must phải đi cùng chi phí của việc đáp ứng nó; đưa vào giai đoạn sau phải đi cùng chi phí của việc **chưa đáp ứng**. Các nhóm dự án nên so sánh:

- **TCO:** Chi phí bản quyền, người dùng, triển khai, cấu hình, phần mở rộng, tích hợp, lưu trữ, hỗ trợ, nâng cấp và đào tạo trong một kỳ đánh giá thống nhất.
- **Tiến độ và đường găng:** Một chức năng chỉ hoàn thành sát go-live có thể đẩy trễ SIT, UAT, diễn tập cutover và nghiệm thu dữ liệu.
- **Rủi ro khi dùng workaround:** Sai sót thủ công, thời gian xử lý, khả năng giám sát, bảo mật, nhân lực cần thêm, thời hạn cho phép dùng.
- **Khả năng đảo ngược quyết định:** Thay giao diện báo cáo thường dễ hơn sửa lại thiết kế mã định danh, phân quyền nền tảng hoặc cấu trúc sổ kế toán đã dùng trên dữ liệu thật.
- **Lợi ích đo được:** Cắt giảm số bước, giảm lỗi, tăng tốc độ xử lý, rút ngắn thời gian chốt sổ hoặc nâng chất lượng quyết định.

Ví dụ một dashboard có thể tiết kiệm thời gian cho quản lý nhưng đưa vào giai đoạn hai không chặn vận hành. Ngược lại, thiếu cơ chế phát hiện giao dịch đồng bộ trùng có thể tạo sai lệch công nợ; lợi ích của việc có dashboard đẹp không thể bù cho rủi ro dữ liệu đó.

**Nguyên tắc:** Không tối ưu số lượng tính năng mua được; tối ưu khả năng đáp ứng mục tiêu nghiệp vụ theo ràng buộc về chất lượng, tiến độ, chi phí, kiểm soát và lộ trình phát triển.

## 12. Gắn yêu cầu với triển khai, kiểm thử và nghiệm thu

Phân loại chính xác ở thời điểm chọn giải pháp sẽ hữu ích khi được truy vết suốt dự án:

~~~mermaid
flowchart TD
    A["Nhu cầu nghiệp vụ và tiêu chí kiểm chứng"] --> B{"Có cần trước go-live?"}
    B -->|Có| C["Must: điều kiện bắt buộc"]
    B -->|Chưa| D["Should/Could/Won't: đề xuất giai đoạn sau"]
    C --> E["Đánh giá fit-gap và bằng chứng của nhà cung cấp"]
    E --> F{"Đáp ứng đáng tin cậy?"}
    F -->|Có| G["Baseline, kế hoạch, SIT/UAT và nghiệm thu"]
    F -->|Chưa hoặc không| H["Khắc phục, xác minh lại hoặc quyết định loại"]
    H --> E
    D --> I["Backlog: giá trị, phụ thuộc, chi phí, owner"]
    G --> J["Đánh giá go/no-go theo điều kiện đã chốt"]
    I --> K["Phê duyệt và lập kế hoạch phát hành sau"]
~~~

Với từng yêu cầu Must, cần duy trì **chuỗi truy vết**:

**ID yêu cầu → thiết kế/fit-gap → hạng mục triển khai → test case → kết quả SIT/UAT → bằng chứng nghiệm thu → quyết định go-live.**

Ví dụ với **M-03 phân quyền**, bảng truy vết phải chỉ ra ma trận vai trò đã phê duyệt, cách cấu hình, trường hợp kiểm thử (được phép và không được phép), log kết quả và người nghiệp vụ xác nhận. Không nên đánh dấu hoàn thành chỉ vì màn hình cấu hình quyền đã xuất hiện.

Với một yêu cầu Should được dời, cần mô tả **cách vận hành tạm thời, owner hỗ trợ, mức chấp nhận rủi ro và điều kiện đóng biện pháp tạm** nếu có ảnh hưởng đến nghiệp vụ. Không nên cho phép phương án thủ công không kiểm soát chỉ để đạt tiến độ go-live.

## 13. Những sai lầm dễ gặp

| Sai lầm | Vì sao nguy hiểm | Biện pháp |
| --- | --- | --- |
| Mọi phòng ban đều gắn mọi yêu cầu là Must | Không xác định được phạm vi tối thiểu khả thi và đường găng | Yêu cầu nêu hậu quả khi thiếu, kiểm tra workaround và phê duyệt phân loại |
| Ưu tiên theo mức độ hấp dẫn của demo | Dễ bỏ qua dữ liệu, kiểm soát, phân quyền và lỗi ngoại lệ | Demo theo kịch bản thực tế và test case có kết quả lưu trữ |
| Đồng nhất Must với tính năng có sẵn ngay tại thời điểm mua | Loại nhầm phương án có thể đáp ứng bằng cấu hình/tích hợp kiểm chứng được | Tách ưu tiên nghiệp vụ với cách triển khai và mốc bắt buộc |
| Chấm điểm bù trừ giữa Must và Could | Một thiếu sót nghiêm trọng bị che bởi nhiều tiện ích | Gate Must trước, scoring so sánh sau |
| Hạ Must khi nhà cung cấp không có | Mất nguyên tắc đánh giá và tăng rủi ro go-live | Chỉ đổi sau đánh giá tác động, quyền phê duyệt và cập nhật baseline |
| Xem vendor roadmap là cam kết nghiệm thu | Tính năng có thể không ra đúng phiên bản/thời điểm | Yêu cầu bằng chứng hiện trạng, thiết kế, thời hạn và ràng buộc hợp đồng |
| Đưa mọi thiếu sót sang giai đoạn hai | Tạo tồn đọng không ngân sách và khó vận hành | Phân loại đúng, làm rõ backlog và cơ chế phê duyệt |
| Chỉ xét phí bản quyền | Bỏ qua tích hợp, migration, tùy chỉnh, hỗ trợ, nâng cấp | So sánh TCO và tác động vòng đời |
| Chỉ đánh giá một phòng ban riêng lẻ | Luồng liên phòng ban không chạy end-to-end | Tổ chức fit-gap, POC và SIT/UAT trên các luồng hoàn chỉnh |

## 14. Bài tập áp dụng và hướng tự đối chiếu

**Tình huống:** Một doanh nghiệp chuẩn bị đưa ERP vào vận hành cho bán hàng, kho và kế toán. Hiện có kênh nhận đơn riêng, kho nhập/xuất hằng ngày, kế toán phải đối soát công nợ và người quản lý cần phê duyệt thanh toán. Hệ thống cũ có số dư đầu kỳ cần chuyển. Các phòng ban đề xuất:

1. Phân quyền ngăn người lập yêu cầu thanh toán tự phê duyệt yêu cầu của mình.
2. Dashboard tương tác cho phép người quản lý tự đổi màu và bố cục biểu đồ.
3. Đồng bộ đơn từ kênh bán hàng hiện có; xử lý khi gửi lại sau timeout không tạo giao dịch trùng.
4. Dự báo bán hàng nâng cao trong 12 tháng với nhiều kịch bản.
5. Chuyển số dư phải thu đầu kỳ và đối soát theo tiêu chí được kế toán trưởng xác nhận.
6. Ứng dụng điện thoại để duyệt thanh toán khi đang di chuyển.

**Yêu cầu thực hành:** Phân loại sơ bộ Must/Should/Could; nêu điều kiện khiến mức ưu tiên đổi; đề xuất ít nhất hai tiêu chí nghiệm thu cho nhóm Must; mô tả cách kiểm tra việc nhà cung cấp thực sự đáp ứng.

### Gợi ý tự đối chiếu

| Đề xuất | Phân loại tham khảo | Lý do và điều kiện |
| --- | --- | --- |
| 1. Phân tách quyền lập và duyệt | **Must** | Là kiểm soát thanh toán đang yêu cầu; kiểm thử tài khoản từng vai trò, hành vi từ chối và audit log |
| 2. Tùy biến màu/bố cục dashboard | **Could** | Không chặn ghi nhận giao dịch; chỉ nâng ưu tiên khi có nhu cầu vận hành quan trọng được chứng minh |
| 3. Đồng bộ đơn và chống trùng | **Must** | Kênh bán hàng vẫn dùng tại go-live; cần test đơn thường, timeout, retry và đối soát |
| 4. Dự báo nâng cao | **Could/Should** | Có thể làm sau nếu kế hoạch hàng hóa vẫn có phương pháp khả thi |
| 5. Chuyển và đối soát số dư | **Must** | Trước vận hành phải có số dư đúng tiêu chí và bằng chứng người nghiệp vụ chấp nhận |
| 6. Phê duyệt trên di động | **Should/Could** | Có thể làm sau nếu duyệt trên web đáp ứng SLA; nâng lên Must nếu thiếu di động làm gián đoạn phê duyệt trọng yếu |

Trong thực tế, phân loại của doanh nghiệp có thể khác bảng này khi phạm vi, điều kiện vận hành hoặc nghĩa vụ đã thay đổi. Điều quan trọng là **lập luận và bằng chứng nhất quán**, không phải trả lời giống một danh sách cố định.

## 15. Checklist dùng trước khi chốt nhà cung cấp

- [ ] Các quy trình cần vận hành tại go-live đã được mô tả từ đầu đến cuối, gồm dữ liệu, tích hợp, phân quyền và kiểm soát.
- [ ] Mỗi Must có owner, lý do không thể trì hoãn, tiêu chí chấp nhận và mốc cần hoàn thành.
- [ ] Những Should/Could được hoãn có phương án vận hành phù hợp, ghi rõ giá trị và điều kiện triển khai sau.
- [ ] Đã kiểm tra phụ thuộc và năng lực nền tảng cần cho tương lai, không chỉ các màn hình của giai đoạn một.
- [ ] Các nhà cung cấp được đánh giá trên kịch bản, dữ liệu và thang điểm thống nhất, có bằng chứng demo/POC.
- [ ] Các khoảng trống Must được xử lý bằng phương án có chứng cứ hoặc quyết định không đạt, không lẫn với backlog tùy chọn.
- [ ] Giá và lịch đã tính bản quyền, tùy chỉnh, tích hợp, dữ liệu, kiểm thử, nâng cấp và hỗ trợ.
- [ ] Quyết định chọn giải pháp gắn với baseline yêu cầu, điều kiện hợp đồng, kế hoạch SIT/UAT, nghiệm thu và go/no-go.
- [ ] Người có thẩm quyền đã xác nhận những ngoại lệ, rủi ro còn lại và chủ sở hữu các hạng mục sau go-live.

**Điểm cần ghi nhớ:** Yêu cầu bắt buộc được xác định bởi **khả năng vận hành và mức kiểm soát phải đạt trước go-live**. Khả năng bổ sung sau được xác định bởi **giá trị tăng thêm và khả năng trì hoãn có kiểm soát**. Trong lựa chọn ERP, đánh giá tính phù hợp của giải pháp phải kiểm chứng được hai điều đó qua quy trình nghiệp vụ, bằng chứng thực nghiệm, chi phí, cam kết và tiêu chí nghiệm thu.
