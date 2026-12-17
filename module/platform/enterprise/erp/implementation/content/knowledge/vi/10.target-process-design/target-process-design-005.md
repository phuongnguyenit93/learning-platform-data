# Xác định kiểm soát phòng ngừa hoặc phát hiện sai sót

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **kiểm soát phòng ngừa** (*preventive control*), **kiểm soát phát hiện** (*detective control*) và hoạt động khắc phục sau khi sai sót được tìm thấy.
2. Xác định rủi ro cụ thể tại từng bước và điểm bàn giao trong quy trình ERP **TO-BE (quy trình đích)**, từ đó lựa chọn thời điểm và loại kiểm soát phù hợp.
3. Thiết kế kiểm soát trên hệ thống, thủ công hoặc kết hợp; mô tả rõ điều kiện kích hoạt, dữ liệu đầu vào, người chịu trách nhiệm, ngoại lệ, bằng chứng và cách theo dõi.
4. Lập **ma trận rủi ro–kiểm soát** (*Risk and Control Matrix – RCM*) có mã định danh để truy vết sang quy trình, yêu cầu fit-gap, phân quyền, cấu hình, tích hợp, chuyển đổi dữ liệu và kiểm thử.
5. Đánh giá **phân tách nhiệm vụ** (*Segregation of Duties – SoD*), ngưỡng phê duyệt, kiểm tra dữ liệu, đối soát và giám sát ngoại lệ mà không tạo quá nhiều bước làm chậm nghiệp vụ.
6. Xây dựng tình huống kiểm thử **SIT/UAT** cho cả giao dịch hợp lệ lẫn hành vi bị cấm, sai sót cần phát hiện và quyền xử lý ngoại lệ.
7. Xác định trách nhiệm vận hành kiểm soát sau go-live, cách lưu bằng chứng và chỉ báo kiểm soát mất hiệu lực.

Bài thuộc chương **Thiết kế quy trình đích** của **ERP_IMPLEMENTATION**. Dự án ERP không chỉ cấu hình các bước giao dịch: còn phải bảo đảm quy trình mua hàng, kho, bán hàng, kế toán và những hệ thống tích hợp hoạt động có kiểm soát, dữ liệu được đối soát, quyền được cấp đúng, các sai sót quan trọng được ngăn hoặc phát hiện đủ sớm trước khi gây hậu quả.

## 1. Kiểm soát là gì trong thiết kế quy trình ERP?

**Kiểm soát** là biện pháp được thiết kế và vận hành để giảm khả năng xảy ra sai sót hoặc giảm khả năng sai sót không được phát hiện, dựa trên một **rủi ro cụ thể**. Rủi ro ở đây có thể liên quan đến số lượng, giá trị, dữ liệu, quyền, giao dịch trùng, trạng thái, gian lận, vận hành hoặc tuân thủ chính sách.

Một kiểm soát tốt không đơn giản là “thêm nút duyệt”; nó phải trả lời được:

- **Rủi ro nào?** Ví dụ hóa đơn cao hơn số hàng đã nhận, phê duyệt sai thẩm quyền hoặc đơn xuất kho bị gửi trùng qua API.
- **Tại bước nào?** Trước khi tạo chứng từ, trước khi ghi sổ, khi bàn giao hoặc sau khi giao dịch hoàn tất.
- **Ngăn hay phát hiện?** Sai sót bị chặn trước khi có tác động, hay được nêu ra qua đối soát/cảnh báo sau khi đã phát sinh?
- **Dựa vào dữ liệu nào?** Đơn hàng, phiếu nhận, hạn mức, quyền, trạng thái đồng bộ hoặc bản đối chiếu.
- **Ai chịu trách nhiệm?** Người thực hiện, người duyệt, người giám sát, chủ dữ liệu, IT và người xử lý ngoại lệ.
- **Bằng chứng nào chứng minh hoạt động?** Quy tắc cấu hình, log từ chối, hồ sơ phê duyệt, báo cáo sai lệch, ticket xử lý và kết quả kiểm thử.

**Nguyên tắc:** kiểm soát phải gắn với rủi ro và kết quả cần bảo vệ, không chỉ gắn với một màn hình ERP. Nếu nghiệp vụ đi qua CRM → ERP → WMS → kế toán thì rủi ro có thể nằm ở ranh giới tích hợp, nơi một kiểm tra trên riêng màn hình ERP không đủ bảo vệ toàn luồng.

## 2. Phân biệt phòng ngừa, phát hiện và khắc phục

| Nhóm hoạt động | Thời điểm và mục đích | Ví dụ trong ERP | Bằng chứng phù hợp |
|---|---|---|---|
| **Phòng ngừa (preventive)** | Trước hoặc ngay lúc sai sót có thể tạo ra tác động; không cho xử lý trái quy tắc hoặc yêu cầu duyệt hợp lệ trước khi tiếp tục. | Trường bắt buộc; ngăn đơn vượt hạn mức chưa duyệt; từ chối người không có quyền; chống tạo chứng từ trùng. | Cấu hình và nhật ký chặn, kết quả thử từ chối, luồng duyệt và định danh người duyệt. |
| **Phát hiện (detective)** | Trong hoặc sau khi xử lý, tìm sai lệch/bất thường đã hoặc có thể xảy ra để điều tra kịp thời. | Đối soát hóa đơn–phiếu nhận; báo cáo đơn lỗi tích hợp; cảnh báo giao dịch bất thường; đối chiếu tồn kho sổ–thực tế. | Báo cáo có kỳ đo, danh sách ngoại lệ, người rà soát, kết quả xử lý và thời gian đóng. |
| **Khắc phục (corrective)** | Sau khi phát hiện, xử lý hậu quả và nguyên nhân để khôi phục trạng thái đúng. | Điều chỉnh chứng từ theo quyền, sửa master data, tái xử lý thông điệp lỗi, phục hồi dữ liệu từ backup. | Yêu cầu sửa, người phê duyệt, chứng từ điều chỉnh, đối soát lại, bài học/phòng tái diễn. |

**Phát hiện không đồng nghĩa với khắc phục.** Một báo cáo hiển thị hóa đơn sai nhưng không có ai đọc, không có hạn xử lý hoặc không theo dõi đến khi đóng thì khả năng phát hiện thực tế rất yếu. Tương tự, một thao tác phê duyệt diễn ra **sau khi tiền đã chuyển** không phải kiểm soát phòng ngừa thanh toán trái phép.

### 2.1. Cùng một rủi ro có thể cần nhiều lớp kiểm soát

Ví dụ rủi ro **thanh toán trùng hóa đơn**:

- *Phòng ngừa:* kiểm tra nhà cung cấp + mã hóa đơn + pháp nhân + các thuộc tính khác theo chính sách; cảnh báo/chặn bản trùng; giới hạn quyền tạo và duyệt thanh toán.
- *Phát hiện:* đối soát danh sách thanh toán ngân hàng với phiếu chi và hóa đơn, báo cáo các giao dịch có dấu hiệu trùng hoặc lệch giá trị.
- *Khắc phục:* phong tỏa giao dịch chưa tất toán nếu còn khả thi, liên hệ thu hồi khoản chi, điều chỉnh sổ có phê duyệt và phân tích nguyên nhân.

Một kiểm soát không bảo đảm loại bỏ mọi rủi ro. Phòng ngừa có thể bị vượt bởi dữ liệu sai hoặc quyền quá rộng; phát hiện cần tần suất đủ nhanh để thiệt hại không tích lũy.

### 2.2. Kiểm soát tự động, thủ công và kết hợp

| Hình thức | Ví dụ | Điểm cần xem xét |
|---|---|---|
| **Tự động trong ERP** | Chặn xác nhận đơn khi thiếu dữ liệu bắt buộc; kiểm tra ngưỡng duyệt. | Quy tắc được hỗ trợ, dữ liệu nguồn đúng, không có lối đi bỏ qua, quyền thay cấu hình được kiểm soát. |
| **Thủ công** | Trưởng kho đếm hàng thực tế và ký biên bản kiểm kê. | Người làm có năng lực, độc lập thích hợp, phương pháp chọn mẫu và bằng chứng có thể kiểm tra lại. |
| **Kết hợp** | ERP tạo báo cáo hóa đơn lệch nhận hàng; kế toán xem, điều tra và ký xác nhận xử lý. | Báo cáo đầy đủ, dữ liệu đáng tin, người nhận đúng, tần suất rõ, có theo dõi ngoại lệ đến khi đóng. |
| **Tại điểm tích hợp** | Connector nhận thông điệp, dùng khóa idempotency để tránh ghi trùng, đưa lỗi vào hàng đợi có giám sát. | Định danh giao dịch, retry, tính nhất quán dữ liệu, log và quyền sở hữu lỗi giữa hai hệ thống. |

