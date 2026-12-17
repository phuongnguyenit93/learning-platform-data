# Nhận diện ngoại lệ, thao tác thủ công và điểm kiểm soát yếu

> **Chương:** Khảo sát hiện trạng  
> **Học phần:** ERP_IMPLEMENTATION — Lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **ngoại lệ nghiệp vụ**, **thao tác thủ công** và **điểm kiểm soát yếu** trong quy trình AS-IS; tránh coi mọi khác biệt là sai phạm hoặc mọi công việc thủ công là lãng phí.
2. Tổ chức khảo sát liên phòng ban dựa trên phỏng vấn, quan sát, chứng từ, nhật ký hệ thống và dữ liệu giao dịch có thể đối chiếu.
3. Lập **exception register**, **manual-work register** và **control-gap register** với bằng chứng, nguyên nhân dự kiến, chủ sở hữu và mức ưu tiên.
4. Đánh giá rủi ro theo mức tác động, khả năng xảy ra, hiệu quả kiểm soát hiện có và yêu cầu tuân thủ; phân biệt thiết kế kiểm soát với vận hành kiểm soát.
5. Biến phát hiện AS-IS thành yêu cầu thiết kế TO-BE, fit-gap, phân quyền, tích hợp, chất lượng dữ liệu và kịch bản SIT/UAT.

## 2. Ba đối tượng cần khảo sát, ba câu hỏi khác nhau

Trong dự án ERP, tài liệu quy trình chính thức thường mô tả **đường đi chuẩn**. Thực tế lại có hàng thiếu, hóa đơn sai, người duyệt vắng mặt, mã dữ liệu không khớp, bảng tính bổ sung, trao đổi qua email hoặc điều chỉnh số liệu cuối kỳ. Những tình huống này quyết định đáng kể đến phạm vi cấu hình, tích hợp, kiểm thử và mức sẵn sàng go-live.

| Đối tượng | Định nghĩa thực hành | Câu hỏi điều tra | Ví dụ trong Procure-to-Pay (P2P) |
|---|---|---|---|
| **Ngoại lệ (exception)** | Giao dịch hoặc tình huống lệch đường đi chuẩn, cần quy tắc và quyết định xử lý riêng | Điều kiện nào kích hoạt? Ai được xử lý, phê duyệt, kết thúc? | Nhận thiếu hàng so với đơn mua; hóa đơn lệch đơn giá |
| **Thao tác thủ công (manual work)** | Bước con người làm ngoài hoặc giữa các hệ thống để nhập, đối chiếu, chuyển hoặc phê duyệt thông tin | Vì sao phải làm? Tần suất, thời gian, sai sót và khả năng tự động hóa thế nào? | Xuất đơn mua ra Excel, nhập lại số nhận hàng từ email |
| **Điểm kiểm soát yếu (control weakness)** | Lỗ hổng về thiết kế hoặc thực thi biện pháp ngăn ngừa, phát hiện, sửa sai trong quy trình | Rủi ro nào không được kiểm soát đầy đủ? Bằng chứng cho thấy kiểm soát thiếu hoặc không hoạt động? | Người tạo đơn mua cũng tự duyệt; đối chiếu ba bên không kiểm tra trường hợp lệch |

**Một tình huống có thể thuộc nhiều nhóm.** Ví dụ, hóa đơn lệch giá là ngoại lệ; việc kế toán tự sửa giá bằng Excel là thao tác thủ công; bỏ qua phê duyệt chênh lệch là điểm kiểm soát yếu. Tuy nhiên, chúng là **ba phát hiện khác nhau** và cần ghi rõ quan hệ để tránh đếm trùng tác động.

Ngược lại, các tình huống sau **không mặc nhiên là vấn đề**:

- Giao hàng một phần là biến thể hợp lệ nếu hợp đồng, quy trình và hệ thống hỗ trợ nhận nhiều đợt.
- Nhân viên xác nhận kiểm kê bằng kiểm tra vật lý là kiểm soát có chủ đích, không nhất thiết cần tự động hóa toàn bộ.
- Người phê duyệt yêu cầu mua giá trị lớn là một bước kiểm soát cần giữ lại dù ERP có thể phê duyệt điện tử.

Khảo sát cần tìm ra **vì sao** thực hành hiện tại tồn tại, có phù hợp chính sách hay không và điều kiện để cải tiến an toàn; không đánh giá chỉ bằng số bước.

## 3. Xác định phạm vi khảo sát AS-IS

Đặt ranh giới trước khi thu thập dữ liệu để có thể diễn giải các phát hiện trong đúng ngữ cảnh.

### 3.1. Nhìn theo quy trình đầu cuối

| Quy trình tham khảo | Điểm chuyển giao cần chú ý | Ngoại lệ, thủ công và điểm yếu thường cần kiểm tra |
|---|---|---|
| **Procure-to-Pay (P2P)** | Đề nghị mua → đơn mua → nhận hàng/dịch vụ → hóa đơn → thanh toán | Đơn mua không duyệt, nhận thiếu, giá lệch, hóa đơn trùng, đổi thông tin thanh toán |
| **Order-to-Cash (O2C)** | Đơn bán → kiểm tra hạn mức → giao hàng → hóa đơn → thu tiền | Đơn vượt hạn mức tín dụng, thiếu hàng, giao hàng trả lại, phân bổ thu tiền thủ công |
| **Record-to-Report (R2R)** | Hạch toán nguồn → đối chiếu → bút toán điều chỉnh → khóa kỳ → báo cáo | Bút toán không có chứng từ, mở lại kỳ, đối chiếu Excel không có người soát xét |
| **Inventory/Warehouse** | Nhập → chuyển → xuất → kiểm kê → xử lý chênh lệch | Tồn âm, sai kho/lô/đơn vị tính, kiểm kê ngoài hệ thống, chỉnh tồn không có quyền duyệt |
| **Manufacturing (nếu thuộc phạm vi)** | Kế hoạch → cấp vật tư → ghi nhận sản lượng → nhập thành phẩm → giá thành | Xuất vật tư ngoài định mức, hàng hỏng, nhập sản lượng trễ, điều chỉnh BOM không kiểm soát |

Cần ghi rõ **pháp nhân, bộ phận, kho/nhà máy, ca làm, nhóm vai trò, hệ thống liên quan và kỳ dữ liệu**. Một ngoại lệ chỉ xuất hiện ở kho thuê ngoài hoặc trong cuối kỳ kế toán có thể bị bỏ sót nếu chỉ phỏng vấn nhân viên trụ sở.

### 3.2. Vẽ quy trình đủ để thấy điểm đứt

Sơ đồ AS-IS nên có:

- Sự kiện bắt đầu, đầu ra cuối cùng và các bước quyết định.
- Người hoặc phòng ban chịu trách nhiệm từng bước (**swimlane**).
- Chứng từ, trường dữ liệu, hệ thống đang dùng và hành động ngoài hệ thống.
- Điểm phê duyệt, đối chiếu, hạch toán và các nhánh ngoại lệ.
- Hướng chuyển giao giữa mua hàng, kho, kế toán, bán hàng, sản xuất và IT.

Ví dụ phác thảo một luồng P2P:

~~~text
Người đề nghị        Mua hàng         Kho             Kế toán AP
    |                   |               |                  |
    v                   |               |                  |
Yêu cầu mua ----------->|               |                  |
    |              Kiểm tra/duyệt       |                  |
    |                   |               |                  |
    |              Lập đơn mua -------->|                  |
    |                   |          Nhận hàng               |
    |                   |               |                  |
    |                   |         [Nhận thiếu?]             |
    |                   |           /       \              |
    |                   |         Có         Không          |
    |                   |       Ghi nhận     |              |
    |                   |       phần thiếu   |              |
    |                   |           \       /              |
    |                   |          Xác nhận nhận hàng ----->|
    |                   |                              Đối chiếu PO,
    |                   |                              nhận hàng, hóa đơn
    |                   |                                    |
    |                   |                              [Chênh lệch?]
    |                   |                                /         \
    |                   |                        Xử lý/duyệt      Ghi AP
~~~

Các nút như **nhận thiếu** và **chênh lệch hóa đơn** cần nhánh cụ thể: ai nhận thông báo, giới hạn chênh lệch nào, có được tiếp tục ghi nhận hay không, lưu bằng chứng gì. Đây thường là nguồn yêu cầu ERP quan trọng hơn đường đi chuẩn.

## 4. Thu thập bằng chứng: quan sát thực tế, không chỉ hỏi “có lỗi không?”

Nên kết hợp các nguồn có khả năng kiểm chứng lẫn nhau:

| Nguồn | Điều giúp phát hiện | Giới hạn phải lưu ý |
|---|---|---|
| **Phỏng vấn chủ quy trình** | Chính sách, phân quyền, quy tắc ngoại lệ và mục tiêu kiểm soát | Có thể mô tả quy định thay vì thực tế |
| **Walkthrough một giao dịch thật** | Diễn biến từ đầu đến cuối, điểm chuyển phòng ban, chứng từ và người xử lý | Một trường hợp chưa đại diện cho cả quy trình |
| **Quan sát tại nơi làm việc** | Copy/paste, Excel, email, giấy, chuyển mã bằng tay, thao tác ngoài hệ thống | Người được quan sát có thể làm khác ngày thường |
| **Nhật ký hệ thống** | Thời điểm, người thao tác, hủy/sửa, phê duyệt, lỗi tích hợp, vòng lặp xử lý | Log không đầy đủ hoặc thiếu ID liên kết giữa hệ thống |
| **Dữ liệu giao dịch và đối soát** | Tỷ lệ ngoại lệ, bản ghi bất thường, tồn âm, hóa đơn trùng, giao dịch sau giờ | Dấu hiệu bất thường chưa tự chứng minh có sai phạm |
| **Phiếu hỗ trợ và biên bản kiểm toán** | Vấn đề lặp lại, lỗi kiểm soát đã phát hiện và cách xử lý | Có thể thiên về trường hợp được báo cáo; không phản ánh tất cả |
| **Tài liệu quy định/quyền hệ thống** | Quy trình đã phê duyệt, sơ đồ quyền, mức phê duyệt, chính sách lưu giữ | Bản tài liệu có thể đã lỗi thời hoặc chưa được thực thi |

**Nguyên tắc bằng chứng:** phân biệt (1) quan sát trực tiếp, (2) số liệu đối soát, (3) lời kể, (4) giả thuyết cần kiểm tra. Một nhân viên nói “đơn nào cũng sửa Excel” là tín hiệu cần khảo sát; chưa đủ để tuyên bố 100% giao dịch có thao tác thủ công.

### 4.1. Phỏng vấn theo tình huống cụ thể

Đừng chỉ hỏi “quy trình có ngoại lệ gì?”. Có thể hỏi:

1. **Giao dịch gần nhất** phải đi đường khác quy định xảy ra khi nào? Cho xem chứng từ đã được che dữ liệu nhạy cảm khi cần.
2. Khi đơn hàng nhận thiếu, sai giá hoặc bị trả lại, ai được quyết định và bằng chứng nằm ở đâu?
3. Bước nào phải xuất dữ liệu, sửa bảng tính rồi nhập lại? Vì sao?
4. Nếu người duyệt nghỉ phép hoặc hệ thống tích hợp lỗi, ai có quyền xử lý thay?
5. Có điều chỉnh nào chỉ thực hiện được bởi một cá nhân hoặc tài khoản quản trị?
6. Tại thời điểm khóa sổ, giao dịch nào chưa kịp vào hệ thống và xử lý chênh lệch ra sao?
7. Nếu sai lệch không được phát hiện, tổn thất hoặc tác động kinh doanh là gì?

Hỏi cùng tình huống từ **nhân viên thực hiện, người duyệt, kế toán/kiểm soát và IT** để nhận diện cách hiểu khác nhau.

### 4.2. Chọn mẫu khảo sát có chủ đích

Một mẫu chỉ gồm giao dịch hoàn tất dễ bỏ qua các trường hợp đáng chú ý. Nên lấy:

- Giao dịch bình thường để biết đường đi chuẩn.
- Giao dịch lớn, sát/vượt hạn mức, nhiều lần sửa, trả lại, điều chỉnh hoặc hủy.
- Giao dịch cuối ngày, cuối tháng/quý, gần khóa sổ.
- Giao dịch từ các đơn vị/địa điểm khác nhau, người duyệt vắng mặt hoặc ca đêm.
- Giao dịch lỗi tích hợp, xử lý lại, dữ liệu thiếu mã hoặc có khiếu nại.

Lấy mẫu theo rủi ro giúp **tìm cơ chế vấn đề** nhưng có thể làm tỷ lệ lỗi trong mẫu cao hơn toàn bộ tổng thể. Nếu muốn tính **tỷ lệ ngoại lệ toàn hệ thống**, cần xác định quần thể giao dịch, kỳ tính, tiêu chuẩn nhận diện và phương án đếm phù hợp; không ngoại suy trực tiếp từ mẫu chỉ tập trung trường hợp rủi ro cao.

### 4.3. Khai thác log hoặc process mining đúng cách

Nếu nhiều hệ thống có thể trích xuất sự kiện, tối thiểu cần **case ID**, tên hoạt động, thời điểm và khi có thể là người/nhóm xử lý. Dữ liệu có thể giúp phát hiện:

- Luồng phê duyệt bị bỏ qua, vòng lặp sửa/hủy, giao dịch chờ quá lâu.
- Thao tác xảy ra sai thứ tự, xử lý lại nhiều lần, thay đổi trạng thái bất thường.
- Chênh lệch thời gian giữa nhận hàng và hạch toán hóa đơn.

Tuy nhiên, **sự kiện không được ghi log không có nghĩa không xảy ra**. Bước phê duyệt bằng email hay việc nhập Excel ngoài hệ thống có thể không xuất hiện trong nhật ký ERP. Nếu case ID khác nhau giữa hệ thống mua hàng, kho và kế toán, phải giải quyết quy tắc nối dữ liệu trước khi rút kết luận. Kiểm tra múi giờ, sự kiện sửa dữ liệu, trùng ID và thời gian ghi nhận so với thời gian nghiệp vụ.

