# Trách nhiệm làm sạch, chuyển đổi và xác nhận dữ liệu

## 1. Vì sao trách nhiệm dữ liệu phải được ghi rõ trong phạm vi đối tác?

Trong dịch vụ **ERP_IMPLEMENTATION**, triển khai ERP bao gồm lựa chọn giải pháp, khảo sát chênh lệch (fit-gap), tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, chuyển đổi hệ thống, nghiệm thu và hỗ trợ vận hành. Dữ liệu là đầu vào chung cho hầu hết các công đoạn này: danh mục hàng hóa quyết định cấu hình tồn kho; khách hàng và nhà cung cấp ảnh hưởng bán hàng, mua hàng và công nợ; số dư mở ảnh hưởng sổ cái; mã người dùng và tổ chức ảnh hưởng phân quyền.

Một dự án có thể có công cụ chuyển đổi dữ liệu tốt nhưng vẫn không go-live được nếu dữ liệu nguồn thiếu, quy tắc chuyển đổi chưa được chốt hoặc không ai có thẩm quyền xác nhận số dư sau khi nạp vào ERP. Đặc biệt, câu “đối tác chịu trách nhiệm migration” không trả lời được ai phải sửa dữ liệu nguồn, ai quyết định gộp bản ghi trùng, ai đối soát kết quả và ai được ký xác nhận.

**Phạm vi công việc của đối tác (Statement of Work – SOW)** vì vậy cần phân biệt bốn trách nhiệm:

| Nhóm trách nhiệm | Câu hỏi cần trả lời | Đầu ra cần có |
|---|---|---|
| **Làm sạch dữ liệu (data cleansing)** | Ai xác định dữ liệu sai, sửa gì, sửa tại nguồn hay trên bản trích xuất, ai duyệt giá trị sửa? | Quy tắc chất lượng, báo cáo lỗi, danh sách sửa, bằng chứng xác nhận dữ liệu sẵn sàng. |
| **Ánh xạ và chuyển đổi (mapping/transformation)** | Trường và giá trị từ nguồn sẽ sang ERP mới như thế nào; ai duyệt ý nghĩa nghiệp vụ? | Tài liệu mapping được duyệt, quy tắc xử lý ngoại lệ, cấu hình/script chuyển đổi có kiểm soát. |
| **Thực thi di chuyển (migration/load)** | Ai trích xuất, tạo gói nạp, chạy thử, chạy thật, khắc phục lỗi kỹ thuật và bảo toàn dấu vết? | Kế hoạch di chuyển, kịch bản chạy, log, báo cáo kết quả, phương án khôi phục hoặc quay lui. |
| **Xác nhận dữ liệu (validation/reconciliation/sign-off)** | Ai chứng minh dữ liệu đủ và đúng về số lượng, giá trị, quan hệ và nghiệp vụ; ai được chấp nhận? | Báo cáo đối soát, danh mục sai lệch, quyết định xử lý, biên bản ký xác nhận trước cổng go-live. |

Phân định trách nhiệm là **thỏa thuận có thể kiểm chứng giữa doanh nghiệp, đối tác triển khai và các bên tích hợp**. Một bên được giao thực hiện không mặc nhiên có quyền phê duyệt thay đổi ý nghĩa của dữ liệu kinh doanh.

## 2. Nguyên tắc phân quyền: ai hiểu dữ liệu, ai thực thi kỹ thuật?

Trong nhiều dự án, doanh nghiệp là chủ sở hữu nghiệp vụ của dữ liệu nguồn và phải quyết định tính đúng đắn của khách hàng, mã hàng, số dư, giao dịch đang mở. Đối tác triển khai thường chịu trách nhiệm chuyên môn về mẫu ánh xạ ERP đích, công cụ nạp, quy trình thử và báo cáo lỗi đối với những phần đã ký trong SOW. IT hoặc chủ hệ thống nguồn hỗ trợ xuất dữ liệu, quyền truy cập, lưu trữ và khả năng tái trích xuất.

Tuy nhiên, **“thường” không thay thế hợp đồng**: nếu đối tác được thuê cả dịch vụ làm sạch hoặc doanh nghiệp giao đơn vị thứ ba quản trị dữ liệu, SOW phải ghi rõ phạm vi, quyền cập nhật, mức độ kiểm tra và người duyệt ở từng bước.

Những quy tắc nên thống nhất ngay từ đầu:

1. **Không suy ra tính đúng đắn chỉ vì nạp thành công.** Bản ghi có thể vượt qua kiểm tra định dạng nhưng sai tài khoản, đơn vị tính, thuế, khách hàng hoặc số dư.
2. **Không tự ý sửa nghiệp vụ.** Chỉ người được doanh nghiệp ủy quyền mới phê duyệt gộp khách hàng, thay đổi mã hàng, thay số dư hoặc chọn chứng từ còn mở để chuyển.
3. **Sửa tại nơi có trách nhiệm quản trị.** Ưu tiên điều chỉnh dữ liệu nguồn hoặc trong tập dữ liệu trung gian có lịch sử phê duyệt, để các lần nạp lại cho ra kết quả nhất quán.
4. **Tách kiểm thử kỹ thuật và xác nhận nghiệp vụ.** Đối tác có thể chứng minh tải thành công; chủ dữ liệu phải xác minh nội dung và tổng kiểm soát.
5. **Mỗi đợt có một bản chụp dữ liệu chuẩn.** Tài liệu đối soát phải chỉ rõ thời điểm trích xuất, bộ lọc, phiên bản mapping và lần chạy nạp.
6. **Trách nhiệm không đồng nghĩa với miễn rủi ro.** Nếu thiếu đầu vào từ doanh nghiệp, đối tác phải thông báo ảnh hưởng theo cơ chế dự án; nếu sai do script hoặc mapping do đối tác triển khai, phải xử lý theo điều khoản trách nhiệm đã ký.

## 3. Khóa phạm vi dữ liệu trước khi phân công

SOW về dữ liệu cần có **data scope register** (danh mục bộ dữ liệu) và các giới hạn về nguồn, đích, giai đoạn và thời gian chốt. Nếu chỉ ghi “di chuyển dữ liệu master và transaction”, mỗi bên có thể hiểu một tập khác nhau.

