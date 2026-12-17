# Tài liệu thao tác, tình huống ngoại lệ và hướng dẫn xử lý lỗi

## 1. Mục tiêu của tài liệu đào tạo và vận hành ERP

Trong dự án **ERP_IMPLEMENTATION**, người dùng cần biết quy trình mới, thao tác đúng trên hệ thống, nhận diện trạng thái chứng từ và xử lý các tình huống không đi theo luồng thông thường. Một buổi đào tạo có thể giúp người dùng hiểu chức năng, nhưng khi làm việc thật họ vẫn cần tài liệu có thể tra cứu ngay tại bước cần thực hiện. Nếu tài liệu chỉ mô tả luồng chuẩn, người dùng dễ lúng túng khi gặp hóa đơn bị block, tồn kho không đủ, đơn hàng bị giữ, interface chưa phản hồi hoặc giao dịch bị từ chối.

**Tài liệu thao tác, tình huống ngoại lệ và hướng dẫn xử lý lỗi** là bộ tài liệu có cấu trúc, mô tả ai thực hiện công việc, mục đích và điều kiện đầu vào, các bước thao tác, kết quả mong đợi, điểm kiểm soát, cách xử lý ngoại lệ, cách thu thập bằng chứng và tuyến hỗ trợ. Bộ tài liệu phải bám sát quy trình đã được phê duyệt và phiên bản hệ thống được triển khai.

Mục tiêu là giúp người dùng hoàn thành công việc nhất quán, giảm lỗi thao tác, bảo vệ kiểm soát nội bộ và giải quyết sự cố theo cách an toàn. Tài liệu cần đủ rõ để người dùng thực hiện nhiệm vụ thường ngày, nhưng cũng phải nói rõ khi nào họ dừng thao tác và chuyển cho người có thẩm quyền.

Sau bài học, người học có thể:

1. Phân loại và lựa chọn đúng loại tài liệu cho từng nhóm người dùng.
2. Xây dựng SOP, work instruction, quick reference và troubleshooting guide.
3. Mô tả luồng chuẩn, điều kiện tiên quyết, kết quả và kiểm soát.
4. Thiết kế hướng dẫn cho tình huống ngoại lệ và lỗi phổ biến.
5. Chuẩn hóa ảnh chụp, dữ liệu mẫu, thuật ngữ, cảnh báo và thông tin nhạy cảm.
6. Quản lý owner, review, phê duyệt, phiên bản và phát hành theo release ERP.
7. Tổ chức cập nhật, đo hiệu quả sử dụng và cải tiến tài liệu từ phản hồi thực tế.

## 2. Kiến trúc bộ tài liệu

### 2.1. Các loại tài liệu và mục đích

| Loại | Câu hỏi được trả lời | Đối tượng chính | Độ chi tiết |
|---|---|---|---|
| Policy/standard | Nguyên tắc hoặc quy định nào phải tuân thủ? | Lãnh đạo, process owner, control owner | Nguyên tắc, phạm vi, trách nhiệm và kiểm soát |
| SOP (Standard Operating Procedure) | Quy trình tổng thể diễn ra như thế nào, ai chịu trách nhiệm? | Process owner, quản lý, các bộ phận tham gia | Luồng đầu-cuối, vai trò, đầu vào/đầu ra, điểm kiểm soát |
| Work instruction (WI) | Một nhiệm vụ cụ thể được thực hiện từng bước ra sao? | Nhân viên trực tiếp thao tác | Điều kiện, bước, trường dữ liệu, kết quả và lưu ý |
| Quick reference/job aid | Khi cần tra cứu nhanh, phải nhớ điều gì? | Người dùng thường xuyên | Tóm tắt, checklist, bảng quyết định hoặc phím/tác vụ |
| Exception handling guide | Khi tình huống lệch luồng chuẩn xảy ra, phải làm gì? | Người dùng, key user, supervisor | Điều kiện nhận diện, xử lý, phê duyệt và chuyển cấp |
| Troubleshooting guide | Khi gặp triệu chứng/lỗi, kiểm tra và khôi phục thế nào? | Key user, support, IT và người dùng có thẩm quyền | Triệu chứng, nguyên nhân có thể, bước chẩn đoán và escalation |
| FAQ | Câu hỏi lặp lại được trả lời thế nào? | Tất cả nhóm người dùng | Câu hỏi ngắn, câu trả lời đã xác nhận, liên kết tài liệu chuẩn |
| Training material | Người học cần hiểu và thực hành nội dung gì? | Học viên, trainer, key user | Mục tiêu, nội dung, ví dụ, bài tập và đánh giá |

Một quy trình thường cần nhiều loại tài liệu bổ trợ. SOP mô tả quy trình mua hàng; WI hướng dẫn tạo yêu cầu mua; quick reference tóm tắt các trạng thái phê duyệt; exception guide xử lý PO vượt ngân sách; troubleshooting guide hướng dẫn khi workflow không gửi được thông báo.

### 2.2. Phân cấp tài liệu

~~~text
Policy / Business Standard
          |
          v
Standard Operating Procedure (SOP)
          |
          +----------------------+
          |                      |
          v                      v
Work Instructions          Process Maps / RACI
          |
          +----------------------+
          |                      |
          v                      v
Quick References        Exception / Troubleshooting
          |
          v
FAQ / Training Exercises / Support Links
~~~

Tài liệu cấp dưới phải nhất quán với tài liệu cấp trên. Nếu WI đưa ra bước khác SOP, cần dừng phát hành và yêu cầu process owner giải quyết mâu thuẫn. FAQ không được tạo ra một quy tắc mới chỉ để trả lời nhanh.

### 2.3. Chọn đúng loại tài liệu

- Người dùng cần hiểu ai làm gì và điểm bàn giao: dùng SOP/process map.
- Người dùng cần thao tác trên một chức năng: dùng WI.
- Người dùng đã được đào tạo, cần nhắc nhanh: dùng quick reference.
- Người dùng cần xử lý trường hợp không theo luồng chuẩn: dùng exception guide.
- Người dùng thấy thông báo lỗi hoặc kết quả bất thường: dùng troubleshooting guide.
- Câu hỏi lặp có câu trả lời đã được phê duyệt: đưa vào FAQ và liên kết nguồn chuẩn.

Không dùng một tài liệu dài duy nhất cho mọi mục đích. Hãy liên kết các tài liệu để người dùng có thể bắt đầu từ hướng dẫn ngắn rồi mở phần chi tiết khi cần.