## 5. Phân loại ngoại lệ trước khi đề xuất giải pháp

Ngoại lệ là tình huống cần xử lý theo quy tắc; không phải tất cả đều cần loại bỏ. Nên chia nhóm để tránh thiết kế ERP thiếu nhánh hợp lệ.

| Nhóm | Ví dụ | Cách tiếp cận TO-BE |
|---|---|---|
| **Biến thể nghiệp vụ hợp lệ** | Đơn mua nhận nhiều lần, bán giao từng phần, hàng trả bảo hành | Cấu hình luồng riêng và kiểm soát chứng từ |
| **Ngoại lệ do dữ liệu** | Mã hàng thiếu đơn vị tính, nhà cung cấp trùng, tài khoản hạch toán sai | Quản trị master data, quy tắc kiểm tra đầu vào |
| **Ngoại lệ do chính sách** | Đơn vượt ngân sách, chiết khấu vượt mức, người duyệt vắng mặt | Cấp phê duyệt, ủy quyền có thời hạn và audit trail |
| **Ngoại lệ do tích hợp/kỹ thuật** | Gửi hóa đơn hai lần, không nhận phản hồi từ WMS, nhập liệu bị timeout | Retry an toàn, giám sát, thông báo lỗi, hàng đợi xử lý |
| **Ngoại lệ do xử lý sai** | Đơn vị tính nhầm, xuất kho âm, nhập trùng hóa đơn | Kiểm tra hợp lệ, xác nhận, hướng dẫn và cơ chế sửa có kiểm soát |
| **Ngoại lệ do tình huống khẩn cấp** | Mạng gián đoạn tại kho, cần xuất hàng theo quy trình dự phòng được duyệt | Quy trình fallback, phân quyền đặc biệt, nhập bù và đối soát hậu kiểm |

Với mỗi ngoại lệ, phải xác định **trigger → người chịu trách nhiệm → hành động được phép → bằng chứng → trạng thái kết thúc → thời hạn xử lý**.

### 5.1. Phân biệt ngoại lệ, lỗi và sự kiện nghi vấn

Ví dụ có 14 hóa đơn trùng số tham chiếu và nhà cung cấp trong một tập dữ liệu. Đây trước hết là **14 cảnh báo nghi vấn trùng**, không mặc nhiên là 14 hóa đơn thanh toán hai lần. Phải xem công ty, kỳ, loại chứng từ, credit note, điều chỉnh và đối chiếu thực tế trước khi xác nhận lỗi hoặc gian lận.

Tương tự, cùng một giao dịch có thể vừa có giá lệch vừa thiếu phiếu nhận. Nếu bảng thống kê chia theo **nguyên nhân chính loại trừ nhau**, cần nói rõ cách chọn nhóm chính; nếu ghi **nhiều nhãn**, tổng số nhãn sẽ khác số giao dịch duy nhất.

### 5.2. Danh mục ngoại lệ (exception register) tối thiểu

| Trường | Nội dung |
|---|---|
| Exception ID | Mã duy nhất, ví dụ EX-P2P-001 |
| Quy trình và bước | P2P, O2C, R2R, kho; điểm phát sinh ngoại lệ |
| Mô tả và điều kiện kích hoạt | Tình huống cụ thể, biểu hiện đo được |
| Quy mô/tần suất | Tập giao dịch, kỳ khảo sát, số lượng phát hiện, tỷ lệ hợp lệ |
| Đơn vị/địa điểm/vai trò | Ai tạo, ai phát hiện, ai phê duyệt và nơi phát sinh |
| Xử lý AS-IS | Bước thủ công, hệ thống và tài liệu đang dùng, thời gian chờ |
| Kiểm soát hiện có | Quy tắc, người thực hiện, log, bằng chứng phê duyệt |
| Rủi ro/hậu quả | Chi phí, chất lượng dữ liệu, doanh thu, tài chính, tuân thủ, vận hành |
| Bằng chứng và độ tin cậy | Mẫu ID đã ẩn thông tin khi cần, nguồn, ngày, người xác nhận |
| Quyết định TO-BE | Chấp nhận có kiểm soát, cấu hình, tích hợp, cải tiến dữ liệu, thay đổi chính sách |
| Trách nhiệm và trạng thái | Chủ quy trình, người xử lý, hạn quyết định, mã yêu cầu liên kết |

## 6. Nhận diện thao tác thủ công: đo công sức và lý do tồn tại

Khi quan sát AS-IS, đánh dấu mọi điểm con người chuyển thông tin giữa công cụ, tổng hợp dữ liệu hoặc xử lý quyết định ngoài hệ thống.

**Các dạng điển hình:**

- **Nhập lặp:** cùng thông tin được nhập vào ERP cũ, bảng tính và phần mềm khác.
- **Copy/paste, xuất rồi nhập:** dữ liệu không được đồng bộ giữa bán hàng, kho và kế toán.
- **Đối soát bằng bảng tính:** tìm giao dịch thiếu, so doanh thu, số dư, tồn kho bằng công thức riêng.
- **Phê duyệt qua email/chat/giấy:** thiếu dữ liệu tập trung hoặc audit trail.
- **Sửa dữ liệu bằng tay:** đổi mã hàng, đơn vị tính, tài khoản, tỷ giá, trạng thái giao dịch.
- **Công việc cứu lỗi:** truy tìm API lỗi, xuất file nhiều lần, gửi lại chứng từ, tự bù dữ liệu.
- **Kiểm soát bằng con người:** kiểm đếm thực tế, phê duyệt ngoại lệ, kiểm tra tính hợp lệ của chứng từ gốc.

Không nên đặt mục tiêu “xóa hết thao tác thủ công”: xác nhận vật lý, xử lý trường hợp bất thường, quyết định phê duyệt và soát xét các giao dịch nhạy cảm thường **cần con người**. Mục tiêu là giảm nhập liệu lặp, chuyển thông tin rời rạc, chờ đợi và sai sót, đồng thời **giữ hoặc cải thiện các kiểm soát cần thiết**.

### 6.1. Bảng đo khối lượng công việc

| Thông tin | Cách đo | Ví dụ giả định |
|---|---|---|
| Số lượt thực hiện | Log, mẫu công việc, thống kê quần thể được kiểm chứng | 400 lượt đối soát/tháng |
| Thời gian chuẩn/lượt | Quan sát đủ nhiều trường hợp theo độ phức tạp | 6 phút/lượt |
| Thời gian tổng | Số lượt × thời gian bình quân | 2.400 phút = 40 giờ/tháng |
| Tỷ lệ làm lại | Lượt phải xử lý lại / tổng lượt theo định nghĩa rõ | 20/400 = 5% |
| Phụ thuộc | Vai trò, hệ thống, nơi lưu file, thời hạn | Kế toán AP tại trụ sở, nhận tệp từ kho |
| Giải pháp đề xuất | Chuẩn hóa dữ liệu, workflow, tích hợp, báo cáo tự động | Tự động so khớp mã chứng từ; để lại bước xử lý lệch |