| Nhóm dữ liệu | Ví dụ | Vấn đề phải xác định |
|---|---|---|
| **Danh mục nền (master data)** | Khách hàng, nhà cung cấp, mã hàng, kho, đơn vị tính, tài khoản kế toán, trung tâm chi phí. | Phạm vi đơn vị, trạng thái còn sử dụng, mã chuẩn, trùng lặp và chủ sở hữu. |
| **Số dư mở (opening balances)** | Tiền, tồn kho, công nợ phải thu/phải trả, số dư tài khoản. | Ngày chốt, nguồn sổ cái/sổ phụ, cấp chi tiết đối soát, cách xử lý chênh lệch. |
| **Giao dịch còn mở (open items)** | Đơn mua chưa nhận hết, đơn bán chưa giao hết, hóa đơn chưa thanh toán. | Tiêu chí “còn mở”, giao dịch giao thoa thời điểm cutover, tham chiếu chứng từ gốc. |
| **Dữ liệu lịch sử** | Đơn hàng đã hoàn tất, lịch sử điều chỉnh giá, chứng từ kế toán các năm trước. | Nạp vào ERP mới hay lưu hệ thống cũ để tra cứu; quyền truy cập và thời hạn lưu theo yêu cầu áp dụng. |
| **Dữ liệu tham chiếu và cấu hình** | Mã thuế, điều kiện thanh toán, tỷ giá, nhóm hàng, trạng thái đơn. | Ai tạo ở ERP trước, mã nào được phép ánh xạ, phiên bản hiệu lực. |
| **Dữ liệu người dùng và phân quyền** | Nhân viên, phòng ban, vai trò, tài khoản đăng nhập. | Tách biệt nhiệm vụ, thông tin nhạy cảm, đồng bộ danh tính và phê duyệt quyền. |

Với mỗi bộ dữ liệu, nên ghi tối thiểu:

- Mã/tên bộ dữ liệu, chủ sở hữu nghiệp vụ, chủ hệ thống nguồn và đích ERP.
- Đơn vị/pháp nhân/kho và quy trình liên quan; điều kiện lọc và mốc chốt.
- Khối lượng ước tính, tần suất cập nhật, phương thức trích xuất và định dạng.
- Điều kiện chất lượng, trường bắt buộc, khóa chính, quan hệ tham chiếu, giá trị kiểm soát.
- Quy tắc xử lý lịch sử, dữ liệu nhạy cảm, thời hạn lưu và quyền truy cập.
- Số vòng migration thử, số lần chạy cutover, tiêu chí đạt và người ký nghiệm thu.

**Ranh giới đặc biệt:** việc không chuyển toàn bộ lịch sử vào ERP mới không đồng nghĩa với được xóa hoặc bỏ quyền tra cứu lịch sử ở hệ thống cũ. Cần ghi rõ trách nhiệm lưu trữ, tra cứu, đối chiếu và hỗ trợ vận hành phần dữ liệu ngoài phạm vi nạp.

## 4. Ma trận RACI giữa doanh nghiệp và đối tác

Sử dụng RACI để làm rõ **R** (Responsible – người trực tiếp thực hiện), **A** (Accountable – người chịu trách nhiệm quyết định/chấp nhận cuối cùng), **C** (Consulted – người cần tham vấn) và **I** (Informed – người cần được thông báo).

Ví dụ phân vai:

- **BO:** Business/Data Owner – chủ dữ liệu, đại diện bộ phận kinh doanh, kho hoặc kế toán được ủy quyền.
- **IT:** đội hệ thống nguồn, hạ tầng và tích hợp của doanh nghiệp.
- **PI:** Partner Implementation – nhóm triển khai ERP chịu trách nhiệm theo SOW.
- **PM:** điều phối dự án và quản trị mốc/biên bản; trong bảng này không thay thế quyền chấp nhận dữ liệu của BO.

Ma trận mẫu dưới đây thể hiện **một vai trò A cho mỗi hoạt động**. RACI thực tế phải được ký theo từng miền dữ liệu và không được mặc nhiên dùng làm điều khoản pháp lý thay hợp đồng.

| Hoạt động | BO | IT | PI | PM | Bằng chứng mong đợi |
|---|:---:|:---:|:---:|:---:|---|
| Chọn tập dữ liệu và quy tắc lọc nghiệp vụ | **A/R** | C | C | I | Data scope được duyệt. |
| Trích xuất dữ liệu nguồn đúng mốc | **A** | **R** | C | I | Tệp, log xuất và thời điểm chụp. |
| Xác định quy tắc kiểm tra chất lượng | **A/R** | C | C | I | Bộ tiêu chí data quality (DQ) được duyệt. |
| Phân tích lỗi, lập danh sách cần làm sạch | **A** | R | R | I | DQ report có mã lỗi và chủ xử lý. |
| Sửa giá trị nghiệp vụ trong nguồn/bản làm sạch | **A** | **R** | C | I | Lịch sử sửa, hồ sơ chấp thuận. |
| Thiết kế quy tắc mapping nguồn–đích | **A** | C | **R** | I | Mapping spec có phiên bản và chữ ký nghiệp vụ. |
| Xây dựng/cấu hình bộ chuyển đổi và nạp | C | C | **A/R** | I | Script/config có kiểm soát, nhật ký kiểm thử. |
| Điều phối lần chạy migration thử | C | R | **A/R** | I | Runbook và load report. |
| Kiểm tra đủ bản ghi, khóa và lỗi nạp | **A** | C | **R** | I | Báo cáo đối soát kỹ thuật. |
| Xác nhận giá trị và ý nghĩa nghiệp vụ | **A/R** | C | R | I | Đối soát số dư, nghiệp vụ, biên bản xác nhận. |
| Phân loại và quyết định xử lý sai lệch dữ liệu | **A/R** | R | R | C | Exception log, quyết định xử lý. |
| Ký dữ liệu sẵn sàng cho cutover | **A/R** | C | C | I | Sign-off theo từng miền dữ liệu. |

Ký hiệu **A/R** nghĩa là cùng một bên vừa trực tiếp thực hiện vừa chịu trách nhiệm chấp nhận. Trong các dòng có nhiều **R**, các bên thực hiện phần việc khác nhau, phải được chia rõ ở kế hoạch chi tiết. Ví dụ IT cung cấp tệp nguồn, PI vận hành quy trình nạp, BO xác nhận dữ liệu đủ và đúng.

