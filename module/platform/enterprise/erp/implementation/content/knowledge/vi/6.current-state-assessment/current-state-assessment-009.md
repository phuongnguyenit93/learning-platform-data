# Xác nhận hiện trạng với người chịu trách nhiệm nghiệp vụ

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao kết quả khảo sát hiện trạng (as-is) phải được **người chịu trách nhiệm nghiệp vụ xác nhận**, thay vì chỉ dựa vào lời kể trong buổi phỏng vấn hoặc sơ đồ do đối tác triển khai tự vẽ.
2. Xác định đúng người xác nhận theo **quy trình, đơn vị, dữ liệu và kiểm soát**; phân biệt trách nhiệm của process owner, key user, data owner, IT, quản lý dự án và đối tác ERP.
3. Kiểm tra và xác nhận mô tả hiện trạng bằng walkthrough, tài liệu nguồn, chứng từ mẫu, log hệ thống, số liệu đối chiếu và biên bản vấn đề.
4. Tổ chức cơ chế xử lý ý kiến mâu thuẫn, ngoại lệ và điểm chưa xác minh; quản lý phiên bản, phạm vi và dấu vết phê duyệt.
5. Tạo một **hồ sơ xác nhận hiện trạng** có thể dùng làm đầu vào cho phân tích fit-gap, thiết kế quy trình đích, tích hợp, dữ liệu, phân quyền, kiểm thử và lập kế hoạch chuyển đổi ERP.

Trong module **ERP_IMPLEMENTATION**, khảo sát hiện trạng là một mắt xích của quá trình lập kế hoạch và triển khai ERP: từ lựa chọn giải pháp, phân tích chênh lệch (fit-gap) đến nghiệm thu và hỗ trợ vận hành; đồng thời chuẩn bị tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Nếu hiện trạng được hiểu sai, các giai đoạn sau có thể thiết kế thiếu bước phê duyệt, chọn sai dữ liệu cần di chuyển, bỏ sót giao diện hoặc xây kịch bản UAT không phản ánh công việc thực tế.

**Nguyên tắc trung tâm:** Bản đồ hiện trạng là một **mô tả có phạm vi, thời điểm và bằng chứng**, cần được chủ sở hữu nghiệp vụ kiểm tra, xác nhận hoặc ghi rõ ngoại lệ. Chữ ký xác nhận as-is **không đồng nghĩa** người ký đồng ý giữ nguyên quy trình đó trong ERP mới.

## 1. Xác nhận hiện trạng là gì và vì sao cần thực hiện?

**Hiện trạng (as-is)** là cách tổ chức **đang thực sự làm việc** trong một phạm vi và thời điểm xác định: ai thực hiện bước nào, dùng tài liệu/hệ thống nào, thông tin chuyển tiếp ra sao, ai phê duyệt, xử lý ngoại lệ thế nào, kiểm soát nào đang áp dụng và kết quả được ghi nhận ở đâu.

**Xác nhận hiện trạng (as-is validation/sign-off)** là hoạt động kiểm tra bản mô tả do nhóm khảo sát tổng hợp so với thực tế và ghi nhận quyết định của người có thẩm quyền về tính đúng đắn, đầy đủ trong phạm vi khảo sát. Đây không chỉ là việc gửi sơ đồ để mọi người “xem cho biết”.

Trong một doanh nghiệp, có thể đồng thời tồn tại:

- **Quy trình được quy định:** chính sách, quy trình ISO, quy chế phê duyệt hoặc hướng dẫn nghiệp vụ đã ban hành.
- **Quy trình được mô tả:** cách nhân viên và trưởng bộ phận kể lại khi phỏng vấn.
- **Quy trình đang vận hành:** những bước thực sự diễn ra trong hệ thống, bảng tính, email, hồ sơ giấy hoặc xử lý thủ công, kể cả ngoại lệ.

Ba cách nhìn này có thể khác nhau. Ví dụ, quy chế yêu cầu đơn hàng vượt hạn mức phải được trưởng bộ phận phê duyệt, nhưng khi khảo sát phát hiện một số đơn đang được cho qua bằng trao đổi email không ghi đầy đủ trong hệ thống. Nếu nhóm dự án chỉ chép quy trình trên giấy, bản as-is sẽ bỏ sót rủi ro kiểm soát; nếu chỉ ghi lời kể của một nhân viên, có thể mô tả sai quy định chính thức.

| Mục đích xác nhận | Kết quả cần có |
|---|---|
| **Thống nhất cách hiểu** | Các bộ phận cùng xác nhận một luồng quy trình xuyên phòng ban và các điểm bàn giao. |
| **Phân biệt chuẩn và ngoại lệ** | Nêu được quy trình thông thường, biến thể theo đơn vị và các trường hợp ít gặp nhưng rủi ro cao. |
| **Phát hiện khoảng trống bằng chứng** | Biết điểm nào đã đối chiếu, điểm nào còn là giả định hoặc ý kiến chưa thống nhất. |
| **Xác lập trách nhiệm** | Có người chịu trách nhiệm xác nhận mỗi quy trình, dữ liệu và kiểm soát liên quan. |
| **Tạo nền cho fit-gap** | Có đầu vào đáng tin để so với quy trình chuẩn ERP, thay vì tranh luận lại “hiện nay đang làm gì”. |
| **Giảm làm lại** | Hạn chế bỏ sót yêu cầu tích hợp, phân quyền, dữ liệu, báo cáo và kịch bản kiểm thử ở các giai đoạn sau. |

Xác nhận hiện trạng không phải thủ tục hợp thức hóa mọi cách làm đang tồn tại. Nếu phát hiện thực hành lệch chính sách, thiếu phân tách nhiệm vụ hoặc dữ liệu không đối soát được, nhóm phải ghi đúng tình trạng và chuyển vấn đề cho người có quyền xử lý, không tự ý “làm đẹp” sơ đồ để dễ ký.

## 2. Ai là người chịu trách nhiệm xác nhận?

### 2.1. Process owner: đầu mối chịu trách nhiệm cuối cùng về quy trình

