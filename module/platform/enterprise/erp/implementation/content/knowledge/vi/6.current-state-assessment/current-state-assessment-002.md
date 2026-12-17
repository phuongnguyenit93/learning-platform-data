# Phỏng vấn người thực hiện, người phê duyệt và chủ quy trình khi khảo sát hiện trạng ERP

## Mục tiêu học tập

Sau khi học bài này, người học có thể:

1. Giải thích vì sao khảo sát hiện trạng (*as-is assessment*) trong dự án ERP phải phỏng vấn nhiều vai trò, không chỉ trưởng bộ phận hoặc người sử dụng phần mềm.
2. Xác định đúng **người thực hiện**, **người phê duyệt** và **chủ quy trình**, kể cả khi một cá nhân kiêm nhiều vai trò.
3. Lập kế hoạch phỏng vấn có phạm vi, mẫu đối tượng, câu hỏi, chứng từ và nguồn dữ liệu kiểm chứng rõ ràng.
4. Thực hiện phỏng vấn theo giao dịch thực tế để ghi nhận luồng chuẩn, ngoại lệ, điểm bàn giao, quy tắc quyết định, kiểm soát và thao tác ngoài hệ thống.
5. Xử lý trường hợp ba nhóm kể khác nhau mà không kết luận vội hoặc biến khảo sát thành đánh giá hiệu suất cá nhân.
6. Tạo đầu ra truy vết được: bản đồ quy trình hiện trạng, ma trận vai trò, danh mục vấn đề, dữ liệu đầu vào cho fit-gap, yêu cầu ERP, tích hợp, phân quyền, chuyển đổi dữ liệu và kế hoạch kiểm thử.
7. Xác nhận kết quả khảo sát với đúng chủ sở hữu nghiệp vụ, nêu rõ phần chưa có bằng chứng và những nội dung cần khảo sát thêm.

## 1. Vì sao phải phỏng vấn đủ ba góc nhìn?

Trong module **ERP_IMPLEMENTATION**, hoạt động triển khai ERP bao gồm lựa chọn giải pháp, khảo sát chênh lệch, thiết kế quy trình, tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, chuyển đổi hệ thống, nghiệm thu và hỗ trợ vận hành. Chất lượng của các bước sau phụ thuộc lớn vào việc hiểu chính xác **cách doanh nghiệp đang vận hành**, bao gồm cả những điều nằm ngoài quy trình được ban hành.

Một quy trình có thể được mô tả theo ba cách khác nhau:

- **Quy trình được quy định:** chính sách, SOP, ma trận phân quyền, quy định phê duyệt và quy tắc kiểm soát.
- **Quy trình thực tế:** việc nhân viên và các hệ thống thực sự làm, bao gồm xử lý ngoại lệ, email, bảng tính, trao đổi ngoài phần mềm và cách sửa lỗi.
- **Quy trình được kỳ vọng:** kết quả, mức kiểm soát và mục tiêu mà chủ quy trình muốn đạt được sau triển khai.

Ba lớp này liên quan nhưng không đồng nhất. Nếu chỉ phỏng vấn người quản lý, nhóm khảo sát có thể vẽ một quy trình lý tưởng chưa từng xảy ra. Nếu chỉ phỏng vấn người thực hiện, nhóm có thể ghi nhận đầy đủ mẹo xử lý nhưng bỏ sót mục tiêu kiểm soát và thẩm quyền. Nếu chỉ phỏng vấn người phê duyệt, nhóm có thể hiểu luồng ra quyết định nhưng không nắm được chất lượng dữ liệu đầu vào hoặc công việc chuẩn bị trước khi trình duyệt.

**Mục tiêu của phỏng vấn hiện trạng là mô tả thực tế bằng bằng chứng, hiểu nguyên nhân khác biệt và xác định tác động tới giải pháp ERP**. Cuộc phỏng vấn không phải buổi bỏ phiếu về tính năng yêu thích, cũng không phải phiên quy trách nhiệm cho cá nhân.

### Ví dụ mở đầu

Một doanh nghiệp quy định yêu cầu mua hàng phải đi qua trưởng bộ phận trước khi mua sắm phát đơn đặt hàng. Người thực hiện cho biết có những hồ sơ được duyệt qua tin nhắn rồi cập nhật vào hệ thống sau; người phê duyệt nói chỉ duyệt hồ sơ có đủ ngân sách; chủ quy trình cho rằng mọi phê duyệt đều được ghi trong ứng dụng hiện hành.

Đây là một **điểm cần kiểm chứng**: quy định nào đang có hiệu lực, trường hợp nào được ngoại lệ, giao dịch nào có đủ bằng chứng, dữ liệu phê duyệt được ghi vào đâu và kiểm soát bù trừ tồn tại hay không. Không nên tự chọn một trong ba câu trả lời làm “sự thật” chỉ vì người nói có chức danh cao hơn.

## 2. Phân biệt vai trò để phỏng vấn đúng người

| Vai trò | Trách nhiệm trong quy trình | Điều họ thường biết rõ | Điều có thể không nắm đầy đủ |
|---|---|---|---|
| **Người thực hiện (process performer/operator)** | Nhập, kiểm tra, chuyển hoặc xử lý giao dịch hằng ngày | Thao tác thực, trường dữ liệu, chứng từ, trường hợp lỗi, bảng tính bổ trợ, lượng việc | Lý do ra chính sách, phạm vi phê duyệt cuối, ưu tiên chiến lược |
| **Người phê duyệt (approver/authorization holder)** | Xem xét điều kiện, rủi ro, ngân sách, hạn mức trước khi cho phép bước tiếp theo | Tiêu chí duyệt/từ chối, ủy quyền, hồ sơ cần có, ngoại lệ và trách nhiệm giải trình | Thời gian nhập liệu, sửa dữ liệu, tái xử lý hoặc thao tác ẩn của nhân viên |
| **Chủ quy trình (process owner)** | Chịu trách nhiệm thiết kế, kết quả và kiểm soát đầu cuối của quy trình | Mục tiêu, chỉ số, ranh giới, quy tắc, trách nhiệm giữa phòng ban và quyền quyết định thay đổi | Chi tiết thao tác của mọi chi nhánh/ca làm hoặc cấu hình thực tế tại từng điểm |

**Một người có thể kiêm nhiều vai trò**, nhưng phải đánh dấu từng vai trò riêng khi ghi nhận nhận định. Ví dụ trưởng phòng mua hàng vừa duyệt yêu cầu vượt ngưỡng vừa là chủ quy trình mua sắm; việc này cần phân biệt với tình huống người tạo giao dịch đồng thời tự phê duyệt, vốn có thể gây rủi ro phân tách nhiệm vụ (*segregation of duties*, SoD).

Các nhóm bổ sung thường cần phỏng vấn theo ranh giới quy trình gồm:

- **Data owner và người đối soát:** nguồn dữ liệu chuẩn, chất lượng dữ liệu, khóa định danh, làm sạch, quy tắc đối chiếu.
- **Chủ hệ thống và nhóm tích hợp:** giao diện trao đổi, lịch batch/API, log lỗi, quyền hệ thống và giới hạn kỹ thuật.
- **Kế toán, kiểm soát nội bộ, an toàn thông tin:** định khoản, đóng kỳ, phân quyền, phê duyệt và bằng chứng kiểm soát.
- **Người nhận bàn giao:** bộ phận tiếp nhận đầu ra của bước trước, ví dụ kho nhận đơn mua hoặc kế toán nhận biên bản nhập kho.
- **Người quản trị vận hành/hỗ trợ:** vấn đề lặp, thao tác sửa lỗi, cách khôi phục và nhu cầu bàn giao sau go-live.

Không nhất thiết phỏng vấn tất cả vai trò cho mọi bước nhỏ; chọn đối tượng theo phạm vi, mức độ quan trọng, rủi ro và nơi có khả năng xuất hiện khác biệt.

## 3. Xác định mục tiêu và ranh giới khảo sát trước khi đặt câu hỏi

Một buổi phỏng vấn hiệu quả bắt đầu từ câu hỏi nghiệp vụ cụ thể. Ví dụ:

> “Trong quy trình từ yêu cầu mua hàng đến thanh toán, ai khởi tạo, ai kiểm tra ngân sách, ai phê duyệt, hệ thống nào ghi nhận, những ngoại lệ nào xảy ra và bằng chứng nào chứng minh giao dịch hợp lệ?”

Cần định nghĩa rõ:

1. **Điểm bắt đầu:** sự kiện làm phát sinh quy trình, chẳng hạn bộ phận đề nghị mua hàng xác nhận nhu cầu.
2. **Điểm kết thúc:** đầu ra được chấp nhận, ví dụ giao dịch thanh toán đã ghi sổ và đối chiếu.
3. **Đơn vị áp dụng:** công ty, chi nhánh, kho, nhà máy, pháp nhân, bộ phận và nhóm người dùng.
4. **Loại giao dịch:** trong/ngoài ngân sách; hàng hóa/dịch vụ; giao dịch thông thường/khẩn cấp; trong/ngoài nước.
5. **Hệ thống:** ERP cũ, phần mềm chuyên ngành, cổng phê duyệt, API, bảng tính, email, chứng từ giấy.
6. **Kỳ khảo sát:** khoảng thời gian có dữ liệu đại diện, xem xét thời điểm cao điểm, cuối kỳ, cuối năm hoặc mùa vụ nếu phù hợp.
7. **Mục đích sử dụng:** bản đồ hiện trạng, danh mục vấn đề, đầu vào fit-gap và yêu cầu cho ERP, không kết luận thiết kế đích trước khi xác minh.

Tránh đặt phạm vi quá rộng như “khảo sát toàn bộ phòng kế toán” trong một giờ. Nên chia thành các luồng đủ hẹp để có thể lần theo một giao dịch cụ thể, đồng thời nhìn được điểm nối tới các luồng khác.

### Đầu ra mong đợi của một chủ đề khảo sát

| Đầu ra | Phục vụ bước triển khai ERP nào? |
|---|---|
| Sơ đồ as-is và danh sách giao điểm liên phòng ban | Thiết kế quy trình mục tiêu, fit-gap, đào tạo |
| Danh mục vai trò, quyền xem/sửa/duyệt | Thiết kế vai trò, phân quyền, SoD, kiểm thử quyền |
| Danh sách trường dữ liệu và nguồn ghi nhận | Data governance, mapping, migration, reconciliation |
| Danh mục hệ thống và điểm tích hợp | Kiến trúc tích hợp, giám sát lỗi, kiểm thử SIT |
| Quy tắc nghiệp vụ và ngoại lệ được xác nhận | Cấu hình ERP, workflow, UAT, test âm tính |
| Vấn đề, rủi ro và giả định chưa xác minh | Quản trị dự án, kiểm soát yêu cầu, quyết định thiết kế |
| Chỉ số baseline có nguồn và kỳ đo | Đo hiệu quả trước/sau, kế hoạch chuyển đổi và vận hành |

## 4. Lập danh sách người được phỏng vấn theo luồng công việc

Không nên chỉ nhờ trưởng phòng “cử một người đại diện”. Hãy tạo **ma trận bao phủ đối tượng** để nhìn thấy nhóm nào còn thiếu.

| Luồng / điểm bàn giao | Người thực hiện | Người phê duyệt | Chủ quy trình | Người cần đối chiếu |
|---|---|---|---|---|
| Tạo yêu cầu mua hàng | Nhân viên yêu cầu | Trưởng bộ phận | Chủ quy trình mua sắm | Ngân sách / kế toán quản trị |
| Phát hành đơn đặt hàng | Nhân viên mua hàng | Người duyệt PO theo hạn mức | Chủ quy trình mua sắm | Kho, nhà cung cấp, pháp chế |
| Nhận hàng | Nhân viên kho | Quản lý kho khi có ngoại lệ | Chủ quy trình kho | Mua hàng, kiểm soát chất lượng |
| Đối chiếu hóa đơn | Nhân viên công nợ phải trả | Người duyệt ngoại lệ/giá trị theo chính sách | Chủ quy trình phải trả | Kho, mua hàng, thuế |
| Chuẩn bị và duyệt thanh toán | Kế toán thanh toán | Người ký/duyệt theo hạn mức | Chủ quy trình thanh toán | Ngân hàng, kiểm soát nội bộ |

Ma trận trên chỉ minh họa cách tổ chức vai trò; **thẩm quyền thật phải đối chiếu chính sách của doanh nghiệp**. Cùng một tên “phê duyệt” có thể là phê duyệt nghiệp vụ, phê duyệt ngân sách, phê duyệt kế toán hoặc phê duyệt thanh toán — không được gộp thành một quyền ERP.

### Chọn mẫu có chủ đích

Thay vì phỏng vấn lặp người làm đúng cùng một việc, ưu tiên:

- Vai trò thực hiện và phê duyệt của **luồng thông thường**.
- Người xử lý **giao dịch ngoại lệ**: thiếu chứng từ, thay đổi giá, trả hàng, hủy giao dịch hoặc hoàn tiền.
- Các **đơn vị có khác biệt thực chất**: công ty con, chi nhánh, kho, ca sản xuất, thị trường hoặc loại tiền.
- Người ở **điểm giao** giữa phòng ban, nơi dữ liệu có thể đổi nghĩa hoặc bị nhập lại.
- Người sử dụng **hệ thống phụ** hoặc thao tác thủ công mà SOP không mô tả.
- Chủ quy trình có quyền xác nhận quy tắc và nhận trách nhiệm cho các điểm còn chưa thống nhất.

Số người và số cuộc phỏng vấn tùy quy mô, biến thể và mức rủi ro. Một cuộc phỏng vấn chỉ là một nguồn thông tin; không suy ra tính đại diện cho toàn doanh nghiệp. Tiếp tục bổ sung đối tượng khi các trường hợp quan trọng vẫn chưa được giải thích hoặc nguồn bằng chứng còn mâu thuẫn.

## 5. Chuẩn bị trước buổi phỏng vấn

### 5.1. Thu thập tài liệu được phép truy cập

Có thể đề nghị bên nghiệp vụ cung cấp các tài liệu sau, phù hợp với quyền được cấp:

- SOP, chính sách, hướng dẫn nghiệp vụ, ma trận ủy quyền, hạn mức duyệt và quy tắc kiểm soát.
- Biểu mẫu, trường nhập liệu, file xuất dữ liệu, danh sách trạng thái và báo cáo đối soát.
- Một số giao dịch đại diện đã được **ẩn hoặc giảm thiểu thông tin nhạy cảm** theo quy định.
- Danh sách vai trò người dùng, nhóm quyền, các bước workflow và màn hình liên quan.
- Nhật ký lỗi, danh sách giao dịch chờ, báo cáo tồn đọng và thống kê khối lượng nếu sẵn có.
- Sơ đồ hệ thống hiện tại và danh sách trao đổi dữ liệu; không yêu cầu mật khẩu, khóa API hay quyền truy cập quá mức.

Tài liệu chính thức là **nguồn để đối chiếu**, không được mặc định là mô tả chính xác hoạt động thực tế.

### 5.2. Chuẩn bị mục tiêu cho từng cuộc phỏng vấn

Mẫu thư mời/tóm tắt nội dung có thể trình bày:

~~~text
Mục đích: hiểu quy trình xử lý yêu cầu mua hàng hiện tại để phục vụ khảo sát ERP.
Phạm vi: từ tạo yêu cầu tới phê duyệt và bàn giao sang bộ phận mua hàng.
Thời lượng dự kiến: 45-60 phút (có thể điều chỉnh).
Người tham dự: người khảo sát, người thực hiện, người ghi nhận; vai trò khác khi cần.
Chuẩn bị: 1 giao dịch thông thường và 1 giao dịch ngoại lệ đã được phép chia sẻ.
Cách làm: đi theo giao dịch thực, ghi rõ bước, vai trò, hệ thống, dữ liệu và kiểm soát.
Đầu ra: biên bản và sơ đồ hiện trạng để người liên quan rà soát, xác nhận.
Bảo mật: dùng kênh lưu trữ/ghi âm theo chính sách, hạn chế dữ liệu cá nhân và bí mật.
~~~

Không cần áp một thời lượng cố định cho tất cả đối tượng. Với quy trình nhiều ngoại lệ hoặc nhiều hệ thống, nên chia phiên theo điểm giao thay vì kéo dài một buổi quá mức có thể ghi nhận chính xác.

### 5.3. Chuẩn bị câu hỏi theo vai trò

Sử dụng bộ câu hỏi mở, không hướng người được hỏi đến giải pháp đã chọn:

- Nên hỏi: “Lần gần nhất bạn gặp hồ sơ thiếu thông tin là khi nào, bạn đã xử lý thế nào?”
- Tránh hỏi: “Có phải vì phần mềm cũ chậm nên cần tự động hóa ngay bước này không?”
- Nên hỏi: “Đâu là căn cứ bạn dùng để duyệt hoặc từ chối?”
- Tránh hỏi: “Mọi phê duyệt đã đúng quy định rồi, phải không?”