Quyết định **go/no-go toàn dự án** phải theo quyền của sponsor/ban chỉ đạo hoặc người được ủy quyền trong cơ chế quản trị dự án. Biên bản sign-off dữ liệu là đầu vào bắt buộc theo tiêu chí đã duyệt, nhưng không tự thay thế quyết định go-live.

## 5. Phạm vi làm sạch dữ liệu: kiểm tra, sửa và phê duyệt

Làm sạch dữ liệu không chỉ là xóa các dòng bị trùng. Nó có thể bao gồm chuẩn hóa mã, sửa giá trị không hợp lệ, bổ sung trường bắt buộc, phân loại bản ghi không sử dụng, liên kết quan hệ tham chiếu và xử lý sai lệch sổ phụ.

### 5.1. Ai sở hữu quy tắc chất lượng?

BO và các chủ quy trình liên quan cần phê duyệt:

1. **Trường bắt buộc:** ví dụ mã hàng, đơn vị tính, đơn vị pháp nhân; trường bắt buộc do thiết kế ERP và quy trình mục tiêu quy định.
2. **Miền giá trị hợp lệ:** danh sách mã thuế, phương thức thanh toán, loại kho, đơn vị tính hoặc trạng thái chứng từ.
3. **Tính duy nhất:** theo mã hàng, mã pháp nhân, định danh khách hàng hay một khóa kết hợp; không mặc định tên trùng là cùng một đối tượng.
4. **Quan hệ và tính toàn vẹn:** hóa đơn tham chiếu khách hàng hiện có; đơn hàng liên kết mã hàng, kho và điều kiện thanh toán hợp lệ.
5. **Độ chính xác nghiệp vụ:** số dư, hạn mức, mã số thuế, trạng thái giao dịch và các trường ảnh hưởng báo cáo/tính thuế.
6. **Độ mới và thời điểm hiệu lực:** dữ liệu phải phản ánh đúng ngày chốt hoặc ngày hiệu lực quy tắc, tránh dùng giá trị hiện tại cho giao dịch quá khứ khi không phù hợp.

PI có thể đề xuất bộ luật kiểm tra tự động và báo cáo lỗi dựa trên đặc tả của ERP đích. Tuy nhiên, các quyết định như **gộp hai khách hàng, thay số dư, đổi chủ sở hữu công nợ, loại mã hàng hoặc loại chứng từ** cần người có thẩm quyền nghiệp vụ phê duyệt.

### 5.2. Phân loại lỗi và vòng sửa

| Mã ví dụ | Vấn đề | Người xử lý nghiệp vụ | PI/IT hỗ trợ |
|---|---|---|---|
| DQ-01 | Mã hàng trùng theo quy tắc định danh được duyệt. | Chủ danh mục hàng quyết định gộp/giữ và mã chuẩn. | Cung cấp danh sách nghi vấn, kiểm tra quan hệ và mapping. |
| DQ-02 | Khách hàng thiếu trường bắt buộc phục vụ xuất hóa đơn. | Chủ dữ liệu khách hàng kiểm tra và bổ sung theo nguồn được xác nhận. | Chỉ rõ quy tắc kiểm tra và lỗi import tương ứng. |
| DQ-03 | Đơn vị tính nguồn không tương thích ERP đích. | Kho/mua hàng phê duyệt quy đổi có cơ sở. | Xây quy tắc đổi và thử tác động lên số lượng, giá trị. |
| DQ-04 | Hóa đơn mở tham chiếu đối tượng không tồn tại trong bộ danh mục. | Kế toán xác định chứng từ và đối tượng đúng. | Kiểm tra khóa tham chiếu, hỗ trợ nạp lại sau sửa. |
| DQ-05 | Số dư công nợ không khớp sổ phụ và sổ cái. | Kế toán truy nguyên nhân, điều chỉnh hoặc quyết định ngoại lệ. | Xuất báo cáo đối soát theo tài khoản, khách hàng và chứng từ. |

Vòng xử lý chuẩn:

~~~text
Trích xuất dữ liệu nguồn
          |
          v
Chạy quy tắc DQ và phát hành lỗi
          |
          v
BO xác nhận lỗi, phân công người sửa
          |
          v
Sửa tại nguồn hoặc vùng staging có audit
          |
          v
Đối tác/IT chạy kiểm tra lại
          |
       +--+----------------+
       |                   |
     Đạt             Chưa đạt / ngoại lệ
       |                   |
       v                   v
  Chốt bộ dữ liệu     Phân tích tác động,
   cho lần chạy        quyết định xử lý
~~~

SOW phải làm rõ **số vòng phát hiện lỗi, số vòng hỗ trợ tái kiểm tra, trách nhiệm sửa dữ liệu hàng loạt và cơ chế tính phí khi phát sinh khối lượng ngoài dự kiến**. Không viết “dữ liệu sạch 100%” nếu chưa định nghĩa loại lỗi, tiêu chí đạt, giới hạn và thủ tục chấp nhận ngoại lệ.

## 6. Ánh xạ dữ liệu và chuyển đổi: hợp tác giữa nghiệp vụ và kỹ thuật

**Mapping** mô tả cách một dữ liệu từ hệ thống nguồn được tạo thành dữ liệu ERP đích. **Transformation** là phép xử lý biến đổi theo mapping, chẳng hạn chuẩn hóa định dạng, quy đổi đơn vị, ghép/tách trường và chuyển mã tham chiếu.

### 6.1. Một dòng mapping cần những gì?