**Process owner (chủ sở hữu quy trình)** là người có thẩm quyền đối với một quy trình nghiệp vụ từ đầu đến cuối, ví dụ order-to-cash (nhận đơn đến thu tiền), procure-to-pay (yêu cầu mua đến thanh toán), record-to-report (ghi nhận đến lập báo cáo). Họ chịu trách nhiệm đánh giá bản mô tả as-is có phản ánh đầy đủ luồng công việc, điểm kiểm soát, quyết định và ngoại lệ trong phạm vi mình quản lý hay không.

Nhiệm vụ khi xác nhận:

1. Xác nhận **ranh giới quy trình**, đơn vị/pháp nhân tham gia, đầu vào/đầu ra và cách giao việc giữa các bộ phận.
2. Kiểm tra các bước có ảnh hưởng đến mục tiêu kinh doanh, quy tắc phê duyệt, phân quyền và kiểm soát nội bộ.
3. Xác định biến thể thực tế, điểm chưa rõ và sự khác nhau giữa quy định với cách thực hiện.
4. Chỉ định người cung cấp bằng chứng, thống nhất cách xử lý bất đồng và quyết định mức độ đủ tin cậy để khóa phiên bản as-is phục vụ fit-gap.
5. Ký xác nhận trong phạm vi thẩm quyền, hoặc ghi rõ các ngoại lệ/điều kiện cần khép lại trước khi dùng bản hiện trạng làm cơ sở.

**Ranh giới:** Process owner không tự thay data owner xác nhận chất lượng toàn bộ dữ liệu, không thay IT chứng minh cấu trúc tích hợp hoặc log kỹ thuật. Họ có thể xác nhận **luồng nghiệp vụ** trong khi hồ sơ ghi rõ một số phát hiện kỹ thuật hoặc dữ liệu đang chờ đầu mối chuyên trách xác minh.

### 2.2. Key user: người mô tả và chứng minh cách làm thực tế

**Key user** là đại diện người sử dụng am hiểu công việc và các ngoại lệ cụ thể. Key user thường mô phỏng từng bước trên hệ thống hiện tại, giải thích vì sao dùng bảng tính phụ, cách xử lý đơn sai hoặc chứng từ bị trả lại và cung cấp mẫu thực tế. Họ có thể xác nhận những gì mình thực hiện, nhưng **không mặc nhiên có quyền ký thay process owner** cho cả quy trình.

### 2.3. Data owner: xác nhận định nghĩa và tình trạng dữ liệu

**Data owner** xác nhận ý nghĩa các trường dữ liệu, nguồn tin cậy, quy tắc chất lượng, cách mã hóa và trách nhiệm sửa dữ liệu nguồn. Ví dụ, một trường “trạng thái khách hàng” trong hệ thống cũ có thể không tương đương với trạng thái sử dụng trong ERP đích. Khi bản as-is nêu dữ liệu khách hàng hoặc công nợ, cần ghi rõ kết quả nào đã được data owner kiểm chứng.

### 2.4. IT: kiểm chứng hệ thống, tích hợp và thực tế phân quyền

**IT** xác nhận các hệ thống, điểm kết nối, lịch đồng bộ, thông điệp lỗi, cơ chế ghi log, luồng tệp, tài khoản, quyền truy cập kỹ thuật và các giới hạn hạ tầng trong hiện trạng. IT không tự quyết định một quy tắc nghiệp vụ là hợp lệ chỉ vì hệ thống đang cho phép.

### 2.5. PM, đối tác và các bộ phận kiểm soát

**PM doanh nghiệp** tổ chức lịch phỏng vấn, quản lý phạm vi, điểm chưa xác nhận và thời hạn đóng. **Đối tác triển khai** có thể dẫn dắt workshop, dựng sơ đồ, ghi biên bản và tổng hợp bằng chứng; nhiệm vụ của họ là phản ánh trung thực những gì được khảo sát, không tự chấp nhận thay doanh nghiệp.

Với các quy trình có ảnh hưởng đáng kể, cần tham vấn **kế toán, kiểm soát nội bộ, pháp chế, an toàn thông tin hoặc quản lý tuân thủ** theo cấu trúc tổ chức. Đây là người cung cấp hoặc xác nhận quy định thuộc phạm vi của họ; cấp phê duyệt cuối cùng vẫn theo ma trận thẩm quyền dự án.

| Kết quả cần xác nhận | Người chịu trách nhiệm chính | Người tham gia cung cấp bằng chứng |
|---|---|---|
| Sơ đồ quy trình end-to-end, kiểm soát và ngoại lệ nghiệp vụ | **Process owner** | Key user các phòng ban, đối tác, người kiểm soát liên quan |
| Thao tác và các biến thể theo tình huống thực tế | Key user phụ trách công việc, process owner xác nhận tổng thể | Người dùng trực tiếp, trưởng nhóm vận hành |
| Định nghĩa trường, nguồn dữ liệu, quy tắc và các vấn đề chất lượng | **Data owner** theo miền | Key user, IT, đối tác |
| Hệ thống, giao diện, luồng đồng bộ và quyền kỹ thuật đang có | **IT** | Chủ hệ thống, nhà cung cấp bên thứ ba, đối tác |
| Phiên bản hồ sơ khảo sát, danh sách vấn đề và biên bản xác nhận | **PM** quản lý hồ sơ; process owner xác nhận nội dung nghiệp vụ | Tất cả đầu mối liên quan |

**Lưu ý về nhiều chủ sở hữu:** Một quy trình xuyên phòng ban không thể được xác nhận đầy đủ chỉ vì một bộ phận đã ký. Nếu không có một process owner đủ thẩm quyền bao quát, PM phải xác lập cơ chế đồng xác nhận theo phân đoạn và chuyển các điểm giao cắt chưa thống nhất lên cấp điều phối được chỉ định.

## 3. Xác định đúng phạm vi trước khi xin xác nhận

Một bản as-is có thể chính xác trong một chi nhánh nhưng sai khi áp dụng cho cả tập đoàn. Trước khảo sát, nên ghi rõ:

- **Pháp nhân/đơn vị:** công ty thành viên, chi nhánh, kho, cửa hàng, nhà máy, trung tâm dịch vụ nào?
- **Quy trình:** điểm bắt đầu/kết thúc, sản phẩm/dịch vụ hoặc nhóm giao dịch nào?
- **Thời kỳ tham chiếu:** ngày hiệu lực chính sách, phiên bản ứng dụng, thời điểm quan sát và kỳ dữ liệu được trích xuất.
- **Hệ thống và công cụ:** ERP cũ, WMS, CRM, kế toán, cổng bán hàng, spreadsheet, email, giấy tờ.
- **Đầu vào và đầu ra:** chứng từ, sự kiện kích hoạt, dữ liệu nguồn, báo cáo và kết quả bàn giao.
- **Phạm vi biến thể:** giao dịch nội địa/xuất khẩu, hàng ký gửi, thanh toán trước, hoàn trả, giao hàng từng phần hoặc chính sách riêng của đơn vị.
- **Hạn chế khảo sát:** chưa truy cập được hệ thống bên thứ ba, chưa có log lịch sử, chưa phỏng vấn người phê duyệt của một nhà máy.

Không phải mọi biến thể đều cần khảo sát với độ sâu như nhau. Nên ưu tiên theo **tần suất, giá trị giao dịch, mức độ phức tạp, rủi ro kiểm soát và ảnh hưởng đến ERP**. Một ngoại lệ ít xảy ra nhưng làm sai thuế hoặc công nợ vẫn có thể quan trọng hơn luồng xử lý phổ biến.

### Những hiện vật của hồ sơ as-is

| Hiện vật | Nội dung tối thiểu | Ai cần xác nhận |
|---|---|---|
| **SIPOC/ranh giới quy trình** | Nhà cung cấp đầu vào, dữ liệu đầu vào, bước chính, đầu ra, đơn vị nhận; mốc đầu/cuối | Process owner |
| **Sơ đồ as-is có swimlane** | Vai trò thực hiện, hệ thống, điểm bàn giao, nhánh quyết định và vòng quay lại | Process owner và đại diện các bộ phận |
| **Danh mục bước và quy tắc** | Mô tả bước, điều kiện, phê duyệt, thời gian, tài liệu, tác động kế toán/kho | Process owner, key user |
| **Danh mục ngoại lệ** | Trường hợp phát sinh, tần suất tham khảo, cách xử lý và rủi ro | Process owner, key user, kiểm soát liên quan |
| **Danh sách hệ thống và giao diện** | Nguồn/đích, dữ liệu truyền, thời điểm, thao tác thủ công, lỗi thường gặp | IT và chủ hệ thống |
| **Danh mục dữ liệu và chất lượng** | Dữ liệu chính, nguồn tin cậy, định nghĩa, sai lệch hoặc vấn đề đã biết | Data owner |
| **Nhật ký vấn đề/chưa rõ** | ID, hai quan điểm, bằng chứng còn thiếu, người giải quyết, hạn và trạng thái | PM quản lý; owner nội dung quyết định |
| **Biên bản xác nhận as-is** | Phiên bản, phạm vi, người xác nhận, bằng chứng, giới hạn và ngoại lệ | Người có thẩm quyền theo hồ sơ dự án |

Đối với sơ đồ, nên phân biệt **bước người dùng làm**, **quy tắc quyết định**, **hệ thống tự động xử lý** và **điểm kiểm soát/phê duyệt**. Nếu chỉ vẽ các ô “nhận đơn → xuất kho → lập hóa đơn”, người duyệt khó biết ai thực hiện, bằng chứng nào tạo ra hoặc điều gì xảy ra khi một bước thất bại.

## 4. Quy trình xác nhận hiện trạng theo từng bước

### Bước 1 — Chuẩn bị danh sách người và câu hỏi

PM cùng process owner xác định **ai hiểu quy trình, ai có quyền phê duyệt và ai sở hữu dữ liệu/hệ thống**. Gửi trước phạm vi, mục tiêu workshop, tài liệu cần chuẩn bị và lịch. Câu hỏi nên bao quát:

1. Quy trình bắt đầu do sự kiện nào và kết thúc khi nào?
2. Ai tạo, sửa, kiểm tra và duyệt chứng từ? Quyền thực tế có khớp quy chế?
3. Bước nào tự động, bước nào thủ công, hệ thống nào trao đổi dữ liệu?
4. Điều gì xảy ra khi thiếu hàng, hạn mức tín dụng bị vượt, hóa đơn bị từ chối hoặc tích hợp lỗi?
5. Số liệu và báo cáo nào được đối soát, bao lâu một lần, ai chịu trách nhiệm khi lệch?
6. Khi nào cần chuyển cấp phê duyệt? Có trường hợp được làm khác quy trình chuẩn không?
7. Đâu là biến thể theo bộ phận, loại giao dịch hoặc pháp nhân?

### Bước 2 — Thu thập từ nhiều nguồn, không chỉ phỏng vấn

Phối hợp:

- **Phỏng vấn:** ghi vai trò, bối cảnh và nhận định của từng người, không mặc nhiên coi là sự thật được xác nhận.
- **Quan sát/walkthrough:** yêu cầu người dùng thực hiện một giao dịch từ đầu đến cuối, chỉ rõ cả bước ngoài hệ thống.
- **Tài liệu hiện hành:** chính sách, hướng dẫn, mẫu biểu, ma trận thẩm quyền, quy định kiểm soát.
- **Bằng chứng vận hành:** chứng từ giao dịch đã hoàn tất, log phê duyệt, trích xuất giao diện, báo cáo đối soát, các ticket sự cố.
- **Mẫu có chủ đích:** ngoài giao dịch bình thường còn xem hồ sơ bị trả lại, giao dịch giá trị lớn, ngoại lệ thuế, hoàn trả hoặc sửa công nợ.

Khi thu thập dữ liệu thật, **chỉ sử dụng mức chi tiết và quyền truy cập được phép**. Tài liệu đào tạo, biên bản chia sẻ rộng hoặc bản mẫu kiểm thử nên che/mã hóa thông tin cá nhân, tài chính nhạy cảm và bí mật kinh doanh theo quy định của doanh nghiệp. Bằng chứng gốc có thể lưu ở kho kiểm soát truy cập với mã tham chiếu.

