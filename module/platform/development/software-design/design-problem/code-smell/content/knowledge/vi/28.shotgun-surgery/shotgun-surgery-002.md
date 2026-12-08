# Dùng lịch sử thay đổi để tìm quy tắc bị phân tán

> **Chương:** Thay đổi phân tán  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL` — học nhận diện những code smell như Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery để phát hiện rủi ro về trách nhiệm và khả năng bảo trì; kiểm chứng bằng ngữ cảnh, test và chỉ số rồi chọn kỹ thuật refactoring phù hợp thay vì sửa máy móc.

Một yêu cầu tưởng như nhỏ — “rút ngắn thời hạn hủy đơn tiêu chuẩn từ 24 giờ xuống 12 giờ” — có thể kéo theo các bản sửa tại API dành cho khách hàng, công cụ hỗ trợ, worker tự động và nhiều test. Nếu mỗi thành phần đang tự tính điều kiện `now - placedAt <= window`, người sửa phải nhớ cập nhật tất cả các bản sao. Bỏ quên một nơi khiến cùng một đơn có thể được phép hủy từ kênh này nhưng bị từ chối ở kênh khác.

Đó là kiểu rủi ro mà code smell **Shotgun Surgery** (thay đổi phân tán) muốn cảnh báo: **một lý do thay đổi** buộc người phát triển thực hiện **nhiều chỉnh sửa nhỏ ở nhiều vị trí**, thường vì kiến thức hoặc trách nhiệm chưa có nơi sở hữu rõ ràng.

Tuy nhiên, việc một commit chạm mười file **không đủ chứng minh** Shotgun Surgery. Thêm một tính năng có thể chính đáng phải cập nhật domain, API schema, UI, migration, tài liệu và test. Một formatter hoặc chiến dịch đổi tên cũng có thể chạm hàng trăm file mà không liên quan tới quy tắc bị phân tán.

Bài học này sử dụng **lịch sử thay đổi (Git history)** như nguồn bằng chứng: điều tra những lần thay đổi mang cùng ý định, xem **những đoạn nào thường xuyên được sửa cùng nhau**, kiểm tra ngữ nghĩa từng diff, rồi xác định quy tắc nào đang bị sao chép hoặc đặt sai chỗ. Kết quả cần có không phải một biểu đồ đẹp về file cùng thay đổi, mà là **giả thuyết về quyền sở hữu quy tắc, test để xác minh và phương án refactoring có kiểm soát**.

Đây là một bài học phương pháp, không phải báo cáo phân tích Git của một repository có thật. Mọi hash commit, đường dẫn ví dụ và thống kê bên dưới đều **được dựng để minh họa**, không phải kết quả đã truy vấn từ dự án của người học.

Sau bài học, bạn có thể:

- Phân biệt **Shotgun Surgery**, **Duplicate Code** và **Divergent Change** bằng lý do thay đổi.
- Khai thác `git log`, `git show`, `git blame`, `git log -S/-G` và lịch sử file để tìm bằng chứng phân tán.
- Lập **ma trận commit × điểm chứa quy tắc**, phân loại các thay đổi đồng thời do cùng chính sách với thay đổi đồng thời do hạ tầng hoặc formatting.
- Sử dụng chỉ số **co-change**, số nơi cần sửa và Jaccard ở mức hỗ trợ điều tra, không suy luận nguyên nhân chỉ từ tương quan.
- Nhận diện những phản chứng như policy khác nhau theo kênh, version lịch sử và quyền override.
- Chuyển **một quy tắc chung đã xác minh** về nơi có trách nhiệm, giữ các hợp đồng khác biệt ở từng caller.
- Viết test TypeScript/Vitest cho kết quả, điều kiện biên, thứ tự lỗi và tác dụng phụ trước/sau refactoring.
- Đánh giá thay đổi bằng các kịch bản lịch sử giả định và dữ liệu bảo trì, không chỉ bằng số file giảm.

## 1. Vì sao lịch sử thay đổi hữu ích hơn chỉ nhìn một file?

Khi đọc một file, ta thấy cấu trúc **hiện tại**. Nhưng Shotgun Surgery liên quan tới **động lực thay đổi**: một quyết định mới đã từng khiến đội sửa ở đâu, sửa vì điều gì, và chỗ nào bị bỏ sót.

Xem hai nhóm commit:

- **Nhóm A:** đổi hạn hủy đơn 48 → 24 giờ, sửa cùng biểu thức tính thời hạn ở Customer API, Support API và batch worker.
- **Nhóm B:** thêm cột `cancellationReason` vào database, request schema, response mapper, UI và test.

Cả hai đều có thể sửa nhiều file. Nhưng nhóm A gợi ý **một luật hủy được cài riêng ở nhiều nơi**; nhóm B có thể là **hợp đồng dữ liệu xuyên các tầng** được triển khai đúng trách nhiệm. Không thể kết luận chỉ từ kích thước diff.

### Mẫu quan sát ba tầng

| Tầng bằng chứng | Ta thấy gì? | Điều vẫn chưa biết |
| --- | --- | --- |
| **Code hiện tại** | Ba hàm đều so sánh `nowMs - placedAtMs` với một cửa sổ thời gian | Chúng có thực sự dùng **cùng chính sách** không? |
| **Git history** | Những commit đổi thời hạn thường chạm cả ba hàm | Có phải do luật chung hay do PR format/refactor lớn? |
| **Nghiệp vụ + test + caller** | Ba kênh được xác nhận áp dụng chính sách hủy tiêu chuẩn | Có override hợp lệ, ngoại lệ phiên bản hay auth riêng không? |

Chỉ khi ghép đủ ba tầng ta mới có cơ sở đề xuất **một nguồn có thẩm quyền cho quy tắc**.

### Shotgun Surgery khác các smell lân cận

| Smell | Câu hỏi chính | Dấu hiệu trong history |
| --- | --- | --- |
| **Shotgun Surgery** | Một lý do thay đổi phải sửa **nhiều nơi**? | Nhiều file/module cùng sửa do một yêu cầu nhỏ |
| **Divergent Change** | **Một nơi** bị sửa vì quá nhiều lý do không liên quan? | Một class xuất hiện trong nhiều loại commit độc lập |
| **Duplicate Code** | Có cùng phép tính/chuỗi lệnh được sao chép không? | Một bug/công thức được sửa lặp ở nhiều bản sao |
| **Feature Envy/Misplaced Behavior** | Quy tắc đang ở nơi khác với dữ liệu/người sở hữu? | Nhiều caller thay đổi khi một bất biến của entity đổi |
| **Long Method/Large Class** | Cách đóng gói có làm khó hiểu một trách nhiệm? | Một thay đổi nhỏ phải động vào nhiều nhánh trong một method/class |
| **Repeated Conditionals** | Cùng một mã kiểu bị xét ở nhiều nơi? | Thêm một biến thể buộc bổ sung nhiều `case` |

Các smell có thể cùng tồn tại: quy tắc bị nhân bản là **Duplicate Code**, vì thế một yêu cầu phải sửa nhiều bản sao và dẫn tới **Shotgun Surgery**. Nhưng **cùng thay đổi** không đồng nghĩa **cùng một quy tắc**.

## 2. Xác định “một lý do thay đổi” trước khi đếm commit

Điểm bắt đầu tốt không phải “file nào được sửa nhiều nhất?”, mà là một câu hỏi có nghĩa:

> Khi chính sách hủy đơn tiêu chuẩn đổi, có bao nhiêu nơi phải hiểu và sửa công thức quyết định một đơn còn được hủy?

Lý do thay đổi có thể là:

- Đổi **cửa sổ hủy tiêu chuẩn** từ 48 giờ thành 24 giờ.
- Đổi **mốc biên**: đúng 24 giờ vẫn được hủy hay đã hết hạn?
- Thêm **trạng thái không được hủy** sau khi giao cho hãng vận chuyển.
- Thêm **ngoại lệ cho đơn đã có booking** theo một chính sách riêng.
- Điều chỉnh **thông báo UI** về hạn hủy mà không đổi luật backend.

Ba thay đổi đầu có thể cùng thuộc một **policy cốt lõi**; hai thay đổi sau cần phân tích để biết chúng thực sự thuộc cùng policy hay không.

### Từ yêu cầu nghiệp vụ sang các “decision point”

Ghi danh sách những nơi **tự quyết định** điều kiện, thay vì liệt kê mọi file có từ `cancel`:

1. Customer API có `if (status !== "PLACED")` và so sánh thời hạn.
2. Cổng hỗ trợ tự phục vụ có cùng hai điều kiện.
3. Worker kiểm tra đơn còn đủ điều kiện hủy tự động theo cùng chính sách.
4. UI chỉ hiển thị nút hủy dựa trên snapshot server, **không** nên là nguồn có thẩm quyền.
5. Repository chỉ tải/lưu đơn; event publisher chỉ phát sự kiện, **không** tự tính thời hạn.
6. Test khẳng định các điều kiện; test sửa cùng policy là cần thiết, **không phải bản sao trách nhiệm runtime**.

Bảng này giúp không nhầm một thay đổi **nhiều tầng cần thiết** với nhiều nơi **cùng tự triển khai một quyết định**.

## 3. Thu thập bằng chứng Git: tìm commit, đọc diff, lần theo dòng

Các lệnh dưới đây **chỉ là ví dụ để người học chạy trong repository được phép**; bài học này không chạy Git hay đọc repository nào ngoài phạm vi bài được giao. Thay `src/...` bằng những đường dẫn đúng của dự án, điều chỉnh thời gian theo giai đoạn có dữ liệu phù hợp.

### 3.1. Tìm những thay đổi theo thời gian

```bash
# Danh sách commit và file thay đổi trong vùng mã liên quan.
git log --since="2026-01-01" --date=short \
  --pretty=format:'%h %ad %s' --name-only -- src/orders/