Một câu trả lời “luôn luôn” hoặc “không bao giờ” là điểm khởi đầu để tìm điều kiện ngoại lệ, chưa phải kết luận.

### 5.4. Thống nhất nguyên tắc bảo mật và an toàn

Trước khi xem màn hình, chụp ảnh, lấy dữ liệu hoặc ghi âm, cần làm rõ cách xin phép, mục đích, nơi lưu, quyền truy cập và thời hạn lưu theo chính sách tổ chức. Dùng dữ liệu tổng hợp/ẩn thông tin nhạy cảm khi có thể. Nếu bắt buộc xem hồ sơ thật, chỉ thu những trường cần thiết và không sao chép tùy tiện thông tin khách hàng, nhân sự, lương, tài khoản ngân hàng hay dữ liệu cá nhân.

Người được phỏng vấn phải hiểu rằng khảo sát nhằm làm rõ **quy trình và kiểm soát**, không nhằm xếp hạng năng suất cá nhân. Điều này đặc biệt hữu ích khi tìm hiểu thao tác ngoài hệ thống, ghi nhận lỗi và các biện pháp khắc phục tự phát.

## 6. Quy trình điều hành một cuộc phỏng vấn

### Bước 1 — Xác định bối cảnh và vai trò

Mời người tham gia mô tả vị trí của họ trong luồng công việc, đơn vị, ca làm, hệ thống sử dụng, loại giao dịch và các điểm bàn giao. Xác định họ đang trả lời với tư cách người trực tiếp thực hiện, người phê duyệt hay chủ quy trình.

### Bước 2 — Đi theo một giao dịch đã xảy ra

Bắt đầu bằng câu hỏi: “Bạn có thể kể và chỉ ra các bước của một giao dịch đã hoàn tất gần đây, từ lúc nhận thông tin đến khi bàn giao không?”

Ghi từng bước:

1. Điều gì kích hoạt bước này?
2. Ai thực hiện? Ai giao cho họ?
3. Dữ liệu/chứng từ đầu vào từ đâu?
4. Thao tác ở hệ thống, bảng tính hoặc kênh nào?
5. Quy tắc xử lý hoặc kiểm tra là gì?
6. Bước tạo ra chứng từ, dữ liệu hoặc trạng thái nào?
7. Chuyển cho ai, theo kênh nào, dựa vào tín hiệu gì?

Không chỉ hỏi về “quy trình chuẩn”. Sau khi đã hiểu luồng thông thường, cần đi qua ít nhất một trường hợp bị từ chối, sửa lại, hủy, làm lại, trễ hạn hoặc phải xin ngoại lệ nếu có.

### Bước 3 — Đào sâu quyết định và điểm kiểm soát

Hỏi về hạn mức, điều kiện phê duyệt, người ủy quyền, cách kiểm tra ngân sách, vai trò được phép sửa dữ liệu sau duyệt và cách phát hiện giao dịch bị bỏ sót. Ghi rõ **quy tắc hiện hành** và **bằng chứng kiểm soát**, tránh viết “đã có kiểm soát” khi mới nghe mô tả bằng lời.

### Bước 4 — Ghi nhận dữ liệu và hệ thống

Xác định tên trường, nguồn chuẩn, mã định danh, danh mục dùng chung, giá trị mặc định, thao tác sao chép, lịch truyền dữ liệu, cách sửa sai, dữ liệu thiếu, dữ liệu bị trùng và nơi lưu lịch sử. Hỏi các bộ phận nhận bàn giao có phải nhập lại thông tin không.

### Bước 5 — Lượng hóa bằng chứng

Đặt câu hỏi về khối lượng, chu kỳ, thời gian chờ, số lần trả hồ sơ, tỷ lệ lỗi, tần suất ngoại lệ và số lượng tồn đọng. Mỗi số liệu cần ghi rõ **nguồn, kỳ đo, mẫu số và cách tính**; nếu chỉ là ước tính của người trả lời, đánh dấu “ước tính chưa xác minh”.

### Bước 6 — Tóm tắt lại ngay trong cuộc họp

Diễn giải ngắn những gì đã ghi nhận và mời người tham gia sửa: “Theo tôi hiểu, sau khi trưởng bộ phận chấp thuận, người mua hàng còn kiểm tra mã ngân sách rồi mới phát đơn; trường hợp thiếu mã được gửi lại người đề nghị. Có bước nào bị thiếu không?”

### Bước 7 — Chốt nội dung cần xác minh

Đọc lại các điểm chưa chắc chắn: quy tắc không nhất quán, màn hình chưa kiểm tra, chứng từ chưa cung cấp, số liệu cần truy xuất hoặc chủ sở hữu chưa xác định. Ghi người phụ trách và hạn phản hồi, không suy diễn thành yêu cầu hệ thống đã được phê duyệt.

## 7. Bộ câu hỏi riêng cho người trực tiếp thực hiện

Mục tiêu là **quan sát cách công việc thực sự diễn ra**: thao tác, quyết định nhỏ, thông tin phải nhập, điểm chờ và cách sửa sai.

| Nhóm câu hỏi | Câu hỏi phỏng vấn | Thông tin cần ghi |
|---|---|---|
| Kích hoạt và đầu vào | Điều gì báo bạn bắt đầu? Bạn nhận từ ai và qua kênh nào? | Event đầu vào, người gửi, chứng từ, hệ thống |
| Thứ tự thao tác | Bạn làm gì đầu tiên? Bước tiếp theo là gì? | Chuỗi bước, thao tác thủ công và tự động |
| Quy tắc nghiệp vụ | Bạn kiểm tra điều kiện gì trước khi lưu/chuyển? | Quy tắc, ngưỡng, dữ liệu bắt buộc |
| Đầu ra và bàn giao | Khi xong, bạn tạo gì và ai biết việc đã xong? | Chứng từ, trạng thái, thông báo, bên nhận |
| Dữ liệu nhập lại | Có trường nào phải copy giữa hệ thống hoặc từ bảng tính không? | Mapping ngầm, điểm sinh lỗi, nguồn chuẩn |
| Ngoại lệ | Lần gần đây nhất hồ sơ bị trả hoặc lỗi đồng bộ diễn ra thế nào? | Trường hợp cụ thể, bước xử lý, thời gian |
| Khối lượng | Mỗi ngày/tuần có bao nhiêu hồ sơ? Cao điểm khi nào? | Số lượng và kỳ đo; nguồn kiểm chứng |
| Quyền và kiểm soát | Bạn được sửa/hủy sau phê duyệt không? Ai xem lịch sử? | Quyền thao tác, audit trail, điểm xung đột |
| Chất lượng dữ liệu | Trường nào thường thiếu, sai, trùng hoặc chậm? | Danh sách vấn đề dữ liệu, tần suất |
| Hỗ trợ vận hành | Khi hệ thống treo hoặc tích hợp lỗi, bạn liên hệ ai? | Cách vận hành hiện tại, khôi phục, hỗ trợ |

**Câu hỏi đào sâu hữu ích:** “Bạn có thể chỉ ra một lần cụ thể không?”, “Dấu hiệu nào cho biết bước này hoàn tất?”, “Nếu người tiếp nhận không phản hồi thì chuyện gì xảy ra?”, “Ai có quyền sửa lại và dấu vết sửa ở đâu?”

Khi người thực hiện nói “tôi luôn làm bằng Excel”, cần hỏi **Excel dùng để tính toán, lưu quyết định, bổ sung dữ liệu thiếu hay chỉ để theo dõi**. Cùng một công cụ có thể che giấu nhiều nhu cầu khác nhau, dẫn tới yêu cầu ERP khác nhau.

## 8. Bộ câu hỏi riêng cho người phê duyệt

Người phê duyệt không chỉ nhấn nút “Approve”. Họ có thể kiểm tra ngân sách, tính hợp lệ, giá, hạn mức, rủi ro, sự phù hợp hợp đồng hoặc khả năng ghi nhận kế toán.