**Diễn giải công sức:** 40 giờ/tháng là **thời gian lao động quan sát hoặc ước lượng**, không tự động là tiền tiết kiệm. Chỉ đưa vào business case tài chính khi xác định được giờ làm thêm, thuê ngoài hoặc nhân lực bổ sung thực sự tránh được. Sau tự động hóa vẫn cần tính thời gian giám sát lỗi, kiểm soát ngoại lệ và bảo trì tích hợp.

### 6.2. Thứ tự xem xét khi cải tiến

1. **Loại bỏ bước không tạo giá trị và không bắt buộc kiểm soát**, ví dụ nhập lại trường đã có nguồn chuẩn.
2. **Chuẩn hóa quy tắc, mã dữ liệu và điểm chịu trách nhiệm** để tránh tự động hóa một quy trình mơ hồ.
3. **Cấu hình khả năng chuẩn của ERP**: validation, luồng duyệt, matching, đối soát, báo cáo.
4. **Tích hợp có giám sát** khi dữ liệu thực sự phải đi qua nhiều hệ thống và có hệ thống nguồn rõ ràng.
5. **Cân nhắc công cụ hỗ trợ thao tác/RPA** nếu ứng dụng không có API thích hợp; kiểm soát tài khoản bot, thay đổi giao diện, lỗi và ghi log.
6. **Giữ bước xét đoán của con người** khi cần phân quyền, chứng từ bổ sung hoặc đánh giá tình huống.

Một quy trình phụ thuộc vào Excel có thể phản ánh **quy tắc nghiệp vụ chưa được định nghĩa**, chứ không chỉ thiếu tính năng. Khi đó ưu tiên thống nhất quy tắc trước khi lập yêu cầu phát triển.

## 7. Nhận diện điểm kiểm soát yếu: kiểm tra cả thiết kế và hiệu lực

**Kiểm soát nội bộ** là các biện pháp hướng tới việc phòng ngừa, phát hiện hoặc sửa sai, bảo vệ tài sản, tính đúng của thông tin, tuân thủ và khả năng vận hành. Trong khảo sát ERP, phải hỏi: *rủi ro là gì, kiểm soát nào xử lý rủi ro đó, ai vận hành, với tần suất nào, bằng chứng ở đâu, khi kiểm soát thất bại thì sao?*

### 7.1. Các loại kiểm soát

| Loại | Vai trò | Ví dụ áp dụng ERP |
|---|---|---|
| **Phòng ngừa (preventive)** | Chặn giao dịch không đáp ứng quy tắc trước khi phát sinh tác động | Kiểm tra bắt buộc mã số thuế; chặn ghi hóa đơn trùng; phê duyệt theo hạn mức |
| **Phát hiện (detective)** | Tìm sai lệch sau hoặc trong quá trình thực hiện | Báo cáo chứng từ sửa sau phê duyệt; đối soát tồn kho với sổ kế toán |
| **Khắc phục (corrective)** | Xử lý sai lệch và phòng ngừa tái diễn | Quy trình đảo bút toán, phê duyệt điều chỉnh, mở ticket và phân tích nguyên nhân |
| **Tự động** | Hệ thống thi hành quy tắc hoặc cảnh báo | Đối chiếu ba bên tự động theo ngưỡng |
| **Thủ công** | Người thực hiện kiểm tra và xác nhận | Trưởng bộ phận soát xét chênh lệch lớn có lưu biên bản |

Phân loại “tự động” và “thủ công” là **cách thực hiện**, còn “phòng ngừa/phát hiện/khắc phục” là **mục đích**; một kiểm soát có thể nằm ở cả hai cách phân loại.

### 7.2. Thiết kế yếu và vận hành yếu

- **Thiết kế kiểm soát không đầy đủ:** quy trình không quy định ai duyệt giao dịch vượt hạn mức; người tạo và người duyệt không được tách quyền; hệ thống không chặn hóa đơn trùng trong cùng pháp nhân theo tiêu chí đã thống nhất.
- **Vận hành kiểm soát không hiệu lực:** quy định có nhưng người thực hiện bỏ qua; log không lưu; người duyệt dùng tài khoản chung; đối soát cuối tháng có báo cáo nhưng không có bằng chứng người soát xét hoặc xử lý chênh lệch.

Không thể kết luận kiểm soát “đang hoạt động tốt” chỉ từ một bản mô tả quy trình. Cần xem **mẫu giao dịch và bằng chứng thực thi**; nếu tài liệu chưa đủ để kết luận, đánh dấu **chưa xác minh**.

### 7.3. Các câu hỏi kiểm soát đặc biệt cần hỏi

| Điểm kiểm soát | Rủi ro | Câu hỏi xác minh |
|---|---|---|
| **Phân tách nhiệm vụ (SoD)** | Một cá nhân tự tạo, duyệt và hưởng lợi từ giao dịch | Vai trò nào được tạo nhà cung cấp, sửa tài khoản ngân hàng, tạo và duyệt thanh toán? |
| **Giới hạn phê duyệt** | Phê duyệt vượt thẩm quyền | Hạn mức theo số tiền, loại giao dịch, pháp nhân; ai ủy quyền khi vắng mặt? |
| **Đối chiếu ba bên (3-way match)** | Ghi nhận/thanh toán khi không khớp đơn mua, nhận hàng, hóa đơn | Chênh lệch được chặn, cảnh báo hay bỏ qua? Ai duyệt ngoại lệ? |
| **Điều chỉnh tồn kho** | Sai số dư, mất hàng hoặc ghi nhận sai kỳ | Điều chỉnh có lý do, chứng từ gốc, người duyệt và log trước/sau? |
| **Ghi nhận và khóa kỳ** | Chứng từ vào sai kỳ, sửa sổ sau khi báo cáo | Ai được mở kỳ, điều chỉnh sau khóa, xem lịch sử? |
| **Tích hợp và nhập liệu hàng loạt** | Trùng, mất hoặc sai bản ghi | Có khóa idempotency, hàng đợi lỗi, reconciliation và cơ chế retry an toàn? |
| **Quyền quản trị** | Sửa cấu hình, dữ liệu hoặc quyền không được theo dõi | Quyền cao được cấp có thời hạn, duyệt độc lập và giám sát không? |
| **Quản trị dữ liệu chủ** | Nhiều mã trùng hoặc dữ liệu thanh toán sai | Ai tạo/sửa, kiểm tra tính duy nhất và phê duyệt trường nhạy cảm? |

**Lưu ý quan trọng:** có thể một giao dịch **hợp lệ về nghiệp vụ** nhưng kiểm soát quanh giao dịch vẫn yếu. Ví dụ mọi khoản thanh toán được thực hiện đúng số tiền, nhưng tài khoản chung cho phép một người vừa sửa ngân hàng của nhà cung cấp vừa phê duyệt thanh toán. Nguy cơ tồn tại trước khi có tổn thất thực tế.

## 8. Quy trình khảo sát theo bước: từ phát hiện đến xác nhận

### Bước 1 — Chuẩn bị phạm vi và danh mục rủi ro

Xác nhận quy trình, pháp nhân/đơn vị, địa điểm, vai trò và ứng dụng đang khảo sát. Thu chính sách, sơ đồ quyền và mẫu chứng từ hiện có; liệt kê những rủi ro cốt lõi để định hướng phỏng vấn và chọn mẫu. Thống nhất trước tiêu chí ngoại lệ và kỳ dữ liệu với chủ quy trình.