### Bước 3 — Phác thảo sơ đồ và ghi nguồn cho từng phát biểu

Nhóm khảo sát lập bản nháp as-is với swimlane theo vai trò, luồng dữ liệu và điểm quyết định. Với mỗi bước quan trọng, ghi:

- Mã bước/quy trình, đơn vị thực hiện và hệ thống.
- Sự kiện đầu vào và đầu ra.
- Quy tắc nghiệp vụ, người phê duyệt, điều kiện ngoại lệ.
- Chứng cứ: mã tài liệu, mã chứng từ mẫu hoặc báo cáo; phiên bản/ngày.
- Mức xác nhận: **đã có chứng cứ**, **mới là lời kể**, hoặc **đang có ý kiến khác nhau**.

Nếu chưa có dữ liệu, không điền kết luận bằng suy đoán chỉ để sơ đồ trông hoàn chỉnh. Dùng nhãn “cần xác minh” và một ID vấn đề.

### Bước 4 — Walkthrough xuyên phòng ban

Cho các vai trò tham gia cùng xem một **trường hợp cụ thể từ đầu đến cuối**. Ví dụ đơn bán hàng được tạo ở CRM, được kiểm tra hạn mức, chuyển cho kho, phát hành hóa đơn và ghi nhận công nợ. Khi một phòng ban nói “tôi đã bàn giao”, phòng tiếp nhận cần xác nhận họ nhận gì, lúc nào và bằng cách nào.

Trong walkthrough, kiểm tra các tình huống:

| Tình huống | Câu hỏi cần xác minh |
|---|---|
| Giao dịch chuẩn | Mọi bước được thực hiện đúng thứ tự và đúng chủ sở hữu? |
| Giao dịch bị từ chối | Ai nhận thông báo, xử lý hoặc hủy, có lưu lý do và quyết định? |
| Quyền đặc biệt | Ai có thể sửa đơn giá, bỏ chặn hoặc sửa sổ sách? Có giám sát không? |
| Tích hợp thất bại | Có log, cảnh báo, chạy lại và đối soát tránh tạo trùng? |
| Dữ liệu thiếu hoặc sai | Ai được sửa nguồn, ai xác nhận kết quả sau sửa? |
| Hoàn trả/điều chỉnh | Trình tự đảo chứng từ và tác động hàng tồn/công nợ ra sao? |

Một phương án hữu ích là yêu cầu **bộ phận nhận bàn giao diễn giải lại** đầu vào từ bộ phận trước. Cách này thường phát hiện các giả định ngầm mà mỗi nhóm tự cho là hiển nhiên.

### Bước 5 — Đối chiếu quy định, lời kể và bằng chứng

Với các điểm khác nhau, ghi ba lớp thông tin: **quy định là gì**, **người dùng cho biết điều gì** và **bằng chứng đang thể hiện điều gì**. Có thể có thực tế vận hành trái quy định; trong hồ sơ as-is cần thể hiện đúng sự khác biệt đó, đồng thời tạo issue/rủi ro để người có thẩm quyền xử lý.

Đừng tự biến một khoảng trống kiểm soát hiện hữu thành “yêu cầu bắt buộc hệ thống mới phải hỗ trợ”. Quy trình **to-be** có thể chuẩn hóa hoặc loại bỏ bước đó sau phân tích fit-gap và phê duyệt thiết kế.

### Bước 6 — Gửi bản nháp, thống nhất ngoại lệ và điều kiện xác nhận

Gửi bộ tài liệu phiên bản cố định cho các owner đúng phạm vi, kèm bảng nhận xét có ID và hạn phản hồi. Mỗi nhận xét cần có loại:

- **Sửa mô tả:** bản nháp sai hoặc thiếu chứng cứ.
- **Khác biệt giữa đơn vị:** hai cách làm cùng tồn tại, cần vẽ nhánh/phiên bản hoặc làm rõ phạm vi.
- **Khác biệt giữa quy định và thực tế:** cần thể hiện cả hai và đánh giá rủi ro.
- **Chưa đủ bằng chứng:** không kết luận cho đến khi xác minh.
- **Đề xuất tương lai:** chuyển sang backlog/fit-gap, không ghi nhầm là hiện trạng.

PM tổ chức buổi rà soát kết quả với process owner, key user, data owner và IT nếu liên quan. Với điểm chưa thể thống nhất, ghi rõ **tác động và chủ sở hữu giải quyết**, không ép ký đồng thuận giả.

### Bước 7 — Xác nhận theo thẩm quyền và khóa phiên bản

Process owner xác nhận mô tả quy trình trong phạm vi của mình; data owner và IT xác nhận các phần dữ liệu/kỹ thuật thuộc sở hữu chuyên môn nếu tài liệu có nội dung tương ứng. Biên bản phải nêu rõ **phiên bản, ngày, phạm vi, hạn chế, vấn đề mở và kết luận đủ/không đủ dùng làm đầu vào bước sau**.

Sau xác nhận, đưa bản được duyệt vào kho có quản lý phiên bản và liên kết với các quyết định fit-gap. Nếu có phát hiện mới, mở yêu cầu sửa hoặc phiên bản bổ sung theo cơ chế thay đổi; **không âm thầm ghi đè** bản đã ký khiến các quyết định thiết kế mất khả năng truy vết.

## 5. Tiêu chí một bản hiện trạng đủ điều kiện trình ký

### 5.1. Đúng, đủ, nhất quán và có thể truy vết

