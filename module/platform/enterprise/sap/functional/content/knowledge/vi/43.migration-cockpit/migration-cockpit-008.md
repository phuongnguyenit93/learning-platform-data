# Tách bản ghi bị từ chối khỏi bản ghi đã nạp để xác định phạm vi thử lại

## Mục tiêu và phạm vi

Trong SAP_FUNCTIONAL, việc nạp dữ liệu chỉ hoàn tất khi dữ liệu đích phục vụ đúng quy trình nghiệp vụ. Một dòng có trạng thái kỹ thuật thành công vẫn có thể ghi sai đối tác, sai hạn thanh toán hoặc sai tài khoản. Ngược lại, một đối tượng bị từ chối có thể chưa tạo dữ liệu đích, nhưng không được kết luận như vậy chỉ từ một thông báo lỗi.

Bài này thuộc chương **Di chuyển dữ liệu với Migration Cockpit**, tập trung vào ba việc:

- Lập danh sách riêng cho dữ liệu đã nạp, bị từ chối, chưa chạy và chưa xác định được kết quả.
- Chọn đúng các thực thể cần sửa và thử lại, có xét phụ thuộc giữa dữ liệu chủ và chứng từ.
- Chứng minh lượt thử lại không nạp chồng dữ liệu đã tồn tại và không bỏ sót lỗi nghiệp vụ.

Thực hành dùng CT09 trong môi trường thử có thể đặt lại. Nhánh Migration Cockpit áp dụng cho di chuyển dữ liệu vào hệ thống đích của phương án triển khai mới. Nếu diễn tập chuyển đổi hệ thống, sử dụng công cụ và nhật ký của phương án chuyển đổi; không dùng Migration Cockpit để nạp lại vào hệ thống vừa chuyển đổi. Mọi thao tác đặt lại, đảo hoặc xử lý dữ liệu đích phải theo thủ tục được phê duyệt cho môi trường thử, không thao tác trực tiếp vào bảng ứng dụng SAP.

## 1. Xác định đơn vị cần theo dõi trước khi đếm lỗi

### 1.1. Dòng tệp không luôn là một thực thể di chuyển

Một thực thể di chuyển, hay *migration object instance*, là đơn vị nghiệp vụ được Migration Cockpit xử lý trong một đối tượng di chuyển. Thực thể có thể gồm nhiều dòng và nhiều cấu trúc: dữ liệu đầu, dữ liệu tổ chức, địa chỉ hoặc các dòng chi tiết. Vì vậy:

- Không lấy số dòng trong bảng tính làm số chứng từ đã nạp.
- Không đếm số thông báo lỗi làm số thực thể bị từ chối. Một thực thể có thể phát sinh nhiều thông báo.
- Khi sửa, giữ đủ cấu trúc liên quan và quan hệ khóa của thực thể theo mẫu và tài liệu đối tượng đang dùng. Không chỉ sao chép ô có màu lỗi sang một tệp rời.

Trong bài CT09, AR-01 và AR-02 là hai khóa nguồn của khoản mở phải thu. BP-A và BP-B là khóa đối tác đích. Bản ghi dữ liệu chủ BP-B và khoản mở AR-02 phụ thuộc BP-B là **hai đơn vị theo dõi khác nhau**, không gộp thành một dòng lỗi.

### 1.2. Khóa nguồn phải tồn tại qua mọi lượt chạy

Sổ theo dõi nên nhận diện bằng tổ hợp: môi trường/client, dự án, đối tượng di chuyển, mã lượt chạy và khóa nguồn đầy đủ. Nếu khóa nguồn chỉ duy nhất trong phạm vi công ty hoặc loại đối tượng, phải giữ cả phạm vi đó.

Không dùng số thứ tự dòng tệp làm khóa lâu dài. Không rút A-09 và B-09 thành cùng khóa 09. Khi khóa bị rút gọn trùng nhau, việc ghép nhật ký với dữ liệu nguồn không còn đáng tin cậy dù số lượng và tổng tiền vẫn đúng.