| Thuộc tính | Ví dụ minh họa |
|---|---|
| Đối tượng và trường nguồn | Hệ thống bán hàng: mã kho, mã hàng, số lượng. |
| Đối tượng và trường ERP đích | Kho, sản phẩm, số lượng theo đơn vị chuẩn. |
| Quy tắc chuyển đổi | Mã kho A01 → WH-HN; 1 thùng = 12 chiếc **chỉ khi** chủ dữ liệu đã xác nhận tỷ lệ tương ứng với mã hàng. |
| Điều kiện lọc | Chỉ giao dịch còn mở tại thời điểm chốt đã duyệt. |
| Quan hệ tham chiếu | Mã hàng và kho đích phải tồn tại trước khi nạp chi tiết chứng từ. |
| Giá trị thiếu/không hợp lệ | Chặn và trả lỗi; chỉ mặc định giá trị nếu quy tắc đã được BO phê duyệt. |
| Kết quả mong đợi | Số lượng quy đổi chính xác, đơn hàng liên kết đúng kho và sản phẩm. |
| Chủ phê duyệt và phiên bản | Process/data owner, ngày hiệu lực, ID thay đổi, bộ test tương ứng. |

**Không tự điền giá trị mặc định** cho trường tài chính, thuế, quyền truy cập hoặc dữ liệu quan trọng chỉ để “nạp thành công”. Chẳng hạn trường khách hàng thiếu mã số thuế cần được xem xét theo quy trình nghiệp vụ và quy định áp dụng; một giá trị giả có thể dẫn đến hóa đơn không đúng.

### 6.2. Phân chia trách nhiệm cụ thể

- **Doanh nghiệp/BO:** giải thích ý nghĩa trường nguồn, chọn quy tắc nghiệp vụ, xác nhận danh mục mã và bảng quy đổi, duyệt tập dữ liệu nào được chuyển.
- **IT/chủ hệ thống nguồn:** cung cấp cấu trúc, tệp mẫu, đặc điểm mã hóa, lịch trích xuất, quyền truy cập hợp lệ và tri thức giới hạn của hệ thống cũ.
- **PI:** phân tích cấu trúc ERP đích, đề xuất mapping, hiện thực quy tắc, kiểm thử bằng dữ liệu mẫu, báo lỗi và cập nhật tài liệu kỹ thuật trong phạm vi hợp đồng.
- **Đầu mối kiểm soát thay đổi:** ghi phiên bản mapping, đánh giá tác động đến tích hợp, test scripts, migration rehearsal, bảo mật và cutover khi quy tắc đổi.

Nếu thay đổi mapping sau UAT có thể làm sai kết quả đã kiểm thử, cần đánh giá lại những kịch bản phụ thuộc và chạy kiểm thử hồi quy phù hợp. Chốt mapping kỹ thuật mà không có xác nhận nghiệp vụ là dấu hiệu hồ sơ còn thiếu.

## 7. Trách nhiệm thực thi di chuyển: từ rehearsal đến cutover

### 7.1. Các công việc cần có trong SOW

| Công đoạn | Trách nhiệm/đầu ra cần quy định |
|---|---|
| Chuẩn bị môi trường | Ai tạo quyền truy cập có thời hạn, vùng lưu dữ liệu tạm, cấu hình ERP đích và công cụ kiểm soát log? |
| Trích xuất và đóng gói | Ai xuất dữ liệu, chạy snapshot đúng mốc, lập checksum/tổng kiểm soát và xác nhận độ đầy đủ? |
| Chạy thử (mock migration) | Bao nhiêu vòng được bao gồm, dữ liệu giống sản xuất đến mức nào, lịch sửa lỗi và điều kiện chuyển vòng? |
| Chuẩn bị phụ thuộc | Thứ tự nạp pháp nhân, danh mục, khách hàng, hàng hóa, số dư, open items và khóa tham chiếu ra sao? |
| Nạp và xử lý lỗi | Ai vận hành công cụ, ghi log, xử lý lỗi kỹ thuật, chạy lại và kiểm soát khả năng nạp lặp? |
| Đối soát | Ai xuất tổng nguồn/đích, truy vết bản ghi, kiểm tra nghiệp vụ và ký xác nhận? |
| Cutover | Ai đóng băng cập nhật nguồn, lấy dữ liệu cuối, thực hiện nạp sản xuất, kiểm tra điều kiện go/no-go? |
| Khôi phục/quay lui | Điều kiện kích hoạt, người quyết định, trách nhiệm sao lưu/khôi phục và cách xử lý giao dịch phát sinh sau điểm chuyển đổi. |
| Bàn giao | Hồ sơ mapping, script/config, log, số liệu đối soát, lỗi còn mở, runbook và đầu mối hỗ trợ. |

**Số vòng migration thử** phải được nêu trong phạm vi giá/nguồn lực; các vòng bổ sung do thay đổi yêu cầu hoặc dữ liệu không đạt cần có điều khoản quản lý tác động. Không mặc định các đợt chạy không giới hạn đã nằm trong hợp đồng.

### 7.2. Kiểm soát khi chạy lại

Nếu lần đầu đã tạo 8.000 bản ghi và 500 bản ghi lỗi, chạy lại toàn bộ tệp không có cơ chế khóa hoặc đối chiếu có thể tạo bản ghi trùng. PI cần thiết kế cách nhận diện lần chạy, khóa định danh nguồn–đích và thao tác **nạp mới, cập nhật, bỏ qua hoặc hoàn tác** theo đặc thù ERP, sau đó kiểm thử hành vi đó. Những dữ liệu có chứng từ/hạch toán không được xử lý như bản ghi danh mục có thể xóa và nạp lại tùy ý.

Quy trình cutover phải có **điểm chốt nguồn**, chế độ khóa/thay đổi giao dịch được phép, danh sách người trực, thời gian dự kiến, tổng kiểm soát đầu vào và tiêu chí phát lệnh quay lui. Việc quyết định rollback thường liên quan cả nghiệp vụ, tích hợp, hạ tầng và tài chính, vì vậy phải có thẩm quyền rõ, không chỉ một nút kỹ thuật.

### 7.3. Bảo vệ và sử dụng dữ liệu

Dữ liệu khách hàng, nhân viên, tài khoản ngân hàng, giá và hợp đồng có thể nhạy cảm. SOW cần quy định phân quyền tối thiểu, môi trường được phép sử dụng dữ liệu thật, yêu cầu che/mã hóa dữ liệu kiểm thử nếu thích hợp, kênh chuyển tệp an toàn, ghi log truy cập và cách xóa hoặc trả lại dữ liệu staging sau bàn giao theo chính sách của doanh nghiệp và pháp luật áp dụng. Tài khoản dịch vụ phải có chủ sở hữu và được thu hồi/điều chỉnh khi kết thúc công việc.

