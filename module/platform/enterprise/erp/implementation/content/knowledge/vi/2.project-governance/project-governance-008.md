# Điểm kiểm soát theo giai đoạn cùng bằng chứng cần có khi triển khai ERP

## 1. Điểm kiểm soát theo giai đoạn là gì?

Triển khai ERP không chỉ là cài đặt phần mềm. Dự án phải đi qua những quyết định liên quan đến mục tiêu kinh doanh, lựa chọn giải pháp, khảo sát chênh lệch (fit–gap), thiết kế quy trình, tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, chuyển đổi hệ thống, nghiệm thu và hỗ trợ vận hành. Mỗi quyết định đều cần có căn cứ.

**Điểm kiểm soát theo giai đoạn (stage gate/quality gate)** là thời điểm những người có thẩm quyền xem xét bằng chứng thực tế so với các tiêu chí chấp nhận đã thống nhất trước, rồi quyết định dự án có đủ điều kiện bước sang giai đoạn tiếp theo hay không.

| Khái niệm | Ý nghĩa | Ví dụ trong dự án ERP |
|---|---|---|
| **Mốc tiến độ (milestone)** | Thời điểm dự kiến hoàn tất công việc | Hoàn thành kiểm thử UAT ngày 15/8. |
| **Sản phẩm bàn giao (deliverable)** | Tài liệu hoặc kết quả công việc được tạo ra | Bộ kịch bản UAT và biên bản chạy thử. |
| **Tiêu chí qua cổng (exit criteria)** | Điều kiện phải đạt, có cách kiểm chứng rõ ràng | Mọi kịch bản UAT trọng yếu đã đạt, lỗi nghiêm trọng được xử lý. |
| **Bằng chứng (evidence)** | Hồ sơ, dữ liệu, nhật ký hoặc xác nhận chứng minh điều kiện đạt | Nhật ký thử nghiệm, kết quả đối soát và chữ ký chủ quy trình. |
| **Quyết định cổng (gate decision)** | Kết luận của cấp phê duyệt | Cho phép chuyển giai đoạn; yêu cầu khắc phục; hoặc tạm dừng. |

**Hoàn thành công việc đúng lịch không đồng nghĩa đủ điều kiện qua cổng.** Tương tự, nghiệm thu một tính năng không chứng minh ngay rằng dự án đã đạt kết quả kinh doanh. Cơ chế stage gate giúp nhận diện sớm rủi ro, ngăn lỗi lan sang giai đoạn sau, quy định người chịu trách nhiệm và lưu được dấu vết quyết định.

## 2. Cách thiết kế một điểm kiểm soát

Không có bộ cổng và ngưỡng chung áp dụng nguyên xi cho mọi tổ chức. Dự án ERP thay hệ thống kế toán lõi nhiều pháp nhân có yêu cầu kiểm soát dữ liệu và vận hành khác với triển khai một phân hệ đơn lẻ. Khi thiết kế, cần trả lời sáu câu hỏi:

1. **Quyết định gì?** Chọn giải pháp, khóa thiết kế, bắt đầu UAT hay go-live?
2. **Điều kiện nào phải đạt?** Phạm vi, tiêu chuẩn, công thức đo, ngưỡng và những ngoại lệ được phép.
3. **Ai tạo và xác minh bằng chứng?** Phân biệt người thực hiện với người kiểm tra hoặc chủ quy trình.
4. **Bằng chứng nằm ở đâu?** Báo cáo, nhật ký, mã phiên bản, kết quả đối soát, biên bản và chữ ký.
5. **Ai được quyền ra quyết định?** Người có trách nhiệm quản trị đúng với rủi ro liên quan.
6. **Nếu chưa đạt thì xử lý sao?** Chủ hành động, hạn, kiểm soát tạm thời, kiểm tra lại và cơ chế leo thang.

Phải thống nhất tiêu chí **trước khi** triển khai công việc cần nghiệm thu. Không đến cuộc họp mới nới lỏng tiêu chí để biến kết quả chưa đạt thành đạt. Mọi thay đổi tiêu chí phải có căn cứ và được cấp có thẩm quyền phê duyệt.

~~~mermaid
flowchart TD
    A[Thống nhất tiêu chí và phạm vi] --> B[Thu thập bộ bằng chứng]
    B --> C[Kiểm chứng bởi chủ trách nhiệm]
    C --> D{Đủ bằng chứng và đạt yêu cầu?}
    D -->|Đạt| E[GO: Phê duyệt chuyển giai đoạn]
    D -->|Tồn tại được phép chấp nhận| F[CONDITIONAL GO: Ghi điều kiện]
    D -->|Không đạt| G[NO-GO: Tạm dừng và sửa]
    F --> H[Theo dõi, retest, xác nhận điều kiện]
    H --> I{Điều kiện đã đóng?}
    I -->|Có| E
    I -->|Không| G
    G --> B
~~~

Một quyết định có điều kiện phải nêu rõ phạm vi được phép tiếp tục và việc nào bị khóa, ai nhận rủi ro, thời hạn khắc phục và ai kiểm tra lại. Không dùng conditional GO để bỏ qua các điều kiện mà quy định hoặc chính sách của tổ chức không cho phép miễn trừ.