**Tự động không mặc nhiên mạnh hơn thủ công.** Tự động hóa dựa vào dữ liệu không đúng hoặc cấu hình chưa được phê duyệt có thể khiến sai sót xảy ra hàng loạt. Ngược lại, kiểm soát thủ công quá nhiều có thể trì hoãn giao dịch và vẫn bỏ sót do quá tải.

## 3. Đi từ mục tiêu kiểm soát đến rủi ro cụ thể

Không bắt đầu bằng câu “cần thêm ba cấp duyệt”, mà bằng **điều gì có thể sai, ảnh hưởng ra sao, ở bước nào và mức độ quan trọng như thế nào**.

Một câu phát biểu rủi ro có cấu trúc:

> Nếu [sự kiện/điểm yếu] xảy ra tại [bước hoặc hệ thống], [đối tượng] có thể [sai sót/hành vi không được phép], dẫn tới [hậu quả nghiệp vụ/kiểm soát].

Ví dụ:

- Nếu **danh mục nhà cung cấp** được tạo không kiểm tra trùng và một người tự tạo rồi tự phê duyệt thanh toán, doanh nghiệp có nguy cơ trả tiền sai đối tượng hoặc trùng.
- Nếu **phiếu giao hàng** không chuyển đầy đủ số lượng thực xuất sang kế toán, hóa đơn có thể ghi nhiều hơn lượng đã giao.
- Nếu **lỗi API** không có chủ theo dõi, giao dịch đã xử lý ở hệ thống đích có thể được gửi lại và tạo bản ghi trùng.
- Nếu **quyền người dùng** không giới hạn theo chi nhánh, nhân viên có thể xem hoặc sửa giao dịch ngoài phạm vi trách nhiệm.

### 3.1. Rà mục tiêu kiểm soát theo chuỗi nghiệp vụ

| Chuỗi ERP | Các mục tiêu nên kiểm tra | Ví dụ rủi ro |
|---|---|---|
| **Procure-to-Pay (P2P)** | Mua đúng thẩm quyền, nhận đúng hàng, hóa đơn hợp lệ, trả đúng đối tượng và không trùng. | Đơn vượt hạn mức; hóa đơn không khớp phiếu nhận; thanh toán hai lần. |
| **Order-to-Cash (O2C)** | Đơn đủ điều kiện, giao hàng đúng, hóa đơn và công nợ chính xác, hạn mức tín dụng được kiểm soát. | Vượt hạn mức chưa duyệt; xuất thiếu nhưng hóa đơn đủ; ghi nhận đơn hai lần. |
| **Inventory / kho** | Số lượng, vị trí, đơn vị tính và trạng thái được cập nhật đúng; điều chỉnh tồn có thẩm quyền. | Tồn âm không hợp lệ; sai kho; điều chỉnh số lượng không có lý do. |
| **Record-to-Report (R2R)** | Hạch toán đúng kỳ, đối chiếu sổ, xử lý chứng từ mở, khóa kỳ và ghi nhận điều chỉnh được phê duyệt. | Ghi giao dịch vào kỳ đã khóa; sai tài khoản; đối soát công nợ không hoàn tất. |
| **Dữ liệu chủ** | Định danh nhất quán, thay đổi có xét duyệt, không trùng và có truy vết. | Hai mã cho cùng một nhà cung cấp; thay tài khoản ngân hàng thiếu kiểm soát. |
| **Tích hợp và bảo mật** | Không mất, sai, trùng giao dịch; quyền tối thiểu; log đủ truy vết và bảo vệ dữ liệu. | Đồng bộ thiếu; retry gây trùng; tài khoản tích hợp có quyền rộng. |

Đối với từng rủi ro, phân loại **ảnh hưởng** và **khả năng** theo thang đã được dự án thống nhất. Không tự gán một “mức rủi ro chuẩn” cho mọi doanh nghiệp. Những vấn đề có điều kiện bắt buộc về bảo mật, quyền hoặc chính sách cần được trình đúng cấp quyết định, kể cả khi tần suất xảy ra thấp.

## 4. Đặt kiểm soát ở đúng điểm của quy trình đích

Trong sơ đồ TO-BE, mỗi kiểm soát cần nằm cạnh **sự kiện tạo rủi ro**, **điều kiện rẽ nhánh** hoặc **điểm bàn giao**.

~~~mermaid
flowchart TD
    A["Người dùng nhập yêu cầu"] --> B{"Dữ liệu bắt buộc hợp lệ?"}
    B -- "Không" --> R["Chặn / hướng dẫn sửa"]
    B -- "Có" --> C{"Có thuộc diện phê duyệt?"}
    C -- "Có" --> D["Chờ đúng người có thẩm quyền"]
    D --> E{"Được duyệt hợp lệ?"}
    E -- "Không" --> R
    E -- "Có" --> F["Ghi nhận / thực thi giao dịch"]
    C -- "Không" --> F
    F --> G["Gửi trạng thái đến hệ thống liên quan"]
    G --> H["Đối soát và cảnh báo ngoại lệ"]
    H --> I{"Có sai lệch?"}
    I -- "Có" --> J["Phân công điều tra và khắc phục"]
    I -- "Không" --> K["Đóng giao dịch / lưu bằng chứng"]
    J --> L["Đối soát lại, đóng ngoại lệ"]
~~~

Trong sơ đồ này:

- B và C–E là **kiểm soát phòng ngừa**.
- H là **kiểm soát phát hiện**, nhưng chỉ hữu hiệu nếu có dữ liệu đầy đủ và người xem kết quả.
- J và L là **hoạt động khắc phục, xác minh và đóng ngoại lệ**.
- G là **điểm tích hợp** cần thêm cơ chế phát hiện lỗi, gửi lại an toàn và tránh trùng.

### 4.1. Xác định người giao, người nhận và trạng thái

Một điểm bàn giao cần có:

- Mã giao dịch ổn định, dữ liệu đầu vào và tiêu chí “đủ để nhận”.
- Trạng thái trước/sau, người hoặc hệ thống chịu trách nhiệm chuyển và tiếp nhận.
- Kiểm soát phòng ngừa **trước khi cho đi tiếp** nếu hậu quả khó đảo ngược.
- Kiểm soát phát hiện **sau chuyển tiếp** nếu có khả năng sai lệch giữa các hệ thống.
- Đường đi khi bị chặn, hết hạn xử lý, người thay thế/ủy quyền hợp lệ và cơ chế báo cấp có thẩm quyền.

Ví dụ, “ERP đã gửi đơn xuất kho” không chứng minh WMS đã ghi đơn thành công. Cần biết ACK kỹ thuật, ACK nghiệp vụ, trạng thái xử lý, số lượng đã ghi và cách đối soát. Mũi tên từ ERP sang WMS trong sơ đồ không thay thế các quy tắc ấy.

## 5. Tiêu chí lựa chọn phòng ngừa hay phát hiện

Không có đáp án chung cho tất cả rủi ro. Có thể dùng các tiêu chí sau để chọn:

| Câu hỏi | Xu hướng thiết kế |
|---|---|
| Sai sót có thể gây thiệt hại khó đảo ngược trước khi phát hiện? | Ưu tiên kiểm soát **phòng ngừa trước khi thực hiện**, có thể kèm phát hiện dự phòng. |
| Quy tắc được định nghĩa rõ, dữ liệu tin cậy và xử lý tự động khả thi? | Cân nhắc **chặn/kiểm tra tự động**, thử cả ca biên và trường hợp bị từ chối. |
| Hành vi bất thường chỉ nhận thấy khi so dữ liệu từ nhiều nguồn hoặc sau một kỳ? | Dùng **đối soát/phát hiện**, xác định tần suất đủ sớm, người duyệt và hành động xử lý. |
| Có nhiều ngoại lệ hợp lệ, cần phán đoán chuyên môn? | Kết hợp quy tắc phân loại, phê duyệt theo rủi ro và **xem xét độc lập**, thay vì cố chặn mọi trường hợp. |
| Ngăn chặn mọi giao dịch có thể làm tê liệt quy trình? | Dùng cơ chế **ngoại lệ có thẩm quyền và lưu vết**, cộng phát hiện để giám sát mức sử dụng ngoại lệ. |
| Kiểm soát phụ thuộc dữ liệu từ hệ thống khác? | Thiết kế kiểm soát tại ranh giới tích hợp, xử lý trễ/lỗi/đối soát và chủ nhiệm xuyên hệ thống. |