## 8. Đối soát và xác nhận dữ liệu: kỹ thuật đạt chưa đủ

Một lần nạp thành công về mặt kỹ thuật chỉ cho biết hệ thống có thể lưu các bản ghi thỏa điều kiện kiểm tra của công cụ. Để nghiệm thu dữ liệu cần ít nhất ba lớp đối soát:

| Lớp | Nội dung đối soát | Ví dụ bằng chứng |
|---|---|---|
| **Đầy đủ và kỹ thuật** | Số dòng nguồn, lọc ra, hợp lệ, nạp thành công, bị từ chối; định danh và lỗi lặp. | Control totals, load log, file reject, bảng đối chiếu mã nguồn–đích. |
| **Giá trị và quan hệ** | Tổng số lượng tồn, giá trị theo kho/mặt hàng, công nợ theo khách hàng/nhà cung cấp, số dư tài khoản, tham chiếu chứng từ. | Báo cáo nguồn và đích tại cùng thời điểm, bảng chênh lệch theo cấp chi tiết. |
| **Nghiệp vụ và vận hành** | Tra cứu đơn còn mở, thực hiện giao dịch liên phòng ban, tuổi nợ, tính giá, thuế, báo cáo và phân quyền. | Kịch bản UAT/đối soát đã chạy, ảnh chụp hoặc kết quả hệ thống, xác nhận chủ quy trình. |

Một bộ đối soát cần ghi: **ID đợt nạp, thời gian snapshot, bộ lọc, phiên bản mapping, công thức tổng, kết quả nguồn–đích, sai lệch được giải trình, người lập, người soát và người ký**. Với dữ liệu tiền tệ cần thống nhất đơn vị, cách làm tròn và tỷ giá; với lượng hàng cần thống nhất đơn vị đo.

### 8.1. Ví dụ đối soát danh mục

Giả sử tệp khách hàng có **12.000 dòng**; kết quả phân loại bằng quy tắc đã thống nhất cho thấy:

| Phân loại không chồng lặp | Số dòng |
|---|---:|
| Đạt kiểm tra và đủ điều kiện nạp | 11.700 |
| Bị giữ để quyết định xử lý nghi vấn trùng | 220 |
| Thiếu thông tin bắt buộc, chờ BO bổ sung | 80 |
| **Tổng số dòng nguồn** | **12.000** |

Nếu 11.700 dòng đạt được nạp đủ và khớp mã, tỷ lệ nạp của **tập đủ điều kiện** là 100%. Điều đó **không** có nghĩa tất cả 12.000 dòng nguồn đã được xử lý xong. Còn 300 dòng chờ quyết định hoặc sửa; nhóm dữ liệu phải xác nhận mỗi dòng sẽ được gộp, loại theo quy tắc có phê duyệt, bổ sung hay đưa vào đợt sau. Không gán nhãn 220 bản ghi “trùng” rồi tự động xóa 220 đối tượng nghiệp vụ mà chưa kiểm chứng quan hệ.

### 8.2. Ví dụ đối soát công nợ mở

Tại cùng một mốc khóa sổ, kế toán nguồn xác nhận **210 hóa đơn phải thu còn mở**, tổng **8,4 tỷ đồng**. Lần nạp thử ghi nhận 208 hóa đơn hợp lệ, tổng **8,1 tỷ**; 2 hóa đơn bị từ chối do mã khách hàng không tồn tại tại ERP đích, tổng **0,3 tỷ**.

\[
\begin{aligned}
\text{Chênh lệch số chứng từ}&=210-208=2\\
\text{Chênh lệch giá trị}&=8,4-8,1=0,3\text{ tỷ đồng}\\
\text{Đối chiếu ban đầu}&=8,1+0,3=8,4\text{ tỷ đồng}
\end{aligned}
\]

**Ý nghĩa:** 0,3 tỷ đã được tìm thấy trong danh sách reject; **chưa thể ký đạt** chỉ vì biết nguyên nhân chênh lệch. BO/kế toán phải xử lý mã khách hàng, PI nạp lại đúng hai hóa đơn, kế toán so sánh theo khách hàng, số chứng từ, ngày đến hạn và tài khoản, rồi xác nhận không còn chênh lệch trọng yếu theo tiêu chí đã duyệt.

Ví dụ chỉ minh họa đối soát đơn giản; dữ liệu thật còn có thuế, tỷ giá, chứng từ giảm trừ, giao dịch đang chuyển tiếp và làm tròn. Không thay đối soát sổ cái và công nợ chi tiết chỉ bằng một tổng tiền.

### 8.3. Tiêu chí nghiệm thu và ngoại lệ

SOW và kế hoạch dữ liệu nên nêu rõ ngưỡng chấp nhận theo **từng miền dữ liệu**:

- Những loại dữ liệu quan trọng phải đối soát không sai lệch về tổng kiểm soát và khóa liên kết, trừ ngoại lệ đã có cơ sở chấp thuận?
- Tỷ lệ bản ghi đạt xác định bằng mẫu số nào: tất cả bản ghi nguồn hay tập dữ liệu đủ điều kiện sau khi lọc theo phạm vi đã duyệt?
- Những lỗi nào **chặn go-live**, chẳng hạn sai số dư trọng yếu, không đủ dữ liệu hạch toán, khóa tham chiếu sai hoặc thiếu dữ liệu bắt buộc?
- Ngoại lệ nào được phép xử lý sau go-live, ai chấp thuận, thời hạn và biện pháp kiểm soát tạm thời?
- Ai ký sign-off theo dữ liệu kho, kế toán, bán hàng, mua hàng và quyền truy cập? Ai tổng hợp trình cổng go/no-go?

**Không có một ngưỡng “95% dữ liệu đúng” áp dụng cho mọi nghiệp vụ.** Độ đầy đủ cho số dư mở, tính hợp lệ chứng từ và quy định tuân thủ có thể đòi hỏi tiêu chí nghiêm ngặt hơn danh mục ít quan trọng. Quyết định phải có căn cứ nghiệp vụ và được thống nhất trước khi chạy nạp cuối.

## 9. Quản lý lỗi, thay đổi và điểm bàn giao giữa hai bên

### 9.1. Exception log cần đủ thông tin xử lý

