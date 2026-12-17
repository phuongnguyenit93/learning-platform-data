# Xử lý phần đơn bị từ chối mà không tạo lại các dòng đã được đối tác ghi nhận

## 1. Mục tiêu và bối cảnh

Trong tích hợp ERP với đối tác, một đơn hàng có thể chứa nhiều dòng nhưng không phải dòng nào cũng được xử lý thành công trong cùng một lần gửi. Hệ thống đích có thể chấp nhận một số dòng, từ chối các dòng còn lại do thiếu mapping hoặc dữ liệu không hợp lệ, rồi trả kết quả nghiệp vụ sau khi đã tạo chứng từ cho phần được chấp nhận.

Đây là tình huống **partial acceptance – chấp nhận một phần**. Nó khác với lỗi toàn bộ thông điệp và khác với việc hệ thống chỉ xác nhận đã nhận tệp. Nếu bên gửi hiểu nhầm ACK kỹ thuật là đơn đã được chấp nhận hoàn toàn, họ có thể không xử lý dòng lỗi. Ngược lại, nếu bên gửi coi một phản hồi một phần là thất bại toàn bộ rồi gửi lại nguyên đơn, hệ thống đích có thể tạo trùng các dòng đã ghi nhận.

Bài học này tập trung vào cách xử lý phần đơn bị từ chối mà vẫn giữ nguyên phần đã được đối tác ghi nhận. Người thiết kế tích hợp cần xác định rõ hợp đồng cho phép chấp nhận từng dòng hay yêu cầu toàn bộ đơn phải thành công; nhận biết phản hồi vận chuyển và phản hồi nghiệp vụ; lưu trạng thái ở cả cấp đơn và cấp dòng; dùng khóa nghiệp vụ và khóa thao tác bù phù hợp; gửi lại riêng phần bị từ chối; và đối soát kết quả cuối cùng.

Sau bài học, người học có thể:

- Phân biệt ACK nhận thông điệp với kết quả nghiệp vụ chấp nhận đơn/dòng.
- Thiết kế hợp đồng partial acceptance và atomic all-or-nothing.
- Quản lý trạng thái đơn hàng và trạng thái từng dòng độc lập.
- Xác định khóa nghiệp vụ, mã thông điệp và khóa idempotency cho thao tác bổ sung.
- Gửi bù đúng dòng bị từ chối vào đơn đã tồn tại mà không tạo lại dòng đã chấp nhận.
- Xử lý timeout, phản hồi đến muộn, gửi đồng thời và phát lại.
- Đối soát số đơn, số dòng, số lượng, giá trị và tham chiếu đích.
- Xây dựng test SIT/UAT và bằng chứng vận hành cho tích hợp ERP–đối tác.

## 2. Hiểu đúng partial acceptance

Giả sử đối tác gửi một PO có hai dòng hàng. Hệ thống ERP nhận được tệp, tạo Sales Order từ dòng hợp lệ, nhưng không thể xử lý dòng còn lại vì mã hàng chưa có mapping. Kết quả có thể là:

- Đơn đã được tạo.
- Dòng 10 đã được ghi nhận.
- Dòng 20 bị từ chối với mã lỗi có thể khắc phục.
- Đơn ở trạng thái một phần, chờ dòng còn lại được xử lý.

Điểm quan trọng là **đơn đã tồn tại ở hệ thống đích**. Bên gửi không được gửi lại toàn bộ lệnh tạo đơn như thể chưa có gì xảy ra. Cần dùng một thao tác bổ sung tham chiếu tới đơn đích và chỉ chứa dòng còn thiếu, nếu hợp đồng tích hợp hỗ trợ cách xử lý này.

### 2.1. Partial acceptance khác với các kết quả khác

| Kết quả | Ý nghĩa | Cách xử lý |
| --- | --- | --- |
| Transport ACK | Tệp/thông điệp đã tới điểm nhận hoặc qua kiểm tra vận chuyển | Chờ kết quả nghiệp vụ |
| Technical reject | Không đọc được thông điệp, sai định dạng hoặc lỗi giao thức | Sửa thông điệp theo lỗi kỹ thuật và gửi lại theo contract |
| Business reject toàn đơn | Không dòng nào được chấp nhận và không tạo chứng từ | Sửa dữ liệu hoặc yêu cầu; gửi lại theo hợp đồng |
| Partial acceptance | Một số dòng đã được ghi nhận, một số dòng bị từ chối | Giữ tham chiếu đơn đã tạo; chỉ xử lý phần bị từ chối |
| Full acceptance | Tất cả dòng hợp lệ đã được ghi nhận | Đối chiếu kết quả và kết thúc yêu cầu |
| Unknown outcome | Chưa xác định được hệ thống đích đã commit hay chưa | Tra cứu trạng thái theo khóa nghiệp vụ; không mặc định thất bại |

### 2.2. Xác định hợp đồng trước khi triển khai

Không phải mọi giao diện đều hỗ trợ partial acceptance. Đặc tả phải nêu rõ một trong hai mô hình:

- **Partial acceptance:** hệ thống đích có thể tạo đơn với các dòng hợp lệ và trả trạng thái riêng cho từng dòng. Phần bị từ chối có thể được bổ sung sau theo một thao tác được hỗ trợ.
- **Atomic all-or-nothing:** chỉ khi tất cả dòng hợp lệ thì mới tạo đơn; nếu có một dòng lỗi, không tạo chứng từ nào. Bên gửi phải sửa dữ liệu và gửi lại nguyên đơn.

Không được suy ra mô hình từ việc response có danh sách lỗi. Cần xác nhận hành vi commit của ERP, cách lưu chứng từ, API/EDI contract và quy trình nghiệp vụ. Nếu hợp đồng yêu cầu nguyên đơn, không áp dụng quy trình bổ sung một dòng vào đơn đã tạo.

## 3. Mô hình dữ liệu và trạng thái ở hai cấp

Một lỗi thiết kế phổ biến là chỉ có một trạng thái ở cấp header, ví dụ SUCCESS hoặc FAILED. Trạng thái đó không mô tả được một đơn đã có dòng hợp lệ nhưng còn dòng bị từ chối.

Nên theo dõi riêng:

1. **Order/header state:** trạng thái tổng thể của yêu cầu/đơn.
2. **Line state:** trạng thái từng dòng.
3. **Transmission state:** trạng thái của từng lần gửi/nhận.
4. **Supplement state:** trạng thái của từng thao tác bổ sung hoặc sửa dòng.

### 3.1. Trạng thái cấp đơn

| Trạng thái tham chiếu | Ý nghĩa |
| --- | --- |
| RECEIVED | Đã nhận yêu cầu, chưa có kết quả nghiệp vụ |
| PROCESSING | Đang xác thực và xử lý |
| PARTIALLY_ACCEPTED | Có ít nhất một dòng được ghi nhận và còn dòng chưa được chấp nhận |
| ACCEPTED | Tất cả dòng thuộc yêu cầu đã được chấp nhận |
| REJECTED | Toàn bộ yêu cầu bị từ chối, không tạo chứng từ |
| PENDING_RECONCILIATION | Chưa rõ kết quả commit hoặc phản hồi chưa đầy đủ |
| CANCELLED | Được hủy theo quy trình và thẩm quyền |

Tên trạng thái cụ thể phụ thuộc hệ thống. Điều cần giữ là không chuyển đơn sang ACCEPTED khi vẫn còn dòng bị từ chối hoặc đang chờ xử lý.

### 3.2. Trạng thái cấp dòng

| Trạng thái tham chiếu | Ý nghĩa |
| --- | --- |
| RECEIVED | Dòng đã nhận |
| VALIDATING | Đang kiểm tra |
| ACCEPTED | Dòng đã được ghi nhận ở đích |
| REJECTED_REPAIRABLE | Dòng bị từ chối vì lỗi có thể sửa, ví dụ thiếu mapping |
| REJECTED_FINAL | Dòng bị từ chối và không được bổ sung theo contract |
| SUPPLEMENT_PENDING | Đã gửi thao tác bổ sung, đang chờ kết quả |
| ACCEPTED_ON_SUPPLEMENT | Dòng được chấp nhận qua thao tác bổ sung |
| CANCELLED | Dòng được hủy hợp lệ |

Không được chuyển dòng ACCEPTED trở lại trạng thái chờ chỉ vì một dòng khác bị lỗi. Trạng thái đã ghi nhận ở đích phải được bảo toàn cho tới khi có thao tác thay đổi hợp lệ.

### 3.3. Trạng thái lần truyền

Mỗi lần gửi có mã thông điệp riêng. Một yêu cầu nghiệp vụ có thể được truyền nhiều lần:

- MSG-01: lần gửi ban đầu.
- MSG-02: lần gửi lại do timeout hoặc yêu cầu bổ sung.
- MSG-03: phản hồi đến muộn của lần đầu.

Transmission state giúp theo dõi vận chuyển, nhưng không thay thế order state hoặc line state. Hai lần truyền khác nhau có thể cùng liên quan tới một đơn nghiệp vụ.

## 4. Phân biệt ACK kỹ thuật và phản hồi nghiệp vụ

ACK chỉ có ý nghĩa trong phạm vi được hợp đồng định nghĩa. ACK nhận tệp không chứng minh đơn đã được tạo, cũng không chứng minh từng dòng đã được chấp nhận.

### 4.1. Các tầng xác nhận

1. **Transport receipt:** hệ thống nhận đã nhận byte/tệp/thông điệp.
2. **Technical validation:** cấu trúc, chữ ký, encoding, schema hoặc envelope hợp lệ.
3. **Business processing:** kiểm tra đối tác, mã hàng, đơn vị, giá, điều khoản và quy tắc.
4. **Document result:** hệ thống đích tạo chứng từ hoặc từ chối một phần/toàn bộ.
5. **Line result:** kết quả của từng dòng, gồm số dòng đích, số lượng, giá trị và mã lỗi.

Một phản hồi ACK có thể chỉ xác nhận tầng 1 hoặc tầng 2. Phản hồi nghiệp vụ phải chỉ rõ đơn nào, dòng nào, kết quả nào và tham chiếu đích nào.

### 4.2. Ví dụ phản hồi