| Nhóm câu hỏi | Câu hỏi phỏng vấn | Thông tin cần ghi |
|---|---|---|
| Thẩm quyền | Bạn được duyệt loại giao dịch nào, trong hạn mức và pháp nhân nào? | Nguồn quy định, điều kiện giới hạn |
| Tiêu chí duyệt | Bạn cần nhìn những dữ liệu/chứng từ nào để đồng ý? | Checklist, nguồn dữ liệu, bước kiểm soát |
| Từ chối/trả lại | Khi nào bạn từ chối hoặc yêu cầu bổ sung? | Nhánh ngoại lệ, lý do, trạng thái |
| Trình tự phê duyệt | Phải có những cấp duyệt nào và theo thứ tự nào? | Workflow, cấp song song/nối tiếp |
| Ủy quyền | Khi bạn nghỉ hoặc vắng mặt, ai thay, trong bao lâu và ai cấp ủy quyền? | Cơ chế delegation, nhật ký hiệu lực |
| Xung đột vai trò | Người tạo và người duyệt có thể là cùng người không? Hệ thống ngăn bằng cách nào? | SoD, kiểm soát bù trừ khi có ngoại lệ |
| Thay đổi sau duyệt | Dữ liệu gì được sửa sau khi bạn đồng ý? Có cần duyệt lại không? | Quy tắc version, vô hiệu hóa phê duyệt |
| Chậm phê duyệt | Bạn nhận thông báo thế nào? Có SLA và cơ chế nhắc/chuyển cấp không? | Điểm chờ, kênh nhắc, escalations |
| Bằng chứng | Ở đâu chứng minh bạn đã duyệt đúng lúc, đúng hồ sơ? | Audit trail, chữ ký, phiên bản chứng từ |
| Hạch toán/tuân thủ | Có ngưỡng, chính sách hoặc điều kiện pháp lý buộc phải dừng không? | Điều kiện bắt buộc, chủ kiểm soát |

Cần phân biệt **người xét duyệt nghiệp vụ** với **người ký ngân hàng**, **người xác nhận kế toán** và **người có quyền quản trị hệ thống**. Một quy trình có thể có nhiều loại phê duyệt, và một phê duyệt không tự động thay thế các loại còn lại.

Nếu người phê duyệt mô tả “hồ sơ thiếu vẫn được duyệt để kịp tiến độ”, hãy hỏi quy tắc ngoại lệ đã ban hành, người cấp phép, cơ chế kiểm soát bù, bằng chứng lưu và tần suất. Không lập tức gắn nhãn tuân thủ hay không tuân thủ khi chưa đối chiếu chính sách và giao dịch thực.

## 9. Bộ câu hỏi riêng cho chủ quy trình

Chủ quy trình trả lời câu hỏi **quy trình tồn tại để tạo kết quả gì, ai chịu trách nhiệm và điều gì phải được kiểm soát**.

| Nhóm câu hỏi | Câu hỏi phỏng vấn | Kết quả cần làm rõ |
|---|---|---|
| Mục tiêu | Quy trình đang tối ưu cho mục tiêu nào: kiểm soát, tốc độ, chi phí, chất lượng dữ liệu? | Kết quả cần đạt, đánh đổi được phép |
| Ranh giới | Ai sở hữu từ đầu đến cuối? Điểm giao nào thường phát sinh tranh chấp? | Ownership và giao diện liên phòng ban |
| Chính sách | Quy định nào chi phối các nhánh, hạn mức và quyền quyết định? | Bộ quy tắc và nguồn có hiệu lực |
| Biến thể | Khác biệt nào giữa pháp nhân, loại hàng, địa điểm hoặc khách hàng là chính đáng? | Biến thể cần giữ hay hợp nhất |
| Chỉ số | Theo dõi chất lượng bằng KPI nào, công thức và nguồn dữ liệu nào? | Baseline và tiêu chí cải thiện |
| Rủi ro | Sai sót hoặc gian lận nào có thể gây thiệt hại lớn? | Kiểm soát bắt buộc và điểm thất bại |
| Bất cập | Những vấn đề nào là hạn chế chính sách, con người, dữ liệu hay công nghệ? | Phân loại nguyên nhân, mức ưu tiên |
| Phạm vi quyền | Ai được thay đổi quy tắc, duyệt ngoại lệ hoặc chấp nhận rủi ro? | Ma trận quyết định và chuyển cấp |
| Triển khai ERP | Quy tắc nào bắt buộc giữ, quy tắc nào có thể thay đổi sau phê duyệt? | Ràng buộc thiết kế, khả năng fit-gap |
| Nghiệm thu | Ai xác nhận luồng mục tiêu và kịch bản UAT đạt yêu cầu? | Chủ thể phê duyệt thiết kế và kiểm thử |

Chủ quy trình có thể khẳng định “mọi nhà máy làm giống nhau”. Cần kiểm chứng với các nhà máy có biến thể đáng kể, đối chiếu hồ sơ và lý do khác biệt. Chủ quy trình cũng có thể không phải người có **quyền chấp thuận thay đổi ngân sách, chính sách kế toán hoặc kiểm soát bắt buộc**; chuyển cấp theo quy định khi vượt thẩm quyền.

## 10. Kỹ thuật phỏng vấn giúp tìm ra công việc bị che khuất

### 10.1. “Đi theo giao dịch” thay vì chỉ hỏi ý kiến

Yêu cầu người tham gia chọn một giao dịch đã hoàn tất, truy từ lúc phát sinh tới đầu ra. Chụp lại các mốc trạng thái hoặc ghi mã giao dịch đã được xử lý bảo mật. Dữ liệu có thể được ẩn danh nhưng vẫn phải giữ khả năng đối chiếu trong phạm vi được phép.

Một câu chuyện thực tế cung cấp những thông tin mà sơ đồ chính thức dễ bỏ qua: người dùng nhập dữ liệu ba lần, chứng từ bị trả do thiếu mã dự án, trạng thái “đã duyệt” trong email không được đồng bộ vào ERP cũ, kế toán phải cập nhật thủ công vào cuối ngày.

### 10.2. Quan sát công việc (*shadowing*) trong phạm vi cho phép

Với công việc nhiều thao tác, quan sát màn hình hoặc ca xử lý giúp xác định bước ẩn và thời gian chờ. Người quan sát cần ghi rõ việc nào chỉ do thấy một lần; không mặc định mọi giao dịch đều giống buổi quan sát. Không sử dụng tài khoản cá nhân của nhân viên để thao tác ngoài quyền được cấp.

### 10.3. Đối chiếu “người kể – chứng từ – dấu vết hệ thống”

Áp dụng ba lớp bằng chứng:

1. **Lời kể:** thông tin định tính về cách làm và nguyên nhân.
2. **Chứng từ:** hồ sơ gốc, phê duyệt, biên bản, biểu mẫu, bảng tính và kết quả đối soát.
3. **Dấu vết hệ thống:** trạng thái, lịch sử thay đổi, thời điểm, mã tham chiếu và các sự kiện tích hợp.

Nếu ba lớp không khớp, coi là **chênh lệch cần xác minh**, không tự xóa đi sự khác biệt. Log kỹ thuật có thể không phản ánh toàn bộ hành động ngoài hệ thống; lời kể có thể không nhớ chính xác mốc thời gian; SOP có thể là phiên bản cũ.

### 10.4. Hỏi tình huống ngoại lệ bằng cấu trúc nhất quán

Với mỗi ngoại lệ, ghi:

- **Điều kiện kích hoạt:** dữ liệu thiếu, giá lệch, khách hàng bị khóa, lỗi mạng, người duyệt vắng mặt.
- **Cách phát hiện:** hệ thống cảnh báo, người dùng kiểm tra thủ công, bên nhận thông báo.
- **Cách xử lý:** trả hồ sơ, chỉnh dữ liệu, tạm treo, phê duyệt ngoại lệ hoặc tái xử lý.
- **Ai được phép:** vai trò, hạn mức và kiểm soát.
- **Đầu ra:** chứng từ sửa, trạng thái, hạch toán đảo, audit trail.
- **Tác động:** độ trễ, lỗi dữ liệu, chênh lệch, rủi ro và thời gian hỗ trợ.

Một quy trình chỉ mô tả luồng thuận (*happy path*) thường chưa đủ để xây dựng kịch bản SIT/UAT và cutover trong dự án ERP.

## 11. Tình huống xuyên suốt: khảo sát quy trình mua hàng đến thanh toán

*Tất cả nhân vật, quy tắc, số liệu và mã hồ sơ trong ví dụ dưới đây là giả định học tập. Các chính sách phê duyệt, hạch toán và ngưỡng chấp nhận thực tế phải do doanh nghiệp xác nhận.*

Một doanh nghiệp có hệ thống mua hàng cũ, ERP kế toán và các file Excel theo dõi ngân sách. Nhóm triển khai ERP mới cần khảo sát luồng **purchase-to-pay (P2P)**: yêu cầu mua → phê duyệt → phát đơn mua → nhận hàng → ghi nhận hóa đơn → thanh toán.