| Trường | Mục đích |
|---|---|
| Mã lỗi, miền dữ liệu, ID bản ghi | Xác định chính xác đối tượng bị ảnh hưởng; hạn chế đưa dữ liệu nhạy cảm vào công cụ theo dõi công khai. |
| Lần chạy, phiên bản mapping, mốc nguồn | Tái hiện được lỗi. |
| Phân loại | Sai nguồn, sai mapping, lỗi công cụ nạp, lỗi phân quyền, chưa rõ nghiệp vụ hay thay đổi phạm vi. |
| Tác động | Số bản ghi/số tiền liên quan, quy trình bị chặn, mức độ nghiêm trọng và rủi ro vận hành. |
| Người xử lý và người quyết định | Một owner thực thi, người duyệt giá trị nghiệp vụ và thời hạn. |
| Phương án, bằng chứng sửa | Ticket, tệp nguồn cập nhật, bản mapping mới, log chạy lại và kết quả đối soát. |
| Trạng thái/ngoại lệ | Mới, đang xử lý, chờ chấp thuận, đã xử lý, chấp thuận ngoại lệ hoặc hoãn có phê duyệt. |

Phân biệt trách nhiệm khắc phục:

- **Lỗi dữ liệu nguồn:** người được doanh nghiệp ủy quyền quyết định và sửa nội dung; đối tác xác định lỗi và hỗ trợ theo phạm vi đã ký.
- **Lỗi mapping/chuyển đổi của đối tác:** PI sửa quy tắc, tái kiểm thử và cung cấp bằng chứng theo điều khoản nghiệm thu.
- **Lỗi hệ thống nguồn hoặc giao diện:** IT/chủ ứng dụng nguồn thực hiện phần của mình; PI phối hợp kiểm thử kết nối/đầu vào.
- **Yêu cầu mới ngoài phạm vi:** PM lập yêu cầu thay đổi, tính tác động thời gian, chi phí, bảo mật, kiểm thử, cutover và xin phê duyệt trước khi triển khai.
- **Trách nhiệm còn tranh luận:** quản trị vấn đề với dữ kiện và mốc xử lý; không tự phân lỗi hay bỏ qua dữ liệu để kịp lịch.

### 9.2. Mốc bàn giao và yêu cầu chứng minh

| Mốc | Gói bằng chứng trước khi thông qua | Chủ thể chấp nhận |
|---|---|---|
| Chốt phạm vi dữ liệu | Data scope register, trách nhiệm, bộ lọc, chính sách lịch sử và số vòng dự kiến. | BO và người quản lý phạm vi được ủy quyền. |
| Chốt mapping | Field mapping, quy tắc biến đổi, danh mục giá trị, trường bắt buộc và kịch bản kiểm thử. | BO cho ý nghĩa nghiệp vụ; PI xác nhận tính thực thi. |
| Kết thúc làm sạch trước nạp thử | DQ report, lỗi xử lý, lỗi còn mở, bản dữ liệu đã duyệt. | BO theo miền dữ liệu. |
| Kết thúc rehearsal | Load log, đối soát nguồn–đích, danh sách ngoại lệ và thời gian chạy. | BO xác nhận dữ liệu; PM theo dõi cổng dự án. |
| Trước cutover/go-live | Bộ dữ liệu cuối cùng, báo cáo số dư/open items, test nghiệp vụ, danh mục lỗi chặn, runbook và phương án quay lui. | Chủ dữ liệu ký sign-off; cấp có thẩm quyền quyết định go/no-go. |
| Bàn giao vận hành | Mapping/script theo thỏa thuận, log, đối soát đã ký, tồn đọng có owner, hướng dẫn nạp bổ sung/tra cứu. | Chủ vận hành và các owner nghiệp vụ liên quan. |

Việc một bên ký **nhận được tệp** khác với ký **dữ liệu đúng và đủ để vận hành**. Biên bản nghiệm thu phải ghi rõ tiêu chí nào đã được chứng minh, ngoại lệ nào được chấp thuận, việc còn lại do ai xử lý và mốc đến hạn.

## 10. Viết điều khoản SOW đủ rõ để đo lường và nghiệm thu

Các bên có thể dùng cấu trúc dưới đây khi xác lập phạm vi. Giá trị thực tế cần điền theo hợp đồng, độ phức tạp hệ thống và rủi ro của doanh nghiệp.

| Thành phần điều khoản | Nội dung cần ghi cụ thể |
|---|---|
| **Đối tượng** | Tên hệ thống nguồn/đích, miền dữ liệu, pháp nhân, kho/chi nhánh, ngày chốt và loại dữ liệu thuộc đợt triển khai. |
| **Bên chịu trách nhiệm** | Người trích xuất, sửa dữ liệu nguồn, duyệt quy tắc, phát triển mapping, chạy nạp, đối soát và ký chấp nhận. |
| **Đầu vào phía doanh nghiệp** | Tệp nguồn theo schema, lịch cung cấp, quyền truy cập hợp lệ, data owner, quy tắc nghiệp vụ và chứng từ đối chiếu. |
| **Dịch vụ đối tác** | Profiling, công cụ DQ, thiết kế mapping, script/config, số vòng migration, kiểm thử và hỗ trợ cutover theo giới hạn cụ thể. |
| **Sản phẩm bàn giao** | Data inventory, mapping spec, DQ/exception logs, test load logs, báo cáo reconciliation, runbook và hồ sơ handover. |
| **Tiêu chí chấp nhận** | Điều kiện kiểm chứng theo bộ dữ liệu, bằng chứng, cách tính chênh lệch, người ký, cách giải quyết ngoại lệ và lỗi chặn. |
| **Giới hạn/loại trừ** | Ví dụ không sửa toàn bộ lịch sử, không chuẩn hóa dữ liệu ngoài bộ đã chốt, không nạp giao dịch đã đóng, không bao gồm vòng migration vượt số đã ký. |
| **Phụ thuộc** | Thời hạn doanh nghiệp cung cấp dữ liệu hợp lệ, người dùng xác nhận, môi trường/kết nối sẵn sàng và ngày khóa sổ. |
| **Thay đổi** | Quy tắc xử lý thêm tập dữ liệu, thêm pháp nhân, thay schema, làm sạch khối lượng bất thường, thay đổi số vòng chạy và phí/tiến độ liên quan. |
| **Bảo mật và lưu trữ** | Phân quyền, truyền và lưu dữ liệu, quản lý bản sao, xóa/trả dữ liệu sau dự án theo thỏa thuận và chính sách áp dụng. |