## 2. Phân loại theo cả kỹ thuật và nghiệp vụ

Các nhóm dưới đây là **nhóm kiểm soát của bài học**, không phải bộ tên trạng thái cố định trên mọi phiên bản SAP. Cần lưu thêm nguyên văn trạng thái và thông báo thực tế của hệ thống.

| Nhóm kiểm soát | Bằng chứng cần có | Cách xử lý phạm vi thử lại |
|---|---|---|
| Đã nạp, nghiệp vụ đúng | Kết quả migration và đối tượng/chứng từ đích khớp nguồn | Loại khỏi danh sách nạp lại |
| Bị từ chối, xác nhận chưa tạo dữ liệu đích | Lỗi tại bước xác định, khóa nguồn, kiểm tra đích và kết quả xử lý tương ứng | Sửa nguyên nhân, mô phỏng lại rồi xét nạp đúng thực thể |
| Chưa chạy hoặc đang chờ phụ thuộc | Chưa có lần migration, hoặc dữ liệu chủ tiền đề chưa sẵn sàng | Giữ riêng; chỉ chạy sau khi tiền đề được xác nhận |
| Đã tạo một phần hoặc kết quả chưa rõ | Có dấu hiệu xử lý dở dang, tác vụ chưa kết thúc, mất kết nối hoặc bằng chứng mâu thuẫn | Tạm giữ; xác minh đích và hướng dẫn của đối tượng trước khi quyết định |
| Đã nạp nhưng nghiệp vụ sai | Có dữ liệu đích, nhưng sai khóa, số tiền, hạn hoặc tài khoản | Không xử lý như bản ghi chưa nạp; cần phương án sửa/đảo/đặt lại hợp lệ |

Ví dụ: giao diện báo lỗi khi nhận kết quả không chứng minh việc ghi dữ liệu đích đã thất bại. Phải xác minh tác vụ và dữ liệu đích trước khi gửi lại. Ngược lại, mô phỏng thành công không phải bằng chứng rằng chứng từ đã được tạo thật.

### Phân biệt vị trí phát sinh lỗi

1. **Lỗi kiểm tra tệp hoặc chuyển vào staging:** dữ liệu có thể chưa trở thành thực thể trong staging. Ghi nhận từ báo cáo kiểm tra tệp; không mặc định sẽ có trong danh sách lỗi migration.
2. **Lỗi mapping hoặc mô phỏng:** cần sửa điều kiện trước migration. Chưa được ghi nhận số lượng mô phỏng thành công là số lượng đã nạp.
3. **Lỗi migration:** đọc kết quả theo thực thể và kiểm tra đích; chú ý trường hợp kết quả chưa rõ hoặc xử lý một phần.
4. **Sai lệch đối chiếu nghiệp vụ:** có thể xuất hiện sau khi mọi thực thể đều báo thành công. Đây vẫn là lỗi phải chặn ký xác nhận.

## 3. Lập sổ phân loại và danh sách thử lại

### 3.1. Bộ thông tin tối thiểu cho mỗi khóa

| Trường | Mục đích |
|---|---|
| Môi trường/client, dự án, đối tượng, mã lượt và thời điểm | Tránh ghép nhầm kết quả giữa các lần thử hoặc hệ thống |
| Tệp/lô nguồn, phiên bản bảng ánh xạ, khóa nguồn nguyên vẹn | Truy ngược được dữ liệu đã gửi |
| Khóa đích dự kiến và khóa đích quan sát được | Phát hiện trường hợp nạp đúng tổng nhưng sai đối tác |
| Bước lỗi, trạng thái nguyên văn, thông báo và dấu vết tác vụ | Phân biệt lỗi dữ liệu, phụ thuộc và lỗi vận hành |
| Số chứng từ/kết quả đích, nếu có | Kiểm tra dữ liệu thực sự tồn tại và quan hệ với nguồn |
| Kết quả kiểm tra đích, nhóm kiểm soát | Chốt có được nạp lại hay phải giữ lại để điều tra |
| Sửa gì, phụ thuộc nào, ai sửa và ai kiểm tra | Kiểm soát nguyên nhân và trách nhiệm |
| Có trong danh sách thử lại hay không, lý do, lượt tiếp theo | Ràng buộc phạm vi trước khi thực hiện |