- ACK-12 lúc 10:00: tệp EDI-12 đã tới hệ thống nhận.
- ORD-12 lúc 10:02: kết quả nghiệp vụ cho PO-4712; đơn đích SO-8201 đã được tạo, dòng 10 được chấp nhận, dòng 20 bị từ chối do thiếu mapping M2.

Nếu chỉ lưu ACK-12 rồi đánh dấu thành công, hệ thống bên gửi sẽ không biết dòng 20 còn thiếu. Nếu chỉ nhận ORD-12 nhưng không liên kết với tệp và request ban đầu, khó truy vết khi có tranh chấp.

## 5. Thiết kế khóa nhận diện đơn, dòng và lần gửi

Để tránh tạo trùng, cần phân biệt khóa nghiệp vụ với mã lần truyền.

### 5.1. Khóa nghiệp vụ cấp đơn

Trong tình huống mô phỏng, khóa yêu cầu tạo đơn gồm:

- Hệ thống nguồn: EXT.
- Đối tác đã xác minh.
- Tổ chức bán: VN01.
- Loại thao tác: tạo.
- Số PO của đối tác.

Tổ hợp này nhận diện yêu cầu nghiệp vụ. Không dùng một mình số PO, mã thông điệp hoặc tổng tiền làm khóa.

Lý do:

- Hai đối tác A và B có thể cùng dùng số PO-4711 nhưng phải tạo hai đơn độc lập.
- Một đối tác có thể gửi lại cùng yêu cầu bằng mã thông điệp mới.
- Tổng tiền có thể giống nhau ở nhiều đơn khác nhau.
- Một yêu cầu sửa đổi phải được phân biệt với yêu cầu tạo ban đầu.

### 5.2. Khóa dòng

Mỗi dòng cần định danh ổn định, ví dụ source line ID 10 hoặc 20, kết hợp với khóa đơn. Nếu nguồn không có line ID ổn định, hai bên phải thống nhất cách tạo khóa dòng và không dựa riêng vào thứ tự hiển thị.

Nội dung dòng dùng để xác minh tính nhất quán, có thể gồm:

- Mã hàng nguồn và mã hàng đã mapping.
- Số lượng và UoM.
- Đơn giá và tiền tệ.
- Ngày giao/địa điểm nếu có.
- Các thuộc tính bắt buộc khác.

### 5.3. Mã thông điệp không phải khóa idempotency

Mỗi lần truyền có thể có message ID mới, nhưng cùng một yêu cầu nghiệp vụ vẫn phải nhận diện là một đơn. Nếu dùng message ID làm khóa tạo đơn, lần gửi lại MSG-A2 sẽ bị coi là yêu cầu mới và có thể tạo thêm Sales Order.

Ngược lại, nếu dùng riêng số PO, đơn của đối tác B có thể bị nhầm thành đơn của đối tác A. Vì vậy, phải dùng khóa nghiệp vụ có đủ phạm vi và lưu message ID để truy vết từng lần truyền.

## 6. Quy tắc so sánh nội dung và phát hiện xung đột

Khi cùng khóa nghiệp vụ được gửi lại, hệ thống phải so nội dung sau khi chuẩn hóa, thay vì chỉ nhìn mã PO.

### 6.1. Chuẩn hóa trước khi so sánh

Có thể chuẩn hóa:

- Mã đối tác và tổ chức bán theo mapping được phê duyệt.
- Mã hàng và đơn vị tính.
- Số lượng theo precision và UoM thống nhất.
- Đơn giá, tiền tệ và quy tắc làm tròn.
- Thứ tự dòng theo line ID ổn định, không theo vị trí dòng trong tệp.
- Ngày theo timezone và định dạng hợp đồng.
- Trường tùy chọn theo quy tắc null/empty đã thống nhất.

Không được bỏ qua trường nghiệp vụ quan trọng khỏi phép so sánh chỉ để yêu cầu được coi là bản gửi lại giống hệt.

### 6.2. Ba kết quả khi gặp cùng khóa

| Khóa nghiệp vụ | Nội dung chuẩn hóa | Hành động |
| --- | --- | --- |
| Chưa tồn tại | Bất kỳ nội dung hợp lệ | Xử lý tạo mới |
| Đã tồn tại | Giống nội dung đã ghi nhận | Trả lại kết quả trước đó; không tạo chứng từ/dòng mới |
| Đã tồn tại | Khác nội dung | Trả xung đột hoặc yêu cầu quy trình thay đổi có thẩm quyền |

Ví dụ cùng khóa tạo đơn nhưng M2 đổi từ 5 chiếc thành 6 chiếc là thay đổi nội dung. Không được coi đó là retry giống hệt. Muốn đổi số lượng phải dùng thao tác sửa đơn được cho phép, có version và quyền phù hợp.

## 7. Hợp đồng partial acceptance cho phép bổ sung dòng

Nếu nghiệp vụ cho phép ghi nhận các dòng hợp lệ trước, hợp đồng phải định nghĩa cách bổ sung phần còn thiếu.

### 7.1. Nội dung hợp đồng cần có