# Xem diff của một commit nghi có thay đổi nghiệp vụ.
git show --stat --oneline 8f31a21
git show --format=fuller 8f31a21 -- src/orders/
```

Ví dụ sử dụng cách xuống dòng `\` thường gặp trong shell kiểu Bash. Trong PowerShell, hãy **viết lệnh trên một dòng** hoặc dùng cú pháp nối dòng của PowerShell, không sao chép dấu `\` để nối dòng như Bash.

Mục tiêu của `git show` là tìm **đoạn code cụ thể** cùng thay đổi: điều kiện, hằng số, error mapping, test và lý do trong commit/PR. Một commit chạm cả API, worker và test nhưng **chỉ đổi tên method** không phải bằng chứng quy tắc bị sao chép.

### 3.2. Tìm commit thay đổi một chuỗi hoặc một biểu thức

```bash
# Pickaxe: commit làm thay đổi số lần xuất hiện chuỗi này.
git log -S 'CANCELLATION_WINDOW_MS' -- src/orders/

# Regex trong diff: các dòng thay đổi phù hợp pattern.
git log -G 'placedAtMs|WINDOW_EXPIRED' -- src/orders/
```

Sự khác nhau đáng nhớ:

- `-S "text"` tìm các thay đổi làm **tăng/giảm số lần xuất hiện** của chuỗi; nếu sửa cách dùng nhưng tổng số lần xuất hiện không đổi, có thể không được trả về.
- `-G "regex"` tìm diff có **dòng thêm/xóa** khớp biểu thức; hữu ích khi nhiều tên hằng số hoặc biến thể cú pháp xuất hiện.
- Cả hai **không tự hiểu ý nghĩa nghiệp vụ**, không bắt hết mọi thay đổi qua rename, generated code hoặc policy ở hệ thống khác.

Không nên chỉ tìm `24 * 60 * 60 * 1000`: một nơi có thể dùng `Duration.ofHours(24)`, nơi khác dùng config key `cancel_window_hours`. Cần lần theo **khái niệm** và mapping, không chỉ literal.

### 3.3. Tìm ai đã chỉnh một đoạn và lý do trong bối cảnh

```bash
# Dòng 15-35 chỉ để minh họa; xác định phạm vi thực tế.
git blame -L 15,35 -- src/orders/customer-cancel.ts

# Xem lịch sử một file, theo dõi rename khi có thể.
git log --follow -- src/orders/customer-cancel.ts
```

`git blame` cho biết **commit gần nhất chạm dòng hiện tại** theo cách Git truy vết được, **không chứng minh người đó tạo ra quy tắc** hay vì sao quyết định đúng. Dòng có thể được move, format, squash, cherry-pick hoặc sinh tự động. Đọc commit/PR/ticket và phần code xung quanh trước khi kết luận.

### 3.4. Quan sát thay đổi theo file hay theo vùng code?

- **Cấp file:** “API file và support file thường đổi cùng nhau” — dễ tìm, nhưng có nhiều nhiễu.
- **Cấp method/hunk:** “Hai biểu thức xét `placedAtMs` được sửa cùng một cách” — bằng chứng mạnh hơn.
- **Cấp quyết định nghiệp vụ:** “Cả hai áp cùng cửa sổ hủy tiêu chuẩn” — cần kiểm chứng với owner/test.
- **Cấp hành vi runtime:** “Hai kênh chấp nhận/từ chối đúng cùng mốc biên” — cần test.

Vì vậy, bắt đầu ở cấp file để **khoanh vùng**, rồi đọc diff ở cấp method và so với hợp đồng. Đừng coi một heatmap đồng thay đổi là kết luận tự động.

## 4. Ví dụ lịch sử thay đổi: cùng một quyết định xuất hiện nhiều nơi

Giả sử repository minh họa có các vị trí sau:

| Ký hiệu | Vị trí | Trách nhiệm hợp lý |
| --- | --- | --- |
| **A** | `customer-cancel.ts` | Xác thực và điều phối yêu cầu của khách |
| **B** | `support-self-service-cancel.ts` | Điều phối hủy chuẩn tại kênh hỗ trợ |
| **C** | `auto-cancel-worker.ts` | Chọn công việc theo cùng điều kiện đủ chuẩn |
| **D** | `order-repository.ts` | Đọc/ghi dữ liệu đơn |
| **E** | `cancel-policy.test.ts` | Bảo vệ quy tắc và các mốc biên |
| **F** | `cancel-ui.ts` | Hiển thị thông tin/nút thao tác theo kết quả backend |

Các commit dưới đây là **dữ liệu giả lập** để học cách phân tích; hash và ngày không tham chiếu một Git repository có thật.

| Commit minh họa | Ý định thay đổi | A | B | C | D | E | F |
| --- | --- | :---: | :---: | :---: | :---: | :---: | :---: |
| `8f31a21` | Đổi thời hạn chuẩn 48 → 24 giờ | ✓ | ✓ | ✓ |  | ✓ | ✓ |
| `2be0d64` | Sửa sai mốc đúng 24 giờ | ✓ | ✓ | ✓ |  | ✓ |  |
| `6cd91af` | Ngăn hủy đơn đã SHIPPED | ✓ | ✓ | ✓ |  | ✓ | ✓ |
| `d4a39f0` | Chạy formatter/đổi tên trong cả module | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| `f313dc0` | Cho nhân viên hỗ trợ có override đặc biệt |  | ✓ |  |  | ✓ |  |
| `13eac21` | Thay mapping dữ liệu repository |  |  |  | ✓ | ✓ |  |

### Kết luận nào được phép rút ra?

- Ba commit đầu là **ứng viên mạnh**: cùng một thay đổi quy tắc chạm A/B/C, và E/F đổi để phản ánh kết quả. Cần đọc **hunks** xác nhận A/B/C tự chứa cùng biểu thức.
- Commit formatter có tất cả cột được đánh dấu nhưng **không chứng minh** nghiệp vụ phân tán; nên loại khỏi nhóm nghiên cứu policy.
- Commit override hỗ trợ chỉ sửa B không có nghĩa B “bị quên” hay sai. Nó là **chính sách khác theo quyền/kênh** nếu hợp đồng xác nhận.
- Repository chỉ có thể cần đổi khi schema thay; **không nên** ép mọi bản sửa D vào cùng một refactoring policy.
- Test E xuất hiện cùng policy change là **đúng và cần thiết**, không phải trách nhiệm nghiệp vụ bị nhân bản.
- UI F có thể cần thay copywriting/visibility; điều này không chứng minh UI phải sở hữu công thức hủy.

Điểm trọng yếu là **phân loại lý do và hunk**. Không lấy “A, B, C thường cùng xuất hiện” làm bằng chứng duy nhất để gom code.

## 5. Ma trận đồng thay đổi giúp đặt câu hỏi, không trả lời thay con người

Một số công cụ phân tích repository có thể tạo đồ thị **co-change**: mỗi đỉnh là file/module, cạnh nối hai đỉnh nếu thường xuất hiện trong cùng commit. Đồ thị là cách tìm nơi cần xem xét, nhưng không biết **nguyên nhân**.

### 5.1. Một sơ đồ phác thảo

```mermaid
flowchart LR
    R["Một yêu cầu: đổi chính sách hủy chuẩn"] --> A["Customer API: tự tính cửa sổ"]
    R --> B["Support self-service: tự tính cửa sổ"]
    R --> C["Auto-cancel worker: tự tính cửa sổ"]
    A --> X["Rủi ro bỏ sót/không nhất quán"]
    B --> X
    C --> X
    R --> T["Tests, UI, tài liệu: cập nhật hợp đồng"]