## 3. Phân tích người dùng và công việc trước khi viết

### 3.1. Xác định nhóm người đọc

Với mỗi tài liệu, xác định:

- Vai trò thực hiện: requester, buyer, AP accountant, warehouse operator, planner, approver, controller.
- Vai trò kiểm tra/phê duyệt.
- Phòng ban, pháp nhân, nhà máy, kho và ca làm việc.
- Mức độ quen thuộc với ERP và thuật ngữ.
- Tần suất thực hiện công việc.
- Quyền truy cập và dữ liệu được phép xem.
- Thiết bị và môi trường sử dụng: máy tính, thiết bị kho, thiết bị di động hoặc màn hình tại dây chuyền.

Một hướng dẫn cho nhân viên kho dùng thiết bị quét mã cần khác tài liệu cho kế toán xử lý chứng từ trên máy tính. Không giả định mọi người dùng đều có quyền hoặc giao diện giống nhau.

### 3.2. Phân tích nhiệm vụ

Trước khi viết, quan sát hoặc xác nhận:

1. Công việc bắt đầu từ sự kiện nào?
2. Người dùng cần chuẩn bị thông tin và chứng từ gì?
3. Điều kiện nào phải đạt trước khi thao tác?
4. Họ thực hiện bước nào trên ERP hoặc hệ thống liên quan?
5. Hệ thống tạo ra trạng thái, số chứng từ hoặc thông báo nào?
6. Ai tiếp nhận ở bước kế tiếp?
7. Ngoại lệ nào thường gặp?
8. Người dùng có thể tự xử lý đến đâu?
9. Khi nào phải dừng và chuyển cấp?
10. Bằng chứng nào cần lưu?

### 3.3. Phân biệt luồng chuẩn và ngoại lệ

Không nên nhồi tất cả ngoại lệ vào giữa các bước của luồng chuẩn. Tài liệu nên mô tả luồng chính rõ ràng, sau đó liên kết tới exception guide theo từng điểm quyết định. Người dùng cần biết tại bước nào họ có thể tiếp tục, tại bước nào phải dừng.

Ví dụ, quy trình nhận hàng có luồng chuẩn là đối chiếu PO, kiểm đếm, ghi nhận GR và đưa hàng vào vị trí. Nếu số lượng thực nhận vượt PO, hàng hư hỏng hoặc batch không khớp, tài liệu phải dẫn tới nhánh ngoại lệ tương ứng.

## 4. Chuẩn cấu trúc và ngôn ngữ tài liệu

### 4.1. Metadata bắt buộc

Mỗi tài liệu nên có:

| Trường | Nội dung |
|---|---|
| Document ID | Mã tài liệu duy nhất, ổn định |
| Title | Tên thể hiện nhiệm vụ/quy trình |
| Process/module | Quy trình và phân hệ liên quan |
| Audience | Nhóm người dùng |
| Owner | Process owner hoặc content owner |
| Author | Người soạn |
| Reviewer/approver | Người kiểm tra và phê duyệt |
| Version | Phiên bản tài liệu |
| Effective date | Ngày bắt đầu áp dụng |
| ERP release | Phiên bản hệ thống/cấu hình liên quan |
| Status | Draft, In review, Approved, Published, Superseded, Retired |
| Related documents | SOP, WI, form, policy, FAQ và support article liên quan |
| Classification | Mức phân loại thông tin và quyền truy cập |

Ngày sửa file không thay thế ngày hiệu lực. Người dùng cần biết phiên bản nào đang áp dụng tại đơn vị và môi trường ERP nào.

### 4.2. Nguyên tắc viết

- Dùng động từ hành động: mở, chọn, nhập, kiểm tra, lưu, gửi duyệt, đối chiếu.
- Mỗi bước mô tả một hành động chính.
- Ghi tên trường, trạng thái và nút theo giao diện đã được xác nhận.
- Nêu điều kiện đầu vào trước bước thao tác.
- Mô tả kết quả mong đợi sau bước.
- Dùng thuật ngữ nhất quán với glossary của dự án.
- Giải thích từ viết tắt ở lần xuất hiện đầu.
- Tránh câu dài, mơ hồ như “xử lý theo quy định”.
- Không dùng ảnh chụp thay cho mô tả bước hoặc điểm kiểm soát.
- Không ghi thông tin đăng nhập, mật khẩu, token hoặc dữ liệu thật nhạy cảm.

### 4.3. Cấu trúc chung của một hướng dẫn

1. Mục đích và phạm vi.
2. Đối tượng và trách nhiệm.
3. Điều kiện tiên quyết.
4. Dữ liệu/chứng từ cần chuẩn bị.
5. Các bước thực hiện.
6. Kết quả mong đợi và cách xác minh.
7. Điểm kiểm soát và lưu ý.
8. Ngoại lệ và lỗi thường gặp.
9. Bằng chứng/hồ sơ cần lưu.
10. Tài liệu liên quan và kênh hỗ trợ.

Không phải tài liệu nào cũng cần đủ mười mục, nhưng phải có đủ thông tin để người đọc thực hiện an toàn và biết giới hạn trách nhiệm.

## 5. Xây dựng SOP

### 5.1. Thành phần SOP

| Thành phần | Nội dung |
|---|---|
| Purpose | Vì sao quy trình tồn tại và kết quả cần đạt. |
| Scope | Pháp nhân, đơn vị, giao dịch và trường hợp áp dụng. |
| Definitions | Thuật ngữ và trạng thái quan trọng. |
| Roles/RACI | Ai thực hiện, kiểm tra, phê duyệt và được thông báo. |
| Trigger/input | Sự kiện bắt đầu và dữ liệu/chứng từ cần có. |
| Process steps | Luồng từ đầu đến cuối, điểm bàn giao. |
| Controls | Phê duyệt, đối chiếu, phân nhiệm, giới hạn và audit trail. |
| Exceptions | Nhánh ngoại lệ và người có thẩm quyền quyết định. |
| Outputs/records | Chứng từ, báo cáo, log và nơi lưu. |
| KPIs/SLAs | Chỉ số, thời gian xử lý và ngưỡng theo dõi. |
| References | Policy, WI, form và hệ thống liên quan. |

### 5.2. Mô tả điểm bàn giao

Mỗi điểm bàn giao cần chỉ rõ:

- Bộ phận gửi và bộ phận nhận.
- Dữ liệu/chứng từ được chuyển.
- Điều kiện để tiếp nhận.
- Trạng thái trước và sau bàn giao.
- SLA hoặc thời gian dự kiến.
- Cách xử lý khi không nhận được hoặc dữ liệu không hợp lệ.

Ví dụ, khi kho ghi nhận goods receipt, thông tin số lượng, batch, kho và chứng từ được chuyển sang quy trình kiểm tra chất lượng hoặc cập nhật tồn. Nếu hàng phải kiểm tra, tồn có thể ở trạng thái quality inspection; không được coi là available stock trước usage decision phù hợp.

### 5.3. SOP cần có process map

Sơ đồ nên làm rõ:

- Điểm bắt đầu/kết thúc.
- Hoạt động và vai trò.
- Nhánh quyết định.
- Hệ thống tạo chứng từ.
- Điểm kiểm soát và ngoại lệ.

Sơ đồ phải khớp với nội dung chữ và phiên bản quy trình. Không đưa mọi trường hợp hiếm vào một sơ đồ khiến luồng chính khó đọc; có thể tách sơ đồ ngoại lệ.

## 6. Xây dựng Work Instruction

### 6.1. Cấu trúc một bước thao tác

Mỗi bước nên có:

- **Mục đích:** người dùng đang hoàn thành việc gì.
- **Điều kiện:** quyền, dữ liệu, trạng thái hoặc chứng từ cần có.
- **Thao tác:** hành động cụ thể trên giao diện.
- **Giá trị nhập:** trường nào cần nhập, định dạng và nguồn lấy.
- **Kiểm tra:** điều gì phải xác minh trước khi lưu/gửi.
- **Kết quả:** thông báo, ID chứng từ hoặc trạng thái mong đợi.
- **Nếu không đạt:** dừng ở đâu, kiểm tra gì và chuyển ai.

Ví dụ:

| Bước | Thao tác | Kiểm tra trước khi tiếp tục | Kết quả mong đợi |
|---|---|---|---|
| 1 | Mở chức năng tạo yêu cầu mua hàng. | User thuộc đúng pháp nhân và có role requester. | Màn hình tạo yêu cầu hiển thị. |
| 2 | Chọn cost center và nhóm hàng. | Cost center còn hiệu lực và thuộc đơn vị yêu cầu. | Dữ liệu tổ chức hợp lệ. |
| 3 | Nhập vật tư/dịch vụ, số lượng và ngày cần. | Mã hàng/UOM, số lượng và ngày cần được xác nhận. | Dòng yêu cầu hợp lệ. |
| 4 | Đính kèm báo giá hoặc tài liệu theo chính sách. | File đúng loại, không chứa thông tin không được phép chia sẻ. | Hồ sơ đủ điều kiện review. |
| 5 | Kiểm tra tổng và gửi duyệt. | Ngân sách, phân quyền và thông tin bắt buộc đã đủ. | Có request ID và trạng thái chờ duyệt. |

Các tên chức năng, trường và trạng thái trong tài liệu thật phải được kiểm chứng trên đúng ERP release và cấu hình. Bảng trên là cấu trúc minh họa, không phải tên menu bắt buộc của mọi hệ thống.

### 6.2. Hướng dẫn theo vai trò

Không đưa thao tác của requester, approver và buyer vào cùng một luồng không phân biệt. Nếu cùng một màn hình có hành vi khác theo quyền, ghi rõ vai trò và điều kiện.

### 6.3. Xác minh kết quả

Sau khi hoàn tất, người dùng cần biết:

- Mã chứng từ hoặc reference nào được tạo.
- Trạng thái hiện tại là gì.
- Chứng từ đang chờ ai hoặc bước nào.
- Có cần gửi thông báo hoặc bàn giao không.
- Nơi tra cứu lịch sử và bằng chứng.

Một thông báo “Saved” không đồng nghĩa chứng từ đã được phê duyệt hoặc ghi sổ. WI phải phân biệt lưu nháp, gửi duyệt, phê duyệt, ghi sổ và hoàn tất.

## 7. Thiết kế tài liệu tình huống ngoại lệ

### 7.1. Cấu trúc exception guide

Mỗi ngoại lệ nên ghi:

1. Exception ID và tên tình huống.
2. Quy trình/bước có thể phát sinh.
3. Dấu hiệu nhận biết.
4. Điều kiện và dữ liệu cần kiểm tra.
5. Tác động nếu tiếp tục thao tác.
6. Việc người dùng được phép làm.
7. Việc phải dừng hoặc không được làm.
8. Vai trò có thẩm quyền quyết định.
9. Bằng chứng cần lưu.
10. Tuyến escalation và SLA.
11. Điều kiện để tiếp tục quy trình.
12. Cách đóng ngoại lệ và cập nhật hồ sơ.

### 7.2. Phân loại ngoại lệ

| Nhóm | Ví dụ | Hướng xử lý |
|---|---|---|
| Dữ liệu thiếu/sai | Thiếu mã nhà cung cấp, UOM hoặc cost center. | Xác minh nguồn, sửa theo master data process. |
| Sai lệch số lượng/giá trị | Invoice lệch PO/GR, nhận hàng vượt PO. | Giữ giao dịch theo tolerance và approval rule. |
| Thiếu nguồn lực | Tồn kho không đủ, ngân sách không đủ. | Kiểm tra kế hoạch, bổ sung hoặc phê duyệt thay thế. |
| Chất lượng | Hàng lỗi, batch bị cách ly. | Giữ trạng thái kiểm tra, chờ QM disposition. |
| Phê duyệt | Người duyệt vắng mặt hoặc workflow bị treo. | Dùng delegation hợp lệ, không chia sẻ tài khoản. |
| Tích hợp | Message pending, rejected hoặc duplicate. | Kiểm tra correlation ID, trạng thái nguồn/đích. |
| Kỳ kế toán | Kỳ đóng hoặc ngày ghi sổ không hợp lệ. | Chuyển Finance/controller theo quy trình. |
| Phân quyền | Người dùng không được phép thực hiện. | Kiểm tra role và yêu cầu cấp quyền chính thức. |

### 7.3. Quy tắc dừng thao tác

Tài liệu phải nêu rõ trường hợp người dùng cần dừng:

- Có nguy cơ thanh toán trùng hoặc tạo giao dịch tài chính lặp.
- Không xác định được người thụ hưởng hoặc tài khoản ngân hàng.
- Tồn kho âm hoặc batch không truy xuất được.
- Hàng chưa được QM giải phóng nhưng có thể bị xuất.
- Kỳ kế toán đã đóng.
- Hệ thống hiển thị trạng thái không rõ sau timeout.
- Người dùng phát hiện dữ liệu nhạy cảm hoặc quyền bất thường.

Không hướng dẫn người dùng retry liên tục khi không biết giao dịch trước đã thành công hay chưa. Trước khi thử lại, cần tra cứu reference/trạng thái để tránh tạo giao dịch trùng.

## 8. Xây dựng Troubleshooting Guide

### 8.1. Cấu trúc theo triệu chứng

| Thành phần | Nội dung |
|---|---|
| Symptom | Người dùng nhìn thấy điều gì? |
| Scope | Vai trò, chức năng, pháp nhân, thời điểm và môi trường bị ảnh hưởng. |
| Safety check | Có giao dịch nào đã được ghi nhận hoặc gửi đi chưa? |
| Possible causes | Các nguyên nhân có thể, sắp xếp theo thứ tự kiểm tra. |
| Diagnostic steps | Cách kiểm tra dữ liệu, trạng thái, quyền, log và dependency. |
| Resolution | Hành động được phép theo vai trò. |
| Escalation | Khi nào chuyển key user, process owner, service desk hoặc IT. |
| Evidence | Mã chứng từ, thời điểm, correlation ID và ảnh/log đã che dữ liệu. |
| Recovery validation | Cách xác minh đã khôi phục và không phát sinh giao dịch trùng. |

### 8.2. Cây quyết định xử lý lỗi

~~~text
Người dùng gặp lỗi hoặc kết quả bất thường
                  |
                  v
       Có giao dịch đã gửi/lưu chưa?
             /           \
           Có             Chưa rõ
           |                 |
           v                 v
 Tra cứu trạng thái,      Không retry ngay;
 ID và log trước         kiểm tra reference/
 khi thao tác tiếp       trạng thái qua support
           |
           v
  Có thể tự xử lý theo WI?
        /       \
      Có         Không
      |            |
      v            v
 Thực hiện      Ghi nhận evidence,
 đúng quyền     chuyển đúng owner
      |            |
      +------v-----+
             |
             v
       Xác minh kết quả
             |
       Đã khôi phục?
         /       \
       Có         Không
       |            |
       v            v
 Ghi nhận và     Escalate theo
 đóng ticket     mức độ ảnh hưởng
~~~

### 8.3. Mẫu troubleshooting

| Triệu chứng | Kiểm tra ban đầu | Người dùng được làm | Khi nào chuyển cấp |
|---|---|---|---|
| Không thấy chứng từ trong danh sách | Pháp nhân, bộ lọc, trạng thái, ngày và quyền xem. | Điều chỉnh bộ lọc trong phạm vi được phép. | Chứng từ tồn tại nhưng user có role đúng vẫn không thấy. |
| Gửi duyệt nhưng chưa có approver | Workflow status, rule, người thay thế và dữ liệu tổ chức. | Tra cứu trạng thái, không gửi lại chứng từ mới. | Workflow không có owner hoặc vượt SLA. |
| Hệ thống timeout sau khi bấm lưu | Tra cứu document ID, transaction status và interface log. | Không bấm gửi lại trước khi xác minh. | Không xác định được giao dịch đã commit hay chưa. |
| Không thể ghi sổ do kỳ đóng | Posting date, fiscal period và thông báo hệ thống. | Dừng và liên hệ Finance. | Cần quyết định mở kỳ hoặc ngày ghi sổ khác. |
| Tồn kho không đủ | Plant, storage location, batch, stock type và reservation. | Kiểm tra tồn khả dụng, không tự điều chỉnh số lượng. | Cần chuyển kho, bổ sung hoặc điều chỉnh tồn. |
| Message tích hợp bị pending | Source document, correlation ID, queue/status. | Ghi lại ID và thời điểm, tránh tạo giao dịch mới. | Quá SLA hoặc trạng thái nguồn/đích không nhất quán. |

Không đưa mã lỗi cụ thể nếu chưa được xác nhận trên phiên bản ERP thực tế. Có thể dùng placeholder trong bản nháp, nhưng tài liệu phát hành phải chứa thông báo/mã lỗi đúng release và cách tra cứu đã được kiểm chứng.

## 9. Ví dụ tài liệu theo quy trình ERP

### 9.1. P2P – Hóa đơn bị payment block

**Tình huống:** AP đưa hóa đơn vào payment proposal nhưng hóa đơn đang bị block.

**Dấu hiệu:** Hóa đơn có payment block hoặc hệ thống loại khỏi danh sách thanh toán kèm lý do.

**Kiểm tra:**

1. Xác nhận supplier, invoice ID và pháp nhân.
2. Kiểm tra trạng thái hóa đơn, payment block reason và lịch sử thay đổi.
3. Kiểm tra có payment instruction hoặc giao dịch đang xử lý trước đó không.
4. Xác định người/role có thẩm quyền gỡ block theo chính sách.

**Xử lý:** AP không tự gỡ block. Nếu block do tranh chấp hoặc sai lệch PO/GR, chuyển owner xử lý nguyên nhân. Chỉ người có thẩm quyền mới được gỡ block sau khi có bằng chứng và phê duyệt. Sau đó tạo proposal mới hoặc chạy lại theo quy trình, đồng thời kiểm tra không có payment instruction trùng.

**Bằng chứng:** Invoice ID, block reason, approval record, audit history, payment proposal trước/sau và người thực hiện.

### 9.2. Inventory – Tồn kho không đủ

**Tình huống:** Người dùng cần cấp vật tư cho lệnh sản xuất nhưng available quantity nhỏ hơn nhu cầu.

**Dấu hiệu:** Reservation hoặc goods issue không thể hoàn tất đủ số lượng.

**Kiểm tra:**

1. Đúng plant, storage location, material và UOM chưa?
2. Có batch bị hold/quality inspection không?
3. Có reservation hoặc picking khác đang giữ số lượng không?
4. Có hàng đang đi đường hoặc chưa ghi nhận GR không?
5. Có sai lệch đồng bộ WMS/ERP không?

**Xử lý:** Không sửa tồn trực tiếp để vượt shortage. Chuyển planner/kho xác minh nguồn bổ sung, chuyển kho hoặc thay thế vật tư theo phê duyệt. Nếu có chênh lệch kiểm kê, thực hiện quy trình inventory adjustment và lưu phê duyệt.