### 11.1. Ba cuộc phỏng vấn cho kết quả khác nhau

**Người thực hiện — nhân viên mua hàng:**

- Hồ sơ phát sinh từ biểu mẫu điện tử; có trường hợp người yêu cầu gửi qua email vì thiếu mã trung tâm chi phí.
- Người mua kiểm tra ba báo giá cho một số nhóm hàng theo chính sách nội bộ, rồi nhập lại mã hàng và nhà cung cấp vào ứng dụng cũ.
- Nếu người phê duyệt đang đi công tác, đôi khi nhóm hỏi ý kiến qua tin nhắn và bổ sung bằng chứng vào hồ sơ sau.
- Đơn mua được gửi nhà cung cấp bằng email; trạng thái chấp nhận của nhà cung cấp nằm ngoài ứng dụng.

**Người phê duyệt — trưởng bộ phận:**

- Kiểm tra nhu cầu, ngân sách còn lại và hạn mức thẩm quyền.
- Khẳng định các yêu cầu vượt hạn mức phải được trình cấp cao hơn.
- Cho biết chính sách có ủy quyền nhưng chưa chắc mọi nhân viên biết cách kích hoạt trên hệ thống.
- Muốn hồ sơ hiển thị đủ ngân sách và tài liệu chứng minh để tránh mở nhiều file.

**Chủ quy trình — quản lý mua sắm:**

- Mục tiêu là mua đúng nhu cầu và ngân sách, tuân thủ phân quyền, có thể kiểm toán và giảm thời gian chờ.
- Quy định mọi thay đổi số lượng/giá sau phê duyệt phải đánh giá tác động đến bước duyệt trước.
- Tin rằng các bước phê duyệt đã được ghi nhận tập trung nhưng chưa có báo cáo đối chiếu giữa email và hệ thống.
- Xem việc chia sẻ mã nhà cung cấp giữa mua hàng, kho và kế toán là điểm cần chuẩn hóa khi triển khai ERP.

**Nhận định ban đầu:** có khả năng thiếu đồng bộ bằng chứng phê duyệt, nhập lại dữ liệu, bất nhất về mã và thiếu dữ liệu ngân sách tại bước quyết định. Đây mới là **giả thuyết khảo sát**, chưa phải kết luận nguyên nhân hoặc đề xuất tùy biến.

### 11.2. Lần theo một giao dịch mẫu

Chọn giao dịch đã được phép sử dụng làm minh họa, mã giả **PR-2408**, với các mốc thời gian tương đối:

| Mốc | Sự kiện trên hồ sơ | Nhóm thực hiện | Điều cần đối chiếu |
|---|---|---|---|
| D0 08:30 | Bộ phận đề nghị tạo yêu cầu | Người yêu cầu | Biểu mẫu, người tạo, mã ngân sách |
| D0 10:00 | Hồ sơ được nhập vào hệ thống mua hàng | Nhân viên mua | Vì sao có khoảng chờ 1 giờ 30 phút? |
| D1 14:00 | Trưởng bộ phận phê duyệt | Người phê duyệt | Nguồn phê duyệt, hạn mức và phiên bản chứng từ |
| D2 09:00 | Đơn mua được phát hành | Nhân viên mua | Có kiểm tra điều kiện sau duyệt không? |
| D5 16:00 | Kho ghi nhận hàng đã nhận | Nhân viên kho | Số lượng, chất lượng, sai lệch so với PO |
| D6 11:00 | Kế toán nhận hóa đơn | Kế toán phải trả | Mã PO, mã nhà cung cấp, số tiền/thuế |
| D7 15:00 | Hóa đơn được đối chiếu | Kế toán phải trả | Đối chiếu đơn mua–nhập hàng–hóa đơn |

**D0, D1...** là các ngày liên tiếp theo lịch trong ví dụ; đây không phải lịch sử giao dịch thật. Khoảng D0 08:30 đến D1 14:00 là **29 giờ 30 phút theo thời gian lịch**, không thể tự suy ra người phê duyệt “làm việc chậm” 29 giờ 30 phút. Muốn đo thời gian xử lý, phải tách **thời gian chờ**, **thời gian thao tác**, lịch làm việc, ngày nghỉ, thông tin thiếu và các mốc ngoài hệ thống.

Tương tự, từ D2 đến D5 bao gồm thời gian giao hàng của nhà cung cấp nên không thể dùng toàn bộ để quy trách nhiệm cho quy trình phê duyệt nội bộ. Phân tách đúng giai đoạn giúp lựa chọn KPI cải thiện công bằng.

### 11.3. Thử định lượng bằng mẫu giao dịch

Giả sử nhóm được cung cấp **20 yêu cầu mua hàng trong cùng một kỳ và đơn vị** để quan sát thao tác trả hồ sơ, sau khi xác minh tính đầy đủ của danh sách:

| Trạng thái hồ sơ | Số giao dịch |
|---|---:|
| Không phải yêu cầu bổ sung | 11 |
| Phải yêu cầu bổ sung một lần | 6 |
| Phải yêu cầu bổ sung từ hai lần trở lên | 3 |
| **Tổng mẫu** | **20** |

Tỷ lệ yêu cầu bổ sung **ít nhất một lần trong mẫu** là (6 + 3) / 20 = **45%**. Tỷ lệ này chỉ mô tả tập 20 hồ sơ được xem xét; không khẳng định toàn doanh nghiệp có tỷ lệ 45%. Cần kiểm tra mẫu được lấy theo quy tắc nào, dữ liệu bao gồm các nhóm hàng/pháp nhân nào, có bỏ sót hồ sơ hủy hoặc tồn đọng không và định nghĩa “yêu cầu bổ sung” có nhất quán không.

Nếu lý do bổ sung là thiếu mã trung tâm chi phí, phải hỏi thêm liệu mã không có ở hệ thống nguồn, người tạo không được truy cập danh mục, dữ liệu master bị thiếu hay trường nhập không bắt buộc. Những nguyên nhân này dẫn đến các giải pháp rất khác nhau.

### 11.4. Lập sơ đồ as-is có vai trò và điểm giao

~~~mermaid
flowchart TD
    A["Người yêu cầu: tạo PR"] --> B{"Đủ dữ liệu và mã ngân sách?"}
    B -- "Không" --> C["Bổ sung / chỉnh hồ sơ"]
    C --> B
    B -- "Có" --> D["Trưởng bộ phận: kiểm tra và phê duyệt"]
    D --> E{"Đúng hạn mức / quy tắc?"}
    E -- "Không" --> F["Chuyển cấp hoặc từ chối theo quy định"]
    F --> G["Cập nhật trạng thái và thông báo"]
    E -- "Có" --> H["Mua hàng: kiểm tra, phát PO"]
    H --> I["Nhà cung cấp: giao hàng"]
    I --> J["Kho: xác nhận hàng thực nhận"]
    J --> K["Kế toán: nhận hóa đơn, đối chiếu"]
    K --> L{"Hóa đơn phù hợp và đủ điều kiện?"}
    L -- "Không" --> M["Giải quyết chênh lệch với các bên"]
    M --> K
    L -- "Có" --> N["Thanh toán theo thẩm quyền và kế hoạch"]
~~~

Sơ đồ này là **bản phác thảo ban đầu để xác minh**. Nó chưa chứng minh thứ tự duyệt theo giá trị, điều kiện nào bắt buộc có PO, chứng từ nào có thể thanh toán không qua nhận hàng, cách xử lý trả hàng hoặc ngoại lệ thuế. Các nhánh phải được xác nhận với chủ quy trình và người giữ kiểm soát liên quan.

### 11.5. Đối chiếu quan điểm, tìm bằng chứng và ghi câu hỏi mở

| Nội dung khác biệt | Lời kể | Bằng chứng cần lấy | Kết luận hợp lệ lúc này |
|---|---|---|---|
| Duyệt qua tin nhắn | Người thực hiện nói có; chủ quy trình nghĩ mọi duyệt đã ở ứng dụng | SOP đang hiệu lực, một số hồ sơ có dấu thời gian và đường phê duyệt | **Chưa xác minh** độ phổ biến và tính hợp lệ |
| Dữ liệu ngân sách | Người duyệt nói phải tra file khác | Màn hình phê duyệt, quyền truy cập, báo cáo ngân sách | Có khả năng dữ liệu phân tán; cần khảo sát nguồn chuẩn |
| Mã nhà cung cấp | Mua hàng nói nhập lại, kế toán dùng danh mục khác | Mẫu chứng từ, danh mục mã, quy tắc đồng bộ | Cần so khớp khóa định danh và dữ liệu master |
| Thay đổi giá sau duyệt | Chủ quy trình yêu cầu rà soát lại | Cấu hình workflow, chứng từ đã sửa, audit log | Cần kiểm chứng cách hệ thống xử lý thay đổi sau duyệt |
| Ngoại lệ khi người duyệt vắng | Người duyệt nói có ủy quyền | Quy chế ủy quyền và hồ sơ kích hoạt thực tế | Chưa thể kết luận cơ chế đã hoạt động |