**Phòng ngừa và phát hiện có thể bổ trợ nhau.** Với giao dịch có giá trị cao, không nên chỉ dựa vào cảnh báo cuối ngày nếu khoản tiền đã chi thì khó thu hồi; đồng thời không nên chỉ dựa vào một luật chặn mà bỏ kiểm tra các ngoại lệ vượt quyền.

### 5.1. Đánh giá chất lượng thiết kế kiểm soát

Một kiểm soát nên được đánh giá theo sáu chiều:

1. **Phù hợp rủi ro:** giảm đúng rủi ro đã nêu hay chỉ tạo thủ tục?
2. **Thời điểm:** diễn ra trước khi hậu quả phát sinh hay phát hiện đủ sớm?
3. **Độ bao phủ:** áp dụng cho đúng loại giao dịch, kênh, pháp nhân, chi nhánh và luồng ngoại lệ?
4. **Độ tin cậy:** dữ liệu, quyền, cấu hình, hệ thống và người thực hiện có đủ?
5. **Bằng chứng:** có thể chứng minh đã thực thi, cảnh báo, rà soát và xử lý không?
6. **Khả năng vận hành:** công suất người xử lý, chi phí, tính khả dụng và tác động đến lead time?

Để tránh kiểm soát quá mức, nên gắn quy tắc với **mức độ rủi ro**: ngưỡng phê duyệt được duyệt, mức trọng yếu, đối tượng đặc biệt và các trường hợp cần leo thang. Các ngưỡng cụ thể phải do chủ quy trình và cấp có thẩm quyền xác nhận.

## 6. Các nhóm kiểm soát phòng ngừa thường gặp

### 6.1. Kiểm tra dữ liệu đầu vào

Ví dụ:

- Bắt buộc mã nhà cung cấp, mã hàng, đơn vị tính và pháp nhân trước khi ghi chứng từ.
- Kiểm tra loại dữ liệu, khoảng giá trị, ngày hiệu lực và khóa tham chiếu.
- Ngăn lập hóa đơn cho đơn không hợp lệ theo chính sách đã duyệt.
- Cảnh báo hoặc chặn tạo trùng mã đối tượng dựa trên tập thuộc tính đã được xác định.

Cần tránh **false positive** (chặn nhầm giao dịch hợp lệ) và **false negative** (để lọt giao dịch sai). Ví dụ hai hóa đơn khác nhau có thể cùng ngày và cùng giá trị; so duy nhất số tiền để chặn trùng sẽ không đủ chính xác. Thiết kế quy tắc phải dựa vào định danh nghiệp vụ, dữ liệu sẵn có và cách xử lý ngoại lệ.

### 6.2. Phê duyệt theo thẩm quyền

Một quy tắc phê duyệt tốt nêu rõ:

- Loại đối tượng: yêu cầu mua, đơn bán vượt hạn mức, điều chỉnh tồn, thay thông tin ngân hàng.
- **Điều kiện kích hoạt:** theo số tiền, loại giao dịch, phòng ban, mức rủi ro hoặc ngưỡng khác đã phê duyệt.
- **Người được phép phê duyệt:** vai trò/cấp, hiệu lực ủy quyền, điều kiện không được duyệt giao dịch của mình.
- **Tác động trạng thái:** giao dịch bị giữ ở trạng thái nào trước khi duyệt, khi từ chối, hết hạn hoặc bị trả lại.
- **Nhật ký:** người phê duyệt, thời điểm, bản ghi dữ liệu tại thời điểm duyệt, lý do ngoại lệ.
- **Khi thay dữ liệu sau duyệt:** thay đổi trường quan trọng có yêu cầu phê duyệt lại không?

**Ví dụ giả định:** đơn mua trên 100 triệu VND cần trưởng phòng phê duyệt. Quy tắc phải xử lý ranh giới **100 triệu**, **100 triệu + 1 đồng**, tiền tệ khác, đơn được chỉnh giá sau duyệt và người duyệt vắng mặt. Viết “trên 100 triệu” là phép so sánh **lớn hơn**, không mặc định bao gồm bằng 100 triệu. Khi chính sách ghi “từ 100 triệu trở lên” thì phép so sánh khác; đây là một ca biên phải đưa vào kiểm thử.

### 6.3. Phân tách nhiệm vụ (SoD)

Mục tiêu là tránh một cá nhân có thể **khởi tạo, tự phê duyệt và hoàn tất** một giao dịch nhạy cảm mà không có kiểm soát độc lập thích hợp.

| Cặp nhiệm vụ có xung đột tiềm năng | Rủi ro | Phương án kiểm soát |
|---|---|---|
| Tạo/sửa nhà cung cấp và phê duyệt chi tiền | Tạo người nhận tiền không hợp lệ rồi thanh toán | Tách vai trò tạo/sửa và duyệt chi; kiểm soát thay tài khoản ngân hàng. |
| Lập đơn mua và duyệt chính đơn của mình | Mua vượt thẩm quyền hoặc không có nhu cầu | Ngăn tự duyệt khi chính sách yêu cầu; duyệt theo vai trò độc lập. |
| Ghi nhận số tồn và phê duyệt điều chỉnh tồn | Che giấu sai lệch kiểm kê | Người kiểm kê/ghi nhận và người duyệt điều chỉnh được phân vai phù hợp. |
| Sửa giá bán/hạn mức và duyệt ngoại lệ bán hàng | Phê duyệt vượt giới hạn hoặc tạo chiết khấu không hợp lệ | Quyền sửa chính sách hạn chế; có phê duyệt và nhật ký. |
| Tạo bút toán và phê duyệt bút toán điều chỉnh nhạy cảm | Điều chỉnh sai mà không bị phát hiện | Phân quyền theo loại bút toán/mức rủi ro và duyệt độc lập. |

Phân tách nhiệm vụ phải kiểm tra **quyền hiệu lực thực tế**, kể cả vai trò chồng lắp, nhóm quyền, tài khoản tích hợp, ủy quyền và quyền tạm. Với doanh nghiệp nhỏ, không phải lúc nào cũng đủ người để tách tất cả: có thể cần **kiểm soát bù trừ** được phê duyệt, như người độc lập rà báo cáo giao dịch nhạy cảm theo tần suất thích hợp. Kiểm soát bù trừ **không mặc nhiên tương đương** với việc tách quyền; cần đánh giá rủi ro còn lại.

### 6.4. Kiểm tra hạn mức, tồn kho và điều kiện thực hiện

- Đơn bán có được giải phóng khi tổng phơi nhiễm tín dụng vượt hạn mức không?
- Giao hàng có yêu cầu tồn khả dụng, quyền xuất và tình trạng lô/serial phù hợp không?
- Phiếu nhận kho có được nhập quá số đã đặt trong giới hạn dung sai được duyệt không?
- Giao dịch có cần khóa kỳ kế toán, kho, hoặc thời điểm hiệu lực?
- Sau khi chỉnh sửa một trường quan trọng, giao dịch có tự quay lại trạng thái chờ xác nhận đúng quy tắc không?

Cần xác định **điểm chặn thực tế**: lúc tạo nháp, lúc xác nhận, lúc xuất/giao, lúc ghi sổ hay lúc thanh toán. Chặn quá sớm có thể ngăn cả việc chuẩn bị hồ sơ hợp lệ; chặn quá muộn có thể không còn tác dụng.

### 6.5. Kiểm soát trước khi ghi qua tích hợp

Khi dữ liệu được gửi từ CRM, WMS, cổng bán hoặc dịch vụ ngoài:

- Kiểm tra schema, mã định danh nghiệp vụ và quyền của tài khoản dịch vụ.
- Phân biệt “đã nhận thông điệp” với “đã xử lý giao dịch nghiệp vụ”.
- Dùng khóa định danh/idempotency phù hợp để hạn chế tạo giao dịch trùng do gửi lại.
- Từ chối hoặc đưa thông điệp không hợp lệ vào luồng lỗi có kiểm soát.
- Không mặc định một HTTP 200/202 nghĩa là mọi bước nghiệp vụ bên đích đã được ghi nhận thành công.