- Đơn có thể được tạo dù một số dòng bị từ chối hay không.
- Dòng nào được phép bổ sung sau.
- Có giữ nguyên số đơn đích đã tạo không.
- Thao tác bổ sung dùng command/type nào.
- Bổ sung vào đơn hiện hữu hay tạo đơn mới.
- Khóa idempotency của thao tác bổ sung.
- Cách xử lý dòng đã được chấp nhận.
- Cách xử lý khi dòng bổ sung cũng bị từ chối.
- Khi nào header chuyển từ PARTIALLY_ACCEPTED sang ACCEPTED.
- Quy tắc hủy hoặc đóng dòng lỗi không thể khắc phục.
- Phản hồi nào là kết quả cuối cùng và thời hạn chờ.

### 7.2. Nguyên tắc gửi bù

Khi một đơn đã có dòng được chấp nhận:

1. Tra cứu đơn đích theo khóa nghiệp vụ.
2. Xác nhận trạng thái và số đơn đích.
3. Lấy danh sách dòng đã được chấp nhận và dòng bị từ chối.
4. Chỉ chọn các dòng được phép bổ sung.
5. Gửi thao tác bổ sung có tham chiếu tới đơn đích hiện hữu.
6. Không gửi lại dòng ACCEPTED.
7. Nhận phản hồi nghiệp vụ và cập nhật trạng thái dòng.
8. Đối soát tổng dòng, số lượng và giá trị sau khi hoàn tất.

Không tạo một lệnh CREATE mới cho toàn bộ PO nếu contract quy định bổ sung dòng vào đơn hiện hữu.

## 8. Hợp đồng atomic all-or-nothing

Một số hệ thống không cho phép đơn ở trạng thái một phần. Khi đó, nếu bất kỳ dòng nào lỗi, toàn bộ yêu cầu bị từ chối và không tạo chứng từ.

Trong mô hình này:

- ERP validate toàn bộ dòng trước khi commit.
- Nếu có lỗi, trả business reject và không có Sales Order.
- Bên gửi sửa dữ liệu rồi gửi lại nguyên đơn theo cùng quy tắc khóa và version.
- Bên nhận phải bảo đảm không có chứng từ một phần còn sót sau khi trả reject.
- Nếu timeout xảy ra trong lúc commit, vẫn phải tra cứu trạng thái trước khi gửi lại.

Không được lấy quy trình partial acceptance để xử lý một API atomic. Ngược lại, không nên yêu cầu gửi lại nguyên đơn trong một giao diện partial nếu một phần đã được ghi nhận, vì sẽ tạo nguy cơ trùng.

### 8.1. Câu hỏi cần chốt với đối tác

- Commit theo từng dòng hay toàn bộ đơn?
- Khi một dòng lỗi, các dòng còn lại có được ghi không?
- Có trả số đơn đích cho phần đã nhận không?
- Có hỗ trợ thao tác thêm dòng vào đơn hiện hữu không?
- Có cho phép dòng bổ sung tham chiếu tới PO gốc và SO đích không?
- Dòng bị từ chối có thể sửa và gửi lại hay phải hủy/tạo mới?
- Phản hồi một phần có định dạng và mã trạng thái nào?
- Có giới hạn thời gian bổ sung và điều kiện đóng đơn không?

## 9. Quy trình xử lý một đơn bị từ chối một phần

Một quy trình tham chiếu:

~~~~mermaid
flowchart TD
    A["Nhận đơn và kiểm tra khóa nghiệp vụ"] --> B["Validate header và từng dòng"]
    B --> C{"Contract partial acceptance?"}
    C -->|Không, atomic| D["Nếu có lỗi: reject toàn đơn, không tạo chứng từ"]
    D --> E["Sửa dữ liệu và gửi lại nguyên đơn theo version hợp lệ"]
    C -->|Có| F["Ghi nhận các dòng hợp lệ"]
    F --> G["Tạo hoặc cập nhật đơn đích"]
    G --> H["Trả kết quả nghiệp vụ theo từng dòng"]
    H --> I["Lưu dòng ACCEPTED và REJECTED_REPAIRABLE"]
    I --> J["Sửa mapping/dữ liệu dòng lỗi"]
    J --> K["Tra cứu lại đơn đích và trạng thái dòng"]
    K --> L["Gửi riêng dòng lỗi như thao tác bổ sung"]
    L --> M["Xác nhận kết quả bổ sung"]
    M --> N{"Còn dòng chưa hoàn tất?"}
    N -->|Có| I
    N -->|Không| O["Đối soát và đánh dấu đơn ACCEPTED"]
~~~~

### 9.1. Các checkpoint bắt buộc

- Trước khi tạo: xác định khóa nghiệp vụ và kiểm tra đơn đã tồn tại chưa.
- Sau khi validate: xác định mô hình partial hay atomic.
- Sau khi commit: đọc lại chứng từ đích để xác nhận dòng nào thực sự tồn tại.
- Trước khi gửi bù: kiểm tra dòng đó chưa được chấp nhận bởi một lần gửi khác.
- Sau khi gửi bù: xác nhận target line ID và trạng thái.
- Trước khi đóng đơn: đối chiếu đủ tất cả dòng thuộc phạm vi.

## 10. Khóa idempotency cho thao tác bổ sung

Một thao tác bổ sung phải có định danh riêng nhưng liên kết với đơn và dòng nguồn.

### 10.1. Thành phần khóa đề xuất