### Bước 2 — Walkthrough đường đi chuẩn và các nhánh khó

Đi theo một giao dịch thực tế từ đầu đến cuối, ghi người thực hiện, thông tin đầu vào, bước duyệt, ứng dụng, chuyển giao và kết quả. Sau đó đi lại những trường hợp **nhận thiếu, hủy, sửa, lệch, hoàn trả, xử lý sau khóa kỳ, hệ thống không kết nối**. Không chỉ khảo sát màn hình ERP; ghi cả phần dùng giấy, email, chat, file chia sẻ và phần mềm ngoài hệ thống.

### Bước 3 — Dựng bản đồ bằng chứng và số lượng

Gắn từng phát hiện với ID chứng từ hoặc báo cáo đã che dữ liệu nhạy cảm khi cần, mẫu khảo sát, khoảng thời gian, định nghĩa phép đếm và người xác nhận. Tách:

- **Sự kiện được log**, **kết quả truy vấn dữ liệu** và **thông tin phỏng vấn**.
- **Số giao dịch duy nhất** và **số nhãn ngoại lệ**.
- **Trường hợp thực sự sai** và **tín hiệu cần xác minh**.
- **Định lượng được trên toàn quần thể** và **chỉ quan sát trên mẫu chọn theo rủi ro**.

Nếu chưa đủ bằng chứng định lượng, ghi “chưa xác minh” thay vì tự ước lượng tỷ lệ.

### Bước 4 — Phân tích nguyên nhân và kiểm soát hiện tại

Điều tra nguyên nhân bằng hỏi “vì sao” có đối chiếu bằng chứng. Có thể do chính sách không rõ, sai master data, phân quyền rộng, giao diện thiếu trường, thiếu API, chưa đào tạo hoặc KPI khuyến khích lách quy trình. Phân biệt **nguyên nhân gốc được xác nhận** với **giả thuyết đang xem xét**.

Ví dụ đơn mua được duyệt sau khi nhận hàng có thể do mua khẩn cấp được phép, nhân viên quên tạo đơn, hoặc thời gian hệ thống sai. Mỗi nguyên nhân cần giải pháp khác nhau; không mặc định là gian lận.

### Bước 5 — Chấm mức ưu tiên dựa trên rủi ro và khối lượng

Một mô hình đơn giản cho workshop:

\[
\text{Điểm rủi ro sơ bộ} = \text{Khả năng xảy ra (1–5)} \times \text{Tác động (1–5)}
\]

| Thang điểm minh họa | Cách diễn giải |
|---|---|
| **Khả năng 1–5** | 1: rất hiếm theo dữ liệu có căn cứ; 5: thường xuyên trong điều kiện đang xét |
| **Tác động 1–5** | 1: nhỏ, xử lý tại chỗ; 5: ảnh hưởng nghiêm trọng tài chính, vận hành hoặc tuân thủ |
| **1–7: thấp** | Theo dõi hoặc cải tiến theo kế hoạch |
| **8–14: trung bình** | Cần có phương án và người chịu trách nhiệm |
| **15–25: cao** | Ưu tiên xác minh và quyết định biện pháp trước khi chốt thiết kế/go-live |

Đây là **thang điểm minh họa**, phải được doanh nghiệp điều chỉnh; không thay thế chính sách đánh giá rủi ro. Điểm nhân **không phải số tiền tổn thất kỳ vọng**. Nếu có rủi ro an toàn, pháp lý hoặc kiểm soát trọng yếu bắt buộc, có thể yêu cầu xử lý dù tần suất thấp; không để điểm tổng che mất sự kiện nghiêm trọng. Cần phân biệt **rủi ro vốn có**, **kiểm soát hiện tại** và **rủi ro còn lại** thay vì trừ điểm tùy ý.

### Bước 6 — Thống nhất hướng xử lý TO-BE và chủ sở hữu

Đối với mỗi phát hiện, cân nhắc:

1. **Chuẩn hóa quy trình/chính sách** để định nghĩa một cách xử lý có trách nhiệm.
2. **Cấu hình ERP chuẩn** như mandatory field, workflow, phê duyệt hạn mức, matching, khóa kỳ, nhật ký.
3. **Sửa dữ liệu và quản trị dữ liệu chủ**: mã chuẩn, ownership, validation, hợp nhất bản ghi.
4. **Tích hợp/hàng đợi lỗi/đối soát** khi điểm yếu xuất phát từ nhiều hệ thống.
5. **Phân quyền/SoD** và quy trình cấp quyền đặc biệt, ủy quyền có thời hạn.
6. **Giữ kiểm soát thủ công có bằng chứng** khi quyết định cần chuyên môn hoặc xác nhận vật lý.
7. **Chấp nhận rủi ro** khi có phân tích và cấp thẩm quyền phê duyệt, kèm biện pháp theo dõi.

Ghi rõ **chức năng có sẵn, cần cấu hình, cần phát triển, đổi quy trình, tích hợp, hoãn hay ngoài phạm vi** để phục vụ fit-gap. Không tự hứa rằng mọi điểm yếu AS-IS sẽ được xử lý trong đợt triển khai hiện tại.

### Bước 7 — Liên kết yêu cầu, thử nghiệm, cutover và nghiệm thu

Mỗi phát hiện được chấp nhận xử lý nên có một đường truy vết:

~~~text
Finding AS-IS -> Rủi ro -> Quyết định TO-BE -> Mã yêu cầu
             -> Thiết kế/quyền/dữ liệu/tích hợp
             -> Kịch bản SIT/UAT -> Bằng chứng nghiệm thu
             -> Người chịu trách nhiệm vận hành sau go-live
~~~

Ví dụ ngoại lệ hóa đơn lệch đơn giá cần kiểm thử giao dịch bình thường, lệch trong/ngoài ngưỡng, người có quyền phê duyệt, người không có quyền, hạch toán sau phê duyệt và audit log. Nếu yêu cầu phụ thuộc dữ liệu master (đơn vị tính, mã nhà cung cấp, thuế), chuẩn bị dữ liệu và kịch bản chuyển đổi phải bao gồm điều kiện đó.

## 9. Ví dụ minh họa: khảo sát P2P tại doanh nghiệp có nhiều địa điểm

> **Tình huống giả định:** Công ty Hoàng Minh có trụ sở tại Hà Nội, nhà máy tại Hải Phòng và kho tại Bắc Ninh. Các bộ phận Mua hàng, Kho và Kế toán AP dùng phần mềm riêng và trao đổi một phần chứng từ qua email/Excel. Phạm vi khảo sát là quy trình mua nguyên vật liệu trong **một tháng giả định**. Toàn bộ số liệu bên dưới chỉ để thực hành phương pháp.

Nhóm khảo sát thống nhất quần thể gồm **1.200 hóa đơn nhà cung cấp** thuộc phạm vi và trong tháng khảo sát. Sau khi chạy các quy tắc phát hiện, thu được **72 hóa đơn được gắn cờ (6% quần thể)**. Mỗi hóa đơn được xếp **một nhãn chính** để phép cộng không trùng; trên thực tế có thể cần nhiều nhãn phụ.