```

Ở đây A/B/C là **điểm chứa quyết định**, còn cập nhật test/UI có thể là **hệ quả hợp lệ** của việc thay đổi contract. Đừng dùng mục tiêu “một commit chỉ được sửa một file” để đánh giá thiết kế.

### 5.2. Một chỉ số minh họa: Jaccard của co-change

Giả sử trong **12 commit đã được lọc theo chủ đề hủy chuẩn**, A xuất hiện trong 7 commit, B trong 6 commit và cả A lẫn B cùng xuất hiện trong 5 commit.

\[
J(A,B) = \frac{|C_A \cap C_B|}{|C_A \cup C_B|}
       = \frac{5}{7 + 6 - 5}
       = \frac{5}{8} = 0{,}625
\]

Trong đó `C_A` và `C_B` là tập các commit **đã chọn** có chạm A/B. Tỷ lệ 0,625 chỉ nói rằng **hai file hay cùng xuất hiện trong tập đang xét**. Nó không chứng minh công thức bị sao chép, không suy ra nguyên nhân hay lợi ích chắc chắn nếu gom file.

**Khi dùng chỉ số này cần ghi rõ:**

- Chọn khoảng thời gian nào và vì sao?
- Có tính merge, revert, squash, generated code và formatter không?
- Một commit lớn có thể “kết nối” mọi file không?
- Dữ liệu có bị thiếu vì shallow clone, repository migration hoặc lịch sử bị rewrite không?
- Commit được lọc theo **ý định nghiệp vụ** hay chỉ theo từ khóa?
- Một file lớn có bị sửa thường xuyên do nhiều lý do không liên quan?

Có thể so sánh thêm **độ rộng thay đổi** (bao nhiêu component phải sửa trong một policy change), **churn**, số bug bỏ sót nhánh và test flakiness. Nhưng tất cả đều là **tín hiệu hỗ trợ**, không phải ngưỡng tự động kết luận.

## 6. Đọc diff ở cấp quy tắc: bản sao nào thật sự tương đương?

Giả sử sau khi đọc history, ta xác nhận ba đường thực thi A/B/C đều áp dụng **một hợp đồng hủy đơn tiêu chuẩn**:

1. Chỉ trạng thái `PLACED` đủ điều kiện.
2. Khoảng thời gian kể từ khi đặt đơn **không vượt quá** 24 giờ.
3. **Đúng 24 giờ vẫn được hủy**.
4. Khi trạng thái không hợp lệ, đường API trả lỗi trạng thái trước lỗi thời hạn.
5. Worker chỉ cần quyết định **đủ điều kiện hay không**, không trả HTTP error.
6. Ủy quyền và quyền override của nhân viên là **hợp đồng khác**, không thuộc phép kiểm tra chung này.

Ta sẽ viết TypeScript để quan sát những điểm phân tán.

### 6.1. Kiểu dữ liệu cho ca nghiên cứu

```ts
type OrderStatus = "PLACED" | "SHIPPED" | "CANCELLED";

type OrderSnapshot = Readonly<{
  id: string;
  placedAtMs: number;
  status: OrderStatus;
}>;

const CANCELLATION_WINDOW_MS = 24 * 60 * 60 * 1000;
```

Giả định `placedAtMs` và `nowMs` là Unix milliseconds hợp lệ, bản ghi đã được parse/validate ở boundary và clock được lấy đúng lúc. Ví dụ chưa định nghĩa chính sách cho timestamp trong tương lai; nếu muốn thêm validation `nowMs < placedAtMs`, đó là **thay đổi nghiệp vụ riêng**, không phải bước làm sạch code tự động.

### 6.2. Trước: hai kênh cùng tự kiểm tra rồi ném lỗi

```ts
function assertWebCancellationBefore(
  order: OrderSnapshot,
  nowMs: number
): void {
  if (order.status !== "PLACED") {
    throw new Error("Order is not cancellable");
  }
  if (nowMs - order.placedAtMs > CANCELLATION_WINDOW_MS) {
    throw new Error("Cancellation window expired");
  }
}

function assertSupportSelfServiceBefore(
  order: OrderSnapshot,
  nowMs: number
): void {
  if (order.status !== "PLACED") {
    throw new Error("Order is not cancellable");
  }
  if (nowMs - order.placedAtMs > CANCELLATION_WINDOW_MS) {
    throw new Error("Cancellation window expired");
  }
}
```

Hai hàm có tên khác vì ở hai kênh, nhưng logic nghiệp vụ **giống hệt theo hợp đồng đã được xác minh**. Nếu chính sách đổi 24 → 12 giờ, sửa một hàm rồi quên hàm kia sẽ tạo hành vi khác nhau.

### 6.3. Trước: worker lặp điều kiện dưới dạng Boolean

```ts
function canAutoCancelBefore(
  order: OrderSnapshot,
  nowMs: number
): boolean {
  return order.status === "PLACED"
    && nowMs - order.placedAtMs <= CANCELLATION_WINDOW_MS;
}
```

Worker không dùng `throw`; nó cần `true/false` để chọn một đơn cho bước tiếp theo. Nếu chỉ tìm code text giống nhau, có thể **bỏ sót bản sao này** vì biểu thức dùng `<=` và AND thay vì `>` cùng hai nhánh lỗi.

Đây là lý do xem history và **ngữ nghĩa** quan trọng: cùng một chính sách có thể được diễn đạt dưới nhiều hình dạng khác nhau.

### 6.4. Ma trận cần bảo vệ

| Order | Thời điểm | API web/support | Worker |
| --- | --- | --- | --- |
| `PLACED` | Trước hạn | Chấp nhận | `true` |
| `PLACED` | Đúng `placedAt + 24h` | Chấp nhận | `true` |
| `PLACED` | `placedAt + 24h + 1ms` | `Cancellation window expired` | `false` |
| `SHIPPED` | Trước hạn | `Order is not cancellable` | `false` |
| `CANCELLED` | Trước hạn | `Order is not cancellable` | `false` |
| `SHIPPED` | Quá hạn | **Lỗi trạng thái trước** | `false` |

Hai đường API có **hợp đồng lỗi**, worker có **hợp đồng lựa chọn**, nhưng tất cả chia sẻ một **quyết định đủ điều kiện**. Không buộc tất cả caller sử dụng một kiểu lỗi nếu việc đó không thuộc yêu cầu.

## 7. Từ bằng chứng lịch sử tới một owner của policy

Một giải pháp sau khi xác nhận cùng quy tắc là tạo **CancellationEligibilityPolicy** hoặc hàm miền thuần có API rõ ràng, trả một kết quả mang lý do từ chối.

### 7.1. Hợp đồng decision không làm mất thông tin lỗi

```ts
type CancellationAssessment =
  | Readonly<{ eligible: true }>
  | Readonly<{
      eligible: false;
      reason: "WRONG_STATUS" | "WINDOW_EXPIRED";
    }>;