## 3. Bản đồ các cổng kiểm soát của dự án ERP

Bảng sau là **mô hình tham khảo để học tập**. Mã G0–G8 chỉ là ký hiệu minh họa, có thể gộp hoặc tách theo pháp nhân, cơ sở, quốc gia hoặc từng đợt triển khai.

| Cổng | Quyết định trọng tâm | Bằng chứng chính | Người phê duyệt tiêu biểu |
|---|---|---|---|
| **G0 – Khởi động/đầu tư** | Có mục tiêu, phạm vi, nguồn lực và quản trị đủ rõ để thực hiện? | Business case, project charter, baseline/KPI, kế hoạch, ngân sách, RACI | Nhà tài trợ, ban chỉ đạo |
| **G1 – Lựa chọn giải pháp** | Chọn sản phẩm, đối tác và phương án triển khai nào? | Yêu cầu, demo theo tình huống, ma trận đánh giá, đánh giá tổng chi phí và rủi ro | Ban chỉ đạo, nghiệp vụ, CNTT, mua sắm |
| **G2 – Thiết kế/fit–gap** | Quy trình tương lai, phương án xử lý chênh lệch và kiến trúc đã được thống nhất? | Blueprint, fit–gap log, thiết kế dữ liệu, tích hợp, phân quyền, yêu cầu kiểm thử | Chủ quy trình, chủ CNTT/bảo mật |
| **G3 – Sẵn sàng SIT** | Cấu hình, phát triển, môi trường và dữ liệu thử đủ ổn định? | Unit test, phiên bản build, cấu hình, kết nối, kế hoạch SIT | Trưởng kỹ thuật, trưởng kiểm thử |
| **G4 – Hoàn tất SIT** | Hệ thống và giao dịch tích hợp đủ ổn định để nghiệp vụ nghiệm thu? | Nhật ký SIT, lỗi/retest, đối soát nguồn–đích, báo cáo bao phủ | Trưởng kiểm thử, CNTT/tích hợp |
| **G5 – Nghiệm thu UAT** | Người dùng đã xác nhận quy trình và kiểm soát nghiệp vụ sử dụng được? | Biên bản UAT, kết quả kịch bản, xác nhận chủ quy trình, xử lý lỗi | Chủ quy trình nghiệp vụ |
| **G6 – Sẵn sàng go-live** | Dữ liệu, cutover, vận hành, quyền và ứng cứu đã sẵn sàng? | Diễn tập chuyển đổi, đối soát migration, quyền, sao lưu/khôi phục, go/no-go pack | Ban chỉ đạo/nhà tài trợ được ủy quyền |
| **G7 – Ổn định production** | Giao dịch thật và hỗ trợ sau go-live trong giới hạn kiểm soát? | Đối soát sau cutover, nhật ký giao dịch, sự cố, số liệu vận hành | Chủ nghiệp vụ, CNTT, hỗ trợ |
| **G8 – Bàn giao/hypercare** | Có thể chuyển sang hỗ trợ thường xuyên và theo dõi lợi ích dài hơn? | Runbook, SLA, backlog, biên bản bàn giao, kế hoạch KPI sau go-live | Chủ dịch vụ/hệ thống, ban chỉ đạo |

Mỗi lần qua cổng nên có một **biên bản quyết định duy nhất**, tham chiếu đến các bằng chứng chi tiết. Trong dự án nhỏ có thể gộp cuộc họp G3/G4, nhưng vẫn phải phân biệt tiêu chí “đủ sẵn sàng để thử” với “đã thử và đạt”.

## 4. Bằng chứng chi tiết theo giai đoạn

### G0 – Mục tiêu và phạm vi được chấp thuận

Trước khi dành ngân sách lớn cho giải pháp, cần lập hồ sơ nêu **vấn đề kinh doanh**, nguyên nhân đang khảo sát, KPI baseline và mức mục tiêu, chủ sở hữu kết quả, nhóm người dùng/pháp nhân/phân hệ trong phạm vi, những việc bị loại trừ, lịch và nguồn lực.

Bằng chứng tối thiểu:

- **Business case:** lợi ích kỳ vọng, giả định, tổng chi phí đầu tư–vận hành, rủi ro và phụ thuộc.
- **Project charter:** mục tiêu, phạm vi, thời gian, các bên tham gia, ngân sách và thẩm quyền thay đổi.
- **Sổ đăng ký rủi ro, quyết định và phụ thuộc:** rủi ro dữ liệu, tích hợp, nhân sự, pháp lý nếu có.
- **Cơ chế quản trị:** ban chỉ đạo, PMO, chủ quy trình, RACI và chính sách quản lý thay đổi.
- **Kế hoạch cổng:** tiêu chí và người phê duyệt dự kiến cho từng giai đoạn sau.