| Tiêu chí | Câu hỏi kiểm tra |
|---|---|
| **Đúng phạm vi** | Có chỉ rõ đơn vị, địa điểm, quy trình, biến thể và thời điểm quan sát? |
| **Đúng vai trò** | Ai tạo, xử lý, duyệt, đối soát và chịu trách nhiệm cuối cùng? |
| **Đủ luồng nghiệp vụ** | Luồng chuẩn, ngoại lệ trọng yếu, trả lại, hủy, điều chỉnh, thất bại tích hợp có được thể hiện? |
| **Đúng điểm bàn giao** | Đầu ra của bộ phận A có đúng là đầu vào bộ phận B? |
| **Đúng dữ liệu và hệ thống** | Có định nghĩa nguồn, đích, trường dữ liệu trọng yếu, giao diện và thao tác ngoài hệ thống? |
| **Đúng kiểm soát** | Có quyền phê duyệt, bằng chứng kiểm soát và khác biệt giữa quy định với thực tế? |
| **Có bằng chứng** | Các nhận định trọng yếu có mã hồ sơ/log, người xác minh, thời điểm và kết quả đối chiếu? |
| **Có owner** | Người có thẩm quyền đã rà soát; ý kiến khác nhau được phân loại và ghi phương án xử lý? |
| **Có phiên bản** | Tài liệu, sơ đồ và biên bản dùng cùng phiên bản; thay đổi sau ký có lịch sử? |

### 5.2. Chữ ký không nên che khuất các vấn đề mở

Có thể tồn tại hai mức xác nhận khác nhau:

- **Xác nhận mô tả trong phạm vi đã khảo sát:** những phần được kiểm tra phản ánh đúng thực tế theo tài liệu và bằng chứng hiện có; các giới hạn và tồn đọng phải ghi cụ thể.
- **Xác nhận sẵn sàng dùng làm baseline cho fit-gap:** những điểm chưa rõ hoặc tranh chấp có tác động lớn đã được đóng hoặc có quyết định quản lý rủi ro đủ rõ để bước sau không phải dựa trên giả định không kiểm soát.

Nếu còn một điểm trọng yếu chưa được kiểm chứng, process owner có thể ký xác nhận **có điều kiện** theo chính sách dự án, nêu nội dung ngoại lệ, thời hạn và người đóng; hoặc từ chối cho phép dùng bản đó làm cơ sở thiết kế cho đến khi được làm rõ. Không gọi hồ sơ “đã xác nhận hoàn toàn” nếu các vấn đề ảnh hưởng thiết kế còn bỏ ngỏ.

## 6. Ví dụ: xác nhận hiện trạng quy trình bán hàng đến công nợ

### 6.1. Bối cảnh minh họa

Doanh nghiệp phân phối triển khai ERP cho chu trình **nhận đơn bán hàng → duyệt đơn → xuất kho → phát hành hóa đơn → theo dõi công nợ**. Hệ thống cũ có phần mềm bán hàng và kế toán, kho sử dụng WMS riêng. Nhóm khảo sát phỏng vấn bán hàng, kho, kế toán, IT, rồi đối chiếu chứng từ của một kỳ đã chốt.

**Dữ liệu giả định của kỳ khảo sát:**

- Tổng cộng **1.000 đơn hàng**.
- **920 đơn** đi theo luồng chuẩn, không cần xử lý thủ công.
- **80 đơn** cần can thiệp thủ công: **50 đơn** do kiểm tra hạn mức tín dụng, **30 đơn** do ngoại lệ chính sách giá. Hai nhóm không trùng nhau trong ví dụ này.
- Trong **50 đơn liên quan hạn mức**, có **17 đơn** được key user cho biết đã có chấp thuận qua email, nhưng chưa tìm được đầy đủ hồ sơ xác nhận tương ứng trong mẫu bằng chứng nhóm khảo sát đang có.

Những số liệu này dùng để luyện kỹ thuật xác nhận, **không phải số liệu từ một doanh nghiệp cụ thể**. Tổng số đơn bằng \(920 + 50 + 30 = 1.000\), tỷ lệ đơn xử lý thủ công \(80 / 1.000 = 8\%\). Không được kết luận 17 đơn đã được duyệt hợp lệ hay chưa được duyệt chỉ từ việc **chưa tìm đủ bằng chứng**.

### 6.2. Ba mô tả khác nhau về cùng một bước

| Nguồn | Phát biểu | Cần kiểm tra thêm |
|---|---|---|
| Quy chế tín dụng | “Đơn vượt hạn mức chỉ được xuất khi người có thẩm quyền phê duyệt.” | Quy chế áp dụng trong kỳ, ngưỡng và người được ủy quyền |
| Key user bán hàng | “Một số trường hợp được trưởng bộ phận đồng ý qua email để kịp giao hàng.” | Email, chuỗi ủy quyền, cách ghi vào hồ sơ đơn |
| Hệ thống/WMS | “Có đơn được chuyển sang kho sau khi trạng thái chặn được gỡ thủ công.” | Log ai gỡ chặn, lúc nào, có đối soát với quyết định phê duyệt hay không |

Nhóm không nên chọn một mô tả rồi bỏ hai mô tả còn lại. Bản as-is có thể nêu: **“Trong kỳ khảo sát, một phần đơn vượt hạn mức được xử lý thủ công; cần xác minh tính đầy đủ và hiệu lực của bằng chứng phê duyệt đối với 17 đơn được nêu”**, đính kèm số liệu, nguồn và ticket. Đây là mô tả thực tế kèm giới hạn bằng chứng, không phải phán quyết tuân thủ.

### 6.3. Xác nhận theo chuyên môn

1. **Key user bán hàng** đối chiếu 50 đơn hạn mức và 30 đơn giá, cho thấy thao tác phát sinh, lý do xử lý và các chứng từ thực tế.
2. **Process owner order-to-cash** rà soát luồng quyết định, điểm bàn giao sang kho và nguyên tắc ủy quyền; xác nhận cách mô tả quy trình, yêu cầu làm rõ rủi ro kiểm soát.
3. **IT** trích log thay đổi trạng thái và đường truyền đơn từ bán hàng đến WMS; phân biệt thao tác thủ công hợp lệ với lỗi đồng bộ.
4. **Data owner khách hàng/công nợ** xác nhận cách tính hạn mức, số dư liên quan và nguồn dữ liệu; chỉ ra trường nào sai hoặc không cùng thời điểm.
5. **Kiểm soát nội bộ hoặc đầu mối được giao** kiểm tra tính phù hợp của hồ sơ phê duyệt theo quy chế, nếu phạm vi dự án cần kết luận về kiểm soát.
6. **PM/đối tác** cập nhật sơ đồ, nguồn chứng cứ và issue về 17 đơn còn thiếu hồ sơ; trình đúng đầu mối trước khi khóa phiên bản.