function assessStandardCancellation(
  order: OrderSnapshot,
  nowMs: number
): CancellationAssessment {
  if (order.status !== "PLACED") {
    return { eligible: false, reason: "WRONG_STATUS" };
  }

  if (nowMs - order.placedAtMs > CANCELLATION_WINDOW_MS) {
    return { eligible: false, reason: "WINDOW_EXPIRED" };
  }

  return { eligible: true };
}
```

**Tại sao không chỉ trả Boolean?** Với worker, Boolean là đủ. Nhưng API cần giữ **lý do lỗi** và thứ tự ưu tiên. Một result có discriminator giúp cả hai dùng **một quyết định chung**, còn adapter quyết định cách biểu diễn cho caller.

Policy này thuần: không gọi database, không lấy `Date.now()` âm thầm, không kiểm tra quyền người dùng, không gửi event. Nó nhận **snapshot đã xác minh** và thời điểm do caller cung cấp, nên dễ test tại mốc biên.

### 7.2. Adapter giữ đúng lỗi của kênh API

```ts
function assertStandardCancellation(
  order: OrderSnapshot,
  nowMs: number
): void {
  const assessment = assessStandardCancellation(order, nowMs);

  if (assessment.eligible) return;

  if (assessment.reason === "WRONG_STATUS") {
    throw new Error("Order is not cancellable");
  }

  throw new Error("Cancellation window expired");
}

function assertWebCancellationAfter(
  order: OrderSnapshot,
  nowMs: number
): void {
  assertStandardCancellation(order, nowMs);
}

function assertSupportSelfServiceAfter(
  order: OrderSnapshot,
  nowMs: number
): void {
  assertStandardCancellation(order, nowMs);
}

function canAutoCancelAfter(
  order: OrderSnapshot,
  nowMs: number
): boolean {
  return assessStandardCancellation(order, nowMs).eligible;
}
```

Các hàm `assertWebCancellationAfter` và `assertSupportSelfServiceAfter` là **adapter tương thích để minh họa đường caller cũ**. Nếu chúng thực sự chỉ forwarding và không phải public contract, sau khi chuyển hết caller có thể bỏ đi, gọi thẳng `assertStandardCancellation` ở boundary phù hợp. **Không giải Shotgun Surgery bằng cách thêm hàng chục Middle Man vô ích.**

Đồng thời, nếu hỗ trợ viên **được phép override** cửa sổ thời gian theo một quyền riêng, cần một use case/decision flow phân biệt đường **standard self-service** với **admin override**. Không dùng policy chung để vô tình tước một ngoại lệ hợp lệ.

### 7.3. Sơ đồ ownership sau khi tập trung quy tắc

```mermaid
flowchart LR
    W["Customer cancellation API"] --> P["assessStandardCancellation"]
    S["Support self-service"] --> P
    J["Auto-cancel selection"] --> P
    P --> O["OrderSnapshot + nowMs"]
    W --> E["HTTP error mapping + auth riêng"]
    S --> A["Support permission + audit riêng"]
    J --> Q["Queue/job orchestration riêng"]
```

Thay đổi thời hạn 24 → 12 giờ lúc này có **một nguồn diễn đạt quyết định**. Vẫn có thể cần sửa **test, tài liệu và thông báo**, nhưng không cần sửa ba công thức riêng ở runtime. Đó mới là điều muốn giảm.

### 7.4. Khi policy đặt tại Order thay vì một helper?

Có thể cân nhắc `order.assessCancellationAt(nowMs)` nếu Order là domain entity sở hữu trạng thái và mốc đặt, có một vòng đời rõ ràng. Một hàm thuần hoặc policy object cũng hợp lý nếu cùng rule cần dùng trên **snapshot, read model, worker và domain service**.

Chọn owner theo **trách nhiệm, dữ liệu và lý do thay đổi**; đừng đưa logic vào một thư mục `utils` chứa mọi thứ, cũng đừng ép toàn bộ hủy đơn vào entity phải biết API, database và event bus.

## 8. Giữ hợp đồng của ứng dụng: một policy chung không thay thế điều phối

Sau khi gom quyết định, các caller vẫn có việc riêng:

- Web API: authenticate/authorize, load order, lấy clock, kiểm tra đủ điều kiện, lưu và trả lỗi HTTP phù hợp.
- Support self-service: tương tự nhưng có context hỗ trợ đã được xác minh.
- Worker: quét dữ liệu để **chọn công việc**; khi thao tác thật vẫn phải kiểm tra trên trạng thái mới nhất.
- Repository: lưu/đọc dữ liệu, version hoặc transaction.
- Publisher/outbox: đảm bảo semantics của sự kiện theo thiết kế hệ thống.

Ví dụ một application service chỉ minh họa ranh giới:

```ts
interface OrderRepository {
  load(id: string): Promise<OrderSnapshot>;
  save(order: OrderSnapshot): Promise<void>;
}

type OrderCancelledEvent = Readonly<{
  type: "OrderCancelled";
  orderId: string;
  cancelledAtMs: number;
}>;

interface OrderPublisher {
  publish(event: OrderCancelledEvent): Promise<void>;
}

interface Clock {
  nowMs(): number;
}

class StandardCancellationService {
  constructor(
    private readonly repo: OrderRepository,
    private readonly events: OrderPublisher,
    private readonly clock: Clock
  ) {}

  async cancel(orderId: string): Promise<void> {
    const order = await this.repo.load(orderId);
    const nowMs = this.clock.nowMs();

    assertStandardCancellation(order, nowMs);

    await this.repo.save({ ...order, status: "CANCELLED" });
    await this.events.publish({
      type: "OrderCancelled",
      orderId,
      cancelledAtMs: nowMs
    });
  }
}
```

Ở đây service giữ thứ tự **load → clock → policy → save → publish**, trong khi policy chỉ quyết định đủ điều kiện. Đó là phân chia trách nhiệm, không phải “mọi đường gọi hủy đơn phải đi qua một class toàn năng”.

**Giới hạn quan trọng:** `save` rồi `publish` không tự là atomic; hai request đồng thời có thể cùng đọc `PLACED` và cùng publish, hoặc DB đã save nhưng publish thất bại. Hệ thống thật cần transaction/optimistic locking, conditional update, outbox/idempotency hoặc giải pháp tương ứng theo hợp đồng. **Refactoring policy không tự sửa concurrency hoặc bảo đảm giao event.**

## 9. Test trước/sau: quy tắc, lỗi và thời điểm

Lịch sử thay đổi chỉ cho biết **những chỗ có thể liên quan**. Để refactor an toàn, cần test bảo vệ một **hợp đồng độc lập**. Ví dụ TypeScript sử dụng Vitest; các hàm `...Before` và `...After` được đặt tên riêng để có thể so sánh trong cùng tài liệu.

### 9.1. Dữ liệu kiểm thử cụ thể

```ts
import { describe, expect, it } from "vitest";

const placedAtMs = Date.UTC(2026, 0, 10, 12, 0, 0);
const inWindowMs = placedAtMs + 60 * 60 * 1000;
const atCutoffMs = placedAtMs + CANCELLATION_WINDOW_MS;
const overCutoffMs = atCutoffMs + 1;