Một khóa thao tác bổ sung có thể kết hợp:

- Source system.
- Partner identity.
- Sales organization.
- Original order business key.
- Target order ID.
- Operation type: ADD_REJECTED_LINE hoặc tương đương.
- Source line ID.
- Correction/supplement version.

Message ID vẫn được lưu riêng cho từng lần truyền. Nếu cùng một thao tác bổ sung bị gửi lại với message ID mới, hệ thống vẫn nhận ra đó là cùng một hành động logic.

### 10.2. Quy tắc xử lý

| Tình huống | Hành động |
| --- | --- |
| Lần bổ sung chưa tồn tại | Xác thực và xử lý dòng vào đơn hiện hữu |
| Cùng supplement key, cùng payload | Trả lại kết quả đã lưu; không thêm dòng |
| Cùng supplement key, payload khác | Trả conflict; yêu cầu version/operation mới được duyệt |
| Dòng đã ACCEPTED trước khi bổ sung | Không thêm lại; trả trạng thái hiện tại |
| Không tìm thấy đơn đích | Chuyển reconciliation; không tự tạo đơn mới |
| Dòng đã bị hủy hoặc đóng | Từ chối bổ sung theo policy |
| Phản hồi chưa rõ kết quả | Tra cứu theo supplement key và target order trước khi retry |

Không tạo khóa mới mỗi lần retry. Nếu mỗi lần truyền tạo một supplement key mới, hệ thống không thể phân biệt gửi lại với một yêu cầu bổ sung mới.

## 11. Xử lý timeout, phản hồi đến muộn và trạng thái chưa rõ

Một tình huống khó là ERP đã lưu đơn hoặc dòng nhưng phản hồi bị mất trên đường về. Bên gửi không biết kết quả, còn hệ thống đích đã commit.

### 11.1. Quy tắc khi mất phản hồi

- Đánh dấu yêu cầu là PENDING_RECONCILIATION/UNKNOWN_OUTCOME.
- Giữ khóa nghiệp vụ và request reference.
- Tra cứu trạng thái tại hệ thống đích theo khóa nghiệp vụ hoặc target document ID nếu đã biết.
- Kiểm tra header và từng line.
- Chỉ gửi lại thao tác còn thiếu sau khi xác nhận trạng thái hiện tại.
- Không mặc định timeout nghĩa là transaction thất bại.

Bộ nhớ khóa tạm thời của middleware không đủ để chứng minh ERP chưa tạo chứng từ. Cần kiểm tra trạng thái đã commit ở hệ thống đích hoặc cơ chế idempotency bền vững do hệ thống đích cung cấp.

### 11.2. Phản hồi đến muộn

Nếu response của lần gửi ban đầu đến sau khi thao tác bổ sung đã hoàn tất, phải đối chiếu response với message ID, business key và version. Không để phản hồi cũ làm lùi trạng thái đơn hoặc dòng.

Ví dụ, dòng 20 đã được chấp nhận qua supplement, sau đó response cũ của lần gửi đầu báo dòng 20 bị từ chối. Response cũ chỉ là lịch sử của lần xử lý trước; trạng thái hiện tại vẫn phải dựa trên kết quả mới nhất đã được xác minh.

### 11.3. Tách ACK và kết quả nghiệp vụ

ACK đến trước response nghiệp vụ là bình thường. Lưu hai sự kiện riêng, không ghi đè một sự kiện lên sự kiện kia. Nếu đối tác chỉ gửi ACK mà không gửi business response trong SLA, tạo cảnh báo và truy vấn trạng thái thay vì đánh dấu hoàn tất.

## 12. Xử lý gửi đồng thời và tranh chấp

Hai request cùng khóa có thể đến gần như đồng thời, trước khi hệ thống ghi nhận đơn. Nếu chỉ kiểm tra khóa trong bộ nhớ cục bộ, cả hai request có thể cùng thấy “chưa tồn tại” và cùng tạo chứng từ.

### 12.1. Kiểm soát ở nơi commit

Cần một cơ chế bảo vệ bền vững tại ranh giới ghi nhận nghiệp vụ:

- Unique constraint hoặc idempotency registry có tính nguyên tử theo business key.
- Khóa phân tán/transactional guard nếu nền tảng hỗ trợ.
- Tra cứu lại target document sau khi có tranh chấp.
- Một request được quyền tạo; request còn lại chờ hoặc trả lại kết quả của request đầu.
- Kiểm tra trạng thái thực tế trong ERP trước khi kết luận.

Khóa của riêng iFlow hoặc middleware không chứng minh được SAP chưa ghi đơn nếu middleware bị restart hoặc trạng thái khóa hết hạn.

### 12.2. Tranh chấp ở cấp dòng

Hai thao tác bổ sung cho cùng line ID cũng phải được tuần tự hóa hoặc xử lý idempotent. Nếu cả hai cùng thêm line 20, chỉ một thao tác được ghi nhận; thao tác còn lại trả lại kết quả đã có hoặc conflict theo contract.

### 12.3. Không dùng thay đổi nội dung như retry

Nếu một request cùng khóa tạo nhưng số lượng M2 đổi từ 5 lên 6, đó là nội dung khác. Không tự cập nhật đơn do request create retry. Phải dùng quy trình change order/update có thẩm quyền, kiểm tra version và audit người sửa.