Khả năng chống trùng phải được chứng minh bằng **thử gửi lại**, kể cả trường hợp lỗi mạng xảy ra **sau khi hệ thống đích ghi giao dịch nhưng trước khi hệ thống nguồn nhận phản hồi**.

## 7. Các nhóm kiểm soát phát hiện thường gặp

### 7.1. Đối soát số lượng và giá trị

Đối soát cần xác định **nguồn A, nguồn B, đơn vị so sánh, kỳ đo, ngưỡng sai lệch, người xử lý và chứng từ đóng chênh lệch**. Các cặp phổ biến:

| Đối soát | Đối tượng và rủi ro phát hiện | Chu kỳ cân nhắc |
|---|---|---|
| Đơn mua – phiếu nhận – hóa đơn | Giá, số lượng hoặc trạng thái hóa đơn không phù hợp đơn/hàng đã nhận | Theo giao dịch, trước thanh toán; báo cáo ngoại lệ định kỳ. |
| Đơn bán – phiếu xuất/giao – hóa đơn | Ghi doanh thu/hóa đơn không phù hợp số đã giao, thiếu liên kết chứng từ | Theo giao dịch và theo kỳ. |
| ERP – WMS | Xuất/nhập tồn hoặc trạng thái lệch giữa hai hệ thống | Theo mức độ rủi ro: gần thời gian thực, theo ca hoặc cuối ngày. |
| Sổ kho – kiểm kê thực tế | Chênh lệch hàng thực tế, định vị kho, đơn vị tính | Kiểm kê định kỳ hoặc theo rủi ro. |
| ERP – ngân hàng | Khoản thanh toán không khớp chứng từ, thanh toán trùng hoặc thiếu | Theo ngày/kỳ thanh toán phù hợp. |
| Sổ chi tiết – sổ tổng hợp | Lệch số dư, giao dịch thiếu hoặc sai tài khoản | Khi đóng kỳ và theo chính sách kế toán. |

**Tần suất là một phần của thiết kế.** Kiểm tra cuối tháng có thể phù hợp một số đối chiếu kế toán, nhưng quá chậm đối với giao dịch tiền hoặc dữ liệu ảnh hưởng trực tiếp đến giao hàng trong ngày.

### 7.2. Báo cáo ngoại lệ và giám sát hàng đợi

Ví dụ danh sách:

- Hóa đơn chưa đối soát hoặc có chênh lệch ngoài mức dung sai.
- Giao dịch đang chờ duyệt quá ngưỡng thời gian được phê duyệt.
- Thông điệp tích hợp lỗi, retry nhiều lần, mất ACK nghiệp vụ.
- Thay đổi nhạy cảm trên danh mục nhà cung cấp hoặc tài khoản ngân hàng.
- Người dùng có xung đột SoD, tài khoản không còn hoạt động nhưng vẫn có quyền.
- Chứng từ điều chỉnh tồn có giá trị lớn hoặc phát sinh ngoài giờ thông thường.

Báo cáo phải có **owner**, **thời điểm phát hành**, **độ đầy đủ dữ liệu**, **quy tắc lọc**, **kênh phân phối được kiểm soát**, **thời hạn xử lý**, **cấp leo thang**, **bằng chứng đóng lỗi**. Chỉ xây dashboard mà không gán người rà soát thì chưa tạo được kiểm soát phát hiện hữu hiệu.

### 7.3. Kiểm tra độc lập và lấy mẫu

Khi tự động hóa chưa bao phủ toàn bộ hoặc rủi ro cao, có thể bố trí kiểm tra theo mẫu bởi người có năng lực và độc lập thích hợp. Mẫu có thể theo rủi ro thay vì ngẫu nhiên thuần túy: chứng từ giá trị lớn, sửa sau duyệt, giao dịch qua đêm hoặc nhiều lần bị trả.

Cần lưu **tổng thể dữ liệu**, **tiêu chí chọn mẫu**, **kích thước mẫu**, **người rà soát**, **bằng chứng**, **sai lệch phát hiện** và **quyết định xử lý**. Không nói “đã kiểm tra đầy đủ” khi chỉ chọn một vài giao dịch.

## 8. Tình huống xuyên suốt: kiểm soát đơn bán, hạn mức và hóa đơn

**Dữ liệu hoàn toàn giả định** cho một doanh nghiệp phân phối:

- Khách hàng **KH-01** có hạn mức tín dụng được phê duyệt **65.000.000 VND**.
- Dư nợ hiện tại và các khoản phơi nhiễm đã tính theo chính sách đánh giá của tình huống là **20.000.000 VND**.
- Bán hàng tạo đơn **SO-018** gồm **100 sản phẩm SP-A**, đơn giá **500.000 VND/sản phẩm**, không xét thuế, chiết khấu hoặc phí.
- Hệ thống kho có **110 sản phẩm** trên sổ theo trạng thái được phép xuất. Sau quyết định ngoại lệ tín dụng hợp lệ, kho thực giao **92 sản phẩm** trong đợt này; **8 sản phẩm chưa giao**.
- Giả sử chính sách doanh nghiệp yêu cầu **chỉ lập hóa đơn cho phần đã giao được xác nhận**, không cho xuất hóa đơn trước giao.
- Một nhân viên vô tình tạo yêu cầu hóa đơn **100 sản phẩm** dù giao thực tế chỉ 92.

### 8.1. Các rủi ro và phép tính

Giá trị đơn bán:

\[
100\times500.000=50.000.000\ \text{VND}
\]

Giá trị phơi nhiễm khi xét đơn mới theo **công thức đã định nghĩa trong tình huống**:

\[
20.000.000+50.000.000=70.000.000\ \text{VND}
\]

Chênh lệch so với hạn mức:

\[
70.000.000-65.000.000=5.000.000\ \text{VND}
\]

=> **Rủi ro R-O2C-01:** đơn vượt hạn mức **5 triệu VND** nếu được xác nhận không qua quyết định ngoại lệ.

Sau khi người có thẩm quyền duyệt ngoại lệ và kho giao **92 sản phẩm**:

\[
V_{\text{đã giao}}=92\times500.000=46.000.000\ \text{VND}
\]

\[
\Delta Q=100-92=8\ \text{sản phẩm}
\]

\[
\Delta V=8\times500.000=4.000.000\ \text{VND}
\]

=> **Rủi ro R-O2C-02:** nếu phát hành hóa đơn 100 thay vì 92, giá trị hóa đơn vượt giá trị phần đã giao **4 triệu VND** theo chính sách giả định. Giá trị trên là **giá trị thương mại trước thuế/phí** của ví dụ, không tự động là bút toán được hạch toán trong mọi thiết lập ERP.

### 8.2. Thiết kế kiểm soát phòng ngừa

**C-P01 — Chặn xác nhận đơn vượt hạn mức nếu chưa duyệt ngoại lệ.**

- Điểm kích hoạt: khi người dùng yêu cầu xác nhận/giải phóng đơn SO-018.
- Dữ liệu cần: khách hàng, hạn mức còn hiệu lực, phơi nhiễm tính theo chính sách và giá trị đơn.
- Điều kiện: khi giá trị sau khi tính vượt 65.000.000, đơn chuyển trạng thái **chờ duyệt ngoại lệ**, chưa được giải phóng.
- Người có quyền: chức danh được doanh nghiệp chỉ định; người bán không tự duyệt nếu chính sách SoD cấm.
- Bằng chứng: trạng thái chặn, số tiền vượt, người duyệt, lý do, thời điểm và bản ghi của đơn tại thời điểm được duyệt.
- Ca biên: bằng hạn mức, vượt 1 đồng, dữ liệu công nợ chưa đồng bộ, người duyệt vắng mặt, đơn sửa tăng giá sau duyệt.

**C-P02 — Chỉ cho lập hóa đơn trên số giao được xác nhận.**

- Điểm kích hoạt: khi tạo/xác nhận hóa đơn từ SO-018.
- Dữ liệu cần: số đã xuất/giao **92**, số đã lập hóa đơn trước đó, trả hàng/điều chỉnh nếu có, đơn giá và tham chiếu chứng từ.
- Điều kiện: hóa đơn yêu cầu 100 sản phẩm **không được ghi nhận như giao dịch hợp lệ** theo chính sách; phải có thông báo rõ số còn có thể lập.
- Bằng chứng: phép kiểm tra hạn chế số lượng, thông báo từ chối, liên kết đơn bán–phiếu giao–hóa đơn.
- Ngoại lệ hợp lệ: nếu chính sách có tiền thu trước hoặc hóa đơn trước giao, đây là **một quy trình riêng** cần thỏa thuận, không âm thầm vượt điều kiện C-P02.