Bảng trên tách **quan sát**, **bằng chứng cần bổ sung** và **kết luận tạm thời**. Không biến “người thực hiện khai có phê duyệt qua tin nhắn” thành kết luận rằng doanh nghiệp cho phép hoặc cấm hành vi đó khi chưa đối chiếu chính sách.

### 11.6. Ghi nhận đầu vào cho ERP mà chưa thiết kế vội

Từ tình huống này, nhóm có thể mở các mục khảo sát và yêu cầu cần làm rõ:

- **OBS-P2P-01:** Người thực hiện nhập lại mã nhà cung cấp và mã chi phí; cần xác định hệ thống nguồn chuẩn và tần suất sai.
- **Q-P2P-02:** Cơ chế phê duyệt ngoài hệ thống có được quy định không? Người nào và trường hợp nào được phép?
- **RISK-P2P-03:** Rủi ro không còn giá trị phê duyệt nếu giá trị/số lượng chứng từ thay đổi sau duyệt.
- **DATA-P2P-04:** Đối soát danh mục nhà cung cấp, mã trung tâm chi phí và trạng thái phê duyệt giữa các hệ thống.
- **CTRL-P2P-05:** Xác định tách biệt người lập, duyệt, phát PO và thanh toán theo chính sách.
- **TEST-P2P-06:** Chuẩn bị kịch bản SIT/UAT cho hồ sơ thiếu dữ liệu, chuyển cấp duyệt, thay đổi sau duyệt và trả hóa đơn.

Những mã trên chỉ minh họa cấu trúc truy vết. **Một observation chưa phải yêu cầu phần mềm đã được phê duyệt**; cần phân tích nguyên nhân, đối chiếu quy tắc, làm fit-gap và xin quyết định thiết kế đúng thẩm quyền.

## 12. Ghi chép phỏng vấn có thể truy vết và kiểm chứng

### 12.1. Cấu trúc biên bản đề xuất

~~~yaml
interviewId: "INT-ASIS-P2P-003"
process: "Mua hàng đến thanh toán"
scope: "Tạo và phê duyệt yêu cầu mua hàng"
organization: "Đơn vị A - tên minh họa"
intervieweeRole: "Người thực hiện / Người phê duyệt / Chủ quy trình"
interviewDate: "YYYY-MM-DD"
interviewer: "Vai trò khảo sát"
processVersionOrSOP: "Mã và phiên bản tài liệu nếu có"
transactionsReviewed:
  - "PR-2408 (mã đã xử lý bảo mật)"
findings:
  - id: "OBS-P2P-01"
    type: "Observed / Reported / Inferred / Unverified"
    statement: "Nhập lại mã nhà cung cấp ở bước phát PO"
    businessImpact: "Có nguy cơ sai mã và tăng thao tác"
    evidenceRef: "Liên kết nguồn được phép lưu"
    evidenceStatus: "Cần xác minh bằng giao dịch/log"
    affectedRoles: ["Mua hàng", "Kế toán"]
    ownerToValidate: "Chủ quy trình mua sắm"
openQuestions:
  - "Danh mục nhà cung cấp chuẩn nằm ở hệ thống nào?"
actions:
  - action: "Đối chiếu mã nhà cung cấp ở 2 hệ thống"
    owner: "Data owner"
    dueDate: "YYYY-MM-DD"
reviewStatus: "DRAFT"
~~~

Ví dụ sử dụng cấu trúc YAML để minh họa dữ liệu biên bản; không phải yêu cầu phải dùng YAML trong dự án. Tên người, đường dẫn file, mã chứng từ và định dạng có thể theo công cụ quản lý của doanh nghiệp.

### 12.2. Tách bốn mức thông tin

| Nhãn | Ý nghĩa | Ví dụ cách ghi |
|---|---|---|
| **Observed (đã quan sát)** | Người khảo sát trực tiếp thấy thao tác hoặc bản ghi | “Trong buổi quan sát, người mua nhập mã nhà cung cấp từ file Excel vào hệ thống.” |
| **Reported (được thuật lại)** | Người tham gia mô tả nhưng chưa kiểm chứng độc lập | “Nhân viên cho biết mỗi tuần xảy ra vài hồ sơ thiếu mã.” |
| **Inferred (suy luận)** | Giả thuyết rút ra từ nhiều dấu hiệu | “Có thể danh mục master chưa đồng bộ.” |
| **Unverified (chưa xác minh)** | Câu hỏi hoặc kết luận còn thiếu bằng chứng | “Chưa rõ người duyệt vắng mặt được ủy quyền theo quy định nào.” |

Mỗi phát hiện nên có **nguồn, thời điểm, phạm vi, người xác nhận và mức độ chắc chắn**. Không dùng suy luận làm dữ kiện để thiết kế workflow hoặc di chuyển dữ liệu khi chưa chứng minh.

### 12.3. Đặt mã và liên kết xuyên các giai đoạn

~~~text
INT-ASIS-P2P-003 (biên bản người thực hiện)
            |
            v
OBS-P2P-01 (nhập lại mã nhà cung cấp)
            |
            +--> EVD-P2P-11 (giao dịch và ảnh màn hình đã xử lý bảo mật)
            +--> DATA-P2P-04 (đối soát danh mục nguồn/đích)
            |
            v
ASIS-P2P-01 (sơ đồ luồng và các điểm giao)
            |
            v
GAP-P2P-0XX (kết quả phân tích fit-gap)
            |
            v
REQ-P2P-0XX (yêu cầu đã xác nhận)
            |
            v
DES-P2P-0XX / SIT-P2P-0XX / UAT-P2P-0XX
~~~

Mã ví dụ cho thấy cách truy vết từ phát hiện ban đầu tới thiết kế và kiểm thử; chúng không thay thế quy tắc đánh mã của dự án.

## 13. Xử lý câu trả lời mâu thuẫn và tình huống nhạy cảm

### 13.1. Không “bỏ phiếu theo chức danh”

Giả sử người thực hiện cho biết đơn mua được phát hành sau email duyệt, còn chủ quy trình khẳng định hệ thống phải có trạng thái duyệt. Cần:

1. Làm rõ họ có nói về cùng **loại giao dịch, công ty, khoảng thời gian và phiên bản quy trình** hay không.
2. Đối chiếu SOP và điều lệ phân quyền có hiệu lực tại thời điểm giao dịch.
3. Chọn các giao dịch đã được phép tiếp cận để xem timestamp, trạng thái, bằng chứng phê duyệt và điều kiện ngoại lệ.
4. Mời người giữ kiểm soát hoặc chủ hệ thống giải thích phần không nhất quán.
5. Ghi kết luận theo bằng chứng; nếu chưa đủ, giữ trạng thái **OPEN/UNVERIFIED** và người phụ trách xác minh.

Nếu khác biệt phát sinh do nhiều biến thể **hợp lệ**, sơ đồ cần thể hiện phân nhánh; không ép tất cả vào một luồng chỉ để bảng khảo sát gọn hơn.

### 13.2. Phân biệt chính sách, thực tiễn và mong muốn

Một người có thể nói: “ERP mới phải tự duyệt tất cả yêu cầu dưới một số tiền.” Đây là **đề xuất tương lai**, không phải sự thật của hiện trạng. Ghi vào mục *improvement idea* hoặc *candidate requirement* và kiểm tra với chủ quy trình, người giữ ngân sách, kiểm soát nội bộ.

Không xem một nhu cầu tiện ích là lý do loại bỏ kiểm soát hiện hành. Nếu có bất đồng giữa tốc độ xử lý và tính phù hợp chính sách, cần lập vấn đề và chuyển đúng người có quyền chấp thuận đánh đổi.

### 13.3. Tạo môi trường phỏng vấn khách quan