## 13. Xử lý lỗi mapping và dữ liệu dòng

### 13.1. Phân biệt lỗi có thể sửa và lỗi cuối cùng

| Loại lỗi | Ví dụ | Cách xử lý |
| --- | --- | --- |
| Mapping chưa có | M2 chưa map tới item đích | Data Owner xác minh, cập nhật mapping, gửi bù dòng |
| UoM không hợp lệ | Không có quy đổi đơn vị | Xác minh item/UoM, không tự đoán |
| Thiếu dữ liệu bắt buộc | Thiếu plant hoặc ngày giao | Yêu cầu nguồn bổ sung theo contract |
| Dữ liệu nghiệp vụ không hợp lệ | Item bị khóa hoặc không bán | Kiểm tra policy; có thể reject cuối |
| Sai quyền | Đối tác không được đặt hàng cho VN01 | Xử lý quyền/định danh, không retry vô hạn |
| Xung đột nội dung | Cùng khóa nhưng quantity khác | Dùng quy trình sửa đổi, không coi là retry |
| Không tìm thấy đơn đích | Supplement tham chiếu sai SO | Giữ chờ, tra cứu và đối soát |

### 13.2. Mapping được sửa không có nghĩa phải gửi lại toàn đơn

Khi chỉ M2 thiếu mapping, cập nhật mapping cho M2 và gửi đúng dòng liên quan. Không thay đổi mapping hoặc payload của M1 đã được ghi nhận. Nếu mapping thay đổi có ảnh hưởng tới dòng đã chấp nhận, phải đánh giá riêng và dùng quy trình sửa đơn có thẩm quyền.

### 13.3. Bảo toàn dữ liệu gốc

Lưu mã hàng nguồn, mã hàng đích, mapping version, UoM, quantity, price, currency và lỗi ban đầu. Điều này giúp giải thích vì sao dòng bị từ chối và vì sao được chấp nhận sau khi sửa.

## 14. Đối soát kết quả ở cấp đơn và cấp dòng

### 14.1. Đối soát cấp đơn

- Một khóa nghiệp vụ tạo tối đa một đơn trong phạm vi contract.
- Target order ID được lưu và trả về cho đúng đối tác.
- Tổng giá trị đơn bằng tổng giá trị các dòng cuối cùng được chấp nhận.
- Trạng thái header phản ánh trạng thái các dòng.
- Đơn không bị đóng khi còn dòng đang chờ xử lý, trừ khi policy cho phép đóng phần còn lại.

### 14.2. Đối soát cấp dòng

Với mỗi dòng nguồn, cần có đúng một kết quả cuối hoặc một trạng thái chờ có owner:

- Source line ID.
- Target order ID và target line ID.
- Item source/target.
- Quantity/UoM và đơn giá/tiền tệ.
- Accepted/rejected/supplemented status.
- Message ID và supplement ID.
- Reason code và mapping version.
- Thời điểm xử lý và người/hệ thống thực hiện.

### 14.3. Phương trình kiểm soát

Với đơn có partial acceptance:

~~~~text
Original lines in scope
= Accepted initially
+ Rejected and awaiting correction
+ Rejected finally
+ Excluded/cancelled with approval

Final accepted lines
= Accepted initially
+ Accepted through valid supplement
~~~~

Không cộng một dòng đã được chấp nhận ban đầu thêm lần nữa khi nhận response của lần gửi lại. Phải đối chiếu theo source line ID và target line ID, không chỉ cộng tổng số dòng.

## 15. Bài tập thực hành: EDI-12 và PO-4712

### 15.1. Bối cảnh

Đối tác gửi tệp EDI-12 chứa PO-4712 với hai dòng như sau:

| Dòng nguồn | Mã hàng | Số lượng | Đơn giá | Giá trị |
| --- | --- | ---: | ---: | ---: |
| 10 | M1 | 3 chiếc | 100.000 VND | 300.000 VND |
| 20 | M2 | 5 chiếc | 80.000 VND | 400.000 VND |
| **Tổng** | | **8 chiếc** | | **700.000 VND** |

Giả định contract cho phép partial acceptance và bổ sung dòng bị từ chối vào đơn đã tạo.

### 15.2. Diễn biến

| Giờ | Sự kiện | Kết quả cần ghi nhận |
| --- | --- | --- |
| 10:00 | ACK-12 xác nhận tệp EDI-12 đã tới | Chỉ là xác nhận vận chuyển/nhận tệp |
| 10:02 | ORD-12 trả kết quả nghiệp vụ | Đơn SO-8201 được tạo; dòng 10 nhận 300.000; dòng 20 bị từ chối do thiếu mapping M2 |
| 10:10 | Mapping M2 được sửa và gửi bù dòng 20 | Thao tác bổ sung tham chiếu SO-8201, giá trị 400.000 |
| Sau đó | Phát lại cùng mã bổ sung | Trả kết quả đã có; không tạo dòng thứ ba |

### 15.3. Kết quả cuối