**Bằng chứng:** Material, plant, location, batch, stock type, requirement, reservation, availability result và material document.

### 9.3. O2C – Đơn hàng bị giữ

**Tình huống:** Sales order không thể chuyển sang giao hàng do credit hold hoặc thiếu điều kiện.

**Kiểm tra:** Customer, credit status, payment status, delivery block, master data, tồn khả dụng và các điều kiện giao hàng.

**Xử lý:** Nhân viên bán hàng không tự bỏ credit hold nếu không có quyền. Chuyển credit controller hoặc owner theo chính sách. Sau khi giải phóng, xác nhận lại trạng thái order và tạo delivery theo quy trình.

**Bằng chứng:** Sales order ID, block reason, credit decision, approver và delivery reference.

### 9.4. Interface – Không rõ kết quả sau timeout

**Tình huống:** Hệ thống nguồn gửi giao dịch nhưng không nhận phản hồi.

**Kiểm tra:** Source transaction ID, message/correlation ID, thời gian gửi, trạng thái queue, acknowledgment và trạng thái chứng từ ở hệ thống đích.

**Xử lý:** Không gửi lại giao dịch mới chỉ vì timeout. Tra cứu trạng thái và dùng cơ chế retry có kiểm soát theo hướng dẫn tích hợp. Nếu message đã được xử lý ở đích, cần lấy kết quả hiện có thay vì tạo bản ghi thứ hai.

**Bằng chứng:** Correlation ID, source/target status, request/response log đã che dữ liệu nhạy cảm và kết quả xác minh.

## 10. Ảnh chụp màn hình, sơ đồ và dữ liệu minh họa

### 10.1. Khi nào nên dùng ảnh?

Ảnh chụp có ích khi cần chỉ ra vị trí trường, bộ lọc, trạng thái hoặc nút thao tác. Chỉ dùng ảnh khi:

- Giao diện đã ổn định trên release mục tiêu.
- Ảnh giúp người dùng nhận diện đúng vùng thao tác.
- Nội dung ảnh không làm lộ dữ liệu thật hoặc thông tin xác thực.
- Có thể đọc được trên thiết bị mà nhóm người dùng sử dụng.
- Có chú thích giải thích điều cần chú ý.

Không chụp toàn màn hình nếu chỉ cần một vùng. Không dùng ảnh mờ, ảnh giao diện cũ hoặc ảnh có dữ liệu cá nhân thật.

### 10.2. Quy tắc chú thích ảnh

- Đánh số hình và tham chiếu từ bước hướng dẫn.
- Dùng khung/đánh dấu nhất quán, không che nội dung cần đọc.
- Ghi rõ tên môi trường nếu giao diện UAT khác production.
- Che tên, email, số tài khoản, giá, địa chỉ hoặc thông tin nhạy cảm.
- Không dựa hoàn toàn vào màu sắc để phân biệt trạng thái.
- Mô tả thay thế (alt text) cho ảnh có ý nghĩa.
- Cập nhật hoặc loại ảnh khi giao diện thay đổi.

### 10.3. Dữ liệu mẫu

Tài liệu nên dùng dữ liệu giả lập có thể nhận biết:

- Mã khách hàng/nhà cung cấp dạng DEMO.
- Mã chứng từ không trùng dữ liệu production.
- Đơn vị tiền tệ và UOM rõ ràng.
- Ngày ví dụ và timezone được ghi.
- Trạng thái và kết quả mong đợi nhất quán.

Không dùng dữ liệu thật từ UAT/production để minh họa nếu chưa được phép. Nếu phải dùng bằng chứng thật trong hồ sơ kiểm toán, lưu ở kho kiểm soát riêng và chỉ liên kết theo quyền phù hợp.

## 11. Biểu mẫu và thành phần tái sử dụng

### 11.1. Mẫu SOP/WI

| Trường | Nội dung cần điền |
|---|---|
| Document ID/title | Mã và tên tài liệu |
| Purpose/scope | Mục đích, phạm vi, trường hợp áp dụng |
| Audience/roles | Vai trò thực hiện và người phê duyệt |
| Preconditions | Quyền, master data, chứng từ và trạng thái đầu vào |
| Inputs | Dữ liệu, file, reference và nguồn |
| Steps | Bước, thao tác, kiểm tra và kết quả |
| Controls | Phê duyệt, đối chiếu, giới hạn và audit trail |
| Exceptions | ID tình huống và liên kết hướng dẫn |
| Outputs | Chứng từ, trạng thái, báo cáo và hồ sơ |
| Support | Key user, service desk, process owner |
| Version/approval | Owner, reviewer, approver, hiệu lực và release |

### 11.2. Mẫu Exception Register

| Trường | Nội dung |
|---|---|
| Exception ID | Mã duy nhất |
| Process/step | Quy trình và bước phát sinh |
| Trigger/symptom | Điều kiện hoặc dấu hiệu nhận biết |
| Impact | Tác động nếu tiếp tục |
| Immediate action | Việc cần làm ngay |
| Prohibited action | Việc không được làm |
| Decision owner | Vai trò có quyền quyết định |
| Resolution path | Các bước xử lý |
| Evidence | Chứng từ/log cần lưu |
| Escalation/SLA | Tuyến và thời gian chuyển cấp |
| Closure criteria | Điều kiện tiếp tục/đóng ngoại lệ |
| Related WI/FAQ | Tài liệu liên quan |

### 11.3. Mẫu Troubleshooting Article

| Trường | Nội dung |
|---|---|
| Issue ID/title | Mã và tên lỗi |
| Symptom | Thông báo hoặc kết quả quan sát |
| Applies to | Vai trò, module, release, môi trường |
| First safety check | Giao dịch đã được lưu/gửi/ghi sổ chưa |
| Diagnostic steps | Các bước kiểm tra an toàn |
| Likely causes | Nguyên nhân đã xác nhận hoặc có thể |
| Resolution | Hành động theo role |
| Escalation criteria | Điều kiện chuyển cấp |
| Evidence to attach | ID, timestamp, correlation ID, log đã mask |
| Recovery check | Cách xác nhận không còn lỗi và không trùng giao dịch |
| Owner/review date | Người phụ trách và ngày review |

### 11.4. Mẫu Quick Reference

Quick reference nên ngắn và tập trung vào một nhiệm vụ:

- Khi nào dùng?
- Ai được dùng?
- Ba đến bảy bước chính.
- Trạng thái/kết quả phải thấy.
- Những lỗi cần dừng ngay.
- Link tới WI/exception guide đầy đủ.

Không biến quick reference thành bản SOP rút gọn thiếu điều kiện hoặc cảnh báo quan trọng.

## 12. Quản trị nội dung và trách nhiệm

### 12.1. Các vai trò quản trị

| Vai trò | Trách nhiệm |
|---|---|
| Process owner | Chịu trách nhiệm tính đúng của quy trình và kiểm soát. |
| Document owner | Duy trì nội dung, phạm vi, phiên bản và lịch review. |
| Author/SME | Soạn nội dung và cung cấp chi tiết nghiệp vụ. |
| Key user | Kiểm tra khả năng hiểu và thực hiện trên thực tế. |
| Technical/system owner | Xác minh tên chức năng, cấu hình, quyền và release. |
| Security/data owner | Kiểm tra dữ liệu minh họa, phân loại và quyền truy cập. |
| Reviewer | Kiểm tra độ chính xác, rõ ràng và tính đầy đủ. |
| Approver | Phê duyệt tài liệu có hiệu lực. |
| Training/OCM lead | Tích hợp tài liệu vào đào tạo và truyền thông. |

Người viết không mặc nhiên là người phê duyệt. Với hướng dẫn ảnh hưởng tới tài chính, an toàn, dữ liệu nhạy cảm hoặc kiểm soát nội bộ, cần reviewer/approver phù hợp.

### 12.2. RACI tham khảo

R = thực hiện; A = chịu trách nhiệm cuối; C = tham vấn; I = được thông báo.

| Hoạt động | Process owner | Document owner/SME | Key user | IT/system owner | Security/data owner | Training/OCM |
|---|---|---|---|---|---|---|
| Xác định nhu cầu tài liệu | A | R | C | C | C | R |
| Soạn SOP/WI | A | R | C | C | C | C |
| Xác minh thao tác ERP | C | R | R | A | I | I |
| Review kiểm soát nghiệp vụ | A | R | C | C | C | I |
| Review dữ liệu/quyền | C | R | I | C | A | I |
| Phê duyệt phát hành | A | R | C | C | C | I |
| Đưa vào đào tạo | C | C | R | I | I | A |
| Cập nhật sau release | A | R | C | R | C | C |

RACI cần được xác nhận theo governance dự án. Một tài liệu không nên có nhiều vai trò A mà không phân định phạm vi.

### 12.3. Review theo nội dung

Không chỉ review chính tả. Người review cần xác nhận:

- Quy trình có khớp thiết kế và policy đã phê duyệt không?
- Thao tác có đúng release, role và môi trường không?
- Dữ liệu mẫu, đơn vị, ngày và kết quả có nhất quán không?
- Các bước có thể thực hiện được từ đầu tới cuối không?
- Có điểm nào khiến người dùng vô tình bỏ qua kiểm soát không?
- Ngoại lệ và escalation có owner không?
- Ảnh chụp có lộ dữ liệu hoặc đã lỗi thời không?
- Người mới có thể hiểu mà không cần suy đoán không?

## 13. Phiên bản, phê duyệt và quản lý thay đổi

### 13.1. Quy tắc phiên bản

Mỗi lần thay đổi cần ghi:

- Version number.
- Ngày cập nhật và ngày hiệu lực.
- Người thay đổi và reviewer.
- Mô tả nội dung thay đổi.
- Lý do và change/request/release liên quan.
- Người phê duyệt.
- Tài liệu bị ảnh hưởng và tài liệu liên kết.

Có thể dùng major version cho thay đổi quy trình, quyền hoặc kiểm soát; minor version cho bổ sung bước/ngoại lệ không làm đổi nguyên tắc; editorial revision cho sửa lỗi trình bày. Quy tắc đánh số phải được dự án thống nhất.

### 13.2. Trigger cần review lại tài liệu

- ERP release hoặc giao diện thay đổi.
- Workflow, role, approval matrix hoặc tolerance thay đổi.
- Quy trình mục tiêu hoặc policy thay đổi.
- Master data, code list hoặc form thay đổi.
- Phát hiện lỗi lặp hoặc workaround mới.
- Kết quả UAT/hypercare cho thấy hướng dẫn gây hiểu nhầm.
- Audit/control review yêu cầu sửa.
- Thay đổi pháp nhân, địa điểm hoặc nhóm người dùng.

### 13.3. Quy trình cập nhật

1. Tạo change request hoặc document change record.
2. Xác định tài liệu, quy trình, vai trò và người dùng bị ảnh hưởng.
3. Soạn thay đổi trên bản nháp có version.
4. Review với process owner, key user và system owner.
5. Kiểm tra lại trên môi trường phù hợp.
6. Phê duyệt và đặt ngày hiệu lực.
7. Phát hành bản mới, thông báo thay đổi và thu hồi bản cũ.
8. Cập nhật training material, FAQ và quick reference liên quan.
9. Lưu lịch sử và bằng chứng phê duyệt.

Không chỉnh trực tiếp tài liệu đã phát hành mà không tăng version hoặc lưu change history. Không để bản PDF cũ tiếp tục được chia sẻ như bản hiện hành.

### 13.4. Review định kỳ

Đặt chu kỳ review theo mức rủi ro và tốc độ thay đổi. Hướng dẫn thao tác thường dùng, ảnh hưởng giao dịch hoặc kiểm soát trọng yếu cần review thường xuyên hơn tài liệu tham khảo ít thay đổi. Ngoài lịch định kỳ, luôn review khi có trigger thay đổi.

## 14. Phát hành, truy cập và thu hồi bản cũ

### 14.1. Nơi lưu trữ chuẩn

Tổ chức cần có một nguồn tài liệu chính thức, có:

- Phân quyền theo vai trò và đơn vị.
- Tìm kiếm theo Document ID, quy trình, module và từ khóa.
- Hiển thị version, status và effective date.
- Lịch sử thay đổi và phê duyệt.
- Liên kết từ LMS/help portal/service desk nếu có.
- Khả năng truy cập phù hợp cho nhà máy/kho và ca làm.
- Sao lưu và kiểm soát retention.

Không để nhiều bản copy trên thư mục cá nhân hoặc nhóm chat mà không biết bản nào là chuẩn.

### 14.2. Trạng thái phát hành