**C-P03 — Phân quyền và phân tách nhiệm vụ.**

- Nhân viên bán hàng lập đơn; người duyệt tín dụng có vai trò đúng và không tự duyệt giao dịch của mình nếu không được phép.
- Kho xác nhận **số thực giao**; không được tự chỉnh hạn mức để vượt chặn.
- Kế toán lập hóa đơn theo chứng từ giao, còn việc sửa/ghi giảm sau phát hành tuân theo quyền và quy trình riêng.
- Người quản trị thay cấu hình hạn mức/quyền phải có thẩm quyền, nhật ký thay đổi và quy trình phê duyệt.

### 8.3. Thiết kế kiểm soát phát hiện

**C-D01 — Đối soát số lượng đơn–giao–hóa đơn.**

- Báo cáo theo giao dịch nêu số đặt, số đã giao, số đã lập hóa đơn và **số còn được phép lập** theo quy tắc đã phê duyệt.
- Nếu có hóa đơn 100 trong khi chỉ giao 92, xuất ngoại lệ **8 sản phẩm**, giá trị thương mại tham chiếu **4 triệu VND**.
- Kế toán phải nhận thông báo/kỳ rà soát và xử lý trước mốc đóng theo chính sách; người xử lý ghi lại nguyên nhân, chứng từ điều chỉnh và đối soát lần cuối.

**C-D02 — Giám sát ngoại lệ hạn mức.**

- Báo cáo tất cả đơn được giải phóng nhờ duyệt vượt hạn mức, người duyệt, mức vượt, lý do và thời điểm.
- Bộ phận quản trị tín dụng/kiểm soát nội bộ theo phân công rà các ngoại lệ bất thường, kể cả trường hợp đơn được chỉnh sau duyệt.

**C-D03 — Đối soát ERP–WMS nếu kho vận hành ở hệ thống ngoài.**

- Theo dõi số lượng thực xuất, số lượng ERP nhận, mã đơn/chuyến giao, trạng thái và lần retry.
- Lỗi chậm/mất/trùng phải vào hàng đợi có chủ xử lý; chỉ đánh dấu đã giao khi sự kiện nghiệp vụ được xác nhận hợp lệ theo thiết kế.

Các kiểm soát phát hiện này **không thay thế** C-P01/C-P02 ở những điểm mà hậu quả phải được chặn trước.

### 8.4. Ma trận kiểm soát của tình huống

| Mã | Rủi ro | Kiểm soát | Loại | Thời điểm | Chủ thực hiện/xác nhận |
|---|---|---|---|---|---|
| C-P01 | R-O2C-01 vượt hạn mức | Chặn và duyệt ngoại lệ tín dụng | Phòng ngừa | Trước xác nhận/giải phóng đơn | Chủ quy trình bán hàng/tín dụng |
| C-D02 | Duyệt vượt mức bất thường | Báo cáo ngoại lệ hạn mức | Phát hiện | Theo chu kỳ và độ rủi ro đã phê duyệt | Chủ kiểm soát tín dụng |
| C-P02 | R-O2C-02 lập hóa đơn quá số giao | So khớp số giao và số đã lập hóa đơn | Phòng ngừa | Trước xác nhận hóa đơn | Kế toán/IT cấu hình |
| C-D01 | Sai lệch số lượng hoặc giá trị | Đối soát đơn–giao–hóa đơn | Phát hiện | Theo giao dịch/kỳ kiểm tra | Kế toán và chủ nghiệp vụ |
| C-P03 | Lạm quyền / tự duyệt | Ma trận vai trò và quy tắc SoD | Phòng ngừa | Khi cấp quyền và lúc giao dịch | Chủ quy trình + IT/bảo mật |
| C-D03 | Lệch giao dịch ERP–WMS | Đối chiếu trạng thái và hàng đợi lỗi | Phát hiện | Gần thời gian thực hoặc theo ca phù hợp | Chủ tích hợp + kho |

Bảng là ví dụ cấu trúc. Khi triển khai thực, nên có thêm **yêu cầu ID, phiên bản chính sách, ngưỡng, logic, dữ liệu nguồn, nơi lưu cấu hình, điều kiện ngoại lệ, người duyệt, kỳ kiểm tra, bằng chứng, test ID và trạng thái nghiệm thu**.

## 9. Lập ma trận rủi ro–kiểm soát (RCM)

Mỗi kiểm soát phải có mã duy nhất, không chỉ xuất hiện như một chú thích trong sơ đồ.

| Trường trong RCM | Nội dung cần ghi |
|---|---|
| **Risk ID / Control ID** | Mã rủi ro và mã kiểm soát không trùng; quy trình và bước TO-BE liên quan. |
| **Mục tiêu kiểm soát** | Kết quả cần bảo vệ: đúng người, đúng số lượng, đúng hạn mức, không trùng, đối soát được. |
| **Rủi ro và mức độ** | Điều gì sai, hậu quả và mức ưu tiên theo tiêu chí doanh nghiệp thống nhất. |
| **Loại** | Phòng ngừa / phát hiện; thủ công / tự động / kết hợp. |
| **Điểm thực hiện** | Sự kiện kích hoạt, vị trí workflow, hệ thống nguồn/đích và thời điểm so với giao dịch. |
| **Quy tắc cụ thể** | Các trường, dữ liệu, so sánh, ngưỡng, dung sai, xử lý khi thiếu thông tin. |
| **Quyền và trách nhiệm** | Chủ quy trình, người thiết kế/duyệt, người vận hành, người rà soát và người khắc phục. |
| **Tần suất** | Mỗi giao dịch, theo ca, hằng ngày hoặc chu kỳ khác; phân biệt thời điểm chạy và thời hạn xử lý. |
| **Ngoại lệ và leo thang** | Trạng thái bị chặn/lỗi, người được duyệt, giới hạn vượt, lý do và hạn đóng. |
| **Bằng chứng** | Log, mã chứng từ, báo cáo, biên bản, ticket, dấu thời gian và nơi lưu. |
| **Phụ thuộc** | Dữ liệu chủ, API, cấu hình, quyền, lịch chạy, môi trường và hệ thống bên ngoài. |
| **Thử nghiệm** | Kịch bản SIT/UAT, ca hợp lệ/không hợp lệ, kết quả mong đợi, bằng chứng và người ký. |
| **Vòng đời** | Trạng thái thiết kế, fit-gap, cấu hình, thử, go-live, vận hành, kiểm tra lại sau thay đổi. |

### 9.1. Đừng ghi mô tả kiểm soát quá chung

**Chưa đủ:** “Kế toán kiểm tra hóa đơn trước thanh toán.”

**Tốt hơn:** “Mỗi ngày làm việc, trước lượt đề xuất thanh toán, kế toán phải trả được chỉ định xem danh sách hóa đơn chưa khớp đơn mua–phiếu nhận theo pháp nhân và kỳ; với mỗi sai lệch vượt ngưỡng được chủ quy trình phê duyệt, tạm giữ hồ sơ thanh toán, gán mã lý do và người xử lý; chỉ giải phóng sau khi có chứng từ/bằng chứng và phê duyệt hợp lệ; báo cáo và dấu vết rà soát được lưu theo quy định.”

Mô tả thứ hai vẫn phải được xác nhận về **ngưỡng, thời gian và phân quyền thật**, nhưng ít nhất đã nêu đối tượng, hoạt động, thời điểm, người xử lý, điều kiện chặn và bằng chứng.

### 9.2. Truy vết từ RCM sang thiết kế và kiểm thử

~~~text
Risk: R-O2C-02
   |
   +--> TO-BE step: Tạo hóa đơn sau xác nhận giao hàng
   +--> Business requirement: BR-O2C-14
   +--> Preventive control: C-P02
   |      +--> Configuration / fit-gap decision
   |      +--> Role and permission matrix
   |      +--> Test: SIT-C-P02-01, UAT-C-P02-01
   |
   +--> Detective control: C-D01
   |      +--> Reconciliation report / owner / frequency
   |      +--> Test: SIT-C-D01-01, UAT-C-D01-01
   |
   +--> Migration / cutover:
          Open sales orders and deliveries
          Reconciliation before and after go-live
~~~