### 6.4. Mẫu kết quả xác nhận sau rà soát

| Mã phát hiện | Tình trạng | Quyết định xử lý trong hồ sơ as-is |
|---|---|---|
| AS-01 | 1.000 đơn, phân nhóm 920 chuẩn và 80 thủ công đã đối chiếu với báo cáo kỳ | Ghi nhận làm số liệu tham chiếu với ngày trích xuất và mẫu nguồn |
| AS-02 | Luồng chuyển trạng thái từ bán hàng sang WMS đã được mô tả; cần IT xác nhận mã trạng thái thực tế | Giữ nhãn “chờ xác minh kỹ thuật”, không chốt quy tắc đồng bộ |
| AS-03 | 17 đơn hạn mức còn thiếu bằng chứng đầy đủ trong bộ hồ sơ khảo sát | Process owner yêu cầu đối chiếu bổ sung, kiểm soát nội bộ xác minh quyền phê duyệt; chưa kết luận hợp lệ/không hợp lệ |
| AS-04 | Đề xuất bổ sung bước phê duyệt điện tử trong ERP mới | Chuyển sang fit-gap/to-be; **không mô tả như bước hệ thống cũ đang có** |

Nếu AS-02 và AS-03 ảnh hưởng trực tiếp đến thiết kế phân quyền, kiểm soát tín dụng hoặc tích hợp, bản xác nhận cần thể hiện **điều kiện phải đóng các vấn đề này** trước khi chốt các thiết kế liên quan. Nếu giả định tiếp tục tồn tại, phải có quyết định chấp nhận rủi ro và người có thẩm quyền, không đơn giản đánh dấu “đã xong” trong biên bản khảo sát.

## 7. Mẫu biên bản xác nhận hiện trạng

Mẫu dưới đây minh họa cấu trúc; khi sử dụng, điền dữ kiện thực tế và điều chỉnh theo quy chế ký duyệt của doanh nghiệp.

| Trường | Thông tin cần điền |
|---|---|
| **Mã hồ sơ và phiên bản** | ASIS-OTC-01 / v1.2 |
| **Tên quy trình** | Nhận đơn đến thu tiền (Order-to-Cash) |
| **Đơn vị áp dụng** | Pháp nhân, chi nhánh, nhóm hàng và phạm vi kênh bán cụ thể |
| **Mốc tham chiếu** | Ngày khảo sát, kỳ trích xuất dữ liệu và phiên bản hệ thống đang vận hành |
| **Đầu ra được xem xét** | SIPOC, sơ đồ swimlane, danh sách vai trò/kiểm soát, giao diện, ngoại lệ, data inventory |
| **Bằng chứng** | Mã chính sách, tài liệu vận hành, báo cáo kỳ, danh mục chứng từ mẫu, log, biên bản walkthrough |
| **Người tham gia** | Process owner, key user liên quan, data owner, IT, đối tác, bộ phận kiểm soát (nếu cần) |
| **Nội dung đã xác nhận** | Các bước/luồng/biến thể phù hợp với phạm vi và bằng chứng nêu trên |
| **Giới hạn và vấn đề mở** | Mã issue, điều chưa rõ, mức ảnh hưởng, người phụ trách, hạn xác minh |
| **Kết luận** | Đủ điều kiện dùng làm đầu vào fit-gap; đủ có điều kiện; hoặc chưa đủ |
| **Xác nhận** | Tên, chức danh/thẩm quyền, ngày, hình thức xác nhận và phiên bản tài liệu được chấp thuận |

### Ví dụ câu kết luận có điều kiện

> Người chịu trách nhiệm nghiệp vụ xác nhận sơ đồ quy trình OTC phiên bản v1.2 phản ánh hiện trạng trong các đơn vị và thời kỳ nêu tại hồ sơ, ngoại trừ AS-02 và AS-03 đang chờ xác minh. Hai vấn đề phải được đóng hoặc xử lý bằng quyết định phù hợp trước khi phê duyệt thiết kế tích hợp và kiểm soát tín dụng có liên quan. Việc xác nhận hiện trạng không phải phê duyệt quy trình tương lai hoặc xác nhận hệ thống mới sẵn sàng vận hành.

**Điểm cần nhớ:** Không dùng chữ ký của key user để thay thế chữ ký process owner khi quy định đòi người sở hữu quy trình phê duyệt. Không ký một bản sơ đồ mà tệp đính kèm và danh sách vấn đề thuộc phiên bản khác; mã phiên bản và dấu vết thay đổi là một phần của bằng chứng.

## 8. Khi các bên không thống nhất hiện trạng

### 8.1. Tranh chấp cách làm giữa hai bộ phận

**Tình huống:** Bán hàng cho rằng đơn hàng được tự động chuyển cho kho sau khi duyệt; kho nói phải tải bảng tính mỗi buổi sáng.

**Cách xử lý:** Quan sát một giao dịch cụ thể, kiểm tra log tích hợp và lịch đồng bộ, hỏi rõ theo chi nhánh/loại đơn và thời điểm. Có thể hai cách cùng tồn tại theo phân hệ hoặc từng giai đoạn. Ghi các nhánh đúng phạm vi và nhờ process owner thống nhất cách mô tả. Không ép một bộ phận rút ý kiến khi chưa xác minh.

### 8.2. Tranh chấp giữa chính sách và vận hành

**Tình huống:** Quy trình chính thức yêu cầu kế toán phê duyệt điều chỉnh công nợ nhưng nhân viên kho cho biết họ từng sửa được số liệu trong hệ thống cũ.

**Cách xử lý:** IT kiểm tra role và audit trail, kế toán/kiểm soát nội bộ xác minh thẩm quyền, process owner phân biệt chính sách với cách làm quan sát được. Ghi rủi ro phân quyền thực tế trong as-is; việc thiết kế role mới tuân thủ SoD thuộc giai đoạn to-be/thiết kế, không được tự sửa lịch sử khảo sát.

### 8.3. Thiếu bằng chứng để kết luận