### 10.1. Ví dụ điều khoản mơ hồ và phiên bản có thể kiểm chứng

**Mơ hồ:** “Đối tác chịu trách nhiệm làm sạch và chuyển đổi toàn bộ dữ liệu để khách hàng nghiệm thu.”

**Rõ hơn:**

> Đối tác lập báo cáo kiểm tra chất lượng theo các quy tắc được chủ dữ liệu doanh nghiệp phê duyệt, thiết kế mapping nguồn–đích, thực hiện các vòng nạp thử nằm trong kế hoạch dự án và cung cấp log cùng bảng đối soát sau mỗi vòng. Doanh nghiệp chịu trách nhiệm xác định, sửa và chấp thuận các giá trị nghiệp vụ trong dữ liệu nguồn; cung cấp bản trích xuất đúng mốc; chủ dữ liệu kho, bán hàng và kế toán ký xác nhận dữ liệu thuộc miền mình phụ trách. Các sửa đổi dữ liệu trực tiếp do đối tác thực hiện, nếu có, phải được ghi thành hạng mục riêng về quyền truy cập, phạm vi, bằng chứng và cơ chế phê duyệt. Khối lượng và số vòng cụ thể được ghi tại phụ lục phạm vi dữ liệu.

Đoạn trên là **mẫu diễn đạt để thảo luận**, không thay thế thỏa thuận pháp lý của một hợp đồng cụ thể. Khi dùng trong dự án thật phải bổ sung danh mục đầu ra, ngày giao, mức dịch vụ, ngưỡng nghiệm thu và điều khoản thương mại đã thống nhất.

### 10.2. Phân biệt ba kiểu cam kết

1. **Cam kết phương pháp/đầu ra:** PI phải cung cấp mapping, script, load log và đối soát theo đặc tả đã duyệt.
2. **Cam kết chất lượng dữ liệu nguồn:** BO đảm bảo dữ liệu nghiệp vụ được kiểm tra và phê duyệt theo quy trình; nếu thuê bên khác làm sạch, phải ghi lại phân chia trách nhiệm và quyền sửa.
3. **Cam kết kết quả vận hành:** những giao dịch trọng yếu chạy đúng sau migration, đối soát đạt và lỗi chặn được xử lý theo tiêu chí nghiệm thu; có thể cần phối hợp nhiều bên.

Không gộp ba cam kết thành một câu chung “đối tác đảm bảo dữ liệu chính xác 100%” khi đối tác không kiểm soát giá trị nghiệp vụ nguồn.

## 11. Tình huống xuyên suốt: ba phòng ban cùng xác nhận dữ liệu

**Bối cảnh giả định:** Công ty thương mại An Phát triển khai ERP cho một pháp nhân, hai kho và quy trình mua hàng, bán hàng, tài chính. Đối tác được thuê thiết kế mapping, xây công cụ nạp, thực hiện hai vòng migration thử và hỗ trợ cutover; **doanh nghiệp** cung cấp dữ liệu, làm sạch các giá trị nghiệp vụ và ký duyệt đối soát. Hệ thống cũ tiếp tục lưu dữ liệu giao dịch lịch sử ngoài phạm vi nạp.

Ở lần migration thử đầu:

- Bộ phận bán hàng cung cấp **5.000 khách hàng**, có **90 bản ghi** được công cụ DQ gắn cờ nghi vấn trùng và **30 bản ghi** thiếu dữ liệu bắt buộc. Các nhóm này được giả định không chồng lặp; 4.880 bản ghi còn lại đạt kiểm tra tự động.
- Kế toán cung cấp danh sách **150 hóa đơn phải thu mở**, tổng **6,0 tỷ VND** tại mốc chụp dữ liệu. Sau lần nạp, ERP mới có **148 hóa đơn**, tổng **5,92 tỷ VND**; hai hóa đơn bị từ chối có tổng **0,08 tỷ VND**.
- Nhóm kho phát hiện quy tắc đổi đơn vị “thùng → chiếc” đang áp dụng chung một tỷ lệ cho nhiều mã hàng dù mỗi mã có quy cách đóng gói khác nhau.

### 11.1. Phân công xử lý

| Việc cần thực hiện | Trách nhiệm chính | Bằng chứng chấp nhận |
|---|---|---|
| Quyết định 90 khách hàng có thật sự trùng hay không, giữ/gộp theo mã nào. | Data owner bán hàng; IT hỗ trợ sửa tại nguồn, PI xuất danh sách và kiểm tra lại. | Danh sách quyết định gộp/giữ, mã ánh xạ và kết quả chạy DQ lại. |
| Bổ sung 30 bản ghi thiếu trường bắt buộc. | Bộ phận bán hàng qua quy trình dữ liệu nguồn. | Bản trích xuất cập nhật và báo cáo kiểm tra đạt. |
| Kiểm tra hai hóa đơn bị từ chối. | Kế toán xác minh khách hàng/chứng từ; PI phân tích lỗi và nạp lại sau sửa. | 150 chứng từ và tổng 6,0 tỷ được đối soát theo tiêu chí đã duyệt, không chỉ theo tổng tiền. |
| Sửa quy tắc quy đổi đơn vị theo từng mã hàng. | Chủ dữ liệu kho duyệt tỷ lệ theo sản phẩm; PI sửa mapping và kiểm thử hồi quy. | Bảng quy đổi đã ký và đối soát lượng tồn tại kho. |
| Xác nhận dữ liệu trước cutover. | Chủ dữ liệu từng miền, PM tổng hợp báo cáo. | Biên bản sign-off, danh sách ngoại lệ và quyết định cổng phù hợp. |

Kiểm tra phép tính công nợ:

\[
5,92+0,08=6,00\text{ tỷ VND}
\]