Cấu trúc này giúp theo dõi một yêu cầu khi chuyển từ khảo sát hiện trạng sang quy trình TO-BE, fit-gap, cấu hình, phân quyền, dữ liệu, tích hợp và nghiệm thu. Khi quy tắc thay đổi, cần biết **test nào phải chạy lại**.

## 10. Thiết kế ngoại lệ để không tạo lối tắt không kiểm soát

Một số giao dịch hợp lệ cần vượt quy tắc thông thường, ví dụ đơn hàng khẩn vượt hạn mức được cấp thẩm quyền đặc biệt phê duyệt. Thiết kế ngoại lệ phải nêu:

1. **Điều kiện được xin ngoại lệ:** loại nghiệp vụ, giới hạn, lý do hợp lệ.
2. **Ai yêu cầu và ai duyệt:** áp dụng SoD và ủy quyền khi vắng mặt.
3. **Được vượt phần nào:** ngưỡng, số lượng, thời hạn, đối tượng hoặc giao dịch cụ thể.
4. **Kiểm tra bổ sung:** chứng từ, đánh giá rủi ro, thông báo cho bộ phận liên quan.
5. **Hiệu lực:** một lần, đến ngày cụ thể hay trong giới hạn đã phê duyệt; không cấp quyền rộng vô thời hạn.
6. **Nhật ký:** người yêu cầu, người duyệt, lý do, giá trị trước/sau và trạng thái.
7. **Giám sát:** báo cáo tần suất ngoại lệ và kiểm tra các trường hợp vượt chính sách.

Nếu ERP không hỗ trợ chính xác cách tạo ngoại lệ theo chuẩn, phải ghi **fit-gap** và đánh giá cấu hình được hỗ trợ, đổi quy trình hoặc mở rộng. Không cấp vai trò administrator cho người dùng để “tạm bỏ chặn” mà không có kiểm soát và quyền được duyệt.

## 11. Dữ liệu, tích hợp và kiểm soát trong giai đoạn chuyển đổi

### 11.1. Chuyển dữ liệu không chỉ là nhập số dòng

Dữ liệu chuyển sang ERP mới có thể chứa lỗi đã tích lũy: mã nhà cung cấp trùng, tồn kho sai đơn vị tính, hóa đơn chưa đối chiếu hoặc đơn hàng có trạng thái không nhất quán. Vì vậy:

- **Phòng ngừa:** quy tắc làm sạch và kiểm tra dữ liệu trước nhập; xác minh khóa định danh, đơn vị tính, loại giao dịch, người duyệt dữ liệu nguồn.
- **Phát hiện:** đối soát số lượng bản ghi, tổng giá trị, số dư, trạng thái chứng từ mở, kho và đơn vị tổ chức sau mỗi lần chuyển.
- **Khắc phục:** phân loại sai lệch, xử lý tại nguồn hoặc mapping, chuyển lại theo cách tránh trùng, giữ bằng chứng người duyệt.
- **Phê duyệt:** chủ dữ liệu và chủ quy trình xác nhận bộ dữ liệu trong phạm vi trước khi quyết định chuyển đổi.

**Ví dụ:** import 1.000 dòng nhưng 20 dòng bị ánh xạ sai đơn vị tính vẫn có thể cho tổng số dòng “đạt 100%”. Chỉ tiêu đối soát phải bảo vệ **ý nghĩa dữ liệu** chứ không chỉ đếm bản ghi.

### 11.2. Tích hợp có hai điểm cần kiểm soát

- **Trước khi gửi/ghi:** kiểm tra dữ liệu, quyền, tính hợp lệ, định danh chống trùng, điều kiện nghiệp vụ.
- **Sau khi gửi/ghi:** đối soát số giao dịch, trạng thái, lượng và giá trị; theo dõi retry, hàng đợi chết (*dead-letter queue*) hoặc lỗi tương đương, cảnh báo khi vượt hạn.

Mỗi lỗi phải có **owner xuyên ranh giới**. Nếu ERP báo gửi thành công nhưng hệ thống kho chưa ghi nhận, đội kỹ thuật và người nghiệp vụ cần thống nhất thế nào là kết quả thực tế và ai xử lý.

### 11.3. Cutover và trạng thái mở

Trong cutover:

- Chốt thời điểm và phạm vi nhập dữ liệu; quy định hệ thống nào là nguồn chính thức.
- Đối soát đơn mở, phiếu nhận chưa hóa đơn, hàng đang đi đường, công nợ và số dư liên quan.
- Hạn chế quyền cập nhật trên hệ thống cũ ở thời điểm đã chốt theo kế hoạch.
- Giám sát giao dịch đồng bộ trùng/lỗi trong thời gian song song hoặc chuyển tiếp.
- Xác nhận quyền, cấu hình kiểm soát và công cụ giám sát hoạt động trên **môi trường production**, không chỉ môi trường UAT.
- Có điều kiện **go/no-go** và người được phép quyết định nếu kiểm soát trọng yếu chưa đạt.

Không coi “đã bật chức năng trên môi trường test” là bằng chứng kiểm soát sẽ hoạt động trong production khi vai trò, dữ liệu, job, endpoint hoặc tham số có thể khác.

## 12. Kiểm thử kiểm soát phòng ngừa và phát hiện

Một kiểm soát chỉ được coi là **thiết kế có thể kiểm chứng** khi viết được test với đầu vào và kết quả rõ.

### 12.1. Các loại ca cần thử

| Loại ca | Kiểm soát phòng ngừa cần chứng minh | Kiểm soát phát hiện cần chứng minh |
|---|---|---|
| **Đúng quy tắc** | Giao dịch hợp lệ đi tiếp, không bị chặn nhầm. | Không phát sinh cảnh báo sai. |
| **Sai quy tắc** | Giao dịch bị từ chối/giữ đúng thời điểm, thông báo dễ hiểu. | Giao dịch sai đi qua đường thử có kiểm soát được ghi trong danh sách ngoại lệ. |
| **Biên ngưỡng** | Bằng, thấp hơn, cao hơn ngưỡng; đổi tiền tệ/đơn vị tính nếu liên quan. | Báo cáo phân loại đúng các trường hợp sát ngưỡng. |
| **Sai quyền/SoD** | Người không được phép hoặc tự duyệt không thể hoàn tất thao tác. | Thay đổi quyền nhạy cảm, ngoại lệ ủy quyền được phát hiện/rà soát. |
| **Dữ liệu thiếu/sai** | Kiểm tra khóa, trường, tham chiếu và trạng thái chặn đúng. | Báo cáo dữ liệu lỗi và các giao dịch chưa đồng bộ không bị bỏ qua. |
| **Lỗi tích hợp** | Không tạo bản ghi trùng, có cơ chế xử lý lại an toàn. | Lỗi/hàng đợi được cảnh báo, giao đến chủ xử lý và đối soát sau khắc phục. |
| **Thay đổi sau duyệt** | Trường quan trọng bị sửa làm vô hiệu duyệt cũ nếu chính sách yêu cầu. | Nhật ký và báo cáo sửa sau duyệt đủ truy vết. |
| **Hủy/hoàn/trả** | Không cho điều chỉnh trái thẩm quyền hoặc làm sai số lượng. | Đối soát được giao dịch gốc và chứng từ đảo/điều chỉnh. |

### 12.2. Ví dụ SIT/UAT cụ thể cho tình huống SO-018

| Test ID | Dữ liệu/động tác | Kết quả mong đợi | Người xác nhận |
|---|---|---|---|
| **UAT-C-P01-01** | KH-01 dư nợ 20 triệu, đơn 50 triệu, hạn mức 65 triệu; nhân viên bán hàng xác nhận. | Đơn bị giữ, thể hiện mức vượt 5 triệu; không thể giải phóng khi chưa duyệt. | Chủ quy trình bán/tín dụng. |
| **UAT-C-P01-02** | Người có đúng quyền duyệt ngoại lệ 5 triệu kèm lý do. | Đơn tiếp tục theo đúng phạm vi duyệt; có nhật ký. | Chủ quy trình tín dụng. |
| **UAT-C-P03-01** | Nhân viên bán tự thử duyệt, người kho thử đổi hạn mức. | Bị từ chối theo SoD/ma trận quyền; không có đường vòng không được phép. | Chủ quy trình + IT/bảo mật. |
| **UAT-C-P02-01** | Kho xác nhận giao 92; kế toán thử lập hóa đơn 100. | Không cho xác nhận hóa đơn 100 theo chính sách; cho phép xử lý 92 với dữ liệu hợp lệ. | Kế toán + kho. |
| **SIT-C-D01-01** | Trong môi trường thử được phép, đưa một bản ghi hóa đơn–giao lệch vào nguồn báo cáo đối soát. | Ngoại lệ 8 sản phẩm/4 triệu xuất hiện đúng phạm vi và người nhận. | IT/tích hợp + kế toán. |
| **SIT-C-D03-01** | Mô phỏng WMS trả lỗi sau khi đã ghi nhận một giao dịch rồi nguồn gửi lại. | Không có giao dịch trùng; có log/đối soát và chủ xử lý nếu trạng thái chưa rõ. | Chủ tích hợp + kho. |