Các câu hỏi về bypass, sửa dữ liệu, thao tác ngoài hệ thống hoặc lỗi kế toán có thể nhạy cảm. Hãy hỏi về **cách quy trình xử lý tình huống**, không yêu cầu cá nhân thú nhận sai phạm trong buổi khảo sát. Không hứa hẹn bảo mật tuyệt đối trái với chính sách và trách nhiệm báo cáo của tổ chức. Nếu xuất hiện dấu hiệu rủi ro nghiêm trọng, sử dụng kênh quản trị/kiểm soát đã được quy định; bảo vệ dữ liệu và quyền truy cập bằng chứng.

## 14. Chuyển phát hiện thành bộ tài liệu as-is và đầu vào fit-gap

Sau các buổi phỏng vấn, nhóm triển khai cần tổng hợp **theo quy trình**, không chỉ ghép các biên bản theo tên người.

### Bộ tài liệu nên có

1. **Process inventory:** tên quy trình, mục tiêu, điểm bắt đầu/kết thúc, chủ quy trình, hệ thống liên quan và mức ưu tiên.
2. **Process map / swimlane:** các bước, vai trò, sự kiện, quyết định, nhánh ngoại lệ, đầu vào/đầu ra và điểm bàn giao.
3. **RACI hoặc ma trận trách nhiệm:** ai thực hiện, ai phê duyệt/chịu trách nhiệm, ai cần tham vấn/thông báo; gắn với vai trò nghiệp vụ thực.
4. **Ma trận quyền và kiểm soát hiện trạng:** quyền tạo, xem, sửa, duyệt, hủy, ủy quyền, nhật ký; các trường hợp SoD cần kiểm tra.
5. **Data and integration inventory:** thực thể, nguồn chuẩn, định danh, chuyển đổi dữ liệu, giao diện và lịch đồng bộ.
6. **Issue/risk/open question log:** hiện tượng, bằng chứng, mức tác động, người xử lý, hạn, trạng thái.
7. **Baseline KPI:** khối lượng, thời gian xử lý/chờ, số giao dịch lỗi, tần suất ngoại lệ, nguồn và công thức đo.
8. **Danh mục yêu cầu ứng viên cho fit-gap:** phân biệt yêu cầu bắt buộc, kỳ vọng cải tiến, giả định và quyết định chờ phê duyệt.

### Phân loại phát hiện đúng bản chất

| Phát hiện | Cần xem xét điều gì trước khi đề xuất ERP? |
|---|---|
| Nhiều lần nhập lại thông tin | Nguồn master, API hiện có, chất lượng dữ liệu, trách nhiệm sở hữu |
| Hồ sơ thường phải trả do thiếu trường | Quy tắc nhập, hướng dẫn người dùng, dữ liệu tham chiếu, workflow |
| Duyệt qua email/tin nhắn | Chính sách duyệt, bằng chứng, ủy quyền và khả năng audit |
| Hệ thống tích hợp cập nhật cuối ngày | Nhu cầu thời gian thực, tải, SLA, cơ chế xử lý lỗi và đối soát |
| Số dư khác nhau giữa hai sổ | Ngày chốt, chính sách hạch toán, mapping, dữ liệu thiếu hoặc trùng |
| Người dùng có quyền quá rộng | Vai trò, phân tách nhiệm vụ, quyền thực tế và quy tắc kiểm soát |
| Luồng xử lý chậm ở bước bàn giao | Thời gian chờ, thiếu đầu vào, tải công việc, hệ thống và SLA |

Một vấn đề “người dùng phải nhập lại dữ liệu” có thể được xử lý bằng quản trị master data, tích hợp, thay đổi phân công, sửa biểu mẫu hoặc chuẩn hóa chính sách. Không mặc định rằng **mọi điểm đau đều cần tùy biến ERP**.

### Chu trình kiểm chứng đầu ra

~~~mermaid
flowchart TD
    A["Phỏng vấn theo vai trò"] --> B["Thu bằng chứng và quan sát giao dịch"]
    B --> C["Vẽ as-is, ghi vấn đề và số liệu"]
    C --> D["Đối chiếu người thực hiện - người duyệt - chủ quy trình"]
    D --> E{"Còn mâu thuẫn / thiếu bằng chứng?"}
    E -- "Có" --> F["Phỏng vấn bổ sung hoặc kiểm tra chứng từ/log"]
    F --> D
    E -- "Không hoặc đã ghi giới hạn" --> G["Chủ quy trình xác nhận phạm vi as-is"]
    G --> H["Bàn giao fit-gap, yêu cầu, dữ liệu, phân quyền, tích hợp và test"]
~~~

Chủ quy trình xác nhận **mô tả hiện trạng trong phạm vi mình quản lý**; các rủi ro hoặc nghĩa vụ thuộc tài chính, kiểm soát và an toàn thông tin vẫn cần người có thẩm quyền tương ứng xem xét. Có thể chốt bộ hồ sơ với danh sách câu hỏi mở rõ ràng, thay vì sửa thành “đã thống nhất” khi còn bất định quan trọng.

## 15. Kiểm tra chất lượng khảo sát và dấu hiệu cần phỏng vấn tiếp

Một kết quả phỏng vấn có thể xem là đủ tốt để chuyển sang bước phân tích kế tiếp khi:

- **Bao phủ vai trò:** mỗi điểm kiểm soát/điểm bàn giao quan trọng có tiếng nói của người thực hiện, người quyết định và chủ quy trình liên quan.
- **Bao phủ biến thể:** các nhánh ngoại lệ và biến thể ảnh hưởng lớn đã được mô tả hoặc đánh dấu thiếu.
- **Có minh chứng:** phát hiện trọng yếu có hồ sơ giao dịch, chính sách, log, đối soát hoặc kế hoạch xác minh cụ thể.
- **Ranh giới rõ:** mọi sơ đồ có điểm bắt đầu/kết thúc, người chịu trách nhiệm, đầu vào/đầu ra, hệ thống và phạm vi đơn vị.
- **Quy tắc có chủ:** hạn mức, quyền phê duyệt, thay đổi sau duyệt và ngoại lệ được đối chiếu nguồn có hiệu lực.
- **Dữ liệu đủ cho thiết kế:** xác định các thực thể/mã quan trọng, nguồn chuẩn, điểm nhập lại và điểm sai lệch.
- **Mức độ chắc chắn rõ:** không dùng ước tính không nguồn làm KPI chính thức; có nhãn cho điều chưa kiểm chứng.
- **Được xác nhận:** chủ quy trình và các chủ thể kiểm soát liên quan đã rà soát những điểm thuộc thẩm quyền của mình.

### Chỉ số theo dõi nội bộ cho khảo sát

| Chỉ số | Cách đo và diễn giải |
|---|---|
| Tỷ lệ vai trò trọng yếu đã được phỏng vấn | Số vai trò cần khảo sát đã có dữ liệu / tổng vai trò đã xác định |
| Tỷ lệ điểm bàn giao có bằng chứng | Số giao điểm có luồng và nguồn kiểm chứng / tổng giao điểm trong phạm vi |
| Tỷ lệ phát hiện trọng yếu được xác minh | Phát hiện đã có chứng cứ/chủ xác nhận / tổng phát hiện trọng yếu |
| Số câu hỏi mở quá hạn | Open item chưa trả lời sau hạn cần thiết cho fit-gap |
| Mức bao phủ ngoại lệ | Số nhóm ngoại lệ đã ghi nhận so với danh mục ngoại lệ được xác định cho phạm vi |
| Số phát hiện phải sửa sau workshop | Gợi ý tính rõ ràng và khả năng truy vết, không dùng để trách phạt cá nhân |

Các công thức cần thống nhất **mẫu số** trước khi báo cáo, và không nên lấy số lượng biên bản lớn làm bằng chứng khảo sát tốt. Một cuộc phỏng vấn đúng người, đi sâu vào giao dịch có thể hữu ích hơn nhiều cuộc họp chỉ mô tả sơ đồ tổng quan.

## 16. Sai sót thường gặp và cách khắc phục