| Mã phát hiện | Nhãn ngoại lệ chính | Số hóa đơn được gắn cờ | Tỷ lệ trên 1.200 | Phỏng vấn/đối chiếu cần thực hiện |
|---|---|---:|---:|---|
| EX-01 | Giá hóa đơn lệch giá PO vượt ngưỡng cảnh báo giả định | 28 | 2,33% | Điều khoản giá, chiết khấu, tỷ giá, người duyệt lệch |
| EX-02 | Chưa tìm thấy xác nhận nhận hàng tương ứng | 22 | 1,83% | Hàng chưa nhận, nhận dịch vụ, hệ thống kho cập nhật trễ hay thiếu liên kết |
| EX-03 | Cảnh báo trùng tổ hợp nhà cung cấp + số hóa đơn | 14 | 1,17% | Có thực sự trùng, điều chỉnh/credit note, khác pháp nhân hay không |
| EX-04 | Điều chỉnh mã hàng/tài khoản bằng tay sau nhập | 8 | 0,67% | Master data sai, mapping thiếu, quyền chỉnh sửa và log |
| **Tổng** | **Giao dịch được gắn cờ, không đồng nghĩa đã xác nhận sai** | **72** | **6,00%** | |

**Cách đọc số liệu:** 28 + 22 + 14 + 8 = 72; 72 / 1.200 = 6%. Các tỷ lệ từng nhóm được làm tròn nên tổng tỷ lệ hiển thị có thể lệch 0,01%. **14 cảnh báo trùng không đồng nghĩa 14 lần thanh toán trùng**. Nhóm khảo sát phải đối chiếu hồ sơ gốc và xác nhận mức rủi ro trước khi kết luận.

### 9.1. Kết quả walkthrough giả định

Nhóm khảo sát xác nhận thêm những thực hành đang diễn ra:

| Phát hiện AS-IS | Loại | Bằng chứng minh họa | Rủi ro hoặc tác động |
|---|---|---|---|
| Mỗi ngày kế toán xuất danh sách hóa đơn rồi so PO trên Excel | Thao tác thủ công | Walkthrough và file đối chiếu mẫu, chưa kết luận mọi ngày đều thực hiện | Nhập lặp, lệch phiên bản, kéo dài xử lý |
| Kho gửi xác nhận nhận hàng qua email; đôi lúc nhập phiếu nhận sau | Thao tác thủ công + yếu tố dữ liệu/tích hợp | Mẫu email, thời gian giao nhận và nhật ký nhập | Chênh lệch thời điểm, kế toán thiếu chứng từ đối soát |
| Người nhập hóa đơn được phép sửa mã tài khoản sau bước xác nhận mà không yêu cầu duyệt lại | Điểm kiểm soát yếu tiềm ẩn | Role matrix, log mẫu và quy định cần đối chiếu | Ghi nhận sai tài khoản hoặc thay đổi chưa được giám sát |
| Hóa đơn có giá lệch được xử lý theo ý kiến qua chat; chưa có danh sách mức được phép | Ngoại lệ + điểm kiểm soát yếu | Phỏng vấn nhiều vai trò và trích mẫu giao dịch | Quyết định không nhất quán, thiếu dấu vết phê duyệt |

Không nên tự chốt rằng kế toán “làm sai”: phải xác nhận với process owner liệu quy trình qua email là **giải pháp tạm được phê duyệt** hay **thực hành ngoài chính sách**, và kiểm tra nó có được ghi nhận hậu kiểm hay không.

### 9.2. Ưu tiên và phương án xử lý minh họa

Giả sử sau workshop, chủ quy trình chấm điểm theo thang ở mục 8 (đây là **giả định đã được workshop chấp thuận** trong ví dụ):

| Phát hiện | Khả năng | Tác động | Điểm | Hướng xử lý TO-BE | Chủ trì |
|---|---:|---:|---:|---|---|
| EX-01 — Lệch giá chưa có quy tắc duyệt thống nhất | 4 | 4 | **16 — cao** | Ngưỡng sai lệch, giữ hóa đơn và workflow duyệt theo cấp | Mua hàng + Kế toán AP |
| EX-02 — Xác nhận nhận hàng cập nhật trễ | 4 | 3 | **12 — trung bình** | Ghi nhận hàng tại nguồn, liên kết phiếu nhận với PO, báo cáo giao dịch chưa khớp | Kho + IT |
| EX-03 — Cảnh báo trùng hóa đơn | 3 | 5 | **15 — cao** | Kiểm tra khóa trùng phù hợp, soát ngoại lệ, kiểm thử credit note và cùng số khác pháp nhân | AP + Kiểm soát nội bộ |
| EX-04 — Sửa hạch toán sau xác nhận | 3 | 4 | **12 — trung bình** | Quyền sửa có giới hạn, duyệt lại, lưu giá trị trước/sau và báo cáo giám sát | Kế toán tổng hợp + IT |

Điểm cao **ưu tiên xử lý** chứ không chứng minh có tổn thất đã xảy ra. Với EX-03, cần điều tra các cảnh báo và đánh giá kiểm soát trước khi thiết kế chặn toàn bộ trường hợp trùng số tham chiếu, vì một số chứng từ điều chỉnh có thể hợp lệ.

### 9.3. Liên kết tới cấu hình, tích hợp và kiểm thử

| Mã nguồn | Yêu cầu TO-BE minh họa | Kịch bản UAT phải bao gồm |
|---|---|---|
| EX-01 | REQ-P2P-01: Không ghi nhận hóa đơn vượt ngưỡng lệch giá khi chưa có người có quyền phê duyệt; lưu log quyết định | Giá khớp; lệch trong ngưỡng; lệch ngoài ngưỡng; duyệt/từ chối; người không có quyền |
| EX-02 | REQ-P2P-02: Đồng bộ phiếu nhận với PO và hiển thị trạng thái chưa nhận/nhận một phần | Nhận đủ; nhận thiếu; hai lần nhận; đồng bộ trễ; lỗi và retry |
| EX-03 | REQ-AP-03: Kiểm tra hóa đơn nghi trùng theo tiêu chí đã xác định; quy trình xác nhận trường hợp hợp lệ | Hóa đơn trùng thật; credit note; cùng số ở pháp nhân khác; sửa hủy và nhập lại |
| EX-04 | REQ-GL-04: Kiểm soát quyền sửa bút toán đã xác nhận, lưu dấu vết và duyệt điều chỉnh | Người được/không được sửa; người duyệt khác; thay đổi sau khóa kỳ; lịch sử trước/sau |

Khi chuyển dữ liệu, cần kiểm tra mã nhà cung cấp/hàng hóa, PO mở, phiếu nhận và hóa đơn chưa khớp. Nếu những giao dịch mở không được làm sạch và đối soát trước cutover, ngoại lệ AS-IS có thể tiếp tục phát sinh ngay trong ERP mới.

## 10. Các mẫu sổ đăng ký và ma trận bàn giao

### 10.1. Sổ thao tác thủ công