**Câu hỏi cổng:** Nếu ERP go-live đúng ngày nhưng không rút ngắn thời gian khóa sổ, ai sẽ đo và xử lý chênh lệch giữa kết quả thực tế với KPI? Nếu chưa xác định chủ lợi ích, G0 vẫn còn thiếu.

### G1 – Lựa chọn giải pháp dựa trên bằng chứng

Không chỉ nhìn vào bộ slide sản phẩm. Hãy yêu cầu demo hoặc proof of concept theo các luồng **bán hàng–kho–kế toán**, **mua hàng–thanh toán**, báo cáo, phân quyền và xử lý ngoại lệ của doanh nghiệp.

Gói bằng chứng gồm: ma trận yêu cầu/khả năng đáp ứng; kết quả dùng thử có người dùng xác nhận; khoảng trống cần cấu hình, tích hợp hoặc phát triển; đánh giá kiến trúc, bảo mật, khả năng vận hành; phương án di chuyển dữ liệu; năng lực triển khai của đối tác; tổng chi phí sở hữu và rủi ro hợp đồng.

Nếu tính năng trọng yếu được hứa hẹn phát triển sau, phải lưu **phụ thuộc, thời điểm bàn giao, cách kiểm thử, trách nhiệm và phương án dự phòng**. Không đánh dấu “đáp ứng sẵn” đối với yêu cầu đang cần tích hợp hoặc tùy chỉnh.

### G2 – Thiết kế và fit–gap được xác nhận

Đây là lúc chốt cách vận hành tương lai trước khi cấu hình sâu.

1. **Blueprint/to-be process:** sơ đồ quy trình liên phòng ban, điểm bàn giao, vai trò, phê duyệt, ngoại lệ và mẫu chứng từ.
2. **Fit–gap register:** mỗi yêu cầu được phân loại đáp ứng sẵn, cấu hình, sửa quy trình, tích hợp, phát triển mới hoặc hoãn; có tác động và quyết định được ký.
3. **Thiết kế tích hợp:** nguồn/đích, trường dữ liệu, nhịp đồng bộ, điều kiện retry, chống tạo trùng, phát hiện lỗi và đối soát.
4. **Thiết kế dữ liệu:** danh mục khách hàng, nhà cung cấp, mã hàng, tài khoản kế toán; quy tắc ánh xạ, làm sạch, di chuyển số dư và giao dịch còn mở.
5. **Ma trận quyền:** vai trò, quyền thao tác, quyền phê duyệt, tài khoản đặc quyền, phân tách nhiệm vụ (SoD) và nhật ký truy vết.
6. **Yêu cầu phi chức năng:** hiệu năng, bảo mật, tính sẵn sàng, sao lưu, khôi phục và vận hành.
7. **Truy vết:** yêu cầu kinh doanh → thiết kế → ca kiểm thử → bằng chứng nghiệm thu.

Ví dụ, nếu bộ phận bán hàng muốn điều chỉnh đơn sau xác nhận còn kế toán yêu cầu bảo toàn lịch sử, hai bên phải chốt quy tắc hủy/sửa và hệ quả ghi sổ ngay ở G2. Tranh cãi về cách xác định doanh thu hoặc quyền phê duyệt không nên để đến UAT mới giải quyết.

### G3 – Sẵn sàng kiểm thử tích hợp

Để cho phép chạy SIT (System Integration Testing), cần có: cấu hình và mã nguồn đúng phiên bản, kết quả thử cấp thành phần, kết quả kết nối và smoke test, môi trường và dữ liệu thử, quyền của tài khoản thử, bộ ca SIT đã duyệt, kế hoạch xử lý lỗi và khả năng tái tạo/khôi phục cấu hình.

Nếu một giao diện lõi chưa gửi được dữ liệu hoặc không xác định được build đã thử, bằng chứng G3 chưa đầy đủ. Sự khác biệt giữa môi trường SIT và production phải được ghi lại để đánh giá tác động.

### G4 – Hoàn tất kiểm thử SIT xuyên phòng ban

SIT chứng minh các phân hệ và ứng dụng tích hợp hoạt động với nhau, bao gồm cả ngoại lệ. Gói bằng chứng nên chứa:

- Danh sách ca được liên kết đến yêu cầu; luồng đầu–cuối và trường hợp hoàn trả, hủy đơn, lỗi kết nối, gửi lại dữ liệu.
- Kết quả từng ca: đầu vào, kết quả mong đợi, kết quả thực tế, người chạy, thời gian, build và trạng thái.
- Đối soát số lượng, giá trị, trạng thái hoặc bút toán giữa hệ thống gửi và nhận.
- Nhật ký lỗi theo mức độ, nguyên nhân, người sửa, retest, kiểm thử hồi quy và ảnh hưởng còn lại.
- Kết quả hiệu năng hoặc tải theo phạm vi/tiêu chuẩn đã thỏa thuận.

Ví dụ, đơn từ thương mại điện tử vào ERP phải được ghi nhận một lần, giữ tồn đúng, tạo giao hàng và hạch toán theo quy trình. Phải kiểm tra trường hợp API timeout rồi gửi lại để phát hiện đơn trùng hoặc ghi thiếu.