| Sai sót | Hệ quả khi triển khai ERP | Cách khắc phục |
|---|---|---|
| Chỉ phỏng vấn trưởng phòng | Bỏ sót thao tác thủ công và ngoại lệ | Bổ sung người thực hiện ở các bước quan trọng |
| Chỉ phỏng vấn người nhập liệu | Thiếu mục tiêu, thẩm quyền và kiểm soát | Phỏng vấn người phê duyệt và chủ quy trình |
| Hỏi “anh/chị muốn ERP có gì?” quá sớm | Trộn hiện trạng với thiết kế tương lai | Ghi as-is và bằng chứng trước; tách ý tưởng cải tiến |
| Dựa hoàn toàn vào SOP | Bỏ sót cách làm thực tế và biến thể | Lần theo giao dịch, màn hình, chứng từ và log |
| Chỉ ghi luồng thuận | SIT/UAT thiếu kịch bản lỗi, sửa và từ chối | Hỏi riêng các nhánh ngoại lệ và điều kiện kích hoạt |
| Gộp nhiều loại phê duyệt | Thiết kế phân quyền sai, phát sinh rủi ro SoD | Tách phê duyệt nghiệp vụ, ngân sách, kế toán, thanh toán |
| Đo thời gian lịch rồi gọi là thời gian thao tác | KPI baseline sai và đánh giá không công bằng | Phân tách chờ, làm việc, lịch công tác và thời gian nhà cung cấp |
| Giải quyết bất đồng theo chức danh | Ghi sai hiện trạng, che khuất rủi ro | Xác minh bằng chính sách hiệu lực và giao dịch cụ thể |
| Copy dữ liệu thật vào biên bản không kiểm soát | Rò rỉ dữ liệu và tăng rủi ro tuân thủ | Giới hạn trường, ẩn dữ liệu, kiểm soát quyền và lưu trữ |
| Mọi phát hiện đều trở thành yêu cầu tùy biến | Phình phạm vi, khó bảo trì và nghiệm thu | Phân loại nguyên nhân, thực hiện fit-gap và phê duyệt yêu cầu |
| Không gắn chủ xác minh cho câu hỏi mở | Tài liệu hiện trạng còn giả định ngầm | Ghi owner, deadline và trạng thái open item |
| Bỏ qua người ở điểm giao phòng ban | Sai thiết kế tích hợp/đối soát | Phỏng vấn cả bên gửi lẫn bên nhận dữ liệu |

## 17. Bộ biểu mẫu dùng ngay

### 17.1. Phiếu chuẩn bị phỏng vấn

~~~text
MÃ BUỔI / NGÀY:
QUY TRÌNH / ĐƠN VỊ / PHÁP NHÂN:
ĐIỂM BẮT ĐẦU / KẾT THÚC:
MỤC TIÊU QUYẾT ĐỊNH KHẢO SÁT:
VAI TRÒ NGƯỜI THAM GIA: thực hiện / phê duyệt / chủ quy trình
NGƯỜI GHI NHẬN VÀ NGƯỜI XÁC MINH:
CHÍNH SÁCH, SOP, CHỨNG TỪ THAM CHIẾU:
MÃ GIAO DỊCH MẪU ĐƯỢC PHÉP XEM:
CÁC CÂU HỎI LUỒNG CHUẨN:
CÁC CÂU HỎI NGOẠI LỆ VÀ KIỂM SOÁT:
DỮ LIỆU, HỆ THỐNG, GIAO ĐIỂM CẦN THỬ:
CÁCH LƯU BIÊN BẢN, BẰNG CHỨNG, QUYỀN TRUY CẬP:
~~~

### 17.2. Phiếu ghi nhận một bước hiện trạng

~~~text
STEP ID:
TÊN BƯỚC:
SỰ KIỆN KÍCH HOẠT:
VAI TRÒ THỰC HIỆN:
VAI TRÒ PHÊ DUYỆT (NẾU CÓ):
ĐẦU VÀO / NGUỒN:
HỆ THỐNG, BIỂU MẪU, CÔNG CỤ NGOÀI HỆ THỐNG:
QUY TẮC KIỂM TRA / QUYẾT ĐỊNH:
THAO TÁC / TRẠNG THÁI:
ĐẦU RA / BÊN NHẬN:
TRƯỜNG DỮ LIỆU QUAN TRỌNG:
THỜI GIAN XỬ LÝ / CHỜ / NGUỒN SỐ LIỆU:
NGOẠI LỆ / CÁCH SỬA / DẤU VẾT:
KIỂM SOÁT / PHÂN QUYỀN / SoD:
BẰNG CHỨNG / NGÀY / PHIÊN BẢN:
MỨC TIN CẬY: Observed / Reported / Inferred / Unverified
NGƯỜI XÁC NHẬN / CÂU HỎI CÒN MỞ:
~~~

### 17.3. Câu hỏi kiểm tra trước khi chốt biên bản

- Đã biết ai **thật sự làm**, ai **có quyền duyệt** và ai **chịu trách nhiệm toàn quy trình** chưa?
- Đã nhận diện đủ điểm bàn giao, hệ thống và dữ liệu nguồn/đích chưa?
- Một giao dịch cụ thể có thể truy từ đầu tới cuối không?
- Có ít nhất những ngoại lệ trọng yếu để chuẩn bị SIT/UAT không?
- Hạn mức, ủy quyền và quyền thay đổi sau duyệt có nguồn chính sách không?
- Số liệu thời gian, tần suất, lỗi có kỳ đo và mẫu số không?
- Những điều chưa được xác minh có người chịu trách nhiệm và thời hạn không?
- Chủ quy trình và người giữ kiểm soát liên quan đã xác nhận những phát hiện thuộc quyền mình chưa?

## 18. Bài tập vận dụng

**Bối cảnh:** Doanh nghiệp chuẩn bị triển khai ERP mới cho quy trình xuất hàng và ghi nhận doanh thu. Người xuất kho nói đơn hàng gấp có thể được xử lý khi nhận email xác nhận từ bán hàng; người duyệt tín dụng nói đơn chỉ được xuất khi đạt điều kiện công nợ; chủ quy trình bán hàng tin rằng hệ thống hiện tại tự chặn mọi đơn vượt hạn mức. Một số đơn trong kỳ được xuất trước khi trạng thái tín dụng thay đổi trên hệ thống.

**Yêu cầu:**

1. Lập danh sách người cần phỏng vấn, phân nhóm **người thực hiện / người phê duyệt / chủ quy trình** và nêu thêm nhóm nào phải đối chiếu.
2. Soạn ít nhất **sáu câu hỏi** cho mỗi trong ba nhóm chính. Ưu tiên câu hỏi mở, tình huống cụ thể, quyền hạn, ngoại lệ và chứng cứ.
3. Liệt kê các chứng từ hoặc log cần xin quyền truy cập để kiểm tra điều kiện chặn tín dụng, thời điểm phê duyệt, thời điểm xuất kho và cập nhật công nợ.
4. Phác thảo luồng chuẩn và nhánh giao dịch gấp, nêu các điểm cần xác minh trước khi ghi thành sơ đồ as-is.
5. Tạo ba mục *open question/risk/observation* có mã, mức tin cậy, người xác minh và tác động dự kiến tới phân quyền, tích hợp hoặc kịch bản SIT/UAT.

### Gợi ý tự đối chiếu

Đáp án tốt cần:

- Tách **người phát lệnh xuất**, **người kiểm tra và duyệt tín dụng**, **người giữ quyền kiểm soát hạn mức**; làm rõ chủ quy trình bán hàng và chủ quy trình công nợ có thể khác nhau.
- Đối chiếu thời điểm email, trạng thái tín dụng, log hệ thống nhận lệnh, timestamp xác nhận xuất hàng và nhật ký thay đổi hạn mức; không kết luận vi phạm chỉ từ mốc thời gian chưa đủ.
- Kiểm tra loại đơn hàng, pháp nhân, hạn mức, ngoại lệ khẩn cấp, quyền override và cách ghi bằng chứng phê duyệt.
- Phân biệt sai lệch do **quy tắc nghiệp vụ**, **độ trễ tích hợp**, **phân quyền**, **thao tác thủ công** hay **dữ liệu nguồn**.
- Chuyển phát hiện đã xác minh thành đầu vào fit-gap và test case về đơn vượt hạn mức, ủy quyền hợp lệ, lỗi cập nhật tín dụng, xử lý lại và đối soát doanh thu/công nợ.

## 19. Ghi nhớ

Phỏng vấn hiện trạng ERP là hoạt động **đối chiếu nhiều góc nhìn trên cùng một giao dịch và cùng một quy tắc kiểm soát**. Người thực hiện giúp phát hiện công việc thực, người phê duyệt làm rõ điều kiện quyết định và dấu vết kiểm soát, còn chủ quy trình xác định mục tiêu, ranh giới và trách nhiệm đầu cuối.

Một bộ hồ sơ khảo sát đáng tin phải phân biệt điều **đã quan sát**, điều **được thuật lại**, điều **đang suy luận** và điều **chưa được chứng minh**. Sự phân biệt này giúp nhóm triển khai lựa chọn giải pháp, phân tích fit-gap, thiết kế tích hợp và phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, nghiệm thu, chuyển đổi và hỗ trợ vận hành dựa trên thực tế đã được xác nhận.