| Manual ID | Bước công việc | Nguồn → đích | Khối lượng | Thời gian | Lý do gốc dự kiến | Kiểm soát liên quan | Quyết định |
|---|---|---|---|---|---|---|---|
| MAN-01 | Đối chiếu hóa đơn với PO trên Excel | Phần mềm AP + email kho → Excel | Cần đo đủ kỳ | Cần quan sát | Thiếu liên kết phiếu nhận | Người kiểm tra ký xác nhận | Khảo sát matching chuẩn của ERP |
| MAN-02 | Nhập bù phiếu nhận từ email | Email kho → hệ thống nhận hàng | Cần đo theo ca/kho | Cần quan sát | Chưa có giao diện hoặc thiết bị tại kho | Soát phiếu nhập và chứng từ vật lý | Đánh giá tích hợp / offline workflow |

**Không ghi số ước lượng không có nguồn** để làm cơ sở dự toán. Trường “cần đo” phải có chủ sở hữu và hạn hoàn thành trước khi chốt business case hoặc baseline giải pháp.

### 10.2. Sổ điểm kiểm soát yếu

| Control-gap ID | Rủi ro cần xử lý | Kiểm soát mong đợi | Kiểm soát đang có | Phát hiện/bằng chứng | Tác động vào ERP |
|---|---|---|---|---|---|
| CG-01 | Ghi nhận hóa đơn lệch PO không được duyệt | Chặn hoặc chuyển duyệt theo ngưỡng có dấu vết | Duyệt qua chat, chưa kiểm chứng độ bao phủ | Giao dịch mẫu và chính sách duyệt | Workflow, ma trận quyền, UAT ngoại lệ |
| CG-02 | Thay đổi tài khoản sau xác nhận không được giám sát | Hạn chế quyền sửa, yêu cầu duyệt và ghi log | Quyền sửa rộng theo phỏng vấn; cần test role | Role export và log giao dịch mẫu | SoD, audit, quyền theo trạng thái và kỳ |

Với mỗi control gap, nên thêm **thiết kế yếu hay vận hành yếu**, chủ sở hữu kiểm soát, mức rủi ro còn lại, biện pháp tạm trước go-live và bằng chứng kiểm thử sau sửa.

### 10.3. Ma trận quyết định AS-IS → TO-BE

| Phát hiện | Giữ nguyên có kiểm soát | Chuẩn hóa chính sách | Cấu hình ERP | Tích hợp | Làm sạch dữ liệu | Thay đổi quyền | Giai đoạn |
|---|---|---|---|---|---|---|---|
| Nhận hàng nhiều đợt | Có, vì hợp lệ | Quy định cách đóng đơn | Cho phép nhận từng phần | Nếu kho dùng hệ thống khác | Kiểm tra UoM, mã hàng | Thủ kho xác nhận | Theo phạm vi đợt 1 |
| Hóa đơn lệch giá | Không tự động cho qua | Quy định ngưỡng và người duyệt | Chặn/chuyển duyệt | Kết nối PO/phiếu nhận | Giá, tiền tệ, đơn vị tính | AP khác người phê duyệt | Theo phạm vi đợt 1 |
| Điều chỉnh tồn kho ngoài ERP | Chỉ duy trì theo kế hoạch dự phòng được duyệt | Quy định kiểm kê và nhập bù | Chứng từ điều chỉnh, audit | Thiết bị kiểm kê nếu cần | Chuẩn kho/vị trí/lô | Phân quyền điều chỉnh | Cần quyết định theo kho |

Ma trận này là **đầu vào cho phân tích fit-gap**, không phải kết luận rằng sản phẩm ERP cụ thể chắc chắn hỗ trợ tất cả chức năng nêu ra. Nhà cung cấp phải chứng minh khả năng qua thiết kế, demo/PoC và kiểm thử.

## 11. Liên kết kết quả khảo sát với các hạng mục triển khai ERP

| Hạng mục tiếp theo | Phát hiện AS-IS đóng góp gì? | Yêu cầu bàn giao |
|---|---|---|
| **Chọn giải pháp / fit-gap** | Danh sách luồng ngoại lệ, khối lượng thủ công và điểm yếu bắt buộc xử lý | Requirement ID, độ ưu tiên, cách chứng minh trong demo/PoC |
| **Thiết kế TO-BE** | Điều kiện xử lý ngoại lệ và quy tắc phân quyền/kiểm soát | Lưu đồ có nhánh, quyết định duyệt, trạng thái và bằng chứng |
| **Tích hợp** | Hệ thống bàn giao dữ liệu, nhập bù, lỗi và đối soát | Ma trận giao diện, owner, lỗi/retry và kiểm tra tính nhất quán |
| **Di chuyển dữ liệu** | Mã trùng, chứng từ còn mở, dữ liệu chưa đối soát, khác biệt mapping | Quy tắc làm sạch, đối chiếu và tiêu chí chấp nhận |
| **Phân quyền** | Quyền rộng, dùng tài khoản chung, người tạo tự duyệt | Role matrix theo tổ chức/kho, SoD, ủy quyền và log |
| **SIT/UAT** | Các ngoại lệ hiếm nhưng rủi ro cao, vòng lặp sửa/hủy | Kịch bản đầu-cuối, trường hợp lỗi và bằng chứng nghiệm thu |
| **Cutover** | Bước nhập bù còn tồn, dữ liệu chưa sạch, phương án xử lý khi hệ thống gián đoạn | Danh sách giao dịch mở, checklist cutover, quyết định go/no-go |
| **Hypercare** | Loại lỗi có thể lặp lại, nhóm người dùng cần hỗ trợ | Kênh tiếp nhận, phân loại, người xử lý, mức ưu tiên và theo dõi KPI |

### Phân công trách nhiệm

- **Process owner:** xác nhận quy trình thực tế, ngoại lệ hợp lệ và ngưỡng kiểm soát; duyệt hướng xử lý nghiệp vụ.
- **Key user theo địa điểm:** cung cấp chứng từ và mô tả thao tác, kiểm tra tính khả thi khi vận hành theo ca/kho/đơn vị.
- **Kiểm soát nội bộ/Finance:** đánh giá rủi ro tài chính, SoD, bằng chứng duyệt và yêu cầu đối soát.
- **IT/dữ liệu/tích hợp:** kiểm chứng log, mapping, giao diện, tài khoản, khả năng phát triển và vận hành.
- **Nhà triển khai ERP:** đối chiếu yêu cầu với khả năng chuẩn, nêu fit-gap và phương án cấu hình/thay đổi.
- **PM/PMO:** quản lý register, quyết định, phụ thuộc, thời hạn, người chịu trách nhiệm và liên kết yêu cầu–UAT.

Mọi thay đổi làm tăng phạm vi như thêm luồng phê duyệt đặc thù, tích hợp hay kho mới phải được đánh giá **tác động chi phí, tiến độ, dữ liệu, quyền, kiểm thử và đào tạo** trước khi đưa vào baseline.

## 12. Sai lầm thường gặp