**SIT đạt** nghĩa là giải pháp đủ tin cậy cho người dùng kiểm tra nghiệp vụ; chưa thay thế việc người dùng trực tiếp xác nhận trong UAT.

### G5 – Nghiệm thu nghiệp vụ UAT

UAT (User Acceptance Testing) là kiểm chứng quy trình bằng người dùng đại diện, với tình huống gần hoạt động thực tế. Bộ hồ sơ cần có phạm vi UAT, danh sách vai trò và kịch bản, minh chứng giao dịch/chứng từ/bút toán, lỗi và kết quả retest, biên bản chủ quy trình ký, hướng dẫn và tình trạng đào tạo.

Các ca quan trọng nên chạy xuyên phòng ban: bán hàng đặt đơn → kho xác nhận → giao hàng → kế toán lập hóa đơn/ghi sổ; hoặc mua hàng đề nghị → duyệt theo hạn mức → nhận hàng → đối chiếu hóa đơn → thanh toán. Ngoại lệ như trả hàng, duyệt vượt hạn mức và giao dịch bị từ chối cần được bao phủ.

Nhà triển khai không thể tự ký thay chủ quy trình để xác nhận phù hợp nghiệp vụ. Nếu vẫn còn lỗi, biên bản phải ghi mức độ, tác động, cách xử lý và người chấp thuận rủi ro.

### G6 – Sẵn sàng chuyển đổi và go/no-go

Đây là cổng quan trọng nhất trước khi giao dịch thật chạy trên ERP. Bộ hồ sơ cần giải quyết đồng thời:

| Nhóm bằng chứng | Phải chứng minh được |
|---|---|
| Kiểm thử | SIT/UAT đạt ngưỡng; lỗi chưa đóng có mức độ, tác động và phê duyệt xử lý. |
| Di chuyển và đối soát dữ liệu | Số dư, tồn kho, công nợ, đơn còn mở và dữ liệu chủ được kiểm tra đúng phạm vi; mọi sai lệch có lời giải. |
| Diễn tập cutover | Các bước khóa dữ liệu, sao lưu, trích xuất, tải, đối soát, mở giao dịch đã chạy trong cửa sổ thời gian dự kiến. |
| Phân quyền, kiểm soát | Quyền theo vai trò, phân tách nhiệm vụ, tài khoản đặc quyền, log và ngoại lệ được kiểm tra. |
| Tích hợp production | Kết nối đích, định tuyến, giám sát lỗi, hàng đợi, cơ chế gửi lại và người trực được xác nhận. |
| Khôi phục và sự cố | Bản sao lưu có thể khôi phục theo kịch bản áp dụng; điều kiện dừng/chuyển hướng và người kích hoạt được xác định. |
| Người dùng và hỗ trợ | Người dùng được đào tạo, có hướng dẫn; helpdesk, nhóm hỗ trợ và nhà cung cấp có lịch trực, kênh báo lỗi, tuyến leo thang. |
| Phê duyệt | Chủ nghiệp vụ, dữ liệu, tài chính, CNTT và người chịu rủi ro xác nhận theo thẩm quyền. |

**Tải dữ liệu thành công không có nghĩa dữ liệu đúng.** Cần đối soát cả tổng bản ghi/tổng giá trị lẫn chi tiết theo khách hàng, nhà cung cấp, mã hàng, kho, tài khoản, kỳ và trạng thái giao dịch. Phải biết khoản nào chưa khớp, vì sao và ai chịu trách nhiệm xử lý.

Tương tự, **có file sao lưu không chứng minh có thể khôi phục**. Cần kết quả diễn tập khôi phục phù hợp rủi ro, mục tiêu thời gian khôi phục và mất dữ liệu được chấp nhận. Hội đồng go/no-go phải xem phiên bản và thời điểm của bằng chứng sát với thời điểm chuyển đổi thực tế.

### G7 – Kiểm soát giao dịch thật sau go-live

Khi mở production, cần theo dõi các giao dịch trọng yếu trong những ngày đầu: đơn bán, xuất nhập kho, mua hàng, hóa đơn, bút toán, công nợ, giao diện ngoài ERP. Bằng chứng gồm nhật ký xử lý, tổng giao dịch đã đối soát, số lượng lỗi/việc bị kẹt, thời gian khắc phục, độ chính xác báo cáo và xác nhận của chủ vận hành.

Phải tách **sự cố ngăn giao dịch hoặc sai tài chính** với yêu cầu hỗ trợ thao tác. Việc sửa lỗi production phải được ghi nhận thay đổi, kiểm thử phù hợp và đánh giá tác động lên dữ liệu.

### G8 – Bàn giao khỏi hypercare và xác nhận kết quả

Hypercare là giai đoạn tăng cường hỗ trợ sau go-live. Điều kiện kết thúc cần dựa vào mức ổn định đã thống nhất, không chỉ theo số ngày đã trôi qua.