Để kiểm tra phát hiện, đôi khi phải **tạo dữ liệu lỗi có kiểm soát trong môi trường test**, bởi kiểm soát phòng ngừa sẽ không cho dữ liệu sai xuất hiện theo đường bình thường. Tuyệt đối không chủ động tạo bút toán sai hoặc chuyển tiền thật trong production chỉ để chứng minh báo cáo phát hiện hoạt động.

### 12.3. Bằng chứng cần ghi

Mỗi test nên có:

- ID kiểm soát và yêu cầu, phiên bản ERP, cấu hình, quyền và dữ liệu đầu vào.
- Người thực hiện, thời gian, môi trường, các bước được chạy.
- Kết quả kỳ vọng và kết quả thực tế, mã chứng từ/log hoặc ảnh bằng chứng không lộ bí mật.
- Trạng thái pass/fail/blocked, lỗi và tác động, người xử lý, phiên bản sửa.
- Người có quyền ký SIT/UAT và ngày kết luận; kịch bản cần chạy hồi quy sau thay đổi.

**SIT (kiểm thử tích hợp hệ thống)** chú trọng dữ liệu và trạng thái qua các thành phần; **UAT (kiểm thử chấp nhận người dùng)** xác minh quy tắc, quyền và kết quả nghiệp vụ. Không mặc định pass một test đơn lẻ đồng nghĩa tất cả kiểm soát của quy trình đã được nghiệm thu.

## 13. Kiểm soát sau go-live: người vận hành và vòng phản hồi

Dù thiết kế phù hợp, kiểm soát vẫn có thể yếu đi khi:

- Nhân sự đổi vai trò nhưng quyền cũ không được thu hồi.
- Quy tắc ngưỡng hoặc workflow thay đổi mà không đánh giá tác động.
- Báo cáo ngoại lệ không còn được xem vì người phụ trách nghỉ việc.
- Kết nối API đổi phiên bản, phát sinh thông điệp lỗi không ai giám sát.
- Dữ liệu chủ chuyển sang cách quản trị mới, gây nhiều trường thiếu hoặc mã trùng.
- Nâng cấp ERP làm thay đổi hành vi chuẩn, mẫu báo cáo hoặc điểm tích hợp.

Vì vậy, mỗi kiểm soát cần người **sở hữu nghiệp vụ**, người **vận hành thực tế**, lịch rà soát, nơi lưu chứng cứ và quy trình xử lý thay đổi.

### 13.1. Một số chỉ báo phù hợp

| Chỉ báo | Ý nghĩa | Hành động khi bất thường |
|---|---|---|
| Tỷ lệ giao dịch bị chặn do dữ liệu thiếu | Theo dõi chất lượng đầu vào và mức cản trở của kiểm soát phòng ngừa. | Phân loại lý do; cải tiến nguồn dữ liệu, hướng dẫn người dùng, không tự tắt luật. |
| Số ngoại lệ vượt hạn mức được duyệt | Giám sát tần suất và mức trọng yếu của việc vượt quy tắc. | Rà chủ duyệt, lý do, hiệu lực và điểm bất thường. |
| Hóa đơn lệch chứng từ giao/nhận | Kiểm tra độ đầy đủ và chính xác của đối soát. | Phân công xử lý, xét tác động và đối soát sau sửa. |
| Tuổi tồn đọng lỗi tích hợp | Đánh giá tốc độ phát hiện và giải quyết lỗi đồng bộ. | Leo thang, sửa connector, xử lý retry/trùng có kiểm soát. |
| Số xung đột SoD còn hiệu lực | Cho thấy phân quyền có rủi ro hoặc cơ chế bù trừ đang cần. | Đánh giá, thu hồi quyền, phê duyệt ngoại lệ và kiểm tra bù trừ. |
| Tỷ lệ báo cáo phát hiện được rà đúng hạn | Đo kiểm soát có thực sự được vận hành hay chỉ tạo dashboard. | Chỉ định người thay, tự động hóa nhắc, cập nhật công suất. |
| Tỷ lệ ngoại lệ đã đóng và kiểm tra lại | Đo khắc phục có hoàn tất hay không. | Yêu cầu bằng chứng đóng, theo dõi nguyên nhân lặp. |

Không dùng **số lỗi bị chặn tăng** để kết luận chắc rằng hệ thống tệ hơn: có thể nhờ kiểm soát mới mà sai sót trước đây bị bỏ qua đã được nhìn thấy. Phân tích cùng khối lượng giao dịch, loại lỗi, thời kỳ và mức rủi ro.

### 13.2. Quản trị thay đổi

Khi thay ngưỡng, thêm kho/chi nhánh, đổi vai trò, nâng cấp ứng dụng hoặc tích hợp mới, cần:

1. Xác định RCM, yêu cầu, báo cáo và test bị ảnh hưởng.
2. Có người có thẩm quyền duyệt thay đổi quy tắc nghiệp vụ.
3. Thử ca đúng/sai/biên, SoD và tích hợp liên quan trước khi triển khai.
4. Lưu phiên bản cấu hình, thông tin triển khai và phương án khôi phục nếu thất bại.
5. Rà kết quả hoạt động sau thay đổi; cập nhật tài liệu TO-BE và hướng dẫn vận hành.

Một kiểm soát không được xem là “đã triển khai vĩnh viễn” chỉ vì có dấu kiểm trong biên bản go-live.

## 14. Các sai lầm thường gặp khi thiết kế kiểm soát

**Sai lầm 1: Dùng một cấp duyệt cho mọi rủi ro.**  
Phê duyệt không kiểm tra đúng dữ liệu hay không đúng thẩm quyền có thể chỉ tăng thời gian chờ. Cần căn cứ mức rủi ro và kết quả cần bảo vệ.

**Sai lầm 2: Có báo cáo nhưng không có người xử lý.**  
Một dashboard phát hiện không hiệu quả nếu không rõ ai rà, lúc nào, hạn đóng và bằng chứng xử lý.

**Sai lầm 3: Chỉ kiểm tra dữ liệu ở giao diện nhập.**  
Dữ liệu có thể đi vào từ API, import hoặc thay đổi sau duyệt. Cần kiểm tra các đường nhập và điểm ghi nghiệp vụ quan trọng.

**Sai lầm 4: Dùng quyền admin để tránh vướng khi UAT.**  
Việc này che lỗi phân quyền và SoD. Phải kiểm thử bằng role đại diện, cả hành vi được phép và bị cấm.

**Sai lầm 5: Kiểm soát không xét trạng thái bất đồng bộ.**  
Thông điệp đã gửi không đồng nghĩa hệ thống đích đã ghi đúng; cần định danh, đối soát, retry và giám sát.

**Sai lầm 6: Dùng kiểm soát phát hiện quá muộn cho giao dịch khó đảo ngược.**  
Nếu tiền đã chi hoặc hàng đã xuất khỏi kho, phát hiện cuối tháng có thể không đủ bảo vệ. Ưu tiên chặn trước theo mức rủi ro.

**Sai lầm 7: Phòng ngừa tuyệt đối, không có ngoại lệ hợp lệ.**  
Nghiệp vụ có thể cần phê duyệt ngoại lệ; phải có đường đi được ủy quyền và lưu vết, không phải tắt quy tắc.

**Sai lầm 8: Đếm đủ dòng dữ liệu mà không đối soát giá trị/trạng thái.**  
Di chuyển dữ liệu đúng số bản ghi vẫn có thể sai đơn vị tính, số dư hoặc liên kết chứng từ.

**Sai lầm 9: Không ghi baseline yêu cầu và cấu hình.**  
Khi thay phiên bản, quyền hoặc tham số, không biết cần chạy lại kiểm soát nào. Cần RCM và truy vết kiểm thử.

## 15. Bài tập thực hành: lựa chọn kiểm soát thích hợp