- Có đúng **một đơn đích SO-8201**.
- Dòng 10 vẫn được giữ nguyên: 3 chiếc M1, 300.000 VND.
- Dòng 20 được bổ sung một lần: 5 chiếc M2, 400.000 VND.
- Tổng đơn cuối cùng: 8 chiếc, 700.000 VND.
- Không có đơn thứ hai và không có dòng thứ ba.
- Lịch sử vẫn thể hiện dòng 20 đã bị từ chối ban đầu và được chấp nhận qua thao tác bổ sung.

Nếu contract yêu cầu nguyên đơn, lần xử lý đầu không được tạo chứng từ. Khi đó phải sửa mapping trước, gửi lại toàn bộ PO-4712 và xác nhận chỉ một đơn được tạo. Không trộn hai mô hình trong cùng một luồng.

## 16. Kiểm thử SIT/UAT

### 16.1. Bộ test case tham chiếu

| Test ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| PART-01 | Gửi EDI-12 với M1 hợp lệ, M2 thiếu mapping | SO-8201 được tạo; line 10 ACCEPTED, line 20 REJECTED_REPAIRABLE |
| PART-02 | Chỉ nhận ACK-12, chưa có ORD-12 | Không đánh dấu đơn hoàn tất; chờ business response |
| PART-03 | Sửa M2 và gửi riêng line 20 vào SO-8201 | Line 20 được thêm vào đơn hiện hữu; line 10 không thay đổi |
| PART-04 | Phát lại cùng supplement ID và payload | Trả kết quả đã xử lý; không tạo dòng thứ ba |
| PART-05 | Gửi lại nguyên PO sau partial acceptance | Hệ thống tra cứu đơn hiện hữu; không tạo SO thứ hai hoặc lặp line 10 |
| PART-06 | Cùng supplement ID nhưng quantity/payload khác | Trả conflict; yêu cầu thao tác/version mới được phê duyệt |
| PART-07 | Timeout sau khi ERP đã commit dòng bổ sung | Tra cứu SO/line theo khóa; không gửi lặp mù |
| PART-08 | Hai supplement cùng thêm line 20 đồng thời | Chỉ một line 20 được ghi nhận |
| PART-09 | Response từ lần gửi đầu đến sau khi line 20 đã bổ sung | Không làm lùi trạng thái hiện tại |
| PART-10 | Đối tác B gửi cùng số PO nhưng partner identity khác | Tạo đơn độc lập; không trả số đơn của đối tác A |
| PART-11 | Contract atomic, một dòng không hợp lệ | Không tạo đơn hoặc dòng nào; trả lỗi toàn đơn |
| PART-12 | Mapping M2 sửa nhưng source line 10 không đổi | Chỉ bổ sung line 20; line 10 giữ nguyên target reference |

### 16.2. Các điểm cần kiểm thử sâu

- ACK vận chuyển và ORD nghiệp vụ được lưu riêng.
- Business key có đủ source system, partner, sales organization, operation và PO number.
- Message ID mới không tạo yêu cầu nghiệp vụ mới.
- Khóa dòng ổn định qua các lần gửi.
- Supplement ID không đổi khi retry cùng một thao tác.
- Cùng khóa nhưng payload khác được xử lý như conflict/change request.
- Hệ thống đích là nơi xác nhận đơn và dòng đã commit.
- Partial acceptance và atomic behavior không bị trộn.
- Response cũ không ghi đè trạng thái mới.
- Tổng số dòng, số lượng và giá trị cuối cùng đối soát đúng.

### 16.3. Tiêu chí nghiệm thu

Có thể nghiệm thu khi:

1. Mỗi business key chỉ tạo một đơn theo contract.
2. Mỗi source line được liên kết tới đúng target line hoặc có exception rõ ràng.
3. Dòng đã ACCEPTED không bị tạo lại khi xử lý dòng lỗi khác.
4. Dòng bị từ chối chỉ được gửi bù theo thao tác được hỗ trợ.
5. Retry cùng supplement không tạo duplicate.
6. ACK không bị hiểu nhầm là business acceptance.
7. Timeout/unknown outcome được tra cứu trước khi gửi lại.
8. Header state phản ánh đúng line state.
9. Có log, correlation, target reference và mapping version.
10. Đối tác, ERP owner và QA xác nhận kết quả.

## 17. Giám sát và vận hành sau go-live

### 17.1. Metrics cần theo dõi

- Số đơn partial acceptance theo đối tác.
- Số dòng bị từ chối theo reason code.
- Tuổi của dòng đang chờ bổ sung.
- Tỷ lệ bổ sung thành công.
- Số lần gửi lại và tỷ lệ duplicate bị chặn.
- Số yêu cầu unknown outcome cần reconciliation.
- Số đơn có header state không khớp line state.
- Số lỗi mapping M1/M2 hoặc master data khác.
- Thời gian từ ACK tới business response.
- Thời gian từ reject tới supplement accepted.

### 17.2. Runbook xử lý

Khi có đơn partial:

1. Tra cứu theo business key và partner.
2. Xác định target order ID đã tạo hay chưa.
3. Đọc business response và trạng thái từng dòng.
4. Xác định reason code của dòng bị từ chối.
5. Giao Data Owner sửa mapping/dữ liệu.
6. Xác nhận dòng đã accepted không bị gửi lại.
7. Tạo supplement operation ID ổn định.
8. Gửi bù đúng dòng và lưu response.
9. Đối soát số dòng và giá trị.
10. Đóng case khi header và toàn bộ line state phù hợp.