**Tình huống:** Data owner cho rằng có đối soát tồn kho mỗi ngày, nhưng nhóm khảo sát chưa tìm thấy báo cáo hoặc bằng chứng ký đối soát của kỳ được chọn.

**Cách xử lý:** Ghi “chưa xác minh đối soát ngày trong kỳ X”, yêu cầu nguồn báo cáo, người thực hiện và ngày ký; có thể dùng kết quả walkthrough hoặc trích xuất kỳ khác **như bằng chứng bổ sung được ghi rõ phạm vi**, không tuyên bố đã xác nhận đầy đủ kỳ X. Nếu kiểm soát này ảnh hưởng thiết kế hoặc go-live, PM chuyển vấn đề đến cấp quyết định.

### 8.4. Chuyển cấp thay vì bỏ phiếu

Khi bất đồng không giải quyết bằng bằng chứng, PM phải:

1. Ghi lại hai hoặc nhiều quan điểm bằng câu trung lập.
2. Gắn với mục nội dung và tác động đến thiết kế, dữ liệu, quyền, tích hợp, UAT hoặc tuân thủ.
3. Xác định tài liệu và bằng chứng còn thiếu, người chịu trách nhiệm cung cấp, hạn quyết định.
4. Chuyển đến process owner chung hoặc cấp được điều lệ dự án ủy quyền.
5. Ghi quyết định cuối cùng, lý do, ngày, phiên bản ảnh hưởng và thông báo cho các bên.

Số đông trong một buổi workshop không mặc nhiên có quyền hợp thức hóa một cách làm sai quy chế. Ngược lại, ý kiến của người có chức danh cao cũng cần được đặt cạnh bằng chứng thực tế nếu mục tiêu là mô tả as-is trung thực.

## 9. Bàn giao hồ sơ xác nhận sang fit-gap và các giai đoạn sau

Một bản as-is đã xác nhận là **đầu vào** để so sánh với tính năng chuẩn ERP, đánh giá thay đổi tổ chức và làm rõ yêu cầu. Nó không phải danh sách tính năng bắt buộc phải sao chép.

| Kết quả khảo sát đã xác nhận | Cách dùng ở giai đoạn sau |
|---|---|
| Bước xử lý nghiệp vụ, phê duyệt, ngoại lệ | So sánh quy trình chuẩn ERP, xác định fit-gap và thiết kế to-be |
| Hệ thống liên quan, luồng trao đổi, bảng tính phụ | Lập interface inventory, quyết định tích hợp hay loại bỏ thao tác thủ công |
| Vai trò đang thực hiện, quyền và kiểm soát | Thiết kế role-based access, SoD, phân tách phê duyệt và kiểm thử quyền |
| Danh sách dữ liệu, nguồn và vấn đề chất lượng | Lập chiến lược làm sạch, mapping, di chuyển, đối soát và chủ sở hữu dữ liệu |
| Khối lượng giao dịch và tình huống ngoại lệ | Xác định tiêu chí hiệu năng, số liệu kiểm thử và kịch bản SIT/UAT liên phòng ban |
| Điểm yếu kiểm soát, thời gian xử lý thủ công | Đặt mục tiêu cải tiến, chỉ số đo sau go-live và thay đổi cách làm việc |
| Giới hạn khảo sát, điểm chưa xác minh | Risk/issue log với owner và hạn đóng trước cổng quyết định phù hợp |

Ví dụ: hiện trạng có bước gửi file Excel để kho xác nhận xuất hàng. Kết quả xác nhận phải ghi file được tạo bởi ai, lúc nào, chứa trường nào và xử lý lỗi ra sao. Trong fit-gap, doanh nghiệp **có thể chọn** tích hợp tự động hoặc dùng khả năng chuẩn của ERP; không tự kết luận “phải giữ Excel” vì đó là cách hiện nay đang vận hành.

Khi thiết kế to-be thay đổi một bước, nên duy trì liên kết **mục as-is → yêu cầu nghiệp vụ → quyết định fit-gap → thiết kế được duyệt → test case → tiêu chí nghiệm thu**. Nếu sau này UAT phát sinh tranh cãi, nhóm có thể lần về chứng cứ và quyết định thay đổi, thay vì quay lại khảo sát từ đầu.

## 10. Những sai lầm thường gặp khi xin xác nhận

| Sai lầm | Hệ quả | Cách làm tốt hơn |
|---|---|---|
| Chỉ phỏng vấn một người, rồi xin chữ ký toàn bộ quy trình | Bỏ sót công việc và biến thể của bộ phận khác | Walkthrough đa vai trò, xác nhận các điểm bàn giao và người sở hữu |
| Coi quy trình trên giấy là cách hệ thống đang chạy | Không phát hiện thao tác ngoài hệ thống và kiểm soát bị bỏ qua | So quy định với chứng từ, log và quan sát thực tế |
| Gộp hiện trạng với đề xuất ERP tương lai | Fit-gap bị thiên lệch, mất đường cơ sở để đo thay đổi | Tách as-is, pain point và ý tưởng to-be thành các phần có nhãn |
| Đánh dấu mọi bước “đã xác nhận” sau cuộc họp | Không thấy phần thiếu chứng cứ và bất đồng | Phân trạng thái từng mục, ghi issue và người có thẩm quyền xử lý |
| Không xác định kỳ dữ liệu và phạm vi đơn vị | Số liệu đúng ở nơi này nhưng bị hiểu là đại diện toàn công ty | Ghi thời điểm, pháp nhân, chi nhánh, loại giao dịch, nguồn trích xuất |
| Không khảo sát ngoại lệ và tình huống lỗi | Bỏ sót yêu cầu phân quyền, tích hợp và UAT | Lấy mẫu theo rủi ro, gồm từ chối, hoàn trả, điều chỉnh, mất kết nối |
| Đối tác tự ký thay doanh nghiệp | Không rõ ai chấp nhận mô tả quy trình | Process owner xác nhận nghiệp vụ, IT/data owner xác nhận phần chuyên môn |
| Chỉnh bản đã ký mà không tăng phiên bản | Khó truy vết quyết định fit-gap và thay đổi | Quản lý phiên bản, nhật ký sửa đổi và thông báo tới người duyệt |
| Hiểu sign-off as-is là đồng ý giữ nguyên hiện trạng | Cản trở chuẩn hóa ERP, hợp thức hóa vấn đề cũ | Ghi rõ xác nhận mô tả khác với phê duyệt giải pháp đích |