Hồ sơ bàn giao gồm runbook, sơ đồ tích hợp, hướng dẫn sự cố, ma trận quyền, tài liệu sao lưu/khôi phục, backlog và chủ xử lý, SLA/OLA nếu áp dụng, lịch trực, bàn giao năng lực cho đội vận hành và chữ ký tiếp nhận. Các lỗi chưa đóng phải có người tiếp nhận và thời hạn.

Theo dõi **lợi ích kinh doanh** như thời gian khóa sổ, sai lệch tồn, tỷ lệ đơn cần sửa, năng suất phê duyệt và mức xử lý trên ERP thường tiếp tục trong kỳ 30/60/90 ngày hoặc chu kỳ phù hợp. Ký bàn giao không tự động đồng nghĩa đã đạt toàn bộ KPI.

## 5. Vai trò: ai tạo bằng chứng và ai phê duyệt?

Nên áp dụng RACI: R là người thực hiện, A là người chịu trách nhiệm cuối, C là người được tham vấn, I là người nhận thông tin. Mỗi quyết định cần có **một chủ chịu trách nhiệm cuối**, kể cả khi nhiều bên cùng ký xác nhận phần việc.

| Nội dung | Người tạo/kiểm tra | Người có trách nhiệm chấp thuận chính |
|---|---|---|
| Mục tiêu, phạm vi, ngân sách | PMO, các bộ phận, tài chính | Nhà tài trợ/ban chỉ đạo |
| Blueprint, fit–gap, UAT | BA, tư vấn ERP, key users | Chủ quy trình nghiệp vụ |
| Kiến trúc và tích hợp | Trưởng kỹ thuật, kiến trúc sư, nhà triển khai | Chủ trách nhiệm CNTT |
| Ma trận quyền và SoD | Chủ quy trình, CNTT, bảo mật/kiểm soát | Chủ kiểm soát được ủy quyền |
| Di chuyển/đối soát số dư | Nhóm migration, kế toán, kho, chủ dữ liệu | Chủ dữ liệu; kế toán trưởng với số dư tài chính |
| Go/no-go | PMO tổng hợp, mọi nhóm xác nhận | Ban chỉ đạo/nhà tài trợ theo quy chế |
| Bàn giao vận hành | Nhóm dự án và hỗ trợ | Chủ hệ thống và chủ dịch vụ |

Người cấu hình hệ thống có thể cung cấp kết quả thử nhưng không nên tự phê duyệt độc lập tính đúng đắn của số dư công nợ thay kế toán trưởng. Với tổ chức nhỏ, nếu không thể tách người, cần kiểm soát bù trừ được chấp thuận và lưu dấu vết.

## 6. Chuẩn hóa gói bằng chứng cho mỗi cổng

Một **gate evidence pack** nên có các trường:

| Trường bắt buộc | Nội dung và cách kiểm tra |
|---|---|
| Gate ID, phạm vi | Đợt triển khai, pháp nhân, kho, phân hệ và quyết định xin phê duyệt. |
| Tiêu chí chấp nhận | Các điều kiện đo được đã được duyệt trước, định nghĩa “trọng yếu” và mức độ lỗi. |
| Nguồn và phiên bản | Tệp, hệ thống quản lý yêu cầu/kiểm thử, build, mapping, môi trường, ngày giờ chốt. |
| Phép đo và mẫu số | Đếm số ca thử, số bản ghi, thời gian thực tế; nêu quy tắc loại trừ. |
| Kết quả và bằng chứng | Báo cáo, nhật ký, đối soát, biên bản có thể truy ngược về từng tiêu chí. |
| Người kiểm chứng | Chủ dữ liệu, chủ nghiệp vụ, người chạy thử và vai trò kiểm tra độc lập nếu cần. |
| Vấn đề còn mở | Mã lỗi, tác động, mức độ, người sửa, biện pháp tạm thời, hạn kiểm tra lại. |
| Biên bản quyết định | GO, CONDITIONAL GO hoặc NO-GO; lý do, phạm vi, người ký, ngày giờ. |
| Hành động sau cổng | Người thực hiện, hạn, điều kiện đóng và liên kết retest/xác nhận. |

Bằng chứng tốt phải **đầy đủ phạm vi, đáng tin cậy, đúng phiên bản và có người chịu trách nhiệm**. Ảnh chụp “Completed” không đủ để chứng minh đã đối soát 100% số dư; cần số kiểm soát, chi tiết sai lệch và xác nhận của người có trách nhiệm. Đối với kiểm thử, phải lưu được đầu vào, kết quả kỳ vọng, thực tế, build và mã lỗi.

### Chuỗi truy vết từ mục tiêu đến quyết định

~~~text
BG-01: Đơn bán bị sửa do tồn kho không chính xác
  KPI-01: Tỷ lệ đơn sửa do sai tồn <= 3% sau 90 ngày
    REQ-018: Cập nhật tồn bán được theo quy tắc nghiệp vụ
      DES-018: Thiết kế quy trình kho - bán hàng - kênh online
      INT-007: Đồng bộ đơn/giữ tồn và cơ chế retry an toàn
      SIT-014: Gửi lại yêu cầu không tạo đơn trùng
      UAT-021: Kiểm tra hết hàng, hoàn hàng, điều chỉnh
      G6-EV-012: Bằng chứng kiểm thử/đối soát phục vụ go-live