Không để tác vụ nền và nhân viên vận hành cùng xử lý một exception mà không có ownership/lock. Một người hoặc một process phải chịu trách nhiệm cho từng dòng đang chờ.

### 17.3. Bằng chứng vận hành

Lưu:
- Original business key và source line ID.
- Message ID của từng lần truyền.
- ACK và business response riêng biệt.
- Target order ID/line ID.
- Mapping version và reason code.
- Supplement operation ID và payload hash/version.
- Thời điểm gửi, nhận và xử lý.
- Trạng thái trước/sau.
- Người xác nhận và quyết định ngoại lệ.

Không ghi dữ liệu nhạy cảm hoặc toàn bộ payload không cần thiết vào log. Dùng ID tham chiếu và phân quyền truy cập chi tiết.

## 18. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Coi ACK nhận tệp là đơn đã được chấp nhận | Bỏ sót dòng lỗi | Chờ business response theo từng dòng |
| Gửi lại nguyên đơn sau partial acceptance | Tạo đơn/dòng trùng | Tra cứu target order và gửi bù phần lỗi |
| Dùng message ID làm khóa nghiệp vụ | Mỗi retry thành một đơn mới | Tách business key và transmission ID |
| Dùng số PO đơn lẻ làm khóa | Hai đối tác bị nhầm đơn | Bao gồm source system, partner, sales org và operation |
| Chỉ lưu trạng thái header | Không biết dòng nào được ghi nhận | Theo dõi line state riêng |
| Dùng cùng khóa cho payload đã thay đổi | Ghi đè thay đổi không được phép | Conflict và change process |
| Gửi bù nhưng không tham chiếu đơn đích | Có thể tạo đơn mới | Gắn target order ID và original business key |
| Dựa vào cache middleware để kết luận chưa commit | Tạo trùng sau restart/timeout | Tra cứu trạng thái ở hệ thống đích |
| Không xử lý response đến muộn | Trạng thái bị lùi | Version và event/response ordering |
| Trộn partial và atomic contract | Hai bên hiểu khác về chứng từ đã tạo | Chốt commit semantics trong interface specification |
| Không đối soát sau bổ sung | Thiếu hoặc thừa dòng vẫn được đóng | Đối chiếu source line với target line |

## 19. Bộ hồ sơ bàn giao và checklist

### 19.1. Hồ sơ thiết kế

1. Interface specification, mô hình partial hoặc atomic.
2. Business key, line key, message ID và supplement idempotency key.
3. Data contract cho ACK, business response và line result.
4. Bảng trạng thái header, line, transmission và supplement.
5. Quy tắc mapping và reason code.
6. Quy trình gửi bù, timeout, retry, replay và reconciliation.
7. Quy tắc thay đổi đơn và version control.
8. Test case SIT/UAT và bằng chứng kết quả.
9. Runbook, metrics, alert và owner.
10. Quy trình exception và sign-off.

### 19.2. Checklist phê duyệt

- [ ] Hợp đồng xác định rõ partial acceptance hay atomic all-or-nothing.
- [ ] ACK kỹ thuật tách khỏi phản hồi nghiệp vụ.
- [ ] Kết quả nghiệp vụ có trạng thái ở cấp đơn và cấp dòng.
- [ ] Business key có source system, partner, tổ chức và loại thao tác.
- [ ] Message ID không được dùng thay business key.
- [ ] Source line ID ổn định và có target line reference.
- [ ] Dòng ACCEPTED không bị gửi lại khi xử lý dòng REJECTED.
- [ ] Supplement tham chiếu đơn hiện hữu và chỉ chứa dòng được phép bổ sung.
- [ ] Cùng supplement ID/payload retry không tạo dòng mới.
- [ ] Cùng key nhưng payload khác được xử lý như conflict/change request.
- [ ] Unknown outcome được tra cứu ở hệ thống đích trước retry.
- [ ] Response đến muộn không làm lùi trạng thái.
- [ ] Gửi đồng thời được kiểm soát tại ranh giới commit.
- [ ] Có đối soát số đơn, số dòng, số lượng, giá trị và trạng thái.
- [ ] Có owner xử lý mapping/reject và SLA cho dòng đang chờ.
- [ ] Có log và bằng chứng đủ để truy vết từ tệp tới đơn/dòng đích.
- [ ] Process Owner, đối tác, ERP owner, Integration và QA ký xác nhận.

**Điểm cần ghi nhớ:** khi hợp đồng cho phép chấp nhận một phần, một đơn có thể đã tồn tại dù một số dòng còn bị từ chối. Hệ thống phải giữ nguyên các dòng đã ghi nhận, xác định đúng dòng lỗi và gửi bù vào đơn hiện hữu bằng một thao tác có khóa idempotency riêng. ACK chỉ xác nhận nhận thông điệp; kết quả nghiệp vụ phải xác nhận từng dòng. Khi business key, line key, trạng thái và đối soát được thiết kế rõ, việc xử lý phần lỗi không làm phát sinh đơn hoặc dòng trùng.