| Trạng thái | Ý nghĩa |
|---|---|
| Draft | Đang soạn, chưa được sử dụng như hướng dẫn chính thức. |
| In review | Đang được kiểm tra. |
| Approved | Đã phê duyệt, chờ ngày hiệu lực nếu có. |
| Published | Đang có hiệu lực và được cung cấp cho người dùng. |
| Superseded | Có bản mới thay thế; giữ để tra cứu lịch sử. |
| Retired | Không còn áp dụng; có quyết định và lý do. |

Tài liệu Draft hoặc In review phải được gắn nhãn rõ để tránh người dùng thao tác theo hướng dẫn chưa được duyệt.

### 14.3. Thu hồi và thông báo

Khi phát hành bản mới:

- Đặt bản cũ thành Superseded/Retired.
- Gỡ khỏi vị trí tải xuống hiện hành.
- Giữ bản cũ trong archive theo retention.
- Gửi thông báo cho nhóm người dùng bị ảnh hưởng.
- Nêu điểm thay đổi, ngày hiệu lực và hành động cần làm.
- Yêu cầu đào tạo lại nếu thay đổi ảnh hưởng bước thao tác hoặc kiểm soát.

Nếu có bản in tại kho hoặc dây chuyền, cần quy trình thay thế bản in và xác nhận bản cũ đã được thu hồi.

## 15. Tích hợp tài liệu với đào tạo và hỗ trợ

### 15.1. Trước lớp đào tạo

- Gửi tài liệu nền và mục tiêu học.
- Nêu phiên bản ERP/môi trường thực hành.
- Chuẩn bị user, role và dữ liệu mẫu.
- Xác định prerequisite và thuật ngữ.
- Chọn tài liệu đúng vai trò.

### 15.2. Trong lớp đào tạo

- Trainer trình bày quy trình tổng thể bằng SOP/process map.
- Học viên thực hành theo WI.
- Dùng quick reference khi thực hiện lại nhiệm vụ.
- Đưa exception guide vào bài tập tình huống.
- Dùng troubleshooting guide để học cách chẩn đoán và escalation.
- Đánh giá bằng thao tác thực tế, không chỉ điểm danh.

### 15.3. Sau lớp đào tạo

- Cấp liên kết tới kho tài liệu chuẩn.
- Thu thập câu hỏi và điểm gây nhầm.
- Cập nhật FAQ sau khi owner xác nhận câu trả lời.
- Theo dõi lỗi thao tác lặp và nhu cầu đào tạo bổ sung.
- Hướng dẫn cách mở ticket và cung cấp evidence.

### 15.4. Tài liệu trong hypercare

Trong hypercare, tài liệu cần truy cập nhanh:

- Top task theo vai trò.
- Lỗi phổ biến và cách kiểm tra an toàn.
- Kênh liên hệ, giờ hỗ trợ và mức ưu tiên.
- Các known issue và workaround đã phê duyệt.
- Cách tra cứu ticket và trạng thái xử lý.

Workaround trong hypercare phải có owner, thời hạn và cách kiểm soát. Không đưa workaround chưa được duyệt vào tài liệu công khai.

## 16. Bảo mật, khả năng tiếp cận và ngôn ngữ

### 16.1. Phân loại thông tin

Tài liệu có thể chứa:

- Thông tin công khai cho mọi người dùng.
- Hướng dẫn nội bộ chỉ dành cho một nhóm vai trò.
- Thông tin kiểm soát, giá, dữ liệu khách hàng/nhà cung cấp.
- Hướng dẫn quản trị hệ thống hoặc bảo mật hạn chế.

Phân loại và quyền truy cập theo chính sách tổ chức. Không đặt tài liệu admin hoặc hướng dẫn cấp quyền nhạy cảm trong kho mà mọi nhân viên đều xem được.

### 16.2. Dữ liệu và bằng chứng

- Dùng tài khoản giả lập, không ghi mật khẩu hoặc token.
- Mask thông tin cá nhân và tài chính.
- Không đính kèm file export thật nếu chưa được phê duyệt.
- Không ghi log đầy đủ payload có dữ liệu nhạy cảm vào tài liệu phổ thông.
- Gắn link tới kho evidence có kiểm soát khi cần lưu bằng chứng thật.

### 16.3. Khả năng tiếp cận

- Dùng tiêu đề theo cấp rõ ràng.
- Bảng có tiêu đề cột và không quá nhiều cột trên màn hình nhỏ.
- Không truyền tải ý nghĩa chỉ bằng màu sắc.
- Dùng ngôn ngữ đơn giản, câu ngắn và thuật ngữ nhất quán.
- Có mô tả thay thế cho hình ảnh quan trọng.
- Cung cấp bản có thể tìm kiếm, không chỉ ảnh scan.
- Cân nhắc bố cục in được cho nhóm vận hành tại hiện trường.

### 16.4. Ngôn ngữ và bản địa hóa

Nếu dự án có nhiều ngôn ngữ, cần một glossary chuẩn và quy tắc dịch:

- Giữ nguyên tên trường/menu chính thức nếu cần nhận diện trên ERP.
- Giải thích thuật ngữ nghiệp vụ bằng ngôn ngữ người dùng.
- Tránh dịch khác nhau cùng một trạng thái.
- Kiểm tra số, ngày, tiền tệ, đơn vị và định dạng địa phương.
- Xác nhận bản dịch với key user/process owner tại địa phương.
- Ghi rõ bản nào là bản chuẩn khi có khác biệt ngôn ngữ.

## 17. Đo hiệu quả tài liệu và cải tiến

### 17.1. Chỉ số gợi ý

| Chỉ số | Cách đo | Ý nghĩa |
|---|---|---|
| Document coverage | Quy trình/vai trò trọng yếu có tài liệu được duyệt / tổng phạm vi. | Độ đầy đủ. |
| Approval currency | Tài liệu Published còn hiệu lực / tổng tài liệu đang dùng. | Mức cập nhật. |
| Review overdue | Tài liệu quá hạn review / tổng tài liệu cần review. | Rủi ro nội dung lỗi thời. |
| Training completion | Người dùng hoàn thành đào tạo / người dùng mục tiêu. | Độ phủ đào tạo. |
| Task competency | Người dùng thực hiện đạt bài thực hành / người được đánh giá. | Khả năng thực hiện. |
| Repeat error rate | Lỗi thao tác lặp theo quy trình/100 giao dịch. | Hiệu quả hướng dẫn. |
| Self-service resolution | Câu hỏi được giải quyết qua tài liệu chuẩn / tổng câu hỏi đủ điều kiện. | Khả năng tự tra cứu. |
| Feedback closure | Phản hồi tài liệu được xử lý trong SLA / tổng phản hồi. | Hiệu quả cải tiến. |
| Time to proficiency | Thời gian tới khi người dùng thực hiện độc lập đạt chuẩn. | Hiệu quả đào tạo. |