~~~

Đây là các mã giả định minh họa. Dự án thực tế nên quản lý mã nhất quán trên yêu cầu, thiết kế, kiểm thử, lỗi và quyết định cổng để có thể kiểm chứng ngược thay vì tìm thủ công nhiều tệp.

## 7. Tiêu chí định lượng, phân cấp lỗi và ngưỡng chấp nhận

Tiêu chí phải xác định rõ **tử số, mẫu số, phạm vi, người xác minh và thời điểm đo**. Những ngưỡng sau hoàn toàn **giả định**, chỉ để minh họa cách định nghĩa:

| Gate | Tiêu chí minh họa | Điều cần giải thích thêm |
|---|---|---|
| G2 | 100% yêu cầu trọng yếu có quyết định fit–gap | Tiêu chuẩn phân loại trọng yếu, tác động và yêu cầu bị hoãn. |
| G4 | 100% ca SIT trọng yếu đạt, không còn Sev1 chưa xử lý | Không tính ca chưa chạy/bị chặn là đạt; cách phân cấp lỗi. |
| G5 | 100% ca UAT trọng yếu đạt, chủ quy trình ký xác nhận | Có bao phủ vai trò, ngoại lệ, phân hệ và quy trình thật? |
| G6 | 100% số dư trọng yếu được đối soát theo tiêu chí đã ký | Mức sai lệch nào được chấp nhận, với người nào phê duyệt? |
| G6 | Cutover diễn tập hoàn tất trong 10 giờ, có 2 giờ dự phòng | Khối lượng dữ liệu, thứ tự phụ thuộc và môi trường có đại diện? |
| G7 | Không có giao dịch tài chính trọng yếu tồn đọng quá hạn | Định nghĩa trọng yếu, hạn, nguồn báo cáo. |
| G8 | Các sự cố còn lại đủ điều kiện tiếp nhận trong hỗ trợ thường xuyên | Chủ xử lý, SLA, hướng dẫn vận hành và năng lực đội hỗ trợ. |

Phân loại lỗi thường tách: **Sev1/Critical** (quy trình lõi dừng, sai số liệu tài chính trọng yếu, mất an toàn dữ liệu/kiểm soát); **Sev2/High** (ảnh hưởng đáng kể, có thể có phương án tạm thời); **Sev3/Medium** và **Sev4/Low** (ảnh hưởng hạn chế). Tuy nhiên, phải dùng định nghĩa do dự án phê duyệt. Một lỗi bút toán nghiêm trọng có thể nguy hiểm hơn hàng chục lỗi giao diện.

Đừng chỉ nhìn tỷ lệ test passed; nếu 95/100 ca đạt nhưng 5 ca chưa đạt đều liên quan thanh toán và đối soát thì cổng vẫn có thể là NO-GO. Một điều kiện đạt cũng không bù trừ điều kiện bắt buộc chưa đạt.

## 8. Ví dụ: go-live bị chặn bởi chênh lệch dữ liệu

Giả sử doanh nghiệp phân phối triển khai ERP cho **một pháp nhân, hai kho** và kênh bán hàng online. Trong diễn tập cutover, nhóm ghi nhận số liệu **giả định**:

| Hạng mục | Hệ thống cũ | Sau tải ERP | Đánh giá |
|---|---:|---:|---|
| Đơn hàng còn mở | 840 đơn | 840 đơn | Tổng số khớp; vẫn phải kiểm tra trạng thái và giá trị. |
| Số lượng hàng tồn | 8.000 đơn vị | 8.000 đơn vị | Tổng lượng khớp; chưa chứng minh đúng từng SKU–kho. |
| Giá trị hàng tồn | 1.200.000.000 đồng | 1.198.000.000 đồng | **Chênh 2.000.000 đồng**, cần điều tra. |
| Mã hàng thuộc phạm vi | 1.200 mã | 1.200 mã | Số bản ghi khớp nhưng có hai mã nghi sai đơn vị tính. |
| Thời gian chuyển đổi | Cửa sổ 10 giờ | Thực tế 9 giờ 20 phút | Đạt mốc thời gian dự kiến nếu khối lượng đại diện. |

Việc khớp tổng lượng nhưng lệch giá trị cho thấy cần **đối soát chi tiết** theo SKU, kho, đơn vị tính, quy tắc định giá và kỳ số liệu. Đội migration điều tra hai mã, xác minh nguyên nhân, sửa mapping hoặc dữ liệu nguồn, tải lại phạm vi bị ảnh hưởng, kiểm tra hồi quy và lưu báo cáo đối soát mới.

Nếu tiêu chí G6 đã thống nhất là **không còn sai lệch giá trị tồn chưa giải thích**, thì quyết định lúc này là **NO-GO với chuyển đổi production**. Kết quả thời gian chuyển đổi tốt không thay thế tiêu chí tài chính. Việc chấp nhận sai lệch, nếu quy định cho phép, cần do người có thẩm quyền quyết định trên cơ sở số liệu và ảnh hưởng được giải thích, không phải vì “chỉ chênh một tỷ lệ nhỏ”.