## 11. Bài tập ứng dụng

### Bài tập 1 — Ai có quyền xác nhận?

Đội triển khai vừa hoàn tất sơ đồ procure-to-pay. Key user mua hàng đã rà soát thao tác tạo đơn; IT đã xác nhận giao diện với nhà cung cấp; kế toán công nợ chưa xem luồng nhận hóa đơn và thanh toán. PM muốn đánh dấu “đã xác nhận toàn bộ P2P” để kịp mốc fit-gap.

**Yêu cầu:** Có thể đánh dấu như vậy không? Ai cần tham gia và nên ghi trạng thái như thế nào?

**Tự đối chiếu:** Chưa đủ cơ sở xác nhận toàn bộ chu trình. Cần xác định process owner P2P hoặc cơ chế owner xuyên phòng ban, bổ sung key user/kế toán phụ trách nhận hóa đơn và thanh toán, data owner nếu liên quan dữ liệu nhà cung cấp/công nợ. Có thể ghi các phân đoạn đã kiểm chứng là “đã rà soát”, nhưng luồng kế toán và các điểm giao cắt phải ở trạng thái “chờ xác nhận”; PM lập issue, người chịu trách nhiệm và hạn. Không dùng chữ ký từng đầu mối để suy ra đã nghiệm thu toàn quy trình.

### Bài tập 2 — Phân biệt điều quan sát được với kết luận

Trong kỳ khảo sát có 200 giao dịch xuất kho. Log cho thấy 12 giao dịch bị chạy lại sau lỗi kết nối. Key user nói “12 giao dịch này đều không trùng”. IT mới kiểm tra tổng số lượng, chưa so từng ID và chưa đối chiếu bảng kê chứng từ đích.

**Yêu cầu:** Bản as-is nên ghi thế nào? Ai phải xác nhận điều gì trước khi nhóm dùng kết luận để thiết kế cơ chế retry cho ERP mới?

**Tự đối chiếu:** Có thể ghi “12/200 giao dịch có sự kiện retry theo log kỳ khảo sát (6%)”; chưa thể kết luận “không trùng” khi thiếu đối soát theo ID/khóa nghiệp vụ ở hệ thống đích. IT và chủ hệ thống kết hợp key user kiểm tra log, định danh giao dịch, bản ghi đích; data owner xác nhận quy tắc dữ liệu nếu ảnh hưởng giá trị/kho. Process owner xác nhận cách xử lý và rủi ro nghiệp vụ. Tạo issue “xác minh tính duy nhất sau retry” với hạn đóng trước chốt thiết kế tích hợp.

### Bài tập 3 — Một thay đổi có phải hiện trạng?

Workshop mô tả hiện tại: trưởng kho duyệt xuất hàng trên phiếu giấy. Trong cùng cuộc họp, trưởng kho đề nghị ERP tự động duyệt mọi đơn dưới một ngưỡng giá trị. Đối tác đưa ngay bước tự động duyệt vào sơ đồ as-is để “đỡ phải vẽ hai lần”.

**Yêu cầu:** Sơ đồ nên thể hiện thế nào và ai duyệt thay đổi quy trình?

**Tự đối chiếu:** Sơ đồ as-is phải giữ bước duyệt giấy nếu đã được chứng minh là cách vận hành hiện tại, kèm ngoại lệ cần ghi. Yêu cầu duyệt tự động là **đề xuất to-be/fit-gap**, cần đánh giá kiểm soát, phân quyền, ngưỡng, tác động dữ liệu và nghiệp vụ; process owner và các cấp kiểm soát có thẩm quyền xem xét theo quy trình thiết kế/phê duyệt. Không đưa bước chưa tồn tại vào bản hiện trạng đã ký.

### Bài tập 4 — Có nên ký có điều kiện?

Nhóm đã kiểm tra 95% nội dung bản mô tả order-to-cash nhưng còn chưa xác minh cách xử lý đơn vượt hạn mức tín dụng và tài khoản có quyền bỏ chặn. Hai vấn đề này ảnh hưởng trực tiếp quy tắc kiểm soát trong ERP mới. Process owner muốn ký “đã xác nhận đầy đủ” và ghi miệng “sẽ xem sau”.

**Yêu cầu:** Đề xuất cách ký và điều kiện chuyển sang thiết kế.

**Tự đối chiếu:** Không nên ký xác nhận đầy đủ. Có thể ký ghi nhận các phần đã đối chiếu và **nêu rõ hai ngoại lệ trọng yếu**, người xác minh, bằng chứng cần bổ sung, hạn đóng và công việc thiết kế bị chặn. Nếu cơ chế dự án cho phép xác nhận có điều kiện, việc chuyển bước phải dựa trên quyết định có thẩm quyền và giới hạn rõ; không chốt thiết kế quyền và kiểm soát tín dụng bằng một giả định chưa kiểm chứng.

## Ghi nhớ

**Khảo sát hiện trạng** cần đủ ranh giới quy trình, con người, hệ thống, dữ liệu, kiểm soát và ngoại lệ. **Xác nhận hiện trạng** cần thêm bằng chứng, owner có thẩm quyền, trạng thái các điểm chưa rõ, biên bản và phiên bản tài liệu. Process owner chịu trách nhiệm về tính đúng đắn của mô tả quy trình; key user cung cấp bằng chứng thao tác; data owner và IT xác minh các phần chuyên môn; PM và đối tác tổ chức và quản lý dấu vết. Một bản as-is được xác nhận trung thực là nền tảng tốt để quyết định **cần giữ, bỏ, chuẩn hóa hay thay đổi điều gì trong ERP mới**, đồng thời chuẩn bị tích hợp, phân quyền, chuyển đổi dữ liệu, SIT/UAT và nghiệm thu có thể truy vết.