### 17.2. Diễn giải chỉ số

- Nhiều lượt xem không chứng minh tài liệu chính xác.
- Ít ticket có thể do người dùng ngại báo lỗi, không nhất thiết do hướng dẫn tốt.
- Tỷ lệ hoàn thành đào tạo không thay thế đánh giá năng lực.
- Lỗi giảm có thể do khối lượng giao dịch giảm; cần xem theo volume và loại giao dịch.
- Tài liệu ngắn hơn không luôn tốt hơn nếu bỏ mất điều kiện kiểm soát.

Kết hợp dữ liệu LMS, service desk, UAT/hypercare, quan sát công việc và phản hồi key user. Phân tích theo vai trò, địa điểm và ca để phát hiện nhóm thiếu hỗ trợ.

### 17.3. Vòng cải tiến

~~~text
Sử dụng tài liệu / thực hiện giao dịch
                 |
                 v
     Câu hỏi, lỗi và feedback
                 |
                 v
       Phân loại và xác minh
                 |
                 v
    Cập nhật WI / FAQ / exception
                 |
                 v
       Review và phê duyệt
                 |
                 v
      Phát hành phiên bản mới
                 |
                 v
        Đào tạo và đo lại
~~~

## 18. Bài tập thực hành

Một doanh nghiệp triển khai ERP cho mua hàng, kho và bán hàng. Nhóm dự án cần phát hành bộ tài liệu cho ba nhiệm vụ:

- Nhân viên AP xử lý hóa đơn nhà cung cấp có sai lệch PO/GR hoặc payment block.
- Nhân viên kho nhận hàng có batch không khớp hoặc số lượng thực nhận khác PO.
- Nhân viên bán hàng gặp đơn hàng bị credit hold hoặc delivery block.

Người dùng có các mức độ quen thuộc ERP khác nhau. Key user sẽ hỗ trợ đào tạo và hypercare; service desk tiếp nhận lỗi kỹ thuật.

**Yêu cầu:**

1. Chọn loại tài liệu phù hợp cho từng nhu cầu.
2. Xác định audience, owner, reviewer và approver.
3. Lập cấu trúc SOP và WI cho một nhiệm vụ.
4. Viết exception guide cho một tình huống bị block.
5. Thiết kế troubleshooting guide cho một lỗi không rõ kết quả sau timeout.
6. Xác định điểm dừng, hành động không được làm và tuyến escalation.
7. Đề xuất metadata, versioning, approval và cách phát hành.
8. Chọn chỉ số đánh giá hiệu quả tài liệu sau go-live.

### 18.1. Hướng tự đối chiếu

- SOP mô tả luồng P2P, nhận hàng hoặc O2C và điểm bàn giao.
- WI mô tả thao tác theo từng vai trò, điều kiện, trường dữ liệu và kết quả.
- Exception guide mô tả block reason, điều kiện, quyền xử lý và phê duyệt.
- Troubleshooting guide bắt đầu từ triệu chứng timeout, yêu cầu tra cứu ID/trạng thái trước retry.
- AP không tự gỡ payment block; kho không tự sửa tồn để vượt thiếu; sales không tự bỏ credit hold.
- Tài liệu có Document ID, owner, version, effective date, ERP release và trạng thái.
- Phát hành qua kho chuẩn; bản cũ được supersede/retire và thông báo nhóm bị ảnh hưởng.
- Đo coverage, competency, lỗi lặp, feedback closure và self-service resolution.

## 19. Checklist nghiệm thu bộ tài liệu

### Nội dung và người dùng

- [ ] Mỗi tài liệu có mục đích, phạm vi và audience rõ.
- [ ] Loại tài liệu phù hợp với nhiệm vụ.
- [ ] SOP, WI, quick reference và exception guide liên kết nhất quán.
- [ ] Vai trò thực hiện, kiểm tra và phê duyệt được nêu.
- [ ] Điều kiện đầu vào, thao tác và kết quả mong đợi rõ.

### Ngoại lệ và xử lý lỗi

- [ ] Có dấu hiệu nhận biết và tác động của ngoại lệ.
- [ ] Có bước kiểm tra an toàn trước khi retry hoặc sửa dữ liệu.
- [ ] Nêu rõ việc người dùng được làm và không được làm.
- [ ] Có owner, escalation path và SLA.
- [ ] Có evidence và recovery validation.
- [ ] Workaround đã được phê duyệt và có hạn sử dụng.

### Chất lượng và quản trị

- [ ] Tên trường/menu/trạng thái đúng ERP release.
- [ ] Ảnh chụp đã mask và còn hiệu lực.
- [ ] Dữ liệu ví dụ là giả lập hoặc được phép sử dụng.
- [ ] Document ID, owner, reviewer, approver, version và effective date đầy đủ.
- [ ] Có change history, lịch review và trigger cập nhật.
- [ ] Quyền truy cập và retention phù hợp phân loại thông tin.

### Phát hành và cải tiến

- [ ] Bản Approved/Published được lưu ở nguồn chuẩn.
- [ ] Bản cũ được thu hồi hoặc đánh dấu Superseded/Retired.
- [ ] Người dùng được thông báo và đào tạo theo thay đổi.
- [ ] Key user/service desk biết cách liên kết ticket với tài liệu.
- [ ] Có KPI coverage, competency, lỗi lặp và feedback closure.
- [ ] Có owner theo dõi cải tiến sau hypercare.

**Đầu ra cần đạt:** bộ SOP, work instruction, quick reference, exception guide và troubleshooting guide được phê duyệt theo vai trò; có metadata, phiên bản, ngày hiệu lực và liên kết giữa các tài liệu; được kiểm chứng trên đúng ERP release; bảo vệ dữ liệu và quyền truy cập; có kế hoạch đào tạo, phát hành, thu hồi bản cũ và cải tiến từ lỗi thực tế. Người dùng phải tìm được hướng dẫn đúng lúc, thực hiện đúng quyền và biết khi nào cần dừng để chuyển cấp.