const placedOrder: OrderSnapshot = {
  id: "ORDER-101",
  placedAtMs,
  status: "PLACED"
};
```

Mốc `atCutoffMs` là **đúng 24 giờ**, không phụ thuộc timezone của máy chạy test; ở đây policy dùng elapsed milliseconds. Nếu nghiệp vụ thật nói “đến hết ngày địa phương” thay vì 24 giờ trôi qua, cần đặc tả thời gian khác và test DST/timezone tương ứng.

### 9.2. Test cả ba đường quyết định bằng một bảng hợp đồng

```ts
const cancellationCases = [
  {
    name: "PLACED trước hạn",
    order: placedOrder,
    nowMs: inWindowMs,
    eligible: true,
    error: null
  },
  {
    name: "PLACED đúng hạn",
    order: placedOrder,
    nowMs: atCutoffMs,
    eligible: true,
    error: null
  },
  {
    name: "PLACED quá hạn 1 ms",
    order: placedOrder,
    nowMs: overCutoffMs,
    eligible: false,
    error: "Cancellation window expired"
  },
  {
    name: "SHIPPED trong hạn",
    order: { ...placedOrder, status: "SHIPPED" as const },
    nowMs: inWindowMs,
    eligible: false,
    error: "Order is not cancellable"
  },
  {
    name: "SHIPPED quá hạn: lỗi trạng thái được ưu tiên",
    order: { ...placedOrder, status: "SHIPPED" as const },
    nowMs: overCutoffMs,
    eligible: false,
    error: "Order is not cancellable"
  }
] as const;

describe("standard cancellation eligibility contract", () => {
  it.each(cancellationCases)(
    "$name",
    ({ order, nowMs, eligible, error }) => {
      const decision = assessStandardCancellation(order, nowMs);

      expect(decision.eligible).toBe(eligible);
      expect(canAutoCancelBefore(order, nowMs)).toBe(eligible);
      expect(canAutoCancelAfter(order, nowMs)).toBe(eligible);

      const checks = [
        () => assertWebCancellationBefore(order, nowMs),
        () => assertSupportSelfServiceBefore(order, nowMs),
        () => assertWebCancellationAfter(order, nowMs),
        () => assertSupportSelfServiceAfter(order, nowMs)
      ];

      for (const check of checks) {
        if (error === null) {
          expect(check).not.toThrow();
        } else {
          expect(check).toThrow(error);
        }
      }
    }
  );
});
```

Test với **expected rõ ràng** giúp phát hiện nếu các bản trước/sau cùng mắc bug. `SHIPPED` quá hạn đặc biệt kiểm tra **thứ tự ưu tiên lỗi**: một refactor vô tình đánh giá thời hạn trước trạng thái sẽ trả lỗi khác.

### 9.3. Test decision reason thay vì chỉ Boolean

```ts
describe("cancellation decision reasons", () => {
  it("trả reason WINDOW_EXPIRED khi quá hạn", () => {
    expect(assessStandardCancellation(
      placedOrder,
      overCutoffMs
    )).toEqual({
      eligible: false,
      reason: "WINDOW_EXPIRED"
    });
  });

  it("trả reason WRONG_STATUS cho SHIPPED", () => {
    expect(assessStandardCancellation(
      { ...placedOrder, status: "SHIPPED" },
      overCutoffMs
    )).toEqual({
      eligible: false,
      reason: "WRONG_STATUS"
    });
  });

  it("giữ đúng mốc 24 giờ là hợp lệ", () => {
    expect(assessStandardCancellation(
      placedOrder,
      atCutoffMs
    )).toEqual({ eligible: true });
  });
});
```

Nếu API bên ngoài phải dùng mã lỗi có version hoặc nội dung được dịch đa ngôn ngữ, adapter cần map `reason` sang contract ấy. Policy không nên tự trả HTTP status, chuỗi UI hay dịch ngôn ngữ.

### 9.4. Test ranh giới I/O khi đưa policy vào service

```ts
function serviceFixture(
  initial: OrderSnapshot,
  nowMs: number
) {
  let stored = { ...initial };
  const trace: string[] = [];
  const emitted: OrderCancelledEvent[] = [];

  const repo: OrderRepository = {
    async load(id) {
      trace.push("load:" + id);
      return { ...stored };
    },
    async save(next) {
      trace.push("save:" + next.status);
      stored = { ...next };
    }
  };

  const events: OrderPublisher = {
    async publish(event) {
      trace.push("publish:" + event.type);
      emitted.push({ ...event });
    }
  };

  const clock: Clock = {
    nowMs() {
      trace.push("clock");
      return nowMs;
    }
  };

  return {
    repo, events, clock, trace, emitted,
    stored: () => ({ ...stored })
  };
}

describe("standard cancellation orchestration", () => {
  it("lưu trước khi phát event; lấy clock một lần", async () => {
    const f = serviceFixture(placedOrder, inWindowMs);
    const service = new StandardCancellationService(
      f.repo, f.events, f.clock
    );

    await service.cancel(placedOrder.id);

    expect(f.stored().status).toBe("CANCELLED");
    expect(f.trace).toEqual([
      "load:ORDER-101",
      "clock",
      "save:CANCELLED",
      "publish:OrderCancelled"
    ]);
    expect(f.emitted).toEqual([{
      type: "OrderCancelled",
      orderId: "ORDER-101",
      cancelledAtMs: inWindowMs
    }]);
  });

  it("đơn quá hạn không save hoặc publish", async () => {
    const f = serviceFixture(placedOrder, overCutoffMs);
    const service = new StandardCancellationService(
      f.repo, f.events, f.clock
    );

    await expect(service.cancel(placedOrder.id))
      .rejects.toThrow("Cancellation window expired");

    expect(f.trace).toEqual(["load:ORDER-101", "clock"]);
    expect(f.stored().status).toBe("PLACED");
    expect(f.emitted).toEqual([]);
  });
});
```

Fake repository trả snapshot theo giá trị và `save` ghi theo giá trị, **không mô phỏng ORM tracking hay transaction**. Cần test tích hợp với storage/queue thật nếu hợp đồng về concurrency, idempotency, rollback hoặc sự kiện đòi hỏi. Test ở đây bảo vệ **thứ tự và quyết định** của use case minh họa.

### 9.5. Test lịch sử thay đổi phải là test cho quy tắc, không phải cho commit

Không viết một test như “commit mới chỉ được sửa một file”. Refactoring tập trung policy vẫn có thể hợp lý cần sửa test, UI và API schema. Hãy viết **test nghiệp vụ** giữ những case từng gây bug:

- Đúng 24 giờ **được phép**; 24 giờ + 1 ms **không được phép**.
- Trạng thái không hợp lệ luôn bị từ chối.
- Hai kênh áp cùng chính sách chuẩn có **cùng quyết định**.
- Worker không chọn một đơn mà API đã từ chối theo cùng policy.
- Authorization, override, transaction và event side effects ở đúng tầng của chúng.

Nếu commit lịch sử từng sửa một bug “quên nhánh worker”, nên đưa **case đó** vào suite regression thay vì chỉ ghim số lượng file thay đổi.

## 10. Những nơi **không** nên gom dù cùng đổi ở Git

### 10.1. Mỗi tầng có một trách nhiệm khác nhau

Một tính năng mới cần cập nhật API DTO, domain rule, database migration, UI và test. Đây có thể là **thay đổi xuyên tầng đúng thiết kế**, không phải quy tắc bị phân tán. Tập trung những **quyết định trùng lặp**, không cố ép mọi lớp vào một file.

### 10.2. Các kênh có chính sách khác nhau một cách có chủ đích

Ví dụ:

- Khách hàng tự hủy: phải trong 24 giờ.
- Nhân viên hỗ trợ có quyền override: có thể hủy muộn trong tình huống đặc biệt và cần audit.
- Worker tự hủy: có thể bị giới hạn bởi cutoff khác theo lịch hoặc lý do vận hành.

Nếu lịch sử chứng minh chúng **thay đổi độc lập**, không nên tạo `CancellationEverythingPolicy` với hàng chục cờ `isAdmin`, `isWorker`, `ignoreLimit` chỉ để có một nơi chứa toàn bộ if.

Một giải pháp có thể giữ **policy chuẩn dùng chung**, còn đường **override** có một policy/use case riêng có contract rõ.

### 10.3. Test và tài liệu “cùng sửa” là hệ quả lành mạnh

Sau khi đổi policy, test, tài liệu hỗ trợ, nội dung UI và analytics dashboard có thể cần cập nhật theo hợp đồng. Đây không phải chứng cứ nên xóa test hay bắt UI đọc hằng số trong entity runtime.

### 10.4. Generated files và schema bindings

Một commit đổi schema có thể làm nhiều file sinh mã thay đổi. Đừng tự động gán nhãn Shotgun Surgery; hãy xác định **nguồn sinh mã** và các điểm định nghĩa có thẩm quyền. Số file thay đổi do codegen không phản ánh số vị trí phải tự quyết định nghiệp vụ.

### 10.5. Commit lớn vì tổ chức công việc, không vì coupling

Một PR kết hợp cleanup, format, rename và bugfix có thể tạo co-change giả. Ngược lại, team có thể chia một feature ra nhiều PR, khiến các file phụ thuộc không xuất hiện cùng commit. Vì vậy cần theo dõi **chuỗi PR/ticket và lý do sửa**, không chỉ commit adjacency.

### 10.6. Quy tắc giống cú pháp nhưng khác miền

Hai module cùng dùng `nowMs - createdAtMs > 24h` có thể đang kiểm tra **hạn hủy đơn** và **thời hạn xác nhận thanh toán** — trùng biểu thức nhưng khác hợp đồng, owner và khả năng thay đổi. Không gom thành helper “isExpired24h” toàn hệ thống chỉ vì chuỗi code giống nhau.

### 10.7. Dữ liệu lịch sử dùng policy version

Một đơn đã chốt trước khi cửa sổ hủy đổi có thể cần giữ **quy tắc cũ** theo hợp đồng. Nếu chỉ chuyển mọi nơi sang hằng số mới, bạn có thể làm sai dữ liệu lịch sử. Cần xác định ngày hiệu lực, policy version hoặc snapshot và test, không kết luận từ việc các file từng sửa cùng lúc.

## 11. Quy trình điều tra trước khi refactoring

```mermaid
flowchart TD
    A["Chọn một thay đổi nghiệp vụ cụ thể"] --> B["Tìm commit/PR liên quan"]
    B --> C["Lập danh sách file, method, hunk bị chạm"]
    C --> D["Lọc formatter, rename, generated, migration"]
    D --> E["Lập ma trận commit × điểm quyết định"]
    E --> F{"Các điểm có cùng ngữ nghĩa policy?"}
    F -- "Chưa rõ" --> G["Đọc caller, test, domain owner, ngoại lệ"]
    G --> F
    F -- "Không" --> H["Giữ ranh giới riêng, ghi lý do"]
    F -- "Có" --> I["Đặc tả hợp đồng + characterization tests"]
    I --> J["Tạo policy/owner chung và chuyển caller"]
    J --> K["Test biên, lỗi, I/O, auth và integration"]
    K --> L{"Giảm số nguồn quyết định và không đổi sai hợp đồng?"}
    L -- "Không" --> M["Xem lại owner, scope hoặc rollback thay đổi"]
    M --> J
    L -- "Có" --> N["Loại bản sao, cập nhật test/tài liệu"]