### Đề bài

Doanh nghiệp giả lập có quy trình mua hàng → nhận kho → thanh toán với dữ kiện:

- Nhà cung cấp **NCC-01**, mặt hàng **SP-B**.
- Đơn mua **40 chiếc**, đơn giá **250.000 VND/chiếc**, không xét thuế, chiết khấu hoặc chi phí khác.
- Kho thực nhận **37 chiếc**, còn **3 chiếc chưa nhận**.
- Hóa đơn nhà cung cấp ghi **40 chiếc**.
- Một nhân viên hiện vừa có quyền **sửa tài khoản ngân hàng của nhà cung cấp**, vừa có quyền **duyệt thanh toán** cho nhà cung cấp đó.
- Chính sách giả định yêu cầu chỉ thanh toán phần được chứng minh hợp lệ, không thanh toán phần chênh lệch chưa được phê duyệt. Kế toán phải đối soát hóa đơn với đơn mua và hàng thực nhận.

**Yêu cầu:**

1. Tính giá trị đơn mua, giá trị theo số hàng đã nhận và giá trị của chênh lệch.
2. Xác định ít nhất **hai rủi ro riêng biệt**.
3. Đề xuất **hai kiểm soát phòng ngừa** và **hai kiểm soát phát hiện**, ghi điểm thực hiện và người chịu trách nhiệm.
4. Nêu một trường hợp **kiểm thử phủ định** cho mỗi kiểm soát phòng ngừa.
5. Nếu doanh nghiệp nhỏ chưa thể tách hai quyền của cùng nhân viên ngay, đề xuất một **kiểm soát bù trừ** và giới hạn của nó.

### Tự đối chiếu

Các phép tính:

\[
V_{\text{đơn mua}}=40\times250.000=10.000.000\ \text{VND}
\]

\[
V_{\text{đã nhận}}=37\times250.000=9.250.000\ \text{VND}
\]

\[
\Delta Q=40-37=3\ \text{chiếc};\qquad
\Delta V=3\times250.000=750.000\ \text{VND}
\]

Các kết quả là **giá trị thương mại tham chiếu** theo dữ kiện đơn giản của bài; số phải trả thực tế chỉ được xác định sau khi áp dụng quy tắc chứng từ và chính sách kế toán được phê duyệt.

**Rủi ro A:** thanh toán cho 3 chiếc chưa nhận, chênh **750.000 VND**, nếu hóa đơn 40 được xử lý như đã nhận đủ.

**Rủi ro B:** nhân viên sửa tài khoản ngân hàng nhà cung cấp rồi tự duyệt thanh toán vào tài khoản không hợp lệ do **xung đột SoD**.

| ID minh họa | Kiểm soát | Loại | Điểm kiểm soát / chủ trách nhiệm |
|---|---|---|---|
| **P-01** | Chỉ đưa hóa đơn vào luồng thanh toán khi so khớp đơn mua–phiếu nhận–hóa đơn theo chính sách; giữ phần chênh chưa được phê duyệt. | Phòng ngừa | Trước đề xuất/duyệt chi; kế toán phải trả và chủ quy trình. |
| **P-02** | Không cho cùng người thay tài khoản ngân hàng và duyệt chi theo quy tắc SoD; thay đổi thông tin nhạy cảm phải có duyệt hợp lệ. | Phòng ngừa | Khi cấp quyền, sửa dữ liệu chủ và duyệt thanh toán; chủ dữ liệu + IT/bảo mật. |
| **D-01** | Báo cáo hóa đơn chưa khớp phiếu nhận/đơn mua và tuổi tồn đọng. | Phát hiện | Theo lịch kiểm tra phù hợp trước kỳ chi; kế toán phải trả rà và xử lý. |
| **D-02** | Báo cáo thay đổi tài khoản ngân hàng và các khoản chi sau thay đổi, người độc lập rà. | Phát hiện | Tại kỳ rà soát đủ sớm theo rủi ro; người kiểm soát được chỉ định. |

Kiểm thử phủ định:

- **P-01:** đưa hóa đơn **40** trong khi phiếu nhận chỉ **37**; kiểm tra phần chênh không được chuyển sang thanh toán trái chính sách, có trạng thái và lý do rõ.
- **P-02:** đăng nhập bằng cùng nhân viên đã sửa tài khoản NCC-01 rồi thử duyệt thanh toán cho NCC-01; hệ thống phải từ chối theo ma trận quyền/luật SoD được duyệt hoặc cơ chế tương đương đã xác định.

Khi chưa thể phân tách nhân sự, có thể quy định **một người độc lập** rà và phê duyệt mọi thay đổi tài khoản ngân hàng trước khi có hiệu lực, đồng thời rà các khoản chi liên quan theo báo cáo không thể tự sửa bởi người đang thực hiện giao dịch. Cần giới hạn thời gian áp dụng, ghi nhận rủi ro còn lại và người chấp thuận. Biện pháp bù trừ **không mặc nhiên loại bỏ hết rủi ro** nếu người rà không độc lập, dữ liệu báo cáo không đầy đủ hoặc tần suất quá chậm.

## 16. Checklist phê duyệt kiểm soát trong thiết kế TO-BE

Trước khi chốt quy trình đích với chủ quy trình và IT:

1. **Rủi ro cụ thể:** có mô tả sự kiện sai, hậu quả và vị trí phát sinh trong quy trình chưa?
2. **Mục tiêu:** kiểm soát bảo vệ đúng số lượng, giá trị, quyền, trạng thái, dữ liệu hay nghĩa vụ đã xác định chưa?
3. **Loại kiểm soát:** phòng ngừa hay phát hiện, thủ công hay tự động; thời điểm có đủ sớm không?
4. **Quy tắc:** các trường dữ liệu, ngưỡng, phép so sánh, ca biên và điều kiện ngoại lệ đã rõ chưa?
5. **Người chịu trách nhiệm:** chủ nghiệp vụ, người thực hiện, người phê duyệt, người giám sát và người khắc phục đã được chỉ định chưa?
6. **Phân quyền:** có SoD, quyền tối thiểu, cấp quyền tạm, kiểm soát tài khoản dịch vụ và đường đi khi người duyệt vắng không?
7. **Dữ liệu:** nguồn nào được tin cậy, dữ liệu chuyển đổi và trường hợp thiếu/sai được xử lý thế nào?
8. **Tích hợp:** lỗi mạng, giao dịch trùng, chậm đồng bộ, trạng thái chưa rõ và chủ hàng đợi đã được xử lý chưa?
9. **Bằng chứng:** có log, báo cáo, mã chứng từ, người rà và biên bản đóng ngoại lệ không?
10. **Fit-gap:** kiểm soát thực hiện bằng chuẩn, cấu hình được hỗ trợ, tích hợp hay extension; ai đã duyệt?
11. **Thử nghiệm:** có ca hợp lệ, bị từ chối, ca biên, quyền sai, lỗi tích hợp và kịch bản phát hiện ngoại lệ không?
12. **Go-live:** dữ liệu, vai trò, tham số và báo cáo trên production đã được xác nhận; có điều kiện no-go nếu kiểm soát trọng yếu chưa đạt không?
13. **Vận hành:** người xem báo cáo, tần suất, hạn xử lý, đào tạo, hỗ trợ sau go-live và cách kiểm tra lại sau nâng cấp đã rõ chưa?
14. **Truy vết:** mã rủi ro, kiểm soát, yêu cầu TO-BE, quyết định fit-gap, kịch bản SIT/UAT và bằng chứng nghiệm thu có liên kết không?

## Ghi nhớ

**Kiểm soát phòng ngừa** hạn chế giao dịch sai hoặc không được phép **trước khi có tác động**; **kiểm soát phát hiện** tìm sai lệch **trong hoặc sau khi xảy ra**, nhưng chỉ thực sự hữu ích khi có người, tần suất và quy trình xử lý. Trong thiết kế quy trình ERP TO-BE, hãy đi từ **rủi ro nghiệp vụ** đến **kiểm soát đặt đúng bước**, định nghĩa **dữ liệu, ngưỡng, vai trò, ngoại lệ, bằng chứng và kiểm thử**, rồi liên kết với ma trận quyền, fit-gap, tích hợp, chuyển đổi dữ liệu, SIT/UAT và vận hành. Một hệ thống có nhiều nút duyệt chưa chắc an toàn; kiểm soát hiệu quả phải **đúng rủi ro, kiểm chứng được và duy trì được sau go-live**.