Bằng chứng để xem xét lại G6:

1. Phiếu MIG-017: hai mã nghi sai, nguyên nhân, người sửa, phiên bản mapping và biện pháp kiểm soát.
2. Báo cáo tải lại và đối soát số lượng/giá trị theo tổng và SKU–kho; nếu đã sửa hoàn toàn, tổng giá trị ERP phải khớp số 1.200.000.000 đồng của nguồn đã kiểm chứng.
3. Retest các giao dịch ảnh hưởng, bao gồm đơn mở, tồn và bút toán; ghi rõ không tạo sai lệch mới.
4. Ký xác nhận của quản lý kho và kế toán trưởng; biên bản cổng G6 mới có thời điểm, kết quả và quyết định.

## 9. Cách ra quyết định và quản lý ngoại lệ

Ba trạng thái phổ biến:

- **GO:** các điều kiện bắt buộc đã đạt, đủ bằng chứng, phạm vi được phép tiếp tục rõ ràng.
- **CONDITIONAL GO:** còn tồn tại được quy chế cho phép chấp nhận; có người nhận rủi ro đúng thẩm quyền, giới hạn công việc, kiểm soát bù trừ, hạn đóng và cách xác minh.
- **NO-GO:** điều kiện quan trọng chưa đạt hoặc thiếu bằng chứng; phải khắc phục rồi đánh giá lại cổng.

Mẫu biên bản tóm tắt:

~~~text
Gate ID / phạm vi      : G6 / ERP wave 1 / pháp nhân A / hai kho
Ngày, giờ             : [thời điểm]
Phiên bản giải pháp   : [build, cấu hình, mapping, dữ liệu]
Tiêu chí              : [các ngưỡng đã được phê duyệt]
Bằng chứng            : [mã/đường dẫn hồ sơ, người xác nhận]
Tiêu chí chưa đạt     : [mô tả, mức độ ảnh hưởng]
Quyết định            : GO | CONDITIONAL GO | NO-GO
Điều kiện, hành động  : [ai làm, làm gì, hạn, retest]
Người nhận rủi ro     : [chức danh được ủy quyền]
Người phê duyệt       : [chức danh, thời điểm, xác nhận]
Tái xem xét           : [thời điểm và điều kiện]
~~~

Mọi thay đổi sau SIT/UAT về cấu hình, quyền, mapping hoặc tích hợp phải đánh giá tác động lên bằng chứng đã duyệt, lập kế hoạch kiểm thử hồi quy và tái phê duyệt khi cần. Không xóa lỗi khỏi sổ theo dõi để tạo báo cáo “không còn lỗi”; phải giữ trạng thái, nguồn gốc và bằng chứng đóng lỗi.

## 10. Bảng theo dõi cổng cho ban chỉ đạo

Một bảng điều hành hữu ích ưu tiên quyết định và chênh lệch so với tiêu chí:

| Gate | Thời điểm dự kiến | Bằng chứng hiện có | Vấn đề cản trở | Trạng thái |
|---|---|---|---|---|
| G2 – Thiết kế | Tuần 8 | Blueprint đã ký, còn hai quyết định fit–gap | GAP-024 và GAP-031 chưa chốt | Chưa đạt |
| G4 – SIT | Tuần 16 | 48/50 ca trọng yếu đạt | Hai ca cần retest | Chưa đạt |
| G5 – UAT | Tuần 20 | Chưa thực hiện | Phụ thuộc kết quả G4 | Chưa đánh giá |
| G6 – Go/no-go | Tuần 24 | Chưa tổng hợp | Phụ thuộc UAT, migration và cutover | Chưa đánh giá |

Tất cả số liệu trong bảng chỉ minh họa. Bảng cần dẫn tới hồ sơ gốc, tên người xác nhận, phiên bản mới nhất và thời điểm họp. Trong cuộc họp, trình bày theo thứ tự: **quyết định cần xin → tiêu chí → bằng chứng → chênh lệch → rủi ro → khuyến nghị → người chịu trách nhiệm**.

## 11. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Mở cổng theo lịch thay vì chất lượng | Đẩy tồn tại sang giai đoạn sau | Chỉ quyết định sau khi đối chiếu từng tiêu chí và chứng cứ. |
| Nhà triển khai tự ký nghiệm thu mọi hạng mục | Không có sự xác nhận độc lập | Chủ nghiệp vụ, chủ dữ liệu và người chịu kiểm soát ký phần của mình. |
| Tiêu chí “tài liệu hoàn tất” quá chung | Không biết đạt đến mức nào | Quy định phạm vi, số liệu, công thức, phiên bản và chủ xác nhận. |
| Chỉ đối soát tổng số bản ghi hoặc tổng tiền | Có thể bỏ sót sai theo khách hàng, SKU, kho | Kiểm tra cả tổng kiểm soát lẫn các chiều chi tiết trọng yếu. |
| SIT/UAT không gắn phiên bản hệ thống | Thay đổi sau thử làm mất hiệu lực bằng chứng | Lưu build/mapping/môi trường, đánh giá và retest phần bị tác động. |
| Conditional GO không có người theo dõi | Tồn tại chuyển thành sự cố production | Ghi chủ xử lý, kiểm soát, hạn và điều kiện buộc kiểm tra lại. |
| Chỉ kiểm tra phần mềm | Nhân viên không xử lý được phát sinh sau go-live | Đưa đào tạo, hướng dẫn, phương án khôi phục và bàn hỗ trợ vào G6–G8. |
| Ký bàn giao là tuyên bố đạt mọi lợi ích | Không phát hiện KPI vận hành chưa cải thiện | Theo dõi lợi ích sau go-live theo kỳ đã phê duyệt. |