Chênh lệch được **giải thích** bởi danh sách hai hóa đơn từ chối, nhưng vẫn **chưa khắc phục**. Trước sign-off, cần sửa hoặc có quyết định hợp lệ về cách xử lý hai hóa đơn và đối soát từng chứng từ. Tương tự, 4.880 khách hàng “đạt tự động” chưa bảo đảm 120 bản ghi bị giữ đã được giải quyết.

### 11.2. Nếu phát sinh thêm vòng thử

Giả sử sau hai vòng migration thử đã ký, doanh nghiệp muốn nạp thêm một pháp nhân chưa có trong data scope ban đầu. PM cần đánh giá khối lượng danh mục và số dư mới, tác động tới mapping, tích hợp, kiểm thử, phân quyền, cutover, chi phí và mốc tiến độ. Đối tác không được mặc nhiên coi đó là dịch vụ đã bao gồm, và doanh nghiệp không nên yêu cầu nạp ngay khi chưa có data owner và tiêu chí đối soát của pháp nhân mới. Kết quả phải đi qua cơ chế quản lý thay đổi đã chốt.

## 12. Những sai sót thường gặp

| Sai sót | Tác động | Cách phòng tránh |
|---|---|---|
| SOW chỉ ghi “partner làm migration”. | Bỏ trống ai sửa nguồn và ai ký xác nhận. | Chia việc thành làm sạch, mapping, nạp và đối soát; gắn RACI và sản phẩm. |
| Lấy kết quả import thành công làm nghiệm thu. | Dữ liệu có thể sai nghĩa, số dư hoặc tham chiếu. | Đối soát kỹ thuật, giá trị và nghiệp vụ theo từng miền. |
| Đối tác tự gộp bản ghi nghi vấn trùng. | Sai đối tượng, sai công nợ hoặc lịch sử giao dịch. | BO phê duyệt quy tắc và từng nhóm ngoại lệ trọng yếu. |
| Không chốt snapshot dữ liệu. | Tổng nguồn thay đổi giữa các lần chạy, không thể so sánh. | Ghi thời điểm, bộ lọc, phiên bản tệp, phiên bản mapping. |
| Không kiểm soát run lại sau khi nạp lỗi. | Dễ trùng danh mục, chứng từ hoặc ghi đè dữ liệu. | Kiểm thử khóa nguồn–đích, cơ chế chạy lại và giới hạn hoàn tác. |
| Không liệt kê vòng migration và đầu vào của mỗi vòng. | Tranh cãi về công sửa, phí, trách nhiệm và thời hạn. | Đặt số vòng, gói bàn giao và điều kiện sẵn sàng trong SOW. |
| Nạp dữ liệu lịch sử không thuộc phạm vi. | Tăng thời gian và chi phí, phát sinh dữ liệu khó đối soát. | Chốt chính sách lịch sử và phương án tra cứu từ đầu. |
| Đến go-live mới kiểm tra tổng công nợ. | Thiếu thời gian truy nguyên sai lệch lớn. | Đối soát từ rehearsal, lặp lại theo mốc kiểm soát đã duyệt. |
| Bỏ qua phân quyền và bảo mật bản sao dữ liệu. | Lộ dữ liệu, khó truy vết ai chỉnh sửa. | Kiểm soát quyền, môi trường, kênh trao đổi, log và xử lý bản sao. |
| Thỏa thuận miệng về ngoại lệ tồn tại sau go-live. | Không có người chịu trách nhiệm hoặc bằng chứng chấp thuận. | Ghi exception log, chủ xử lý, hạn, biện pháp kiểm soát và người duyệt. |

## 13. Checklist để rà soát phạm vi đối tác

Trước khi duyệt SOW, kế hoạch migration hoặc biên bản chấp nhận dữ liệu, kiểm tra:

- [ ] Danh mục dữ liệu đã xác định hệ thống nguồn/đích, pháp nhân, bộ lọc, thời điểm snapshot, dữ liệu lịch sử và số lần nạp.
- [ ] Có chủ dữ liệu cho từng miền; quyền quyết định sửa/gộp/loại bản ghi được ghi rõ.
- [ ] RACI phân biệt người trích xuất, làm sạch, duyệt mapping, triển khai công cụ, nạp, đối soát và ký sign-off.
- [ ] Quy tắc chất lượng và mapping có phiên bản, bằng chứng phê duyệt nghiệp vụ và cách xử lý dữ liệu thiếu hoặc không hợp lệ.
- [ ] SOW nêu đầu vào doanh nghiệp phải cung cấp, đầu ra của đối tác và điều kiện ảnh hưởng lịch/chi phí nếu đầu vào trễ hoặc không đạt.
- [ ] Số vòng kiểm tra/làm sạch/migration rehearsal, phạm vi hỗ trợ lỗi và điều kiện bổ sung khối lượng đã được chốt.
- [ ] Đối soát có đủ kiểm tra số dòng, khóa, giá trị, số dư, quan hệ và tình huống nghiệp vụ, không chỉ tỷ lệ import thành công.
- [ ] Mỗi sai lệch có mã, nguyên nhân, chủ xử lý, bằng chứng và quyết định về mức độ chặn go-live.
- [ ] Cutover có mốc đóng băng, log, phương án nạp lại/khôi phục, phân quyền thực thi và đường quyết định go/no-go.
- [ ] Dữ liệu nhạy cảm, bản sao staging, quyền truy cập, lưu trữ và bàn giao được kiểm soát theo thỏa thuận.
- [ ] Sign-off theo từng miền được ký bởi người có thẩm quyền nghiệp vụ; ngoại lệ còn mở có owner và hạn rõ ràng.
- [ ] Có cơ chế change request khi thêm nguồn dữ liệu, pháp nhân, thay mapping hoặc mở rộng vòng migration.

**Điểm cần ghi nhớ:** đối tác triển khai ERP có thể chịu trách nhiệm về phương pháp chuyển đổi, mapping và công cụ nạp; doanh nghiệp phải bảo đảm việc quyết định ý nghĩa, chất lượng và chấp nhận dữ liệu có người đủ thẩm quyền. SOW tốt biến trách nhiệm làm sạch, di chuyển và xác nhận dữ liệu thành **đầu vào, thao tác, sản phẩm, bằng chứng và điểm phê duyệt có thể truy vết** — từ lần chạy thử đầu tiên đến đối soát số dư mở, nghiệm thu và bàn giao vận hành.