Giữ kết quả lượt cũ, không ghi đè lịch sử lỗi bằng kết quả lượt mới. Một bảng chốt trạng thái hiện tại có thể đi kèm nhật ký diễn biến theo lượt. Một khóa nguồn có hai lượt ghi nhật ký không có nghĩa được phép có hai khoản mở đang hiệu lực ở đích.

### 3.2. Quy tắc chốt phạm vi

Với từng đối tượng và phạm vi nguồn đã khóa, mọi thực thể phải thuộc đúng một nhóm hiện tại ở mục 2. Tổng số nhóm phải bằng tổng số thực thể trong phạm vi. Đối tượng dữ liệu chủ và đối tượng khoản mở cần có phép đếm riêng.

Danh sách nạp lại phải đồng thời thỏa mãn:

- Khóa nguồn nằm trong phạm vi đã phê duyệt, không bị rút gọn hoặc trùng ngoài ý muốn.
- Nguyên nhân đã được sửa và có bằng chứng kiểm tra.
- Phụ thuộc đã sẵn sàng.
- Đã xác minh trạng thái dữ liệu đích và khả năng xử lý lại của đối tượng.
- Không nằm trong nhóm đã nạp đúng, nhóm đã nạp sai chưa xử lý, hoặc nhóm kết quả chưa rõ.

Danh sách nạp lại có thể gồm thực thể từng bị từ chối và thực thể chưa chạy do phụ thuộc nay đã được giải quyết. Hai loại phải được gắn lý do riêng. Một bộ lọc chỉ chọn trạng thái lỗi sẽ không tự bao phủ đầy đủ nhóm chưa chạy.

## 4. Dùng khả năng của Migration Cockpit đúng phạm vi

### 4.1. Chọn thực thể, không chọn lại cả tệp theo thói quen

Tài liệu SAP mô tả các lựa chọn như **All Instances with Errors**, hoặc chọn các thực thể cụ thể trên **Migration Object Instances** để migration. Khả năng và nhãn lựa chọn phải được kiểm tra theo phiên bản, phương án di chuyển và đối tượng đang dùng. Trước khi thực hiện, đối chiếu tập khóa được chọn với danh sách thử lại đã duyệt; tên bộ lọc không thay thế kiểm tra này. [SAP Help: Migrating Data to the SAP S/4HANA System](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/29193bf0ebdd4583930b2176cb993268/ab4f8a99ae864ae8b056d3e43eb3b761.html).

Không dùng lựa chọn toàn bộ chỉ vì thao tác nhanh hơn. Cũng không đổi khóa nguồn hoặc mở dự án mới chỉ để vượt cơ chế nhận diện đã xử lý: dữ liệu nghiệp vụ cũ vẫn có thể còn ở đích.

### 4.2. Correction file trong phương án staging