| Sai lầm | Tác hại | Cách tránh |
|---|---|---|
| Chỉ khảo sát đường đi chuẩn | Bỏ sót nhận thiếu, trả hàng, điều chỉnh, sự cố và UAT không đủ | Walkthrough ngoại lệ và chọn mẫu theo rủi ro |
| Gọi mọi ngoại lệ là sai phạm | Thiết kế chặn quy trình hợp lệ, gây tắc vận hành | Tách biến thể hợp lệ, cảnh báo nghi vấn và lỗi đã xác nhận |
| Xem Excel luôn là không cần thiết | Loại bỏ cả bước kiểm soát quan trọng | Đo lý do, điều kiện và bằng chứng của công việc thủ công |
| Tin hoàn toàn vào lời phỏng vấn | Tỷ lệ và nguyên nhân thiếu căn cứ | Đối chiếu log, chứng từ, quan sát và xác nhận nhiều vai trò |
| Lấy mẫu rủi ro rồi ngoại suy thành tỷ lệ chung | Phóng đại tần suất lỗi | Tách mẫu rủi ro với đo toàn bộ tổng thể |
| Chỉ kiểm tra có quy trình/kiểm soát trên giấy | Không phát hiện phê duyệt bằng tài khoản chung hoặc bỏ qua bước kiểm tra | Test cả thiết kế lẫn bằng chứng vận hành |
| Đếm cùng một giao dịch nhiều lần | Sai tỷ lệ và sai business case | Định nghĩa giao dịch duy nhất, nhãn chính và nhãn phụ |
| Chỉ sửa màn hình ERP, bỏ qua hệ thống liên quan | Lỗi chuyển giao và dữ liệu tiếp tục tồn tại | Khảo sát đầu cuối và tích hợp theo case ID |
| Bỏ qua dữ liệu mở khi chuyển hệ thống | Lặp ngoại lệ ngay ngày go-live | Làm sạch, mapping, nạp thử và đối soát cutover |
| Không chỉ định chủ sở hữu phát hiện | Quyết định treo, không có tiêu chí nghiệm thu | Mỗi finding có owner, trạng thái, hạn và traceability |

## 13. Bài tập vận dụng

### Đề bài

Một kho tại doanh nghiệp sản xuất đang thực hiện những công việc sau:

1. **Nhận hàng nhiều đợt** cho một đơn mua vì nhà cung cấp giao thiếu lần đầu; mọi phiếu nhận có số lượng và người xác nhận.
2. Nhân viên kho ghi lượng nhận trên giấy, cuối ca gửi ảnh qua chat; kế toán nhập lại số liệu vào phần mềm. Mỗi tháng có khoảng **300 phiếu nhận**, mỗi phiếu mất **4 phút nhập lại**, chưa tính sửa lỗi.
3. Người duyệt phiếu điều chỉnh tồn kho và người trực tiếp sửa số lượng dùng **chung một tài khoản** trên phần mềm.
4. Khi kết nối với hệ thống tài chính bị gián đoạn, nhân viên bấm gửi lại; một số chứng từ có cùng ID nguồn xuất hiện nhiều lần trong danh sách nhận.

Yêu cầu:

- Phân loại từng trường hợp theo **ngoại lệ**, **thao tác thủ công**, **điểm kiểm soát yếu**; tình huống nào có thể thuộc nhiều nhóm?
- Tính khối lượng nhập lại **ước tính trong tháng** của trường hợp 2.
- Xác định ít nhất **một bằng chứng cần kiểm tra** và **một hướng xử lý TO-BE** cho các trường hợp 3 và 4.
- Đề xuất ít nhất hai kịch bản UAT phải được đưa vào kế hoạch.

### Gợi ý tự đối chiếu

1. Trường hợp **1** là biến thể nghiệp vụ hợp lệ nếu được duyệt và có chứng từ đầy đủ; cần hệ thống cho phép nhận nhiều lần và kiểm tra số còn mở. Trường hợp **2** là thao tác thủ công, đồng thời có thể trở thành điểm yếu nếu thiếu đối soát/chứng từ và quyền. Trường hợp **3** là dấu hiệu kiểm soát phân quyền/SoD yếu; trường hợp **4** là ngoại lệ tích hợp và có thể có điểm kiểm soát yếu về chống trùng/retry.
2. 300 phiếu × 4 phút = **1.200 phút = 20 giờ/tháng** nhập lại. Đây là thời gian ước lượng, **chưa phải tiền tiết kiệm** và chưa tính thời gian kiểm tra, sửa lỗi.
3. Trường hợp **3**: lấy role matrix, log các lần điều chỉnh và quy định phê duyệt; thiết kế tài khoản cá nhân, phân tách quyền tạo/duyệt/sửa, kiểm thử audit log. Trường hợp **4**: kiểm tra ID nguồn, log yêu cầu–phản hồi và trạng thái trước/sau retry; dùng cơ chế idempotency, phát hiện trùng, quản lý lỗi và đối soát.
4. UAT nên có **nhận hàng nhiều lần**, **người thiếu quyền thử duyệt điều chỉnh tồn**, **gửi lại giao dịch khi timeout**, **chứng từ trùng ID nguồn**, **nhập bù sau sự cố** và **đối soát kho–kế toán**.

## 14. Checklist kết thúc khảo sát

- [ ] Đã chốt quy trình, pháp nhân, đơn vị, địa điểm, vai trò, ứng dụng và kỳ dữ liệu khảo sát.
- [ ] Có sơ đồ AS-IS với chuyển giao giữa phòng ban, đường đi chuẩn và ngoại lệ quan trọng.
- [ ] Ngoại lệ được phân loại: biến thể hợp lệ, sai dữ liệu, sai quy tắc, sự cố tích hợp, khẩn cấp hoặc cần điều tra.
- [ ] Có số lượng/tần suất **kèm quần thể và phương pháp đếm**, hoặc ghi rõ chưa xác minh.
- [ ] Các bước thủ công có lý do tồn tại, khối lượng, thời gian, người thực hiện và kiểm soát liên quan.
- [ ] Các điểm yếu có rủi ro, kiểm soát mong đợi, thiết kế hiện tại, bằng chứng vận hành và owner.
- [ ] Phân biệt quan sát thực tế, cảnh báo nghi vấn, kết luận đã xác minh và giả thuyết nguyên nhân.
- [ ] Có biện pháp tạm cho rủi ro nghiêm trọng trước khi ERP mới sẵn sàng.
- [ ] Chủ quy trình, IT, Finance/kiểm soát và đại diện địa điểm đã xác nhận phần mình sở hữu.
- [ ] Phát hiện ưu tiên đã được liên kết với quyết định TO-BE, fit-gap, yêu cầu, dữ liệu, quyền và kịch bản SIT/UAT.
- [ ] Có danh sách quyết định còn mở, người phê duyệt, hạn giải quyết và tác động đến scope/cutover.

**Điểm cốt lõi:** Khảo sát hiện trạng ERP có giá trị khi chỉ ra được **ngoại lệ nào cần hỗ trợ, thao tác thủ công nào nên cải tiến và rủi ro nào chưa được kiểm soát đầy đủ**. Mỗi kết luận cần bằng chứng, người chịu trách nhiệm và đường truy vết sang thiết kế, dữ liệu, tích hợp, phân quyền, kiểm thử và nghiệm thu hệ thống.