## 12. Bài tập tự đánh giá

**Tình huống giả định:** Công ty bán lẻ chuẩn bị qua G6 để triển khai ERP cho ba cửa hàng và một kho. Tiêu chí đã được ban chỉ đạo thông qua gồm: **40/40 ca UAT trọng yếu phải đạt; công nợ và tồn kho đối soát, không còn sai lệch chưa giải thích; diễn tập cutover không vượt 8 giờ; các vai trò có quyền duyệt thanh toán không vi phạm nguyên tắc phân tách nhiệm vụ**.

Kết quả thực tế:

- 39/40 ca UAT trọng yếu đạt; ca hoàn hàng và hoàn tiền chưa đạt.
- Công nợ đã đối soát; tồn kho còn chênh 12.000.000 đồng chưa xác định nguyên nhân.
- Diễn tập cutover hoàn thành trong 7 giờ 30 phút.
- Một tài khoản còn có thể vừa tạo vừa duyệt thanh toán; đội kỹ thuật dự kiến sửa quyền nhưng chưa retest.

**Yêu cầu:** (1) Ra quyết định G6 và nêu bằng chứng thiếu; (2) xác định người phải xác nhận các hạng mục; (3) lập danh sách hành động để đánh giá lại; (4) nếu đề xuất conditional GO, xác định những điều kiện bắt buộc phải xem xét.

### Gợi ý tự đối chiếu

Quyết định hợp lý theo tiêu chí đã nêu là **NO-GO**. Ba điều kiện chưa đạt là UAT hoàn trả/hoàn tiền, tồn kho chưa đối soát và xung đột quyền duyệt thanh toán. Cutover đúng thời gian không bù được ba lỗi còn lại.

Chủ quy trình bán hàng/hoàn trả ký kết quả retest UAT; quản lý kho và kế toán xác nhận đối soát sau khi xử lý chênh lệch; chủ kiểm soát tài chính, bảo mật và CNTT xác nhận quyền đã sửa và kiểm thử lại. PMO tổng hợp hồ sơ; ban chỉ đạo theo phân quyền ra quyết định mới.

Nếu cân nhắc conditional GO, phải xác định quy chế có cho phép miễn trừ các điều kiện này không, ai có quyền nhận rủi ro, tác động giao dịch và tài chính, kiểm soát bù trừ, phạm vi được chạy, hạn đóng và bằng chứng tái kiểm tra. Với các điều kiện **bắt buộc và chưa đạt** trong tình huống, không thể tự gắn nhãn conditional GO chỉ để giữ lịch.

## 13. Checklist trước phiên họp cổng

- [ ] Cổng, quyết định xin phê duyệt và phạm vi đã nêu rõ.
- [ ] Tiêu chí chấp nhận và ngưỡng rủi ro được thống nhất trước khi đo.
- [ ] Bằng chứng có nguồn, phiên bản, ngày/giờ, người thực hiện và người xác minh.
- [ ] Kết quả thử nghiệm bao phủ giao dịch thường, ngoại lệ, các phòng ban và hệ thống liên quan.
- [ ] Dữ liệu và tích hợp đã đối soát phù hợp với mức độ quan trọng của nghiệp vụ.
- [ ] Quyền, kiểm soát nội bộ, sao lưu/khôi phục và hỗ trợ vận hành đã được xem xét.
- [ ] Lỗi chưa đóng có chủ xử lý, tác động, mức độ, hạn và kế hoạch retest.
- [ ] Người phê duyệt đúng thẩm quyền; biên bản có quyết định, lý do và phạm vi.
- [ ] Mọi thay đổi sau kiểm thử đã được đánh giá ảnh hưởng và chạy lại thử nghiệm cần thiết.
- [ ] Điều kiện còn mở được bàn giao theo dõi đến khi có bằng chứng hoàn thành.

**Nguyên tắc xuyên suốt:** chuyển mỗi giai đoạn triển khai ERP bằng một **quyết định có thẩm quyền**, dựa trên **tiêu chí đo được** và **bằng chứng có thể truy vết**. Cách làm này kết nối quản trị dự án với chất lượng giải pháp và khả năng vận hành thực tế, từ lựa chọn sản phẩm đến hỗ trợ sau go-live.