Theo tài liệu SAP Cloud Public Edition, correction file chứa các thực thể trong staging có trạng thái **Error**, có thể dùng để sửa lỗi mô phỏng hoặc migration rồi tải lên để xử lý tiếp. Vì vậy tệp này không tự bao gồm mọi dòng bị chặn ngay từ kiểm tra tệp, mọi thực thể chưa chạy hoặc dữ liệu đã nạp sai nhưng báo thành công. [SAP Help: Creating Correction Files](https://help.sap.com/docs/SAP_S4HANA_CLOUD/d5699934e7004d048c4801b552f3b013/682acc3ca592480785cbcc399b12c3e8.html).

Khi hệ thống và đối tượng đang dùng hỗ trợ chức năng này:

1. Tạo correction file từ đúng đối tượng và các tệp nguồn liên quan.
2. Giữ nguyên bản tải xuống làm bằng chứng. Lưu bản sửa với phiên bản riêng theo quy trình của dự án.
3. Đối chiếu các khóa trong tệp với sổ phân loại; xác nhận không lẫn thực thể đã nạp đúng.
4. Sửa nguyên nhân, giữ các cấu trúc liên quan theo mẫu đối tượng. Nếu thay đổi mapping dùng chung, đánh giá lại mọi khóa bị ảnh hưởng.
5. Tải lại và xử lý staging theo quy trình hỗ trợ của phiên bản/đối tượng. Mô phỏng lại phạm vi bị tác động trước khi migration.
6. Sau migration, nối kết quả mới về từng khóa nguồn và kiểm tra dữ liệu đích.

Nếu chức năng không có trên hệ thống, dùng cách sửa và chọn thực thể được tài liệu đối tượng hỗ trợ. Không tự thay thế bằng cập nhật trực tiếp bảng staging hoặc bảng nghiệp vụ.

### 4.3. Xóa dữ liệu trung gian không đồng nghĩa đảo dữ liệu đích

SAP nêu giới hạn đối với việc xóa dữ liệu gắn với thực thể đã migration thành công; không coi Migration Cockpit là công cụ đảo chung cho dữ liệu đã nạp. [SAP KBA 2812591: Migration Cockpit: not possible to reverse data migrated](https://userapps.support.sap.com/sap/support/knowledge/en/2812591).

Trong bài thử, nếu cần đặt lại hoặc đảo dữ liệu đã nạp sai, nhóm kỹ thuật và chủ nghiệp vụ phải chọn thủ tục hợp lệ, lưu bằng chứng và xác nhận trạng thái sau xử lý. Xóa tệp tải lên, xóa dòng theo dõi hoặc sửa bảng ánh xạ không tự sửa chứng từ đã có ở đích.

## 5. Thực hành độc lập: BP-B bị từ chối do thiếu trường bắt buộc

### 5.1. Đề bài

CT09 dùng VND, giờ Việt Nam, khóa nguồn lúc **20:00 ngày 30/09/2026**. Bảng dưới dùng đơn vị **triệu đồng**. Nếu mẫu nhập yêu cầu VND, 80 triệu phải được biểu diễn thành 80.000.000 đồng theo định dạng được mẫu chấp nhận, không nhập số 80 với ý nghĩa 80 đồng.

| Khóa nguồn khoản mở | Đối tác nguồn | Đối tác đích đúng | Giá trị | Hạn thanh toán |
|---|---|---|---:|---|
| AR-01 | A-09 | BP-A | 80 | 25/09/2026, đã quá hạn tại thời điểm chốt |
| AR-02 | B-09 | BP-B | 50 | 12/10/2026, chưa đến hạn tại thời điểm chốt |

Thực hiện nhánh thiếu trường **riêng biệt** với nhánh R1 hoán đổi mapping ở mục 6. Bắt đầu từ bản thử sạch, dùng mapping đúng. Bỏ một trường thực sự bắt buộc của BP-B theo mẫu và cấu hình đang dùng; ghi rõ tên trường trong biên bản. Đề bài không ấn định một trường SAP cụ thể vì tính bắt buộc phụ thuộc mẫu và cấu hình.

Kịch bản kiểm soát dự kiến:

- BP-A được nạp và xác nhận đúng; BP-B bị từ chối, xác nhận chưa tồn tại ở đích trong bản thử sạch.
- AR-01 được nạp đúng vào BP-A, giá trị 80, hạn 25/09/2026.
- AR-02 được giữ ở nhóm chưa chạy do BP-B chưa sẵn sàng; không cố nạp chứng từ phụ thuộc để tạo thêm lỗi.

Đây là kết quả dự kiến để thực hành phân loại, không phải nhật ký đã chạy trên một hệ thống SAP cụ thể. Nếu kết quả quan sát khác, ghi đúng trạng thái thực tế. Nếu AR-02 đã được thử và bị từ chối thì chuyển vào nhóm bị từ chối sau khi kiểm tra đích, không ghi là chưa chạy.

Yêu cầu người học:

1. Lập bảng riêng cho dữ liệu chủ và khoản mở, chỉ rõ khóa nào được nạp lại, khóa nào phải giữ nguyên.
2. Xác định thứ tự sửa và tải lại để AR-02 có thể tạo đúng khoản mở ở BP-B.
3. Liệt kê bằng chứng cần kiểm tra trước và sau mỗi lần chạy.
4. Chứng minh sau khi hoàn tất có đúng hai khoản mở, tổng 130, không xuất hiện bản sao AR-01.

### 5.2. Tự đối chiếu: phạm vi và thứ tự xử lý

| Đơn vị theo dõi | Nhóm trước khi sửa | Quyết định |
|---|---|---|
| Dữ liệu chủ BP-A | Đã nạp đúng | Không nạp lại |
| Dữ liệu chủ BP-B | Bị từ chối, xác nhận chưa có ở đích | Bổ sung trường bắt buộc, xử lý lại đúng thực thể BP-B |
| Khoản mở AR-01 | Đã nạp đúng | Giữ nguyên, loại khỏi danh sách nạp lại |
| Khoản mở AR-02 | Chưa chạy do phụ thuộc | Chỉ chạy sau khi BP-B được nạp và xác nhận đủ vai trò/dữ liệu tổ chức cần thiết cho khoản phải thu |

Thứ tự hợp lệ:

1. Lưu nhật ký lỗi BP-B và kết quả thành công BP-A, AR-01; chốt danh sách khóa đích hiện có.
2. Bổ sung trường bắt buộc của BP-B từ nguồn được phép sử dụng. Không điền giá trị giả chỉ để qua kiểm tra.
3. Kiểm tra/mô phỏng lại BP-B theo phương án đang dùng, sau đó nạp BP-B. Xác minh kết quả và dữ liệu chủ đích.
4. Kiểm tra mapping AR-02 → BP-B cùng dữ liệu tiền đề tài chính. Mô phỏng và nạp AR-02 theo đúng đối tượng khoản mở.
5. Đối chiếu toàn bộ hai khoản mở, bao gồm AR-01 vốn không được nạp lại.

Sổ theo dõi cuối phải có đúng một khoản mở đang hiệu lực cho AR-01 và một khoản cho AR-02. Hai khoản lần lượt là 80 và 50; tổng 130. Phải kiểm tra hạn thanh toán và tài khoản đối chiếu theo thiết kế, không chỉ số lượng và tổng tiền.

Nếu chỉ dùng bộ lọc lỗi sau khi sửa BP-B, AR-02 thuộc nhóm chưa chạy có thể không nằm trong lựa chọn đó. Vì vậy cần hai danh sách thực thi theo hai đối tượng: BP-B để xử lý lỗi dữ liệu chủ, AR-02 để thực hiện lần đầu sau khi giải quyết phụ thuộc.

Không cộng số bản ghi BP với số khoản mở để kết luận đã nạp đủ công nợ. Nếu việc nạp khoản mở đã tạo số dư trên tài khoản đối chiếu thì không nạp thêm số dư tổng phải thu 130 vào cùng phạm vi, tránh ghi nhận hai lần.

## 6. Đối chứng: R1 đã nạp thành công nhưng sai khách hàng

### 6.1. Đề bài

Ở một nhánh thử độc lập, bước chuẩn hóa rút A-09 và B-09 thành cùng khóa 09. Bảng ánh xạ được sửa tay nhưng ghép ngược:

| Khóa nguồn | Đích đúng | Đích R1 bị ghép nhầm | Giá trị và hạn đi kèm khoản mở |
|---|---|---|---|
| AR-01 | BP-A | BP-B | 80; hạn 25/09/2026 |
| AR-02 | BP-B | BP-A | 50; hạn 12/10/2026 |

R1 vẫn có hai khoản mở phải thu, tổng 130 và sổ cái cân. Giả sử kết quả kỹ thuật báo đã nạp thành công. Hãy quyết định hai khoản có thuộc danh sách “bị từ chối để thử lại” hay không và cách kiểm soát lượt R2.

### 6.2. Tự đối chiếu: không đưa dữ liệu đã nạp sai vào nhóm chưa nạp

Hai khoản thuộc nhóm **đã nạp nhưng nghiệp vụ sai**, không phải hai khoản bị từ chối. Bộ lọc Error hoặc correction file có thể không chỉ ra chúng. Đối chiếu theo đối tác phát hiện:

| Đối tác | Nguồn đúng | R1 ở đích | Chênh lệch đích trừ nguồn |
|---|---:|---:|---:|
| BP-A | 80 | 50 | -30 |
| BP-B | 50 | 80 | +30 |
| Tổng | 130 | 130 | 0 |

AR-01 quá hạn đang nằm sai khách hàng BP-B. Tổng tiền đúng và sổ cái cân không đủ để tài chính ký. Bài thử không cho phép lệch khóa, số lượng hoặc tiền trên bất kỳ khoản mở nào.

Đối với R2:

1. Giữ nguyên nhật ký R1, đánh dấu cả AR-01 và AR-02, ghi khóa sai/đúng và phiên bản mapping gây lỗi.
2. Sửa nguyên nhân chuẩn hóa, giữ phân biệt A-09 và B-09; xác minh lại mapping AR-01 → BP-A, AR-02 → BP-B.
3. Chọn thủ tục đặt lại hoặc đảo hợp lệ trong môi trường thử. Chốt chính xác đối tượng và chứng từ chịu tác động. Không nạp thêm hai khoản đúng khi hai khoản sai vẫn còn hiệu lực.
4. Xác minh trạng thái sau xử lý trước khi nạp R2. Nếu đặt lại toàn bộ môi trường thì phạm vi tải lại có thể gồm cả dữ liệu chủ và các phụ thuộc; không được mặc định mọi đối tượng thành công trước đó vẫn tồn tại. Nếu chỉ xử lý các khoản sai, xác nhận dữ liệu chủ giữ lại vẫn đúng.
5. Chạy R2 theo phạm vi đã duyệt, lưu liên kết tới R1 và chứng từ xử lý sai sót. Đối chiếu từng khóa nguồn, đối tác, số tiền, hạn và tài khoản.

Kết quả cần đạt là AR-01 có đúng một khoản mở hiệu lực 80 ở BP-A, AR-02 có đúng một khoản mở hiệu lực 50 ở BP-B. Nếu sử dụng đảo hợp lệ, chứng từ gốc và chứng từ đảo vẫn phải truy vết được trong lịch sử; yêu cầu “một khoản mở” không có nghĩa xóa lịch sử kế toán.

Kiểm tra chạy lặp cùng đầu vào sau R2 phải giữ kết quả nghiệp vụ đúng một khoản cho từng khóa nguồn. Thực hiện bằng cơ chế kiểm soát đã duyệt, xác minh hệ thống chặn/bỏ qua hay cần đặt lại theo tài liệu đối tượng. Không giả định mọi đối tượng Migration Cockpit tự bảo đảm chống trùng và không đổi khóa để buộc nạp lại.

## 7. Bằng chứng để đóng phạm vi thử lại

### Trước khi thực thi

- [ ] Đúng môi trường thử, dự án, đối tượng và ảnh nguồn chốt 20:00 ngày 30/09/2026.
- [ ] Mỗi khóa có nhóm kiểm soát và bằng chứng đích; không còn khóa mơ hồ trong danh sách sắp nạp.
- [ ] Phân biệt thành công mô phỏng với thành công migration; tác vụ trước đã kết thúc hoặc được xử lý rõ ràng.
- [ ] Bản sửa và mapping có phiên bản; kiểm tra tác động nếu sửa quy tắc dùng chung.
- [ ] Danh sách lựa chọn trên hệ thống khớp danh sách khóa đã duyệt; đủ tiền đề và không có thực thể đã nạp đúng bị chọn lại.
- [ ] Có phương án khôi phục và người chịu trách nhiệm; không dùng xóa staging thay cho xử lý dữ liệu đích.

### Sau khi thực thi

- [ ] Lưu mã lượt, thời điểm, thông báo, kết quả và khóa/chứng từ đích theo từng thực thể.
- [ ] Chứng minh các khóa lỗi đã được giải quyết và các khóa giữ nguyên không bị nạp thêm hoặc thay đổi ngoài phạm vi.
- [ ] Đối chiếu khoản mở theo đối tác, chứng từ/tham chiếu nguồn, hạn thanh toán, số tiền, tiền tệ và tài khoản đối chiếu.
- [ ] Đếm thực thể nghiệp vụ duy nhất, không đếm số dòng tệp, số thông báo hay số lần xuất hiện trong lịch sử chạy.
- [ ] Đối chiếu công nợ với sổ cái, không nhập thêm số dư tổng nếu khoản mở đã tạo số dư tương ứng.
- [ ] Người thực hiện và người kiểm tra ký bằng chứng; trưởng tài chính xác nhận công nợ và sổ cái. Nhật ký kỹ thuật không thay thế xác nhận nghiệp vụ hoặc quyết định cuối của dự án.

Nếu thử thu 20 triệu cho AR-01, chỉ thực hiện trên **bản sao sau R2**. Kết quả kỳ vọng: BP-A còn 60, BP-B còn 50; tiền gửi NH-01 tăng từ 40 lên 60. Giao dịch này là bằng chứng kiểm tra khả năng sử dụng khoản mở, phải loại khỏi biên bản số dư lúc chốt 20:00. Không nhầm công nợ sau thử thu 110 với thiếu dữ liệu migration so với ảnh chốt 130.

## 8. Những lỗi thường làm phạm vi thử lại sai

| Cách làm sai | Hậu quả | Cách kiểm soát |
|---|---|---|
| Tải lại toàn bộ tệp vì có một BP lỗi | Lẫn thực thể đã nạp và thực thể chưa nạp | Chốt danh sách theo khóa và đối tượng trước khi chọn |
| Chỉ sửa ô lỗi mà bỏ dữ liệu tổ chức liên quan | Thực thể vẫn không đủ điều kiện hoặc thiếu phần cần dùng | Kiểm tra đầy đủ cấu trúc và tiền đề của đối tượng |
| Thấy lỗi thì mặc định chưa có ở đích | Có thể nạp chồng khi xử lý trước đã ghi dữ liệu | Đối chiếu nhật ký tác vụ và dữ liệu đích; giữ riêng kết quả chưa rõ |
| Chỉ dùng correction file làm danh sách tổng lỗi | Bỏ sót lỗi đầu vào, thực thể chưa chạy hoặc đã nạp sai | Hợp nhất nguồn bằng chứng trong sổ phân loại, không hợp nhất mù quáng các tệp nạp |
| Sửa mapping rồi lập tức nạp lại R1 | Không xóa được ảnh hưởng của khoản sai đã nạp | Xử lý dữ liệu đích hợp lệ trước khi chạy phạm vi mới |
| Chỉ kiểm tra tổng 130 | Không phát hiện BP-A thiếu 30, BP-B thừa 30 | Đối chiếu từng khóa và thuộc tính nghiệp vụ |
| Đổi khóa nguồn để tránh báo trùng | Mất dấu liên kết và có thể sinh khoản mở thứ hai | Giữ khóa nguồn bền vững, xử lý nguyên nhân thực tế |

## Kết luận

Phạm vi thử lại được xác định bằng **khóa nguồn, trạng thái xử lý thực tế, dữ liệu đích và phụ thuộc**, không chỉ bằng màu lỗi. Giữ nguyên bản ghi đã nạp đúng; sửa và xử lý lại thực thể bị từ chối sau khi xác minh; chạy các thực thể đang chờ theo thứ tự phụ thuộc; tách riêng dữ liệu đã nạp sai để xử lý hợp lệ. Chỉ đóng lượt khi từng khoản mở đúng khóa, đúng tiền, đúng hạn, đúng tài khoản và không còn bản sao ngoài ý muốn.