```

### Bước 1 — Chọn một thay đổi nhỏ có dấu vết rõ

Ưu tiên những yêu cầu đã từng gây lỗi bỏ sót: đổi phí, hạn hủy, điều kiện phân loại, business threshold, enum variant. Không bắt đầu bằng việc phân tích mọi file trong repo rồi tìm cách gom tất cả.

### Bước 2 — Gom bằng chứng history đủ ngữ cảnh

Tìm commit theo PR/ticket hoặc từ khóa nghiệp vụ, lấy danh sách file đổi và xem diff. Nếu có squash/rebase, xem PR discussion; nếu repo thiếu lịch sử, ghi nhận giới hạn và dùng test/caller/current code thay thế. Không bịa “đã đổi cùng nhau” nếu không có bằng chứng.

### Bước 3 — Phân loại hunk thành các nhóm

Ví dụ `Policy implementation`, `Policy caller/adaptor`, `Validation`, `Persistence`, `UI presentation`, `Tests`, `Generated formatting`. Chỉ những hunk **tự đưa ra cùng quyết định** mới là ứng viên chính để tập trung.

### Bước 4 — Phác đồ thị thay đổi với chú thích nguyên nhân

Ghi ai gọi ai và nơi nào chứa công thức. Một đường cạnh co-change nên có ghi chú như **“đổi mốc 24 giờ ở cả A/B”**, thay vì chỉ ghi “đổi trong cùng commit”.

### Bước 5 — Xác minh chính sách thực sự chung

Phỏng vấn/review với owner nếu cần; đối chiếu acceptance criteria, test, dữ liệu lịch sử và quyền override. Từ chối gom nếu hai ngữ nghĩa khác nhau. **Không suy luận hợp đồng chỉ từ việc ba phương thức có cùng tên `canCancel`.**

### Bước 6 — Khóa hành vi trước khi chuyển

Viết test cho đúng mốc biên, lỗi, thứ tự validation, side effect và những exception lịch sử. Nếu bản cũ có bug, phân biệt **characterization của bug** và **regression của hành vi mong muốn** để review thấy đây là sửa bug có chủ đích, không gọi tất cả là refactoring thuần.

### Bước 7 — Chuyển một điểm quyết định có owner rõ

Tạo policy/domain method với input tối thiểu và output mang ý nghĩa, tránh nhận cả `RequestContextEverything` hoặc gọi database từ công thức. Chuyển từng caller, giữ adapter tương thích khi cần, loại bản sao sau khi mọi đường đã dùng owner mới.

### Bước 8 — Kiểm chứng theo phạm vi rủi ro

Unit test policy; integration/contract test API và worker; nếu có database, queue, transaction hoặc nhiều instance, kiểm tra hành vi tương ứng. Đừng dùng một test gọi hàm thuần để khẳng định đã giải quyết consistency đa transaction.

### Bước 9 — Thử một yêu cầu tương lai

Giả lập “24 giờ → 12 giờ” hoặc “thêm trạng thái `PACKED` không được hủy”. Sau refactoring, **bao nhiêu implementation phải thay**, và có còn caller tự kiểm tra window/status không? Test, UI và tài liệu vẫn có thể phải sửa **vì đó là hợp đồng**, nhưng không nên tồn tại nhiều nguồn tính policy không được kiểm soát.

### Bước 10 — Ghi lại quyết định và giới hạn

Ghi policy owner, caller được dùng, ngoại lệ kênh, nguồn thời gian, version, test liên quan và lý do **không** gom những nhánh khác. Lịch sử quyết định này giúp người bảo trì sau này không tái tạo bản sao khi thêm feature.

## 12. Kiểm chứng tác dụng phụ và ranh giới thực thi

Một quy tắc đủ điều kiện hủy có thể thuần, nhưng **thực hiện hủy** thường thay đổi dữ liệu và phát sự kiện. Chuyển code từ ba caller về một policy không nên âm thầm thay đổi những hợp đồng ngoài phép quyết định.

| Phạm vi | Rủi ro khi gom code | Kiểm chứng phù hợp |
| --- | --- | --- |
| **Clock** | Mỗi caller gọi `Date.now()` nhiều lần hoặc ở thời điểm khác | Inject/fix clock, test đúng cutoff |
| **Thứ tự lỗi** | Worker boolean bị ép ném lỗi hoặc API đổi reason | Test từng adapter và case đồng thời sai status/quá hạn |
| **Authorization** | Policy thuần bị coi là đã kiểm tra quyền | API/worker giữ auth/permission theo nguồn tin cậy |
| **Status persistence** | Hai request cùng đọc `PLACED` và cùng hủy | Optimistic lock/conditional update, integration race test |
| **Event publication** | Save thành công nhưng publish lỗi, hoặc publish trước commit | Transaction/outbox/idempotency theo hợp đồng |
| **Multi-tenant** | Policy hoặc repository dùng mutable `currentTenant` global | Explicit context/tenant-scoped query và test isolation |
| **Worker selection** | Chọn đơn đủ điều kiện từ snapshot cũ rồi không kiểm tra lại | Revalidate tại thời điểm ghi, đảm bảo atomicity |
| **UI** | Hiển thị nút hủy từ client clock rồi tin là được hủy | Backend vẫn là nguồn quyết định cuối |
| **Historical rules** | Policy mới áp lên đơn đã chốt trước ngày hiệu lực | Policy version/effective date và test dữ liệu cũ |
| **API compatibility** | Caller cũ cần lỗi/response format khác | Adapter/versioning/contract test |

**Đừng đồng nhất “giảm ba if xuống một if” với “hệ thống an toàn khi đồng thời”.** Refactoring có thể giảm sai lệch quy tắc; persistence và event delivery vẫn cần thiết kế bảo đảm ở đúng tầng.

## 13. Một số anti-pattern khi dùng history

### 13.1. Gom file chỉ vì chúng thường cùng commit

Cùng commit có thể do codegen, formatter, chuyển package, migration hay thay schema. Trước khi trích abstraction, cần đối chiếu **hunk, bug, lý do thay đổi, owner và test**.

### 13.2. Chỉ tìm các đoạn code giống hệt nhau

Một nơi viết `elapsed <= limit`, nơi khác viết `elapsed > limit` rồi throw. Text search có thể không bắt tương đương. Lịch sử cùng sửa policy là manh mối để đọc **ngữ nghĩa**, không chỉ literal.

### 13.3. Nhìn một commit rồi tuyên bố xu hướng

Một commit lớn là điểm bắt đầu, không phải thống kê. Tìm **nhiều thay đổi cùng chủ đề** hoặc bug tái diễn, rồi kiểm tra giả thuyết; nếu chưa đủ lịch sử, nói rõ mức độ tin cậy.

### 13.4. Bỏ qua các thay đổi không đồng thời

Team có thể triển khai API ở PR này và worker ở PR sau. Không xuất hiện cùng commit không chứng minh chúng độc lập. Xem ticket/PR liên quan, release train và giai đoạn rollout.

### 13.5. Dùng chỉ số co-change không lọc nhiễu

Một file cấu hình formatter xuất hiện trong mọi commit có thể nối tất cả module trên đồ thị. Lọc migration/cơ học, cân nhắc độ lớn commit và phân tích ở cấp method trước khi suy ra coupling.

### 13.6. Chọn abstraction quá rộng

Thấy quy tắc hủy xuất hiện ba nơi rồi tạo `GlobalCancellationManager` chứa cả auth, DB, retry, email, UI message, worker schedule và policy. Vấn đề ban đầu đã chuyển thành **Large Class** và có thể **Global Data**. Chia trách nhiệm: policy thuần, các use case/adapter riêng.

### 13.7. Gom các kênh có ngoại lệ thật

Nhân viên hỗ trợ được cấp quyền override không nên bị buộc đi qua policy self-service mà không có đường xử lý hợp lệ. Tách **phần chung** và **khác biệt có chủ đích**, test quyền và audit.

### 13.8. Đổi policy cùng lúc với refactor nhưng không nói rõ

Nếu đang tập trung cửa sổ 24 giờ mà tiện tay đổi thành 12 giờ, một test thất bại có thể do business change, không phải do Move Method. Chốt baseline trước và tách sửa luật với di chuyển cấu trúc nếu có thể.

### 13.9. Dùng `git blame` để quy trách nhiệm cá nhân

`blame` phục vụ truy vết **lịch sử kỹ thuật**, không phải xác định ai “gây lỗi”. Commit gần nhất có thể chỉ format hoặc move code. Dùng kết quả để tìm bối cảnh và yêu cầu, không quy lỗi cho cá nhân.

### 13.10. Tối ưu để “một commit = một file”

Sau khi tập trung policy, một yêu cầu mới vẫn phải sửa test, tài liệu, UI hoặc migration. Điều muốn giảm là **số điểm tự triển khai cùng quyết định**, không phải tổng số file được phép xuất hiện trong một commit.

### 13.11. Bỏ qua giới hạn của dữ liệu lịch sử

Shallow clone, git history rewrite, repository split, squash và chuyển code giữa package có thể làm lịch sử khó truy vết. Ghi mức độ tin cậy và tìm thêm bằng chứng trong test, contract và các quyết định nghiệp vụ đã được lưu.

### 13.12. Đặt policy chung sai owner

Đưa điều kiện hủy vào `utils/time.ts` hoặc một singleton được mọi module import không tự làm rõ ai chịu trách nhiệm. Chọn nơi sở hữu **ngữ nghĩa hủy đơn**, khả năng test/version và input rõ ràng, không chỉ là file dễ truy cập.

## 14. Những chỉ số nên theo dõi trước và sau

| Chỉ số | Đo gì? | Cảnh báo diễn giải |
| --- | --- | --- |
| **Số điểm quyết định cùng policy** | Bao nhiêu hàm tự tính điều kiện hủy chuẩn? | Đếm cả adapter gọi chung không phải bản sao |
| **Độ rộng thay đổi một policy** | Một thay đổi thời hạn cần sửa bao nhiêu implementation? | Test/UI/docs vẫn có lý do chính đáng để đổi |
| **Co-change/Jaccard có lọc** | Các vị trí có thường sửa cùng chủ đề không? | Tương quan không chứng minh nguyên nhân |
| **Số bug bỏ sót caller** | Đã từng có nơi dùng quy tắc cũ sau release không? | Thiếu báo cáo không chứng minh không có bug |
| **Thời gian review yêu cầu đổi policy** | Reviewer có tìm được tất cả hiệu ứng không? | Còn phụ thuộc quy mô và quy trình team |
| **Test điều kiện biên** | 24h, 24h+1ms, trạng thái sai, lỗi ưu tiên | Coverage cao không bảo đảm mọi contract đúng |
| **Số hàm lấy thời gian hiện tại ngầm** | Clock coupling dễ tạo hành vi khác nhau | Không phải mọi `Date.now()` đều có vấn đề |
| **Số dependency của policy** | Policy có kéo auth/DB/events không? | Dependency hợp lý vẫn có thể tồn tại |
| **Số consumer ngoài repo** | Rủi ro API migration khi đổi hàm | Không có caller nội bộ không nghĩa public contract an toàn |
| **Số phiên bản rule đang có hiệu lực** | Đơn lịch sử cần policy khác không? | Nhiều version có thể là yêu cầu đúng |

### Cách so sánh có trách nhiệm

Một ghi nhận hữu ích:

> “Trước: ba điểm A/B/C tự tính cùng thời hạn hủy; hai bug lịch sử do một điểm chưa cập nhật. Sau: một policy có thẩm quyền, A/B/C chỉ dùng kết quả qua adapter; test biên/worker/API đạt. UI, test và tài liệu vẫn được cập nhật khi đổi contract.”

Một ghi nhận **không đủ**:

> “Trước đổi 12 file; sau đổi 3 file nên chắc chắn tốt hơn.”

Tổng số file là chỉ số thô, dễ bị ảnh hưởng bởi cách tổ chức test, formatter và commit. Phải nói **những trách nhiệm nào đã được gom** và **hợp đồng nào vẫn đúng**.

## 15. Bài tập vận dụng

### Bài tập A — Phân loại commit đa file

Một PR thêm trạng thái `PAID` cho đơn, sửa database schema, API, UI, domain logic và test. Chỉ dựa trên việc PR chạm năm tầng, có nên gắn nhãn Shotgun Surgery?

*Gợi ý:* Không. Đây có thể là thay đổi contract xuyên tầng hợp lệ. Hãy xem **mỗi tầng có tự đưa ra cùng một quyết định nghiệp vụ** hay chỉ thực hiện trách nhiệm của nó.

### Bài tập B — Tìm manh mối từ lịch sử

Ba commit đổi hạn hủy đều chỉnh cùng biểu thức `now - placedAt <= window` ở API web, tool hỗ trợ và worker. Đây là bằng chứng gì, và cần làm gì trước khi gom?

*Gợi ý:* Là giả thuyết mạnh về **một rule phân tán**. Đọc diff, kiểm tra quyền override, dữ liệu lịch sử và test trước khi đặt owner chung.

### Bài tập C — Co-change cao nhưng không phải smell

Một file `generated-client.ts` xuất hiện trong hầu hết commit đổi API, còn file schema thay theo cùng các commit. Jaccard rất cao. Vì sao chưa nên kết luận Shotgun Surgery?

*Gợi ý:* Client có thể được **sinh từ schema**, là hệ quả bình thường. Xác định nguồn mã có thẩm quyền, generated files và pipeline codegen.

### Bài tập D — Hai biểu thức khác chữ nhưng cùng nghĩa

`canAutoCancel` trả `elapsed <= window`, còn Customer API throw khi `elapsed > window`. Công cụ tìm chuỗi giống hệt có thể bỏ sót điều gì?

*Gợi ý:* Cùng một bất biến được viết dưới hai dạng. Dùng lịch sử sửa mốc biên, test và ngữ nghĩa để kiểm chứng, không chỉ tìm literal.

### Bài tập E — Quy tắc khác nhau theo kênh

Một tài liệu nội bộ cho phép admin hủy muộn khi có quyền đặc biệt và lý do audit bắt buộc. Có nên ép admin và khách tự phục vụ dùng chính xác cùng policy Boolean?

*Gợi ý:* Không. Chia sẻ điều kiện tiêu chuẩn nếu phù hợp; quản lý override bằng policy/use case có hợp đồng riêng, kiểm tra quyền và audit. Một hàm với `skipAllChecks` có thể nguy hiểm.

### Bài tập F — Mốc đúng 24 giờ

Một PR tập trung policy đổi `elapsed > 24h` thành `elapsed >= 24h`. Test chỉ kiểm tra 1 giờ và 48 giờ đều xanh. Vì sao vẫn có regression?

*Gợi ý:* Đúng 24 giờ trước đây hợp lệ, nay bị từ chối. Thêm test `atCutoffMs` và `atCutoffMs + 1` với Clock cố định.

### Bài tập G — Worker chọn theo snapshot cũ

Worker dùng policy chung chọn đơn đủ điều kiện, nhưng trước khi ghi `CANCELLED`, request khác đã chuyển đơn sang `SHIPPED`. Policy đã tập trung có tự bảo đảm an toàn không?

*Gợi ý:* Không. Cần kiểm tra lại trên trạng thái mới và bảo vệ ghi bằng transaction/optimistic lock/conditional update; test concurrency theo storage thật.

### Bài tập H — History chỉ có một commit lớn

Repo đã squash toàn bộ giai đoạn phát triển thành một commit. Có thể dùng co-change để kết luận gì?

*Gợi ý:* Rất ít. Ghi giới hạn lịch sử, xem code hiện tại, caller, test, kiến trúc và PR/ticket nếu có. Không tự bịa chuỗi commit “đã từng sửa cùng nhau”.

### Bài tập I — LSP và ownership

Reviewer đề xuất đưa `assertStandardCancellation` vào một base controller để API web và support cùng kế thừa. Có giải được gốc Shotgun Surgery không?

*Gợi ý:* Có thể giảm bản sao trước mắt nhưng tạo coupling qua inheritance và không giúp worker dùng policy. Cân nhắc domain method/policy nhỏ được **kết hợp**, còn controller giữ trách nhiệm auth/HTTP.

### Bài tập J — Quy tắc xuất hiện ở test và tài liệu

Sau refactor, mỗi lần đổi hạn hủy phải cập nhật một policy, nhiều test regression, nội dung trợ giúp và thông báo UI. Có thể gọi còn Shotgun Surgery không?

*Gợi ý:* Không chỉ vì số file. Tập trung policy giảm **nguồn quyết định**, còn cập nhật test/docs/communication là trách nhiệm hợp lệ của thay đổi hợp đồng.

### Bài tập K — Dữ liệu lịch sử theo ngày hiệu lực

Năm trước đơn đặt theo cửa sổ 48 giờ, hiện nay là 24 giờ. Khi khôi phục đơn cũ, policy mới làm đơn hết hạn sớm hơn điều khách được hứa. Lịch sử sửa code gợi ý điều gì?

*Gợi ý:* Một commit policy có thể là thay đổi với **ngày hiệu lực/version**, không nhất thiết áp dụng hồi tố. Làm rõ contract lịch sử, snapshot hoặc policy version thay vì gom thành một hằng số áp cho mọi đơn.

### Bài tập L — Chỉ số sai mục tiêu

Team đặt KPI “sau refactor mỗi commit chỉ sửa tối đa 2 file”. Hậu quả có thể là gì?

*Gợi ý:* Người phát triển có thể bỏ test/docs hoặc chia PR không có lý do. Đo **số nguồn quy tắc và lỗi bỏ sót**, không dùng tổng file như mục tiêu tuyệt đối.

### Phiếu điều tra từ Git history đến refactoring

```text
Thay đổi nghiệp vụ:       Đổi cửa sổ hủy tiêu chuẩn / sửa mốc biên
Nguồn lịch sử:            Commit + PR/ticket + diff (không chỉ tên file)
Bằng chứng giả lập:       8f31a21, 2be0d64, 6cd91af
Vị trí cùng quyết định:   Customer API, Support self-service, Worker
Vị trí cập nhật hợp lệ:   UI, test, tài liệu, API contract
Nhiễu đã loại:            Formatter, rename, generated, migration độc lập
Quy tắc chung:            PLACED và elapsed <= cancellation window
Mốc biên:                 Đúng 24h hợp lệ; 24h+1ms không hợp lệ
Lỗi cần giữ:              WRONG_STATUS trước WINDOW_EXPIRED
Ngoại lệ cần tách:        Admin override, policy version lịch sử
Owner đề xuất:            Standard cancellation domain policy
Giải pháp:                Decision result + adapter ở từng caller
Không chuyển vào policy:  Auth, HTTP status, DB, event bus, transaction
Test:                     API/worker contract, clock boundary, I/O trace
Kiểm tra thêm:            Concurrency, outbox, tenant, API compatibility
Chỉ số trước/sau:         Số điểm tự tính policy, bug bỏ sót, co-change
Giới hạn bằng chứng:      Lịch sử có thể thiếu/squash; không quy trách nhiệm cá nhân
Tiêu chí hoàn tất:        Một nguồn quyết định, caller đúng hợp đồng
```

## Ghi nhớ

**Dùng lịch sử thay đổi để tìm quy tắc bị phân tán, không phải để kết luận mọi commit chạm nhiều file đều có Shotgun Surgery.** Bắt đầu từ **một lý do thay đổi có nghĩa**, tìm commit/PR và đọc diff ở cấp method, lập ma trận **commit × điểm quyết định**, loại nhiễu từ formatter, codegen, migration và thay đổi nhiều tầng hợp lệ. Chỉ khi **ngữ nghĩa, người sở hữu và hợp đồng** xác nhận một quyết định đang được cài lặp, hãy tập trung nó vào policy/domain method phù hợp, giữ những adapter khác biệt ở từng kênh. Dùng **test biên, lỗi, caller, thứ tự I/O và kiểm chứng integration** để bảo đảm không thay đổi sai hành vi. Chỉ số co-change, Jaccard, churn và số file sửa giúp định hướng điều tra, nhưng không thay thế hiểu biết nghiệp vụ. Kết quả cần đạt là **ít nguồn quyết định bị sao chép hơn, ít nguy cơ bỏ sót thay đổi hơn và trách nhiệm rõ hơn**, không phải chỉ làm commit nhỏ đi.
